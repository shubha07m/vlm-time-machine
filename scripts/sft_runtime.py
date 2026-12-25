"""Shared precision, accelerator lifecycle and persistent resource controls for SFT."""
from contextlib import nullcontext
import gc
import json
import math
import os
from pathlib import Path
import resource
import shutil
import sys
import threading
import time

from scripts.collect_data import require

DEFAULTS = dict(isolate_training_process=False, clear_device_cache=False,
                mixed_precision='off', grad_scaler_init_scale=128.0, persistent_memory_logging=False, resource_guard=False,
                min_start_disk_gib=40, min_free_disk_gib=15, min_available_ram_gib=8,
                memory_sample_interval_seconds=0.1, mps_high_watermark_ratio=None,
                mps_low_watermark_ratio=None, diagnostic_updates=None,
                diagnostic_prelude=False, diagnostic_max_grid=False)


def resolve_options(config):
    return {**DEFAULTS, **config}


def backend(device):
    name = device.split(':')[0]
    require(name in ('cpu', 'mps', 'cuda'), 'Supported devices: cpu, mps, cuda[:index]')
    require(device in ('cpu','mps','cuda') or (name=='cuda' and len(device.split(':'))==2 and device.split(':')[1].isdigit()), 'Invalid device')
    return name


def validate_options(config):
    c = resolve_options(config); device = backend(c['device']); dtype = c['dtype']; amp = c['mixed_precision']
    require(dtype in ('float32','bfloat16','float16'), 'Unsupported loading dtype')
    require(amp in ('off','bf16','fp16'), 'mixed_precision must be off, bf16 or fp16')
    for k in ('isolate_training_process','clear_device_cache','persistent_memory_logging','resource_guard',
              'diagnostic_prelude','diagnostic_max_grid'):
        require(type(c[k]) is bool, k+' must be boolean')
    if amp != 'off':
        require(dtype in ('float32', {'bf16':'bfloat16','fp16':'float16'}[amp]), 'Loading dtype conflicts with autocast precision')
    require(not (device=='cpu' and (dtype=='float16' or amp=='fp16')), 'CPU FP16 training is unsupported; use FP32 or BF16')
    for k in ('min_start_disk_gib','min_free_disk_gib','min_available_ram_gib','memory_sample_interval_seconds','grad_scaler_init_scale'):
        require(type(c[k]) in (int,float) and math.isfinite(c[k]) and c[k]>0, 'Invalid '+k)
    require(c['min_start_disk_gib']>=c['min_free_disk_gib'], 'Starting disk threshold must cover abort threshold')
    for key in ('mps_high_watermark_ratio','mps_low_watermark_ratio'):
        v=c[key]
        require(v is None or (type(v) in (int,float) and 0<v<=1), key+' must be null or in (0,1]; safety limits cannot be disabled/raised')
    hi,lo=c['mps_high_watermark_ratio'],c['mps_low_watermark_ratio']
    require(hi is None or lo is None or lo<=hi, 'MPS low watermark exceeds high watermark')
    n=c['diagnostic_updates']
    require(n is None or (type(n) is int and 1<=n<=3), 'Diagnostic updates must be 1–3')
    require(not c['diagnostic_max_grid'] or (n is not None and n>=2), 'Maximum-grid diagnostic requires at least two updates; first group stays unchanged')
    require(not c['diagnostic_prelude'] or n is not None, 'Diagnostic prelude requires diagnostic mode')


def configure_environment(config):
    """Call before importing/initializing torch in every model process. Never raise a limit."""
    if backend(config['device'])!='mps':return {}
    effective={}
    for short,default in (('high',1.7),('low',1.4)):
        key=f'PYTORCH_MPS_{short.upper()}_WATERMARK_RATIO'
        current=float(os.environ.get(key,default))
        require(math.isfinite(current) and 0<current<=default, key+' disables or raises an allocator safety limit')
        proposed=config.get(f'mps_{short}_watermark_ratio')
        require(proposed is None or (type(proposed) in (int,float) and 0<proposed<=1), 'Unsafe requested MPS watermark')
        value=min(current,proposed) if proposed is not None else current
        if short=='low':value=min(value,effective['high'])
        if proposed is not None or value!=current:os.environ[key]=str(value)
        effective[short]=value
    return effective


