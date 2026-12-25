"""Portable model/task identities. Local-only validation, never model execution."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
from scripts.collect_data import require
from scripts.sft_dataset import portable_path,load_partitions,SPLITS
from scripts.vlm_adapter import validate_adapter_identity
from scripts import vlm_harness as harness,sft_runtime as runtime

ROOT=Path(__file__).resolve().parents[1]
INFERENCE_KEYS=('device','dtype','attention','min_pixels','max_pixels','max_new_tokens','do_sample','temperature','top_p','use_cache','seed')

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def file_hash(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(Path(path).read_text())
def json_rows(path):return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]

def validate_inference(c):
 runtime.validate_options(c)
 require(c['local_files_only'] is True,'Benchmark never downloads models')
 require(c['do_sample'] is False,'Benchmark requires deterministic generation')
 require(c['mixed_precision']=='off','Benchmark uses explicit loading dtype; AMP is not part of this protocol')
 require(c['device']!='mps' or os.environ.get('PYTORCH_ENABLE_MPS_FALLBACK')!='1','Disable implicit MPS fallback')

def read_registry(path):
 config=read(path);require(config['schema_version']==1,'Unsupported registry version')
 validate_inference(config['inference'])
 for key in config['models']:
  require(key.replace('_','').isalnum(),'Unsafe model key')
 return config

def versions():
 return {name:importlib.metadata.version(name) for name in ('torch','torchvision','transformers','peft','accelerate')}

def adapter_provenance(directory,config):
 directory=Path(directory)
 saved=read(directory/'training_identity.json');validate_adapter_identity(saved,config,config['revision'])
 peft=read(directory/'adapter_config.json')
 require(peft['base_model_name_or_path']==config['model_id'],'Adapter base mismatch')
 require(peft['peft_type']=='LORA' and peft.get('task_type')=='CAUSAL_LM','Expected causal LoRA adapter')
 blob=(directory/'adapter_model.safetensors').read_bytes();length=int.from_bytes(blob[:8],'little')
 header=json.loads(blob[8:8+length]);actual={}
 for name,info in header.items():
  if name=='__metadata__':continue
  lo,hi=info['data_offsets'];require(0<=lo<hi<=len(blob)-8-length,'Invalid tensor offsets')
  actual[name]=hashlib.sha256(blob[8+length+lo:8+length+hi]).hexdigest()
 require(actual==read(directory/'tensor_checksums.json'),'Adapter tensor integrity failed')
 return dict(training_identity=saved,config=peft,tensor_count=len(actual),
             files={f:file_hash(directory/f) for f in ('adapter_model.safetensors','adapter_config.json','training_identity.json','tensor_checksums.json')})

def resolve_model(root,entry,common,cache=None):
 from huggingface_hub import snapshot_download
 config=dict(common,model_id=entry['model_id'],revision=entry['revision'])
 require(len(config['revision'])==40,'Pin exact model revision')
 key=(config['model_id'],config['revision'])
 if cache is not None and key in cache:base=cache[key]
 else:
  snapshot=Path(snapshot_download(config['model_id'],revision=config['revision'],cache_dir=config.get('cache_dir'),local_files_only=True))
  files={}
  for p in sorted(snapshot.iterdir()):
   if not p.is_file():continue
   value=file_hash(p);blob=p.resolve().name
   require(len(blob)!=64 or value==blob,'Cached model blob checksum mismatch: '+p.name)
   files[p.name]=dict(sha256=value,bytes=p.stat().st_size)
  require('config.json' in files and any(n.endswith('.safetensors') for n in files),'Missing cached weights/config')
  base=dict(model_id=config['model_id'],revision=config['revision'],files=files,harness=harness.identity(),versions=versions(),python=sys.version)
  if cache is not None:cache[key]=base
 adapted=adapter_provenance(portable_path(root,entry['adapter_path']),config) if entry.get('adapter_path') else None
 return dict(base=base,adapter=adapted,training_precision=entry.get('training_precision'),checkpoint_role=entry['checkpoint_role'],inference_precision=common['dtype'])

def load_approved(root,entry):
 path=portable_path(root,entry['path']);require(file_hash(path)==entry['sha256'],'Dataset checksum mismatch')
 paths={s:str(path.with_name(s+'.jsonl').relative_to(Path(root).resolve())) for s in SPLITS}
 data,provenance=load_partitions(root,paths);examples=data['test']
 require(len(examples)==entry['count'],'Dataset count mismatch')
 result=[]
 for ex in examples:
  identity=dict(images=[{k:i[k] for k in ('image_id','sha256')} for i in ex['images']],messages=ex['messages'][:-1],metadata=ex['metadata_mode'],profile=ex['temporal_profile_mode'])
  result.append(dict(id=digest(identity),input_identity=identity,example=ex))
 require(len({r['id'] for r in result})==len(result),'Duplicate example identities')
 return result,dict(**entry,partitions=provenance,example_ids=[r['id'] for r in result])

# A task adapter returns canonical input/target records. Future evaluation-only,
# counterfactual or public tasks implement this boundary; metrics/runner stay shared.
DATASET_LOADERS={'approved_sft':load_approved}
def load_dataset(root,entry):
 require(entry['kind'] in DATASET_LOADERS,'Unregistered dataset adapter: '+entry['kind'])
 return DATASET_LOADERS[entry['kind']](Path(root).resolve(),entry)

def request_identity(model,common,dataset,row):
 return digest(dict(model=model,settings={k:common[k] for k in INFERENCE_KEYS},dataset_sha256=dataset['sha256'],
  input=row['input_identity'],engine='qwen3_vl-v1',harness=harness.identity()))

def historical_predictions(root,entry,common,provenance,dataset,examples):
 """Return only fully compatible training-run predictions plus an explicit audit."""
 if not entry.get('historical_run'):return [],dict(reused=False,reason='No historical run registered')
 folder=portable_path(root,entry['historical_run']);old=read(folder/'config.json');reasons=[]
 for k in INFERENCE_KEYS:
  if old.get(k)!=common.get(k):reasons.append('inference setting differs: '+k)
 if old.get('mixed_precision','off')!='off':reasons.append('historical autocast differs')
 saved=read(folder/'model_provenance.json')
 for k in ('model_id','revision','harness','versions','python','files'):
  # Model provenance records matplotlib too; compare every currently relevant version.
  match=all(saved[k].get(n)==v for n,v in provenance['base'][k].items()) if k=='versions' else saved[k]==provenance['base'][k]
  if not match:reasons.append('model provenance differs: '+k)
 if file_hash(folder/'dataset/test.jsonl')!=dataset['sha256']:reasons.append('dataset differs')
 kind='adapted' if entry.get('adapter_path') else 'base'
 if kind=='adapted':
  if portable_path(root,entry['adapter_path'])!=(folder/'adapter').resolve():reasons.append('historical adapter is a different checkpoint')
  else:
   if adapter_provenance(folder/'adapter',dict(common,model_id=entry['model_id'],revision=entry['revision']))!=provenance['adapter']:reasons.append('adapter bytes differ')
   if not read(folder/'reload.json').get('adapter_tensors_verified'):reasons.append('historical reload not verified')
 if read(folder/'status.json')['status']!='complete':reasons.append('historical run incomplete')
 if reasons:return [],dict(reused=False,reason='; '.join(reasons))
 predictions=json_rows(folder/(kind+'_predictions.jsonl'))
 require(len(predictions)==len(examples),'Historical attempt count mismatch')
 for pred,ex in zip(predictions,examples):require(pred['image_ids']==ex['example']['image_ids'],'Historical image order mismatch')
 phase='reload' if kind=='adapted' else 'baseline'
 return predictions,dict(reused=True,source=str((folder/(kind+'_predictions.jsonl')).relative_to(Path(root).resolve())),
  source_sha256=file_hash(folder/(kind+'_predictions.jsonl')),proof='Pinned model/cache files, adapter tensor hashes, dataset bytes (prompts/images/metadata), dtype, backend, software and decoding all match.',
  memory=read(folder/(phase+'_memory.json')),memory_scope='Historical '+phase+' worker, including loss evaluation; not generation-only',
  model_loading_seconds=None,source_identity=read(folder/(phase+'_identity.json')))
