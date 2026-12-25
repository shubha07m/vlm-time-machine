"""Isolated benchmark lifecycle fixture: no pretrained model, cache or real images."""
import json
from pathlib import Path
from scripts import benchmark as b
from scripts import benchmark_registry as reg
from tests.test_schema3 import answer

def make(root):
 root=Path(root);root.mkdir(exist_ok=True)
 ex=dict(alias_map={'I01':'a','I02':'b'},image_ids=['a','b'],images=[],physical_location_id='fixture',
  messages=[{'role':'system','content':[{'type':'text','text':'test only'}]},{'role':'user','content':[{'type':'text','text':'compare'}]},
  {'role':'assistant','content':[{'type':'text','text':json.dumps(answer())}]}])
 examples=[dict(id=reg.digest(i),input_identity={'number':i},example=ex) for i in range(2)]
 common=dict(device='cpu',dtype='float32',mixed_precision='off',attention='sdpa',min_pixels=1,max_pixels=16,max_new_tokens=30,do_sample=False,
  temperature=.7,top_p=.8,use_cache=True,seed=42,local_files_only=True,cache_dir=None,resource_guard=False,persistent_memory_logging=True,clear_device_cache=False)
 raw=b''.join(reg.canonical(ex)+b'\n' for _ in examples);(root/'test.jsonl').write_bytes(raw)
 entry=dict(label='Tiny fixture',model_id='fixture',revision='a'*40,adapter_path=None,training_precision=None,checkpoint_role='pretrained',color='#008779',historical_run=None)
 dataset=dict(path='test.jsonl',sha256=reg.file_hash(root/'test.jsonl'),count=2,label='Synthetic fixture',kind='approved_sft',scope='Synthetic')
 provenance=dict(base={'model_id':'fixture','revision':'a'*40},adapter=None,training_precision=None,checkpoint_role='pretrained',inference_precision='float32')
 manifest=dict(schema_version=1,benchmark_id='fixture',registry={'data_root':str(root)},dataset_key='fixture',dataset=dataset,examples=examples,inference=common,
  models={k:dict(entry={**entry,'label':k},provenance=provenance,reuse_audit={'reused':False}) for k in ('one','two')},engine_sources={},blind_labels={'one':'Model B','two':'Model A'},protocol='Synthetic')
 run=root/'run';run.mkdir();b.atomic_json(run/'manifest.json',manifest);(run/'dataset.jsonl').write_bytes(raw)
 return run,manifest

def install():
 from scripts import vlm_adapter
 class Adapter:
  def __init__(self,config):self.dtype=config['dtype'];self.revision=config['revision'];self.device='cpu'
  def generate(self,messages):
   assert [m['role'] for m in messages]==['system','user']
   return json.dumps(answer()),dict(input_tokens=7,generated_tokens=3,inference_seconds=.01)
 vlm_adapter.Qwen3VLAdapter=Adapter
 b.input_messages=lambda ex,root:ex['messages'][:-1]
 reg.resolve_model=lambda root,entry,common:dict(base={'model_id':'fixture','revision':'a'*40},adapter=None,training_precision=None,checkpoint_role='pretrained',inference_precision='float32')
 b.runtime.memory_sample=lambda *args:dict(rss_bytes=100,process_peak_rss_bytes=200,system_available_bytes=32*2**30,swap_used_bytes=0,free_disk_bytes=100*2**30)
