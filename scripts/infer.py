"""Offline temporal inference CLI; adapters receive only harness-selected messages."""
import argparse
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_data import load_observations, atomic_json
from scripts import vlm_harness as harness
from scripts import temporal_profile
from scripts.temporal_profile import temporal_metadata
from scripts.vlm_harness import profile_mode, validate_temporal_result
from scripts.vlm_adapter import Qwen3VLAdapter

CONFIG = Path(__file__).resolve().parents[1] / 'configs/inference.json'


def read_config(argv=None):
    """Read explicit configuration, apply CLI/root overrides, reject invalid values."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default=str(CONFIG))
    parser.add_argument('--adapter-path', help='Saved LoRA directory; validates base revision, harness and processor bounds')
    parser.add_argument('--metadata', choices=('on', 'off'), help='Contextual dates/location; default from config (on)')
    parser.add_argument('--temporal-profile', choices=('auto', 'on', 'off'), help='Computed window profile; auto follows metadata for v3')
    for name in ('model-id', 'revision', 'adapter', 'device', 'dtype', 'cache-dir',
                 'data-root', 'manifest', 'output-dir', 'harness', 'attention'):
        parser.add_argument('--' + name)
    for name in ('min-pixels', 'max-pixels', 'max-new-tokens', 'start-index', 'image-count', 'seed'):
        parser.add_argument('--' + name, type=int)
    for name in ('temperature', 'top-p'):
        parser.add_argument('--' + name, type=float)
    for name in ('local-files-only', 'do-sample', 'use-cache'):
        parser.add_argument('--' + name, action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument('--sequence', action='append', dest='sequences', help='Repeat to select several sequences')
    parser.add_argument('--list-sequences', action='store_true', help='List every available sequence without loading a model')
    parser.add_argument('--inspect-inputs', action='store_true', help='Print allowed message audit without loading a model')
    args = vars(parser.parse_args(argv))
    config = json.loads(Path(args.pop('config')).read_text())
    config.setdefault('temporal_profile', 'auto')
    expected = set(json.loads(CONFIG.read_text()))
    if set(config) - {'adapter_path'} != expected:
        raise ValueError('Configuration keys must match configs/inference.json')
    inspect = args.pop('inspect_inputs')
    if args.pop('list_sequences'):
        inspect = 'list'
    args['data_root'] = args['data_root'] or os.environ.get('VLM_DATA_DIR')
    config.update({k: v for k, v in args.items() if v is not None})
    for key in ('model_id', 'revision', 'data_root', 'manifest', 'output_dir'):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f'{key} must be a nonempty string')
    for key in ('local_files_only', 'do_sample', 'use_cache'):
        if type(config[key]) is not bool:
            raise ValueError(f'{key} must be boolean')
    if config['adapter'] != 'qwen3_vl':
        raise ValueError('Unsupported adapter')
    if config['harness'] != harness.VERSION:
        raise ValueError('Only temporal-v4 is supported for active inference')
    if config['metadata'] not in ('on', 'off'):
        raise ValueError('metadata must be on or off')
    profile_mode(config)
    if not isinstance(config['device'], str) or not re.fullmatch(r'auto|cpu|mps|cuda(?::\d+)?', config['device']):
        raise ValueError('Device must be auto, cpu, mps, cuda or cuda:N')
    if config['dtype'] not in ('auto', 'float32', 'float16', 'bfloat16'):
        raise ValueError('Unsupported dtype')
    if config['attention'] not in ('sdpa', 'eager'):
        raise ValueError('Attention must be sdpa or eager')
    for key in ('min_pixels', 'max_pixels', 'max_new_tokens', 'image_count', 'start_index', 'seed'):
        if type(config[key]) is not int or config[key] < (0 if key in ('start_index', 'seed') else 1):
            raise ValueError(f'Invalid {key}')
    if config['min_pixels'] < 1024 or config['min_pixels'] > config['max_pixels'] or not 2 <= config['image_count'] <= 21:
        raise ValueError('Invalid image limits/count')
    for key in ('temperature', 'top_p'):
        if type(config[key]) not in (float, int) or not math.isfinite(config[key]) or config[key] <= 0:
            raise ValueError(f'Invalid {key}')
    if config['top_p'] > 1:
        raise ValueError('top_p must be at most 1')
    if not isinstance(config['sequences'], list) or not config['sequences'] or not all(isinstance(s, str) and s for s in config['sequences']):
        raise ValueError('Select nonempty sequence IDs')
    if config['cache_dir'] is not None and (not isinstance(config['cache_dir'], str) or not config['cache_dir']):
        raise ValueError('cache_dir must be null or a path')
    return config, inspect


def paths(config):
    """Resolve data-root-relative inputs/output and constrain outputs beneath the root."""
    root = Path(config['data_root']).expanduser().resolve()
    manifest = (root / Path(config['manifest']).expanduser()).resolve()
    output = (root / Path(config['output_dir']).expanduser()).resolve()
    if not output.is_relative_to(root) or output == root:
        raise ValueError('Output directory must be beneath data_root')
    return root, manifest, output


def prepare_request(bundle, config):
    """Select a contiguous chronological window; keep alias mapping application-owned."""
    start, count = config['start_index'], config['image_count']
    task = harness
    observations = bundle['observations'][start:start + count]
    if len(observations) != count:
        raise ValueError('Requested image window exceeds sequence length')
    ids = [o['metadata']['id'] for o in observations]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate input image IDs')
    mapping = dict(zip(harness.image_aliases(len(ids)), ids))
    context = {}
    if config['metadata'] == 'on':
        # Project only allowed fields; never route full manifest records to the harness.
        context = dict(captures=[{key: (o['metadata'].get('capture') or {}).get(key)
                                 for key in ('value', 'precision', 'uncertainty')}
                                for o in observations],
                       location_name=(bundle.get('location') or {}).get('name'))
    if profile_mode(config) == 'on':
        inputs = [dict(image_id=alias, capture=capture) for alias, capture in zip(mapping, context['captures'])]
        context['profile'] = temporal_profile.build_profile(inputs, 'selected_window')
    messages = task.build_messages([o['image'] for o in observations],
                                      metadata=config['metadata'], **context)
    return observations, mapping, messages


def save_result(output_dir, result):
    """Use a unique run filename; preserve independent model/harness attempts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '-' + uuid4().hex[:12] + '.json')
    atomic_json(path, result)
    return path


