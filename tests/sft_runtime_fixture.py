"""Random, tiny non-Qwen model for SFT lifecycle tests. Never downloads weights."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import torch
from transformers import PretrainedConfig, PreTrainedModel, GenerationMixin
from transformers.modeling_outputs import CausalLMOutput
from scripts import train_sft as train


class Block(torch.nn.Module):
    def __init__(self):
        super().__init__();self.gradient_checkpointing=False
        for name in ('q_proj','k_proj','v_proj','o_proj'):setattr(self,name,torch.nn.Linear(8,8,bias=False))
        self.gate_proj=torch.nn.Linear(8,12,bias=False);self.up_proj=torch.nn.Linear(8,12,bias=False)
        self.down_proj=torch.nn.Linear(12,8,bias=False)
    def forward(self,x):
        x=x+self.o_proj(torch.tanh(self.q_proj(x)+self.k_proj(x)+self.v_proj(x)))
        return x+self.down_proj(torch.nn.functional.silu(self.gate_proj(x))*self.up_proj(x))


class TinyVLM(PreTrainedModel, GenerationMixin):
    config_class=PretrainedConfig;supports_gradient_checkpointing=True
    def __init__(self):
        super().__init__(PretrainedConfig(vocab_size=17,hidden_size=8))
        self.embed=torch.nn.Embedding(17,8);self.vision=torch.nn.Linear(3,8,bias=False)
        self.model=torch.nn.Module();self.model.language_model=torch.nn.Module()
        self.model.language_model.layers=torch.nn.ModuleList([Block(),Block()])
        self.head=torch.nn.Linear(8,17,bias=False)
    def get_input_embeddings(self):return self.embed
    def prepare_inputs_for_generation(self,input_ids,**kwargs):return dict(input_ids=input_ids,**kwargs)
    def forward(self,input_ids=None,inputs_embeds=None,pixel_values=None,image_grid_thw=None,logits_to_keep=0,use_cache=False,**kwargs):
        assert not use_cache
        x=self.embed(input_ids) if inputs_embeds is None else inputs_embeds
        if pixel_values is not None:x=x+self.vision(pixel_values.to(self.vision.weight.dtype)).mean(0)
        for block in self.model.language_model.layers:
            if block.gradient_checkpointing and self.training:x=block._gradient_checkpointing_func(block.__call__,x)
            else:x=block(x)
        return CausalLMOutput(logits=self.head(x[:, -logits_to_keep:]))


def config(root):
    c=train.read_config('configs/sft_memory_experiment.json')
    model=TinyVLM();targets=[m for n,m in model.named_modules() if n.startswith('model.language_model.layers.') and n.rsplit('.',1)[-1] in train.PROJECTIONS]
    c.update(device='cpu',dtype='float32',mixed_precision='off',rank=2,expected_target_modules=len(targets),
             expected_trainable_parameters=sum(2*(m.in_features+m.out_features) for m in targets),resource_guard=False,
             data_root=str(root),epochs=1,gradient_accumulation=2,disk_reserve_gib=.0001,artifact_budget_gib=.0001,
             model_id='synthetic-tiny-no-pretrained-weights',datasets={s:'source/'+s+'.jsonl' for s in train.SPLITS},
             expected_datasets=None,mps_high_watermark_ratio=None,mps_low_watermark_ratio=None)
    return c


def prepare(processor, example, root, device='cpu'):
    i=example['index'];length=6+i%3;tokens=torch.arange(length).reshape(1,-1)%17
    labels=tokens.clone();labels[:,:3]=-100
    batch=dict(input_ids=tokens,attention_mask=torch.ones_like(tokens),labels=labels,
               pixel_values=torch.ones(8+i%2,3)/10,image_grid_thw=torch.tensor([[1,2,2],[1,2,2]]))
    audit=dict(shapes={k:list(v.shape) for k,v in batch.items()},total_tokens=length,supervised_tokens=length-3)
    return {k:v.to(device) for k,v in batch.items()},audit


class Adapter:
    def __init__(self,c):
        torch.manual_seed(17)
        self.model=TinyVLM().to(getattr(torch,c['dtype'])).eval()
        self.torch=torch;self.device=c['device'];self.dtype=c['dtype'];self.revision=c['revision'];self.processor=None
        if c.get('adapter_path'):
            from peft import PeftModel
            self.model=PeftModel.from_pretrained(self.model,c['adapter_path'],is_trainable=False).eval()
    def synchronize(self):pass
    def generate(self,messages):return 'not-json',dict(input_tokens=4,generated_tokens=1,inference_seconds=.01)


def load(root,paths):
    root=Path(root).resolve();data={};provenance={}
    for split,p in paths.items():
        path=root/p;raw=path.read_bytes();data[split]=[json.loads(x) for x in raw.splitlines()]
        provenance[split]=dict(path=str(path.relative_to(root)),count=len(data[split]),sha256=hashlib.sha256(raw).hexdigest())
    return data,provenance


def provenance(adapter,c):
    return dict(model_id=c['model_id'],revision=c['revision'],harness={},min_pixels=c['min_pixels'],max_pixels=c['max_pixels'],files={},device=c['device'],dtype=c['dtype'])


def sample(*args):
    return dict(rss_bytes=100,process_peak_rss_bytes=200,system_available_bytes=32*2**30,
                swap_used_bytes=0,free_disk_bytes=100*2**30)


def install():
    train.Qwen3VLAdapter=Adapter;train.prepare_example=prepare;train.load_partitions=load;train.model_provenance=provenance
    train.runtime.memory_sample=sample
    train.evaluate.input_messages=lambda e,r:[{'role':'system'},{'role':'user'}]


def create_sources(root,count=5):
    from tests.test_schema3 import answer
    path=Path(root)/'source';path.mkdir()
    for split in train.SPLITS:
        rows=[dict(index=i,alias_map={'I01':'a','I02':'b'},image_ids=['a','b'],physical_location_id=split,
                   messages=[dict(role='assistant',content=[dict(type='text',text=json.dumps(answer()))])]) for i in range(count if split=='train' else 1)]
        (path/(split+'.jsonl')).write_text(''.join(json.dumps(x)+'\n' for x in rows))
