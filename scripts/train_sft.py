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
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from uuid import uuid4

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_data import require
from scripts.sft_dataset import load_partitions, prepare_example, SPLITS
from scripts.vlm_adapter import Qwen3VLAdapter
from scripts import evaluate, vlm_harness

REPO = Path(__file__).resolve().parents[1]
PROJECTIONS = ('q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj')


def write_json(path, value):
    with Path(path).open('w') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def validate_config(config):
    require(not config.get('adapter_path'), 'Training must start from the original base student')
    require(config['micro_batch_size'] == 1, 'This implementation processes one multimodal example per microbatch')
    for key in ('updates', 'gradient_accumulation', 'rank', 'alpha', 'max_new_tokens'):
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
    config = json.loads(Path(path).read_text())
    if os.environ.get('VLM_DATA_DIR'): config['data_root'] = os.environ['VLM_DATA_DIR']
    validate_config(config)
    return config


def disk_guard(config, path, extra_bytes=0):
    free = shutil.disk_usage(path).free
    needed = (config['disk_reserve_gib'] + config['artifact_budget_gib'])*2**30 + extra_bytes
    require(free >= needed, f'Disk reserve failed: {free/2**30:.2f} GiB free; need {needed/2**30:.2f} GiB including artifacts')
    return free


def memory_sample(torch, device):
    import psutil
    out = dict(rss_bytes=psutil.Process().memory_info().rss,
               process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024),
               system_available_bytes=psutil.virtual_memory().available,
               swap_used_bytes=psutil.swap_memory().used)
    if device == 'mps':
        out.update(device_allocated_bytes=torch.mps.current_allocated_memory(),
                   device_driver_bytes=torch.mps.driver_allocated_memory())
    elif device.startswith('cuda'):
        out.update(device_allocated_bytes=torch.cuda.memory_allocated(), device_driver_bytes=torch.cuda.memory_reserved(),
                   cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated())
    return out


class MemoryMonitor:
    """Sample process/device allocation; MPS has no exact peak allocator API."""
    def __init__(self, torch, device):
        self.torch, self.device = torch, device
        self.stop = threading.Event(); self.peak = {}; self.minimum_free_disk = shutil.disk_usage(REPO).free
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        try:
            while not self.stop.is_set():
                sample = memory_sample(self.torch, self.device)
                for key, value in sample.items(): self.peak[key] = max(self.peak.get(key,0), value)
                self.minimum_free_disk = min(self.minimum_free_disk, shutil.disk_usage(REPO).free)
                self.stop.wait(0.1)
        except Exception as exc: self.error = str(exc)

    def __enter__(self): self.thread.start(); return self

    def __exit__(self, *args): self.stop.set(); self.thread.join()

    def report(self):
        return dict(sample_interval_seconds=0.1, sampled_maxima=self.peak,
                    minimum_free_disk_bytes=self.minimum_free_disk, sampling_error=self.error)


def causal_loss(logits, labels):
    """Standard next-token cross-entropy, with exactly one causal shift."""
    import torch.nn.functional as F
    shifted = labels[:, 1:].contiguous()
    count = int((shifted != -100).sum())
    require(count > 0, 'No supervised next tokens')
    loss = F.cross_entropy(logits[:, :-1].contiguous().view(-1, logits.shape[-1]), shifted.view(-1), ignore_index=-100)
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
        for example in examples:
            batch, _ = prepare_example(adapter.processor, example, root, adapter.device)
            loss, n = forward_loss(adapter.model, batch)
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
    count = sum(p.numel() for p in trainable.values())
    require(count == config['expected_trainable_parameters'], 'Unexpected trainable parameter count')
    adapter.model.config.use_cache = False
    if config['gradient_checkpointing']:
        adapter.model.enable_input_require_grads()
        adapter.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    return dict(target_modules=targets, target_module_count=len(targets), trainable_parameters=count,
                trainable_tensors=len(trainable), total_parameters=sum(p.numel() for p in adapter.model.parameters()),
                gradient_checkpointing=config['gradient_checkpointing'], use_cache_during_training=False)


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