def synchronize(torch, device):
    if backend(device)=='mps':torch.mps.synchronize()
    elif backend(device)=='cuda':torch.cuda.synchronize(device)


def clear_cache(torch, device, enabled):
    if not enabled:return
    synchronize(torch,device);gc.collect()
    if backend(device)=='mps':torch.mps.empty_cache()
    elif backend(device)=='cuda':
        with torch.cuda.device(device):torch.cuda.empty_cache()


class Precision:
    def __init__(self, torch, config, check_hardware=True):
        self.torch=torch;self.config=resolve_options(config);validate_options(self.config)
        self.device=backend(config['device']);self.mode=self.config['mixed_precision']
        if check_hardware:
            if self.device=='mps':
                require(torch.backends.mps.is_available(), 'MPS requested but unavailable; no fallback')
                if config['dtype']=='bfloat16' or self.mode=='bf16':
                    require(torch.backends.mps.is_macos_or_newer(14,0), 'MPS BF16 requires macOS 14 or newer')
            elif self.device=='cuda':
                require(torch.cuda.is_available(), 'CUDA requested but unavailable; no fallback')
                with torch.cuda.device(config['device']):
                    if config['dtype']=='bfloat16' or self.mode=='bf16':
                        require(torch.cuda.is_bf16_supported(), 'CUDA device lacks BF16 support')
            if self.mode!='off':
                require(torch.amp.autocast_mode.is_autocast_available(self.device), 'Autocast unavailable for '+self.device)
        self.scaler = torch.amp.GradScaler(self.device,init_scale=self.config['grad_scaler_init_scale']) if self.mode=='fp16' else None

    def autocast(self):
        if self.mode=='off':return nullcontext()
        return self.torch.autocast(self.device,dtype=getattr(self.torch,{'bf16':'bfloat16','fp16':'float16'}[self.mode]))

    def backward(self, loss):
        (self.scaler.scale(loss) if self.scaler else loss).backward()

    def unscale(self, optimizer):
        if self.scaler:self.scaler.unscale_(optimizer)

    def step(self, optimizer):
        # The caller verifies finite *unscaled* gradients before clipping/stepping.
        if self.scaler:
            self.scaler.step(optimizer);self.scaler.update()
        else:optimizer.step()


def memory_sample(torch, device, root):
    import psutil
    sample=dict(rss_bytes=psutil.Process().memory_info().rss,
                process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
                system_available_bytes=psutil.virtual_memory().available,swap_used_bytes=psutil.swap_memory().used,
                free_disk_bytes=shutil.disk_usage(root).free)
    if torch is not None and backend(device)=='mps':
        sample.update(device_allocated_bytes=torch.mps.current_allocated_memory(),device_driver_bytes=torch.mps.driver_allocated_memory())
    elif torch is not None and backend(device)=='cuda':
        sample.update(device_allocated_bytes=torch.cuda.memory_allocated(device),device_driver_bytes=torch.cuda.memory_reserved(device),
                      cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(device))
    return sample


class ResourceGuardError(RuntimeError):pass


def check_resources(config, sample, starting=False):
    if not config.get('resource_guard',False):return
    key='min_start_disk_gib' if starting else 'min_free_disk_gib'
    for measured,minimum in (('free_disk_bytes',config.get(key,DEFAULTS[key])),
                             ('system_available_bytes',config.get('min_available_ram_gib',8))):
        if sample[measured]<minimum*2**30:
            raise ResourceGuardError(f'{measured}: {sample[measured]/2**30:.2f} GiB < {minimum} GiB; stopping at safe boundary')


