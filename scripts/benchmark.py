"""Reproducible local VLM benchmark; one isolated model process at a time."""
import argparse
from contextlib import contextmanager
from datetime import datetime,timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from uuid import uuid4
if __package__ in (None,''):sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import benchmark_registry as registry,benchmark_metrics as metrics,sft_runtime as runtime
from scripts.collect_data import require
from scripts.sft_dataset import input_messages,portable_path

ROOT=registry.ROOT
SOURCES=('scripts/vlm_adapter.py','scripts/vlm_harness.py','scripts/temporal_profile.py','scripts/sft_dataset.py')

def stamp():return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')+'-'+uuid4().hex[:8]

def atomic_json(path,value,replace=False):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 fd,name=tempfile.mkstemp(prefix='.pending-',dir=path.parent)
 try:
  with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
  if replace:os.replace(name,path)
  else:os.link(name,path)
 finally:
  if Path(name).exists():Path(name).unlink()

@contextmanager
def lock(path):
 Path(path).parent.mkdir(parents=True,exist_ok=True)
 with Path(path).open('a') as stream:
  try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('Another evaluation process holds '+str(path)) from None
  try:yield
  finally:fcntl.flock(stream,fcntl.LOCK_UN)

def data_root(config,override=None):
 path=Path(override or os.environ.get('VLM_DATA_DIR') or config['data_root']).expanduser()
 return (path if path.is_absolute() else ROOT/path).resolve()

def inspect(config,dataset,models,root):
 require(dataset in config['datasets'],'Unknown dataset')
 require(models and len(set(models))==len(models) and all(m in config['models'] for m in models),'Unknown/duplicate model selection')
 examples,provenance=registry.load_dataset(root,config['datasets'][dataset]);cache={};resolved={};reuse={}
 for key in models:
  entry=config['models'][key]
  resolved[key]=registry.resolve_model(root,entry,config['inference'],cache)
  _,reuse[key]=registry.historical_predictions(root,entry,config['inference'],resolved[key],provenance,examples)
 return examples,provenance,resolved,reuse

def prediction_path(run,model,example_id):return Path(run)/'models'/model/'predictions'/(example_id+'.json')

def prediction_rows(run,manifest,model):
 expected={r['id']:r for r in manifest['examples']};found={}
 for file in (Path(run)/'models'/model/'predictions').glob('*.json'):
  row=registry.read(file);key=row['example_id']
  require(key in expected and key not in found and file.stem==key,'Unknown/duplicate cached example')
  fingerprint=registry.request_identity(manifest['models'][model]['provenance'],manifest['inference'],manifest['dataset'],expected[key])
  require(row['request_id']==fingerprint and row['model_key']==model,'Stale cache identity; create a new benchmark')
  found[key]=row
 return [found[r['id']] for r in manifest['examples'] if r['id'] in found]

def make_record(manifest,model,example,raw,stats,source):
 score=metrics.score_modes(raw,example['example'],stats)
 return dict(example_id=example['id'],model_key=model,
  request_id=registry.request_identity(manifest['models'][model]['provenance'],manifest['inference'],manifest['dataset'],example),
  created_at=datetime.now(timezone.utc).isoformat(),source=source,**score)

def create_run(config,dataset,models,root,output=None,reuse=True):
 examples,provenance,resolved,audits=inspect(config,dataset,models,root)
 output=Path(output) if output is not None else portable_path(root,config['output_dir'])/stamp()
 output=output.resolve();require(output.is_relative_to(root) and output!=root,'Benchmark output must be below data root')
 output.mkdir(parents=True,exist_ok=False)
 manifest=dict(schema_version=1,benchmark_id=output.name,created_at=datetime.now(timezone.utc).isoformat(),
  registry=config,dataset_key=dataset,dataset=provenance,examples=examples,inference=config['inference'],
  models={key:dict(entry=config['models'][key],provenance=resolved[key],reuse_audit=audits[key]) for key in models},
  engine_sources={p:registry.file_hash(ROOT/p) for p in SOURCES},
  blind_labels={key:'Model '+chr(65+i) for i,key in enumerate(sorted(models,key=lambda k:registry.digest(k)))},
  protocol='Common precision benchmark. Epoch 5 primary; earlier epochs validation-selected. Teacher is not ground truth.')
 atomic_json(output/'manifest.json',manifest)
 (output/'dataset.jsonl').write_bytes(portable_path(root,config['datasets'][dataset]['path']).read_bytes())
 atomic_json(output/'resolved_config.json',dict(dataset=dataset,models=models,inference=config['inference'],data_root_policy='VLM_DATA_DIR or --data-root; paths are data-root-relative'))
 for key in models:
  pred,audit=registry.historical_predictions(root,config['models'][key],config['inference'],resolved[key],provenance,examples) if reuse else ([],dict(reused=False,reason='Reuse explicitly disabled'))
  atomic_json(output/'models'/key/'reuse.json',audit)
  for original,ex in zip(pred,examples):
   stats={k:original[k] for k in ('input_tokens','generated_tokens','inference_seconds','image_grid_thw','pixel_values_shape','reached_token_limit','runtime_error') if k in original}
   record=make_record(manifest,key,ex,original['raw_prediction'],stats,dict(kind='historical',**audit))
   atomic_json(prediction_path(output,key,ex['id']),record)
 return output

