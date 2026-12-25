"""Explicit multimodal LoRA SFT. The default config runs the frozen five-update T0."""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from uuid import uuid4

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_data import require
from scripts.sft_dataset import load_partitions, prepare_example, SPLITS
from scripts.vlm_adapter import Qwen3VLAdapter
from scripts import evaluate, vlm_harness, sft_runtime as runtime
from contextlib import nullcontext

REPO = Path(__file__).resolve().parents[1]
PROJECTIONS = ('q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj')


def write_json(path, value):
    with Path(path).open('w') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def validate_config(config):
    runtime.validate_options(config)
    require(type(config.get('gradient_checkpointing',False)) is bool, 'gradient_checkpointing must be boolean')
    require(not config.get('adapter_path'), 'Training must start from the original base student')
    require(config['micro_batch_size'] == 1, 'This implementation processes one multimodal example per microbatch')
    require(('epochs' in config) != ('updates' in config), 'Specify either epochs or updates, not both')
    for key in (('epochs' if 'epochs' in config else 'updates'), 'gradient_accumulation', 'rank', 'alpha', 'max_new_tokens'):
        require(type(config[key]) is int and config[key] > 0, 'Invalid '+key)
    for key in ('learning_rate','max_grad_norm','disk_reserve_gib','artifact_budget_gib'):
        require(isinstance(config[key], (int,float)) and math.isfinite(config[key]) and config[key] > 0, 'Invalid '+key)
    require(0 <= config['lora_dropout'] < 1 and config['weight_decay'] >= 0, 'Invalid regularization')
    require(config['dtype'] in ('float32','float16','bfloat16'), 'Precision must be explicit')
    require(config['device'] != 'auto', 'Backend must be explicit; no silent fallback')
    require(os.environ.get('PYTORCH_ENABLE_MPS_FALLBACK', '0') != '1', 'Disable implicit MPS fallback')
    require(isinstance(config['revision'], str) and len(config['revision']) == 40, 'Pin an exact model revision')
    require(set(config['datasets']) == set(SPLITS), 'Need train/validation/test paths')
    require(config['min_pixels'] <= config['max_pixels'], 'Invalid image bounds')


def read_config(path):
    config = runtime.resolve_options(json.loads(Path(path).read_text()))
    if os.environ.get('VLM_DATA_DIR'): config['data_root'] = os.environ['VLM_DATA_DIR']
    validate_config(config)
    return config


def validate_dataset_provenance(config, provenance):
    """Optional exact-snapshot gate; dynamic full-dataset configurations stay dynamic."""
    expected = config.get('expected_datasets')
    if expected is None: return
    require(set(expected) == set(SPLITS), 'Frozen experiment requires all three dataset expectations')
    for split in SPLITS:
        require(provenance[split]['count'] == expected[split]['count'], f'Frozen {split} count mismatch')
        require(provenance[split]['sha256'] == expected[split]['sha256'], f'Frozen {split} checksum mismatch')


def disk_guard(config, path, extra_bytes=0):
    free = shutil.disk_usage(path).free
    needed = (config['disk_reserve_gib'] + config['artifact_budget_gib'])*2**30 + extra_bytes
    require(free >= needed, f'Disk reserve failed: {free/2**30:.2f} GiB free; need {needed/2**30:.2f} GiB including artifacts')
    return free


def memory_sample(torch, device):
    return runtime.memory_sample(torch,device,REPO)


def event(adapter, phase=None, name='boundary', **values):
    monitor = getattr(adapter,'monitor',None)
    if monitor is not None: monitor.event(phase,name,**values)


def batch_context(batch):
    labels=batch['labels']
    return dict(sequence_length=labels.shape[1],supervised_tokens=int((labels[:,1:]!=-100).sum()),
                image_grid_thw=batch['image_grid_thw'].cpu().tolist() if 'image_grid_thw' in batch else None)


def autocast(adapter):
    precision=getattr(adapter,'precision',None)
    return precision.autocast() if precision else nullcontext()


def phase_cleanup(adapter, config):
    if not config.get('clear_device_cache',False):return
    event(adapter,name='before_cache_cleanup')
    runtime.clear_cache(adapter.torch,adapter.device,config.get('clear_device_cache',False))
    event(adapter,name='after_cache_cleanup')


def causal_loss(logits, labels):
    """Standard next-token cross-entropy, with exactly one causal shift."""
    import torch.nn.functional as F
    shifted = labels[:, 1:].contiguous()
    count = int((shifted != -100).sum())
    require(count > 0, 'No supervised next tokens')
    import torch
    with torch.autocast(logits.device.type,enabled=False):
        loss = F.cross_entropy(logits[:, :-1].float().contiguous().view(-1, logits.shape[-1]), shifted.view(-1), ignore_index=-100)
    return loss, count