def train_updates(adapter, examples, root, config, output):
    torch = adapter.torch
    parameters = {n:p for n,p in adapter.model.named_parameters() if p.requires_grad}
    initial = {n:p.detach().cpu().clone() for n,p in parameters.items()}
    optimizer = torch.optim.AdamW(parameters.values(), lr=config['learning_rate'], weight_decay=config['weight_decay'])
    records = []
    with Path(output).open('x') as stream:
        for step, indices in enumerate(update_groups(len(examples),config['gradient_accumulation'],config['updates'],config['seed']),1):
            disk_guard(config, root)
            adapter.synchronize(); started = time.perf_counter()
            adapter.model.train(); optimizer.zero_grad(set_to_none=True)
            batches = [prepare_example(adapter.processor, examples[i], root)[0] for i in indices]
            denominator = sum(int((b['labels'][:,1:] != -100).sum()) for b in batches)
            value = 0.0
            for batch in batches:
                batch = {k:v.to(adapter.device) for k,v in batch.items()}
                loss, count = forward_loss(adapter.model, batch)
                value += float(loss.detach())*count/denominator
                (loss*count/denominator).backward()
                del loss, batch
            gradients = {n:p.grad for n,p in parameters.items()}
            require(all(g is not None and bool(g.isfinite().all()) for g in gradients.values()), 'Missing or nonfinite LoRA gradient')
            nonzero = sum(bool(g.count_nonzero()) for g in gradients.values())
            require(nonzero > 0, 'All LoRA gradients are zero')
            norm = torch.nn.utils.clip_grad_norm_(list(parameters.values()), config['max_grad_norm'], error_if_nonfinite=True)
            before = {n:p.detach().cpu().clone() for n,p in parameters.items()}
            optimizer.step(); adapter.synchronize()
            delta2, changed, maximum = 0.0, 0, 0.0
            for name, p in parameters.items():
                require(bool(p.isfinite().all()), 'Nonfinite updated LoRA parameter')
                delta = p.detach().cpu()-before[name]
                delta2 += float(delta.double().square().sum()); changed += bool(delta.count_nonzero())
                maximum = max(maximum,float(delta.abs().max()))
            require(changed > 0, 'Optimizer did not change LoRA parameters')
            row = dict(update=step, loss=value, supervised_tokens=denominator, training_indices=indices,
                       microbatches=len(indices), gradient_norm_before_clip=float(norm), nonzero_gradient_tensors=nonzero,
                       gradient_tensors=len(gradients), changed_tensors=changed, update_l2=math.sqrt(delta2),
                       maximum_parameter_change=maximum, learning_rate=config['learning_rate'],
                       seconds=time.perf_counter()-started, memory=memory_sample(torch,adapter.device))
            records.append(row); stream.write(json.dumps(row,allow_nan=False)+'\n'); stream.flush()
            print(json.dumps(row),flush=True)
            del batches, gradients, before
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
    checks = {n:hashlib.sha256(p.detach().cpu().contiguous().numpy().tobytes()).hexdigest() for n,p in tensors.items()}
    write_json(directory/'tensor_checksums.json', checks)
    return sum(p.stat().st_size for p in directory.rglob('*') if p.is_file())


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


def reload_worker(run):
    """Fresh interpreter entry: revalidate frozen data, reload, then final eval/generation."""
    run = Path(run); config = json.loads((run/'config.json').read_text())
    root = Path(config['data_root'])
    paths = {s:str((run/'dataset'/(s+'.jsonl')).relative_to(root)) for s in SPLITS}
    data, provenance = load_partitions(root, paths)
    original = json.loads((run/'dataset_provenance.json').read_text())
    require(all(provenance[s]['sha256'] == original[s]['sha256'] for s in SPLITS), 'Frozen dataset changed')
    adapter = Qwen3VLAdapter(dict(config, adapter_path=str(run/'adapter')))
    with MemoryMonitor(adapter.torch, adapter.device) as memory:
        from peft import get_peft_model_state_dict
        state = get_peft_model_state_dict(adapter.model)
        expected = json.loads((run/'adapter/tensor_checksums.json').read_text())
        actual = {n:hashlib.sha256(p.detach().cpu().contiguous().numpy().tobytes()).hexdigest() for n,p in state.items()}
        require(actual == expected, 'Reloaded adapter differs from saved tensors')
        losses = {s:measure_loss(adapter,data[s],root) for s in ('train','validation')}
        summary = evaluate.generate_predictions(adapter,data['test'],root,run/'adapted_predictions.jsonl')
    write_json(run/'reload.json', dict(process_id=os.getpid(), adapter_tensors_verified=True,
               losses=losses, evaluation=summary, memory=memory.report(), device=adapter.device,dtype=adapter.dtype))