def verify_inputs(run,manifest,root):
 require(registry.file_hash(run/'dataset.jsonl')==manifest['dataset']['sha256'],'Frozen benchmark dataset changed')
 for path,sha in manifest['engine_sources'].items():require(registry.file_hash(ROOT/path)==sha,'Inference code changed; create a new benchmark')
 for ex in manifest['examples']:
  for image in ex['example']['images']:
   require(registry.file_hash(portable_path(root,image['path']))==image['sha256'],'Benchmark image changed')

def worker(run,key,root,limit=None):
 run=Path(run).resolve();root=Path(root).resolve();manifest=registry.read(run/'manifest.json');verify_inputs(run,manifest,root)
 common=manifest['inference'];registry.validate_inference(common);runtime.configure_environment(common)
 entry=manifest['models'][key]['entry']
 require(registry.resolve_model(root,entry,common)==manifest['models'][key]['provenance'],'Model identity changed; refusing stale benchmark')
 completed={r['example_id'] for r in prediction_rows(run,manifest,key)}
 pending=[r for r in manifest['examples'] if r['id'] not in completed]
 if limit is not None:pending=pending[:limit]
 if not pending:return
 session=run/'models'/key/'sessions'/stamp();session.mkdir(parents=True)
 config=dict(common,model_id=entry['model_id'],revision=entry['revision'])
 if entry.get('adapter_path'):config['adapter_path']=str(portable_path(root,entry['adapter_path']))
 adapter=None;imported_torch=None;started=time.perf_counter()
 with lock(root/'evaluation/.inference.lock'):
  monitor=runtime.ResourceMonitor(None,'cpu',config,root,session/'inference')
  try:
   with monitor:
    monitor.event('loading','before_model_load',starting=True)
    import torch
    imported_torch=torch
    runtime.Precision(torch,config)
    from scripts.vlm_adapter import Qwen3VLAdapter
    load_started=time.perf_counter();adapter=Qwen3VLAdapter(config);load_seconds=time.perf_counter()-load_started
    require(adapter.dtype==common['dtype'] and adapter.revision==entry['revision'],'Runtime model precision/revision changed')
    monitor.torch=torch;monitor.device=adapter.device
    identity=dict(process_id=os.getpid(),model_key=key,model_loading_seconds=load_seconds,
                  model_provenance=manifest['models'][key]['provenance'],memory_scope='New isolated inference worker: loading and generation',
                  inference_dtype=adapter.dtype,session=str(session.relative_to(run)))
    atomic_json(session/'identity.json',identity)
    monitor.event('inference','after_model_load')
    for index,ex in enumerate(pending):
     monitor.event(event='before_example',example_id=ex['id'],example_index=index)
     raw=None;stats={}
     try:
      messages=input_messages(ex['example'],root)
      raw,stats=adapter.generate(messages)
      require(stats['generated_tokens']>0 and stats['input_tokens']>0,'Empty generation')
     except Exception as exc:
      stats={'runtime_error':f'{type(exc).__name__}: {exc}'}
     record=make_record(manifest,key,ex,raw,stats,dict(kind='generated',session=str(session.relative_to(run)),process_id=os.getpid()))
     atomic_json(prediction_path(run,key,ex['id']),record)
     print(json.dumps(dict(model=key,example_id=ex['id'],strict=record['strict']['schema_valid'],normalized=record['normalized']['schema_valid'],**stats)),flush=True)
     monitor.event(event='after_example',example_id=ex['id'],**stats)
     if stats.get('runtime_error'):raise RuntimeError('Generation failed; retained attempt, stopping this model safely')
    runtime.clear_cache(torch,adapter.device,common['clear_device_cache'])
    monitor.event('complete','worker_complete')
   atomic_json(session/'status.json',dict(status='complete',attempts=len(pending),seconds=time.perf_counter()-started,compatibility_verified=True))
  except BaseException as exc:
   atomic_json(session/'status.json',dict(status='guard_stopped' if isinstance(exc,runtime.ResourceGuardError) else 'failed',error=f'{type(exc).__name__}: {exc}',seconds=time.perf_counter()-started))
   raise
  finally:
   adapter=None
   if imported_torch:
    try:runtime.clear_cache(imported_torch,common['device'],True)
    except Exception:pass