def forward_loss(model, batch):
    labels = batch['labels']
    # All supervised positions are a contiguous response suffix. Project only its
    # preceding states plus the final state: identical CE, smaller vocabulary logits.
    count = int((labels != -100).sum())
    require(bool((labels[:, -(count+1):-count] == -100).all()), 'Expected masked prefix and response suffix')
    output = model(**{k:v for k,v in batch.items() if k != 'labels'},
                   use_cache=False, logits_to_keep=count+1)
    loss, actual = causal_loss(output.logits, labels[:, -(count+1):])
    require(actual == count and bool(loss.isfinite()), 'Nonfinite loss or causal-token count mismatch')
    return loss, count


def measure_loss(adapter, examples, root):
    torch = adapter.torch
    adapter.model.eval(); total, count = 0.0, 0
    with torch.no_grad():
        for index, example in enumerate(examples):
            event(adapter,name='before_prepare',microbatch=index+1)
            batch, _ = prepare_example(adapter.processor, example, root, adapter.device)
            if getattr(adapter,'monitor',None):event(adapter,name='before_forward',**batch_context(batch))
            with autocast(adapter):loss, n = forward_loss(adapter.model, batch)
            event(adapter,name='after_forward')
            total += float(loss)*n; count += n
            del batch, loss
    adapter.synchronize()
    return dict(loss=total/count, supervised_tokens=count, examples=len(examples))


def frozen_hashes(model):
    """Hash every original parameter byte, streaming one tensor at a time to CPU."""
    result = {}
    for name, parameter in model.named_parameters():
        if 'lora_' in name: continue
        require(not parameter.requires_grad and parameter.grad is None, 'Original parameter was trainable: '+name)
        normalized = name.removeprefix('base_model.model.').replace('.base_layer.', '.')
        data = parameter.detach().cpu().contiguous()
        result[normalized] = hashlib.sha256(memoryview(data.view(-1).view(__import__('torch').uint8).numpy())).hexdigest()
    return result


def initialize_lora(adapter, config):
    import torch
    from peft import LoraConfig, get_peft_model
    targets = [name for name, module in adapter.model.named_modules()
               if name.startswith('model.language_model.layers.') and name.rsplit('.',1)[-1] in PROJECTIONS
               and isinstance(module, torch.nn.Linear)]
    require(len(targets) == config['expected_target_modules'], 'Unexpected language projection count')
    torch.manual_seed(config['seed'])
    adapter.model = get_peft_model(adapter.model, LoraConfig(r=config['rank'], lora_alpha=config['alpha'],
        lora_dropout=config['lora_dropout'], target_modules=targets, bias='none', task_type='CAUSAL_LM'))
    trainable = {n:p for n,p in adapter.model.named_parameters() if p.requires_grad}
    require(all('lora_' in n and '.language_model.layers.' in n for n in trainable), 'Unexpected trainable weights')
    for parameter in trainable.values():parameter.data=parameter.data.float()
    count = sum(p.numel() for p in trainable.values())
    require(count == config['expected_trainable_parameters'], 'Unexpected trainable parameter count')
    adapter.model.config.use_cache = False
    if config['gradient_checkpointing']:
        adapter.model.enable_input_require_grads()
        adapter.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False,'preserve_rng_state':True})
    return dict(target_modules=targets, target_module_count=len(targets), trainable_parameters=count,
                trainable_tensors=len(trainable), total_parameters=sum(p.numel() for p in adapter.model.parameters()),
                gradient_checkpointing=config['gradient_checkpointing'], use_cache_during_training=False,
                trainable_dtypes=sorted({str(p.dtype) for p in trainable.values()}))


def update_groups(size, accumulation, updates, seed):
    """Shuffle each epoch; finish short groups using their actual token denominator."""
    require(size > 0 and accumulation > 0 and updates > 0, 'Empty or invalid update schedule')
    rng = random.Random(seed); completed = 0
    while completed < updates:
        order = list(range(size)); rng.shuffle(order)
        for start in range(0, size, accumulation):
            yield order[start:start+accumulation]
            completed += 1
            if completed == updates: return


