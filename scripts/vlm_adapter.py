"""Qwen3-VL dense checkpoint adapter; no temporal task instructions live here."""
import time

IDENTIFIER = 'qwen3_vl'
VERSION = '1'


def select_runtime(torch, device, dtype):
    """Choose one available backend; explicit unavailable choices fail visibly."""
    if device == 'auto':
        device = 'cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu'
    if device.startswith('cuda'):
        if not torch.cuda.is_available():
            raise ValueError('CUDA requested but unavailable')
        index = torch.device(device).index or 0
        if index >= torch.cuda.device_count():
            raise ValueError('CUDA device index unavailable')
        torch.cuda.set_device(index)
    if device == 'mps' and not torch.backends.mps.is_available():
        raise ValueError('MPS requested but unavailable')
    if dtype == 'auto':
        dtype = 'float32' if device == 'cpu' else 'float16' if device == 'mps' else (
            'bfloat16' if torch.cuda.is_bf16_supported() else 'float16')
    if device.startswith('cuda') and dtype == 'bfloat16' and not torch.cuda.is_bf16_supported():
        raise ValueError('This CUDA device does not support bfloat16')
    return device, dtype


def prepare_inputs(processor, messages, device):
    """Translate canonical pixel/text blocks through Qwen's own chat template."""
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    images = [b['image'] for m in messages for b in m['content'] if b['type'] == 'image']
    inputs = processor(text=[text], images=images, return_tensors='pt')
    inputs.pop('token_type_ids', None)
    if 'pixel_values' not in inputs or 'image_grid_thw' not in inputs:
        raise ValueError('Processor did not produce vision tensors')
    if len(inputs['image_grid_thw']) != len(images):
        raise ValueError('Processor image count differs from input count')
    return inputs.to(device)


class Qwen3VLAdapter:
    """Load one dense Qwen3-VL model and generate once for each canonical request."""
    identifier = IDENTIFIER
    version = VERSION

    def __init__(self, config):
        import torch
        from transformers import AutoConfig, AutoProcessor, Qwen3VLForConditionalGeneration
        self.torch = torch
        self.config = config
        self.device, self.dtype = select_runtime(torch, config['device'], config['dtype'])
        kwargs = dict(revision=config['revision'], cache_dir=config['cache_dir'],
                      local_files_only=config['local_files_only'], trust_remote_code=False)
        model_config = AutoConfig.from_pretrained(config['model_id'], **kwargs)
        if model_config.model_type != 'qwen3_vl':
            raise ValueError('qwen3_vl adapter requires a dense Qwen3-VL checkpoint')
        self.revision = model_config._commit_hash
        if not self.revision:
            raise ValueError('Use a Hugging Face model ID/revision with a resolvable commit hash')
        # Freeze processor and weights to the same resolved commit, even for branch revisions.
        kwargs['revision'] = self.revision
        self.processor = AutoProcessor.from_pretrained(
            config['model_id'], min_pixels=config['min_pixels'], max_pixels=config['max_pixels'],
            use_fast=False, **kwargs)
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            config['model_id'], dtype=getattr(torch, self.dtype),
            attn_implementation=config['attention'], **kwargs).to(self.device).eval()
        self.synchronize()

    def synchronize(self):
        """Wait for accelerator work so wall-clock timing includes actual execution."""
        if self.device == 'mps':
            self.torch.mps.synchronize()
        elif self.device.startswith('cuda'):
            self.torch.cuda.synchronize(self.device)

    def generate(self, messages):
        """Return raw generated text and evidence of actual image tensor consumption."""
        torch = self.torch
        torch.manual_seed(self.config['seed'])
        self.synchronize()
        started = time.perf_counter()
        inputs = prepare_inputs(self.processor, messages, self.device)
        stats = {'image_grid_thw': inputs['image_grid_thw'].cpu().tolist(),
                 'pixel_values_shape': list(inputs['pixel_values'].shape),
                 'input_tokens': inputs['input_ids'].shape[1]}
        generation = {k: self.config[k] for k in ('max_new_tokens', 'do_sample', 'use_cache')}
        if self.config['do_sample']:
            generation.update(temperature=self.config['temperature'], top_p=self.config['top_p'])
        else:
            generation.update(temperature=None, top_p=None, top_k=None)
        with torch.inference_mode():
            ids = self.model.generate(**inputs, **generation)
        generated = ids[:, inputs['input_ids'].shape[1]:]
        raw = self.processor.batch_decode(generated, skip_special_tokens=True,
                                          clean_up_tokenization_spaces=False)[0]
        self.synchronize()
        stats.update(generated_tokens=generated.shape[1],
                     reached_token_limit=generated.shape[1] >= self.config['max_new_tokens'],
                     inference_seconds=time.perf_counter() - started)
        return raw, stats