class ResourceMonitor:
    """Flush samples and boundary events; guards raise on the main thread at safe boundaries.

    Native kernels cannot be interrupted safely by this monitor. Sampled MPS maxima
    are lower bounds, not exact allocator peaks. CUDA exposes its own allocator peak.
    """
    def __init__(self, torch, device, config, root, prefix):
        self.torch=torch;self.device=device;self.config=resolve_options(config);self.root=root;self.prefix=Path(prefix)
        self.started=time.perf_counter();self.stop=threading.Event();self.lock=threading.RLock()
        self.context=dict(phase='initializing',epoch=None,update=None,microbatch=None,
                          sequence_length=None,image_grid_thw=None,supervised_tokens=None)
        self.maxima={};self.minima={};self.first_swap=None;self.violation=None;self.error=None
        self.stream=None;self.thread=None

    def open(self):
        if self.config['persistent_memory_logging']:
            self.stream=Path(str(self.prefix)+'_telemetry.jsonl').open('x')
        return self

    def _sample(self,event,starting=False):
        with self.lock:
            sample=memory_sample(self.torch,self.device,self.root)
            if self.first_swap is None:self.first_swap=sample['swap_used_bytes']
            for key,value in sample.items():
                dest=self.minima if key in ('system_available_bytes','free_disk_bytes') else self.maxima
                dest[key]=min(dest.get(key,value),value) if dest is self.minima else max(dest.get(key,value),value)
            try:check_resources(self.config,sample,starting)
            except ResourceGuardError as exc:self.violation=str(exc)
            row=dict(self.context,event=event,process_id=os.getpid(),elapsed_seconds=time.perf_counter()-self.started,
                     memory=sample,guard_violation=self.violation)
            if self.stream:self.stream.write(json.dumps(row,allow_nan=False)+'\n');self.stream.flush()
            return row

    def event(self,phase=None,event='boundary',starting=False,**context):
        with self.lock:
            if phase is not None and phase!=self.context['phase']:
                self.context=dict(phase=phase,epoch=None,update=None,microbatch=None,
                                  sequence_length=None,image_grid_thw=None,supervised_tokens=None)
            if 'microbatch' in context and context['microbatch']!=self.context.get('microbatch'):
                for key in ('sequence_length','image_grid_thw','supervised_tokens','microbatch_seconds','update_seconds',
                            'examples_per_second','supervised_tokens_per_second','generated_tokens','inference_seconds','forward_seconds','backward_seconds','optimizer_step_seconds'):
                    self.context.pop(key,None)
            self.context.update(context)
            row=self._sample(event,starting)
        self.check();return row

    def check(self):
        if self.violation:raise ResourceGuardError(self.violation)
        if self.error and (self.config['resource_guard'] or self.config['persistent_memory_logging']):
            raise RuntimeError('Resource telemetry failed: '+self.error)

    def _run(self):
        try:
            while not self.stop.wait(self.config['memory_sample_interval_seconds']):self._sample('sample')
        except Exception as exc:self.error=str(exc)

    def __enter__(self):
        self.open();self.thread=threading.Thread(target=self._run,daemon=True);self.thread.start();return self

    def close(self):
        self.stop.set()
        if self.thread:self.thread.join()
        if self.stream:self.stream.flush();self.stream.close();self.stream=None
        Path(str(self.prefix)+'_memory.json').write_text(json.dumps(self.report(),indent=2)+'\n')

    def __exit__(self,*args):self.close()

    def report(self):
        return dict(sample_interval_seconds=self.config['memory_sample_interval_seconds'],sampled_maxima=self.maxima,
                    sampled_minima=self.minima,minimum_free_disk_bytes=self.minima.get('free_disk_bytes'),
                    swap_growth_bytes=max(0,self.maxima.get('swap_used_bytes',0)-(self.first_swap or 0)),
                    guard_violation=self.violation,sampling_error=self.error,
                    peak_note='MPS maxima are sampled, not exact peaks; available RAM/free disk are minima')