def training_schedule(size, config):
    """Derive updates from actual approved size; never carry gradients across epochs."""
    require(size > 0, 'Empty training partition')
    per_epoch = math.ceil(size/config['gradient_accumulation'])
    updates = config['epochs']*per_epoch if 'epochs' in config else config['updates']
    for step, indices in enumerate(update_groups(size,config['gradient_accumulation'],updates,config['seed'])):
        yield dict(epoch=step//per_epoch+1, indices=indices, epoch_end=(step+1)%per_epoch==0)


def train_updates(adapter, examples, root, config, output, epoch_callback=None, schedule=None):
    torch = adapter.torch
    parameters = {n:p for n,p in adapter.model.named_parameters() if p.requires_grad}
    initial = {n:p.detach().cpu().clone() for n,p in parameters.items()}
    optimizer = torch.optim.AdamW(parameters.values(), lr=config['learning_rate'], weight_decay=config['weight_decay'])
    precision = getattr(adapter,'precision',None) or runtime.Precision(torch,dict(config,device=adapter.device))
    records = []
    with Path(output).open('x') as stream:
        for step, group in enumerate(schedule if schedule is not None else training_schedule(len(examples),config),1):
            indices = group['indices']
            event(adapter,'train','before_update',epoch=group['epoch'],update=step,microbatch=None,sequence_length=None,image_grid_thw=None,supervised_tokens=None,
                  loss_scale=precision.scaler.get_scale() if precision.scaler else 1.0)
            disk_guard(config, root)
            adapter.synchronize(); started = time.perf_counter()
            adapter.model.train(); optimizer.zero_grad(set_to_none=True)
            batches = [prepare_example(adapter.processor, examples[i], root)[0] for i in indices]
            denominator = sum(int((b['labels'][:,1:] != -100).sum()) for b in batches)
            value = 0.0
            micro_times=[]
            for micro, batch in enumerate(batches,1):
                event(adapter,name='before_transfer',microbatch=micro,**batch_context(batch))
                batch = {k:v.to(adapter.device) for k,v in batch.items()}
                adapter.synchronize(); micro_started=time.perf_counter()
                event(adapter,name='before_forward')
                with precision.autocast():loss, count = forward_loss(adapter.model, batch)
                adapter.synchronize();event(adapter,name='after_forward',forward_seconds=time.perf_counter()-micro_started)
                value += float(loss.detach())*count/denominator
                backward_started=time.perf_counter();event(adapter,name='before_backward')
                precision.backward(loss*count/denominator)
                adapter.synchronize()
                micro_seconds=time.perf_counter()-micro_started;micro_times.append(micro_seconds)
                event(adapter,name='after_backward',microbatch_seconds=micro_seconds,backward_seconds=time.perf_counter()-backward_started,
                      examples_per_second=1/micro_seconds,supervised_tokens_per_second=count/micro_seconds)
                del loss, batch
            precision.unscale(optimizer)
            gradients = {n:p.grad for n,p in parameters.items()}
            require(all(g is not None and bool(g.isfinite().all()) for g in gradients.values()), 'Missing/nonfinite unscaled LoRA gradient; optimizer not stepped (FP16 AMP: consider a lower grad_scaler_init_scale)')
            nonzero = sum(bool(g.count_nonzero()) for g in gradients.values())
            require(nonzero > 0, 'All LoRA gradients are zero')
            norm = torch.nn.utils.clip_grad_norm_(list(parameters.values()), config['max_grad_norm'], error_if_nonfinite=True)
            before = {n:p.detach().cpu().clone() for n,p in parameters.items()}
            event(adapter,name='before_optimizer_step')
            optimizer_started = time.perf_counter()
            precision.step(optimizer); adapter.synchronize()
            event(adapter,name='after_optimizer_step',optimizer_step_seconds=time.perf_counter()-optimizer_started)
            delta2, changed, maximum = 0.0, 0, 0.0
            for name, p in parameters.items():
                require(bool(p.isfinite().all()), 'Nonfinite updated LoRA parameter')
                delta = p.detach().cpu()-before[name]
                delta2 += float(delta.double().square().sum()); changed += bool(delta.count_nonzero())
                maximum = max(maximum,float(delta.abs().max()))
            require(changed > 0, 'Optimizer did not change LoRA parameters')
            seconds = time.perf_counter()-started
            row = dict(update=step, epoch=group['epoch'], loss=value, supervised_tokens=denominator, training_indices=indices,
                       microbatches=len(indices), microbatch_seconds=micro_times, gradient_norm_before_clip=float(norm), nonzero_gradient_tensors=nonzero,
                       gradient_tensors=len(gradients), changed_tensors=changed, update_l2=math.sqrt(delta2),
                       maximum_parameter_change=maximum, learning_rate=config['learning_rate'],
                       seconds=seconds, examples_per_second=len(indices)/seconds,
                       supervised_tokens_per_second=denominator/seconds, memory=memory_sample(torch,adapter.device))
            records.append(row); stream.write(json.dumps(row,allow_nan=False)+'\n'); stream.flush()
            print(json.dumps(row),flush=True)
            event(adapter,name='after_update',update_seconds=seconds,examples_per_second=len(indices)/seconds,supervised_tokens_per_second=denominator/seconds)
            del batches, gradients, before
            if group['epoch_end'] and epoch_callback is not None:
                epoch_callback(group['epoch'], step)
    total2 = sum(float((p.detach().cpu()-initial[n]).double().square().sum()) for n,p in parameters.items())
    del optimizer, initial
    return records, math.sqrt(total2)


def adapter_identity(adapter, config):
    return dict(model_id=config['model_id'], revision=adapter.revision, harness=vlm_harness.identity(),
                min_pixels=config['min_pixels'], max_pixels=config['max_pixels'])


def save_adapter(adapter, config, directory):
    directory = Path(directory)
    adapter.model.save_pretrained(directory, safe_serialization=True, save_embedding_layers=False)
    write_json(directory/'training_identity.json', adapter_identity(adapter,config))
    from peft import get_peft_model_state_dict
    tensors = get_peft_model_state_dict(adapter.model)
    checks = tensor_checks(tensors)
    write_json(directory/'tensor_checksums.json', checks)
    return sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())