def frame_quality(image):
    """Flag only uniform RGB pixels as confirmed blank; darkness alone is not a defect."""
    extrema = image.convert('RGB').getextrema()
    spread = max(high-low for low, high in extrema)
    return dict(status='confirmed_blank' if spread == 0 else
                'suspected_low_information' if spread <= 2 else 'usable',
                channel_extrema=[list(pair) for pair in extrema], method='rgb-range-v1')


def runtime_info(adapter):
    """Record the actual shared model runtime and dependency versions."""
    versions = {p: importlib.metadata.version(p) for p in
                ('torch', 'torchvision', 'transformers', 'huggingface-hub', 'tokenizers', 'safetensors', 'Pillow', 'numpy')}
    runtime = dict(python=platform.python_version(), platform=platform.platform(),
                   machine=platform.machine(), device=adapter.device, dtype=adapter.dtype,
                   dependencies=versions, mps_fallback=os.environ.get('PYTORCH_ENABLE_MPS_FALLBACK', '0'),
                   cuda_version=adapter.torch.version.cuda)
    if getattr(adapter, 'adapter_identity', None):
        runtime['lora_adapter'] = adapter.adapter_identity
    return runtime


def execute_request(config, request, adapter, runtime, load_seconds, *, output_path=None):
    """Generate and preserve one prepared request; shared by CLI and resumable campaigns."""
    root, manifest, output_dir = paths(config)
    if output_path is not None and Path(output_path).exists():
        raise FileExistsError(output_path)
    task = harness
    bundle, observations, mapping, messages = request
    result = dict(result_schema_version=4, generated_output_schema_version=task.OUTPUT_SCHEMA_VERSION,
        metadata_mode=config['metadata'], created_at=datetime.now(timezone.utc).isoformat(),
        sequence=bundle['sequences'][0], image_ids=list(mapping.values()), alias_map=mapping,
        model={'id': config['model_id'], 'requested_revision': config['revision'], 'resolved_revision': adapter.revision},
        harness=task.identity(), adapter={'id': adapter.identifier, 'version': adapter.version},
        effective_config=dict(config, temporal_profile=profile_mode(config), device=adapter.device, dtype=adapter.dtype), runtime=runtime,
        manifest={'path': os.path.relpath(manifest, root), 'sha256': bundle['manifest_sha256']},
        location=bundle['location'], observations=[o['metadata'] for o in observations],
        model_visible_messages=harness.message_record(messages), model_load_seconds=load_seconds,
        raw_response=None, parsed_output=None, output=None, inference_seconds=None)
    result.update(temporal_profile_mode=profile_mode(config), **temporal_metadata(bundle, observations),
                  response_origin='vlm', frame_quality=[dict(image_id=o['metadata']['id'], **frame_quality(o['image'])) for o in observations])
    print('Generating ' + bundle['sequences'][0]['id'] + '...', flush=True)
    started = time.perf_counter()
    try:
        if any(q['status'] == 'confirmed_blank' for q in result['frame_quality']):
            result.update(status='unusable_input', response_origin='application_input_check',
                          validation=dict(valid=False, errors=['Confirmed uniform blank frame; no VLM call or physical-change claim.']),
                          inference_seconds=0.0)
            if output_path is None:
                return save_result(output_dir, result), result
            atomic_json(Path(output_path), result)
            return Path(output_path), result
        raw, stats = adapter.generate(messages)
        result.update(raw_response=raw, **stats)
        validation = task.parse_response(raw, mapping)
        result.update(parsed_output=validation.pop('parsed_output'), output=validation.pop('output'),
                      validation=validation, status='valid' if validation['valid'] else 'invalid')
    except Exception as exc:
        result.update(status='runtime_error', validation={'valid': False, 'errors': [f'{type(exc).__name__}: {exc}']},
                      inference_seconds=time.perf_counter() - started)
    if output_path is None:
        filename = save_result(output_dir, result)
    else:
        filename = Path(output_path)
        if filename.exists():
            raise FileExistsError(filename)
        atomic_json(filename, result)
    return filename, result