def execute(run,root,models=None,limit=None):
 run=Path(run).resolve();manifest=registry.read(run/'manifest.json');models=models or list(manifest['models'])
 require(all(k in manifest['models'] for k in models),'Model not in frozen benchmark')
 failures=[]
 with lock(run/'.execution.lock'):
  verify_inputs(run,manifest,root)
  for key in models:
   if len(prediction_rows(run,manifest,key))==len(manifest['examples']):continue
   command=[sys.executable,str(Path(__file__).resolve()),'_worker','--run',str(run),'--model',key,'--data-root',str(root)]
   if limit is not None:command.extend(['--limit',str(limit)])
   log=run/'models'/key/('worker-'+stamp()+'.log');log.parent.mkdir(parents=True,exist_ok=True)
   print('Isolated inference:',key,flush=True)
   with log.open('x') as stream:
    result=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
   if result.returncode:failures.append(dict(model=key,returncode=result.returncode,log=str(log.relative_to(run))))
   # Never begin another model when current host resources are unsafe.
   runtime.check_resources(manifest['inference'],runtime.memory_sample(None,'cpu',root))
  from scripts.benchmark_report import generate_report
  report=generate_report(run,root)
  counts={k:len(prediction_rows(run,manifest,k)) for k in manifest['models']}
  runtime_errors={k:sum(bool(r.get('runtime_error')) for r in prediction_rows(run,manifest,k)) for k in manifest['models']}
  summary=dict(runtime_errors=runtime_errors,status='complete' if all(v==len(manifest['examples']) for v in counts.values()) and not failures and not any(runtime_errors.values()) else 'partial',attempts=counts,worker_failures=failures,report=str(report.relative_to(run)))
  atomic_json(run/'status.json',summary,replace=True);print(json.dumps(summary,indent=2));return summary

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
 for name in ('inspect','run'):
  q=sub.add_parser(name);q.add_argument('--config',default=str(ROOT/'configs/evaluation.json'));q.add_argument('--dataset',default='local40_test');q.add_argument('--models',nargs='+');q.add_argument('--dtype',choices=('float32','bfloat16','float16'));q.add_argument('--data-root')
  if name=='run':q.add_argument('--prepare-only',action='store_true');q.add_argument('--limit',type=int);q.add_argument('--no-reuse',action='store_true')
 for name in ('resume','report','_worker'):
  q=sub.add_parser(name);q.add_argument('--run',required=True);q.add_argument('--data-root')
  if name=='resume':q.add_argument('--models',nargs='+');q.add_argument('--limit',type=int)
  if name=='_worker':q.add_argument('--model',required=True);q.add_argument('--limit',type=int)
 args=p.parse_args(argv)
 if getattr(args,'limit',None) is not None:require(args.limit>0,'Limit must be positive')
 if args.command in ('inspect','run'):
  config=registry.read_registry(args.config)
  if args.dtype:config['inference']['dtype']=args.dtype
  root=data_root(config,args.data_root);models=args.models or list(config['models'])
  if args.command=='inspect':
   examples,dataset,resolved,reuse=inspect(config,args.dataset,models,root)
   print(json.dumps(dict(dataset=dataset,models={k:dict(revision=r['base']['revision'],adapter_tensors=r['adapter']['tensor_count'] if r['adapter'] else 0,training_precision=r['training_precision'],inference_precision=r['inference_precision'],reuse=reuse[k]) for k,r in resolved.items()}),indent=2));return
  run=create_run(config,args.dataset,models,root,reuse=not args.no_reuse);print('Benchmark:',run,flush=True)
  if not args.prepare_only:
   result=execute(run,root,limit=args.limit)
   if result['worker_failures'] or any(result['runtime_errors'].values()):raise SystemExit(1)
 else:
  run=Path(args.run).resolve();manifest=registry.read(run/'manifest.json');root=data_root(manifest['registry'],args.data_root)
  if args.command=='_worker':worker(run,args.model,root,args.limit)
  elif args.command=='resume':
   result=execute(run,root,args.models,args.limit)
   if result['worker_failures'] or any(result['runtime_errors'].values()):raise SystemExit(1)
  else:
   from scripts.benchmark_report import generate_report
   print(generate_report(run,root))

if __name__=='__main__':main()