def complete_epoch(adapter, config, run, data, root, frozen, epoch, step):
    """Diagnostic eval and adapter-only save; never select an epoch using its loss."""
    started = time.perf_counter()
    phase_cleanup(adapter,config)
    losses = evaluate_losses(adapter,data,root,epoch,step)
    phase_cleanup(adapter,config)
    require(frozen_hashes(adapter.model)==frozen, 'Original pretrained weights changed')
    disk_guard(config,root)
    path = run/'adapter' if epoch==config['epochs'] else run/'checkpoints'/f'epoch-{epoch:03d}'
    size = save_adapter(adapter,config,path)
    row = dict(epoch=epoch,update=step,losses=losses,adapter_path=path.relative_to(run).as_posix(),
               adapter_bytes=size,seconds=time.perf_counter()-started,
               frozen_parameters_unchanged=True,memory=memory_sample(adapter.torch,adapter.device))
    with (run/'epoch_metrics.jsonl').open('a') as stream: stream.write(json.dumps(row,allow_nan=False)+'\n')
    return row


def model_provenance(adapter, config):
    from huggingface_hub import snapshot_download
    snapshot = Path(snapshot_download(config['model_id'],revision=adapter.revision,cache_dir=config['cache_dir'],local_files_only=True))
    files = {}
    for path in sorted(snapshot.iterdir()):
        if not path.is_file(): continue
        sha = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda:stream.read(8*1024*1024), b''): sha.update(block)
        files[path.name] = dict(bytes=path.stat().st_size, sha256=sha.hexdigest())
        # Hugging Face LFS blobs are named by their content SHA-256.
        blob = path.resolve().name
        if len(blob) == 64: require(sha.hexdigest() == blob, 'Cached model blob checksum mismatch')
    return dict(**adapter_identity(adapter,config), snapshot=str(snapshot), files=files,
                cache_bytes=sum(v['bytes'] for v in files.values()), device=adapter.device, dtype=adapter.dtype,
                versions={p:importlib.metadata.version(p) for p in ('torch','torchvision','transformers','peft','accelerate','matplotlib')},
                python=sys.version, process_id=os.getpid())


def evaluate_losses(adapter, data, root, epoch=0, update=0):
    losses={}
    for split in ('train','validation'):
        event(adapter,split+'_loss','phase_start',epoch=epoch,update=update)
        losses[split]=measure_loss(adapter,data[split],root)
    return losses


def generate_predictions(adapter, data, root, path, phase):
    event(adapter,phase,'phase_start')
    def before(index):event(adapter,name='before_generation',microbatch=index+1)
    def after(index, row):
        event(adapter,name='after_generation',sequence_length=row.get('input_tokens'),
              image_grid_thw=row.get('image_grid_thw'),generated_tokens=row.get('generated_tokens'),
              inference_seconds=row.get('inference_seconds'))
    with autocast(adapter):
        return evaluate.generate_predictions(adapter,data,root,path,before_example=before,after_example=after)


def frozen_data(run, config):
    root=Path(config['data_root']).resolve()
    paths={s:str((run/'dataset'/(s+'.jsonl')).relative_to(root)) for s in SPLITS}
    data, provenance=load_partitions(root,paths)
    original=json.loads((run/'dataset_provenance.json').read_text())
    require(all(provenance[s]['sha256']==original[s]['sha256'] for s in SPLITS),'Frozen dataset changed')
    validate_dataset_provenance(config,provenance)
    return data


def tensor_checks(tensors):
    import torch
    return {n:hashlib.sha256(p.detach().cpu().contiguous().view(-1).view(torch.uint8).numpy().tobytes()).hexdigest()
            for n,p in tensors.items()}


def reload_worker(run):
    return model_worker(Path(run),'reload')