def plot_losses(run, metrics, initial, final):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1,2,figsize=(10,4))
    axes[0].plot([r['update'] for r in metrics],[r['loss'] for r in metrics], marker='o',label='Training update CE')
    for split in ('train','validation'):
        axes[0].plot([0,len(metrics)],[initial[split]['loss'],final[split]['loss']],marker='s',linestyle='--',label=split+' eval CE')
    axes[0].set(xlabel='Optimizer updates',ylabel='Assistant token cross-entropy'); axes[0].legend()
    axes[1].plot([r['update'] for r in metrics],[r['gradient_norm_before_clip'] for r in metrics],marker='o')
    axes[1].set(xlabel='Optimizer update',ylabel='Gradient norm before clipping')
    fig.tight_layout(); fig.savefig(Path(run)/'training_loss.png',dpi=150); plt.close(fig)


def run_experiment(config, run):
    import torch
    root = Path(config['data_root']).expanduser().resolve()
    config = dict(config, data_root=str(root))
    validate_config(config); disk_guard(config,root)
    run = Path(run); run.mkdir(parents=True,exist_ok=False)
    write_json(run/'config.json',config)
    started = time.perf_counter()
    try:
        data, provenance = load_partitions(root,config['datasets'],run/'dataset')
        write_json(run/'dataset_provenance.json',provenance)
        torch.manual_seed(config['seed']); random.seed(config['seed'])
        print('Loading original base student',flush=True)
        adapter = Qwen3VLAdapter(config)
        with MemoryMonitor(torch,adapter.device) as memory:
            write_json(run/'model_provenance.json',model_provenance(adapter,config))
            audits = {}
            for split in SPLITS:
                audits[split] = []
                for example in data[split]:
                    batch,audit = prepare_example(adapter.processor,example,root)
                    audits[split].append(audit); del batch
            write_json(run/'loss_mask_audit.json',audits)
            adapter.model.requires_grad_(False)
            frozen = frozen_hashes(adapter.model)
            write_json(run/'frozen_parameter_checksums.json',frozen)
            print('Measuring initial train/validation loss',flush=True)
            initial = {s:measure_loss(adapter,data[s],root) for s in ('train','validation')}
            write_json(run/'initial_losses.json',initial)
            print('Generating held-out base prediction',flush=True)
            baseline = evaluate.generate_predictions(adapter,data['test'],root,run/'base_predictions.jsonl')
            require(baseline['runtime_errors'] == 0, 'Base generation failed; see saved raw attempt')
            write_json(run/'lora_audit.json',initialize_lora(adapter,config))
            require(frozen_hashes(adapter.model) == frozen, 'LoRA injection changed original weights')
            print('Executing train-only optimizer updates',flush=True)
            metrics,delta = train_updates(adapter,data['train'],root,config,run/'training_metrics.jsonl')
            require(frozen_hashes(adapter.model) == frozen, 'Original pretrained weights changed')
            disk_guard(config,root)
            size = save_adapter(adapter,config,run/'adapter')
            write_json(run/'integrity.json',dict(frozen_parameters_unchanged=True, frozen_parameter_tensors=len(frozen),
                       total_lora_delta_l2=delta,adapter_bytes=size,optimizer_updates=len(metrics)))
        write_json(run/'training_memory.json',memory.report())
        del adapter; gc.collect()
        if config['device']=='mps': torch.mps.empty_cache()
        elif config['device'].startswith('cuda'): torch.cuda.empty_cache()
        print('Reloading adapter in a fresh process',flush=True)
        subprocess.run([sys.executable,str(Path(__file__).resolve()),'--reload-run',str(run)],check=True,cwd=REPO)
        reloaded = json.loads((run/'reload.json').read_text())
        require(reloaded['process_id'] != os.getpid(), 'Reload was not a fresh process')
        require(reloaded['evaluation']['runtime_errors'] == 0, 'Adapter generation failed; see saved raw attempt')
        write_json(run/'final_losses.json',reloaded['losses'])
        summary = dict(base=baseline,adapted=reloaded['evaluation'],
                       limitation='T0 verifies mechanics. One held-out example cannot establish generalization; semantic scores are unreviewed.')
        write_json(run/'evaluation_summary.json',summary)
        plot_losses(run,metrics,initial,reloaded['losses'])
        final = dict(status='complete',optimizer_updates=len(metrics),seconds=time.perf_counter()-started,
                     output_bytes=sum(p.stat().st_size for p in run.rglob('*') if p.is_file()),
                     disk_free_bytes=shutil.disk_usage(root).free)
        write_json(run/'status.json',final)
        (run/'report.md').write_text(f"# Local multimodal SFT\n\nCompleted {len(metrics)} train-only optimizer updates.\n"
            f"Base: {config['model_id']} @ {config['revision']}; {config['device']} / {config['dtype']}.\n\n"
            f"Initial train/validation CE: {initial['train']['loss']:.6f} / {initial['validation']['loss']:.6f}.\n"
            f"Final train/validation CE: {reloaded['losses']['train']['loss']:.6f} / {reloaded['losses']['validation']['loss']:.6f}.\n\n"
            f"LoRA total parameter delta L2: {delta:.6f}; every original parameter checksum unchanged.\n"
            f"Adapter tensors verified in fresh process {reloaded['process_id']}.\n\n"
            f"Base/adapted valid test outputs: {baseline['valid']}/{baseline['attempts']} and "
            f"{reloaded['evaluation']['valid']}/{reloaded['evaluation']['attempts']}.\n\n"
            "See evaluation_summary.json, raw predictions, loss_mask_audit.json and training_loss.png.\n"
            "Human semantic fields are unscored. Final update is predetermined; no validation/test model selection.\n"
            "One test example cannot establish generalization. Adapter-only saves do not support exact optimizer resume.\n")
        print('Complete: '+str(run),flush=True)
        return final
    except BaseException as exc:
        write_json(run/'status.json',dict(status='failed',error=f'{type(exc).__name__}: {exc}'))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',default=str(REPO/'configs/sft_debug.json'))
    parser.add_argument('--reload-run',help=argparse.SUPPRESS)
    parser.add_argument('--verify',action='store_true',help='One temporary update with full save/reload/evaluation, never the official run')
    args = parser.parse_args(argv)
    if args.reload_run: reload_worker(Path(args.reload_run).resolve()); return
    config = read_config(args.config)
    root = Path(config['data_root']).expanduser().resolve()
    if args.verify:
        # Temporary directory must stay under data_root for portable frozen references.
        with tempfile.TemporaryDirectory(prefix='sft-verification-',dir=root/'training') as folder:
            run = Path(folder)/'run'
            run_experiment(dict(config,updates=1),run)
            # Compact measurements only on stdout. All checkpoint/plot/debug artifacts
            # are removed by TemporaryDirectory; no verification adapter can seed T0.
            evidence = {p.stem:json.loads(p.read_text()) for p in run.glob('*.json')
                        if p.name not in ('frozen_parameter_checksums.json','config.json','loss_mask_audit.json')}
            audits = json.loads((run/'loss_mask_audit.json').read_text())
            evidence['loss_mask_shapes'] = {s:[{k:v for k,v in a.items() if k!='supervised_decode'} for a in rows] for s,rows in audits.items()}
            print('VERIFICATION_EVIDENCE='+json.dumps(evidence,allow_nan=False),flush=True)
    else:
        output = (root/config['output_dir']).resolve()
        require(output.is_relative_to(root) and output != root,'Output must be beneath data root')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        run_experiment(config,output/(stamp+'-'+uuid4().hex[:8]))


if __name__ == '__main__': main()