def run(config, inspect=False, adapter_factory=Qwen3VLAdapter):
    """Load through collection API, run once per sequence, and save valid/failed attempts."""
    root, manifest, output_dir = paths(config)
    available = json.loads(manifest.read_text())['sequences'] if inspect == 'list' or config['sequences'] == ['all'] else []
    if inspect == 'list':
        print(json.dumps([dict(id=s['id'], location_id=s['location_id'], images=len(s['image_ids']),
                              review_status=s.get('review_status')) for s in available], indent=2))
        return 0
    sequence_ids = [s['id'] for s in available] if config['sequences'] == ['all'] else config['sequences']
    requests = []
    # Validate every selected window before downloading/loading a model.
    for sequence_id in sequence_ids:
        bundle = load_observations(manifest, sequence_id=sequence_id)
        observations, mapping, messages = prepare_request(bundle, config)
        requests.append((bundle, observations, mapping, messages))
    if inspect:
        for _, _, _, messages in requests:
            print(json.dumps(harness.message_record(messages), indent=2))
        return 0
    started = time.perf_counter()
    print('Loading model...', flush=True)
    adapter = adapter_factory(config)
    load_seconds = time.perf_counter() - started
    runtime = runtime_info(adapter)
    failure = False
    for request in requests:
        filename, result = execute_request(config, request, adapter, runtime, load_seconds)
        print(json.dumps({'sequence': result['sequence']['id'], 'status': result['status'],
                          'seconds': result['inference_seconds'], 'result': str(filename)}), flush=True)
        failure |= result['status'] != 'valid'
        if result['status'] == 'runtime_error':
            break
    return int(failure)


def main(argv=None):
    """Run from the repository root or use explicit config/data paths."""
    try:
        config, inspect = read_config(argv)
        return run(config, inspect)
    except KeyboardInterrupt:
        print('Inference interrupted.', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'Inference stopped: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