def plot_losses(run, metrics, initial, final, epochs=()):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1,2,figsize=(10,4))
    axes[0].plot([r['update'] for r in metrics],[r['loss'] for r in metrics], marker='o',label='Training update CE')
    for split in ('train','validation'):
        points = [(0,initial[split]['loss'])]+[(r['update'],r['losses'][split]['loss']) for r in epochs]
        if points[-1][0] == len(metrics): points[-1] = (len(metrics),final[split]['loss'])
        else: points.append((len(metrics),final[split]['loss']))
        axes[0].plot([p[0] for p in points],[p[1] for p in points],marker='s',linestyle='--',label=split+' eval CE')
    axes[0].set(xlabel='Optimizer updates',ylabel='Assistant token cross-entropy'); axes[0].legend()
    axes[1].plot([r['update'] for r in metrics],[r['gradient_norm_before_clip'] for r in metrics],marker='o')
    axes[1].set(xlabel='Optimizer update',ylabel='Gradient norm before clipping')
    fig.tight_layout(); fig.savefig(Path(run)/'training_loss.png',dpi=150); plt.close(fig)


def selected_schedule(size, config, audits=None):
    schedule=list(training_schedule(size,config))
    if config.get('diagnostic_updates'):
        schedule=schedule[:config['diagnostic_updates']]
        if config.get('diagnostic_max_grid') and audits is not None:
            index=max(range(size),key=lambda i:(math.prod(audits['train'][i]['shapes']['pixel_values']),audits['train'][i]['total_tokens']))
            if index not in schedule[1]['indices']:schedule[1]['indices'][-1]=index
    return schedule


def save_schedule(run, data, config, audits=None):
    groups=selected_schedule(len(data['train']),config,audits)
    write_json(run/'schedule.json',dict(approved_counts={s:len(data[s]) for s in SPLITS},
               optimizer_updates=len(groups),microbatches=sum(len(r['indices']) for r in groups),
               epochs=config.get('epochs'),gradient_accumulation=config['gradient_accumulation'],
               diagnostic=bool(config.get('diagnostic_updates')),
               maximum_grid_included=bool(config.get('diagnostic_max_grid') and audits is not None),
               primary_checkpoint='diagnostic final' if config.get('diagnostic_updates') else 'final configured epoch/update',groups=groups))
    return groups


def worker_identity(run, config):
    return dict(process_id=os.getpid(),config_sha256=hashlib.sha256((run/'config.json').read_bytes()).hexdigest(),
                dataset_sha256={s:hashlib.sha256((run/'dataset'/(s+'.jsonl')).read_bytes()).hexdigest() for s in SPLITS},
                model_id=config['model_id'],revision=config['revision'],dtype=config['dtype'],mixed_precision=config['mixed_precision'],
                seed=config['seed'],min_pixels=config['min_pixels'],max_pixels=config['max_pixels'])


def model_worker(run, phase):
    """One model lifecycle; baseline/training may share it only when isolation is off."""
    run=Path(run).resolve();config=runtime.resolve_options(json.loads((run/'config.json').read_text()))
    validate_config(config);watermarks=runtime.configure_environment(config)
    if 'effective_mps_watermarks' in config:
        require(watermarks==config['effective_mps_watermarks'],'Allocator environment changed between processes')
    import torch
    root=Path(config['data_root']).resolve();data=frozen_data(run,config)
    diagnostic=bool(config['diagnostic_updates']);prefix='reload' if phase=='reload' else 'baseline' if phase=='baseline' else 'training'
    adapter=None
    monitor=runtime.ResourceMonitor(None,'cpu',config,root,run/prefix)
    try:
        with monitor:
            monitor.event('loading','before_model_load')
            precision=runtime.Precision(torch,config)
            torch.manual_seed(config['seed']);random.seed(config['seed'])
            adapter=Qwen3VLAdapter(dict(config,adapter_path=str(run/'adapter')) if phase=='reload' else config)
            adapter.precision=precision;adapter.monitor=monitor
            monitor.torch=torch;monitor.device=adapter.device
            monitor.event('loading','after_model_load',mps_watermarks=watermarks)
            identity=worker_identity(run,config);write_json(run/(prefix+'_identity.json'),identity)
            if phase=='reload':
                from peft import get_peft_model_state_dict
                expected=json.loads((run/'adapter/tensor_checksums.json').read_text())
                require(tensor_checks(get_peft_model_state_dict(adapter.model))==expected,'Reloaded adapter differs from saved tensors')
                if diagnostic:
                    event(adapter,'validation_loss','phase_start')
                    losses={'validation':measure_loss(adapter,data['validation'][:1],root)};summary=None
                else:
                    losses=evaluate_losses(adapter,data,root)
                    phase_cleanup(adapter,config)
                    summary=generate_predictions(adapter,data['test'],root,run/'adapted_predictions.jsonl','adapted_generation')
                write_json(run/'reload.json',dict(**identity,adapter_tensors_verified=True,losses=losses,evaluation=summary,
                           memory=monitor.report(),device=adapter.device))
            else:
                provenance=model_provenance(adapter,config)
                previous=run/'model_provenance.json'
                if previous.exists():
                    old=json.loads(previous.read_text())
                    for key in ('model_id','revision','harness','min_pixels','max_pixels','files','device','dtype'):
                        require(provenance[key]==old[key], 'Model/processor identity changed between phases: '+key)
                else:write_json(previous,provenance)
                if not (run/'loss_mask_audit.json').exists():
                    audits={}
                    event(adapter,'mask_audit','phase_start')
                    for split in SPLITS:
                        audits[split]=[]
                        for i,example in enumerate(data[split]):
                            event(adapter,name='before_prepare',microbatch=i+1)
                            batch,audit=prepare_example(adapter.processor,example,root)
                            audits[split].append(audit);del batch
                    write_json(run/'loss_mask_audit.json',audits)
                else:audits=json.loads((run/'loss_mask_audit.json').read_text())
                adapter.model.requires_grad_(False)
                event(adapter,'integrity','before_frozen_hash')
                frozen=frozen_hashes(adapter.model)
                original=run/'frozen_parameter_checksums.json'
                if original.exists():require(frozen==json.loads(original.read_text()),'Base weights changed between phases')
                else:write_json(original,frozen)
                do_baseline=phase in ('baseline','combined') and (not diagnostic or config['diagnostic_prelude'])
                if do_baseline:
                    initial=evaluate_losses(adapter,data,root);write_json(run/'initial_losses.json',initial)
                    phase_cleanup(adapter,config)
                    baseline=generate_predictions(adapter,data['test'],root,run/'base_predictions.jsonl','base_generation')
                    write_json(run/'baseline_evaluation.json',baseline)
                    require(baseline['runtime_errors']==0,'Base generation failed; see saved raw attempt')
                    phase_cleanup(adapter,config)
                if phase!='baseline':
                    event(adapter,'lora','before_initialize')
                    write_json(run/'lora_audit.json',initialize_lora(adapter,config))
                    require(frozen_hashes(adapter.model)==frozen,'LoRA injection changed original weights')
                    phase_cleanup(adapter,config)
                    schedule=save_schedule(run,data,config,audits)
                    epoch_records=[]
                    def finish_epoch(epoch,step):
                        epoch_records.append(complete_epoch(adapter,config,run,data,root,frozen,epoch,step))
                    metrics,delta=train_updates(adapter,data['train'],root,config,run/'training_metrics.jsonl',
                            epoch_callback=finish_epoch if 'epochs' in config and not diagnostic else None,schedule=schedule)
                    require(len(metrics)==len(schedule),'Optimizer update count differs from frozen schedule')
                    require(diagnostic or 'epochs' not in config or len(epoch_records)==config['epochs'],'Missing epoch checkpoints')
                    event(adapter,'integrity','after_training')
                    require(frozen_hashes(adapter.model)==frozen,'Original pretrained weights changed')
                    disk_guard(config,root)
                    size=epoch_records[-1]['adapter_bytes'] if epoch_records else save_adapter(adapter,config,run/'adapter')
                    write_json(run/'integrity.json',dict(frozen_parameters_unchanged=True,frozen_parameter_tensors=len(frozen),
                        total_lora_delta_l2=delta,adapter_bytes=size,optimizer_updates=len(metrics)))
            event(adapter,'complete','worker_complete')
        write_json(run/(prefix+'_status.json'),dict(status='complete',**identity))
    except BaseException as exc:
        write_json(run/(prefix+'_status.json'),dict(status='guard_stopped' if isinstance(exc,runtime.ResourceGuardError) else 'failed',
            process_id=os.getpid(),error=f'{type(exc).__name__}: {exc}'))
        raise
    finally:
        # Mandatory disposal at process handoff is independent of optional phase cleanup.
        adapter=None;gc.collect()
        try:runtime.clear_cache(torch,config['device'],True)
        except Exception as exc:write_json(run/(prefix+'_cleanup_error.json'),dict(error=str(exc)))


def spawn_worker(run, phase):
    print('Starting isolated '+phase+' process',flush=True)
    with (run/(phase+'_process.log')).open('x') as log:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),'--worker-phase',phase,'--run-dir',str(run)],
                       check=True,cwd=REPO,stdout=log,stderr=subprocess.STDOUT)
    prefix='reload' if phase=='reload' else 'baseline' if phase=='baseline' else 'training'
    identity=json.loads((run/(prefix+'_identity.json')).read_text())
    expected=worker_identity(run,json.loads((run/'config.json').read_text()))
    require(identity['process_id']!=os.getpid(),'Worker was not a fresh process')
    require({k:v for k,v in identity.items() if k!='process_id'}=={k:v for k,v in expected.items() if k!='process_id'},'Worker experiment identity mismatch')


def run_experiment(config, run):
    config=runtime.resolve_options(config)
    root=Path(config['data_root']).expanduser().resolve();config=dict(config,data_root=str(root))
    validate_config(config)
    config['effective_mps_watermarks']=runtime.configure_environment(config)
    data,provenance=load_partitions(root,config['datasets']);validate_dataset_provenance(config,provenance)
    if not config['resource_guard']:disk_guard(config,root)
    run=Path(run).resolve();run.mkdir(parents=True,exist_ok=False)
    write_json(run/'config.json',config);print('Resolved configuration: '+json.dumps(config,sort_keys=True),flush=True)
    started=time.perf_counter()
    try:
        # Host-only preflight writes evidence even when starting thresholds fail.
        sample=runtime.memory_sample(None,'cpu',root);write_json(run/'starting_resources.json',sample)
        runtime.check_resources(config,sample,starting=True)
        disk_guard(config,root)
        (run/'dataset').mkdir()
        for split in SPLITS:
            raw=(root/provenance[split]['path']).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==provenance[split]['sha256'],'Dataset changed while freezing snapshot')
            (run/'dataset'/(split+'.jsonl')).write_bytes(raw)
        write_json(run/'dataset_provenance.json',provenance);save_schedule(run,data,config)
        diagnostic=bool(config['diagnostic_updates'])
        if config['isolate_training_process']:
            if not diagnostic or config['diagnostic_prelude']:spawn_worker(run,'baseline')
            spawn_worker(run,'training')
        else:model_worker(run,'combined')
        # Worker exit (or model_worker disposal) happens before the next model loads.
        spawn_worker(run,'reload')
        reloaded=json.loads((run/'reload.json').read_text())
        metrics=[json.loads(x) for x in (run/'training_metrics.jsonl').read_text().splitlines()]
        integrity=json.loads((run/'integrity.json').read_text())
        update_seconds=sum(r['seconds'] for r in metrics)
        throughput=dict(update_seconds=update_seconds,microbatches=sum(r['microbatches'] for r in metrics),
                        supervised_tokens=sum(r['supervised_tokens'] for r in metrics))
        throughput.update(examples_per_second=throughput['microbatches']/update_seconds,
                          supervised_tokens_per_second=throughput['supervised_tokens']/update_seconds)
        write_json(run/'training_throughput.json',throughput)
        if diagnostic:
            memory=json.loads((run/'training_memory.json').read_text())
            write_json(run/'diagnostic_summary.json',dict(optimizer_updates=len(metrics),integrity=integrity,
                memory=memory,throughput=throughput,first_group=metrics[0]['training_indices'],
                reload_validation=reloaded['losses'],baseline_prelude=config['diagnostic_prelude']))
            (run/'report.md').write_text('# Bounded memory diagnostic\n\n'+
                f"{len(metrics)} updates; first group {metrics[0]['training_indices']}.\n"+
                'Frozen weights and adapter reload verified; see diagnostic_summary.json and phase telemetry.\n'+
                'Not the official five-epoch experiment. No final test generation or checkpoint selection.\n')
        else:
            initial=json.loads((run/'initial_losses.json').read_text());baseline=json.loads((run/'baseline_evaluation.json').read_text())
            require(reloaded['evaluation']['runtime_errors']==0,'Adapter generation failed; see saved raw attempt')
            write_json(run/'final_losses.json',reloaded['losses'])
            summary=dict(base=baseline,adapted=reloaded['evaluation'],test_examples=len(data['test']),
                         limitation='Small selected collection; structural validity is not semantic improvement. Human fields unscored; final checkpoint predetermined.')
            write_json(run/'evaluation_summary.json',summary)
            epochs=[json.loads(x) for x in (run/'epoch_metrics.jsonl').read_text().splitlines()] if (run/'epoch_metrics.jsonl').exists() else []
            plot_losses(run,metrics,initial,reloaded['losses'],epochs)
            (run/'report.md').write_text('# Local multimodal SFT\n\n'+
                f"Completed {len(metrics)} updates / {len(epochs)} epochs; {config['model_id']} @ {config['revision']}.\n"+
                f"{config['device']} / loaded {config['dtype']} / AMP {config['mixed_precision']}.\n"+
                f"Initial losses: {initial}; final losses: {reloaded['losses']}.\n"+
                f"LoRA delta L2 {integrity['total_lora_delta_l2']}; original weights unchanged; fresh reload PID {reloaded['process_id']}.\n"+
                f"Base/adapted valid: {baseline['valid']}/{baseline['attempts']} / {reloaded['evaluation']['valid']}/{reloaded['evaluation']['attempts']}.\n"+
                'See raw predictions, evaluation_summary.json, training_loss.png and phase memory reports.\n'+
                'Human semantics unscored. Adapter-only saves cannot exactly resume optimizer state.\n')
        final=dict(status='complete',diagnostic=diagnostic,optimizer_updates=len(metrics),seconds=time.perf_counter()-started,
                   output_bytes=sum(p.stat().st_size for p in run.rglob('*') if p.is_file()),disk_free_bytes=shutil.disk_usage(root).free)
        write_json(run/'status.json',final);print('Complete: '+str(run),flush=True);return final
    except BaseException as exc:
        guard=isinstance(exc,runtime.ResourceGuardError)
        for p in run.glob('*_status.json'):
            guard=guard or json.loads(p.read_text()).get('status')=='guard_stopped'
        write_json(run/'status.json',dict(status='guard_stopped' if guard else 'failed',error=f'{type(exc).__name__}: {exc}',
                   worker_returncode=exc.returncode if isinstance(exc,subprocess.CalledProcessError) else None))
        raise


def apply_overrides(config, values, validate=True):
    config=dict(config)
    for value in values:
        require('=' in value, 'Override must be KEY=VALUE')
        key,raw=value.split('=',1)
        require(key in config, 'Unknown configuration option: '+key)
        try:parsed=json.loads(raw)
        except json.JSONDecodeError:parsed=raw
        config[key]=parsed
    if validate:validate_config(config)
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--set',action='append',default=[],metavar='KEY=VALUE',help='Override one config value (JSON or bare string); repeatable')
    parser.add_argument('--worker-phase',choices=('baseline','training','reload'),help=argparse.SUPPRESS)
    parser.add_argument('--run-dir',help=argparse.SUPPRESS)
    parser.add_argument('--diagnostic-updates',type=int,choices=(1,2,3),help='Bounded diagnostic, separate from official runs; no baseline by default')
    parser.add_argument('--diagnostic-prelude',action='store_true',help='Include complete baseline loss/generation before diagnostic updates')
    parser.add_argument('--diagnostic-max-grid',action='store_true',help='Include maximum-grid training example in second update; requires 2–3 updates')
    parser.add_argument('--config',default=str(REPO/'configs/sft_debug.json'))
    parser.add_argument('--reload-run',help=argparse.SUPPRESS)
    parser.add_argument('--verify',action='store_true',help='One temporary update with full save/reload/evaluation, never the official run')
    parser.add_argument('--check-data',action='store_true',help='Validate approved exports and print schedule; no model or run artifacts')
    args = parser.parse_args(argv)
    if args.worker_phase:
        require(args.run_dir is not None,'Worker needs run directory')
        model_worker(Path(args.run_dir),args.worker_phase);return
    if args.reload_run: reload_worker(Path(args.reload_run).resolve()); return
    config = apply_overrides(read_config(args.config),args.set,validate=False)
    if args.diagnostic_updates is not None:config['diagnostic_updates']=args.diagnostic_updates
    if args.diagnostic_prelude:config['diagnostic_prelude']=True
    if args.diagnostic_max_grid:config['diagnostic_max_grid']=True
    require(not (args.verify and config['diagnostic_updates']), '--verify and --diagnostic-updates are separate modes')
    validate_config(config)
    root = Path(config['data_root']).expanduser().resolve()
    if args.check_data:
        data, provenance = load_partitions(root,config['datasets'])
        validate_dataset_provenance(config,provenance)
        schedule = selected_schedule(len(data['train']),config)
        print(json.dumps(dict(approved_counts={s:len(data[s]) for s in SPLITS},optimizer_updates=len(schedule),
                              epochs=config.get('epochs'),microbatches=sum(len(r['indices']) for r in schedule)),indent=2))
        return
    if args.verify:
        # Temporary directory must stay under data_root for portable frozen references.
        with tempfile.TemporaryDirectory(prefix='sft-verification-',dir=root/'training') as folder:
            run = Path(folder)/'run'
            diagnostic = dict(config,updates=1); diagnostic.pop('epochs',None)
            run_experiment(diagnostic,run)
            # Compact measurements only on stdout. All checkpoint/plot/debug artifacts
            # are removed by TemporaryDirectory; no verification adapter can seed T0.
            evidence = {p.stem:json.loads(p.read_text()) for p in run.glob('*.json')
                        if p.name not in ('frozen_parameter_checksums.json','config.json','loss_mask_audit.json')}
            audits = json.loads((run/'loss_mask_audit.json').read_text())
            evidence['loss_mask_shapes'] = {s:[{k:v for k,v in a.items() if k!='supervised_decode'} for a in rows] for s,rows in audits.items()}
            print('VERIFICATION_EVIDENCE='+json.dumps(evidence,allow_nan=False),flush=True)
    else:
        output = (root/('training/diagnostics' if config['diagnostic_updates'] else config['output_dir'])).resolve()
        require(output.is_relative_to(root) and output != root,'Output must be beneath data root')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        run_experiment(config,output/(stamp+'-'+uuid4().hex[:8]))


if __name__ == '__main__': main()
