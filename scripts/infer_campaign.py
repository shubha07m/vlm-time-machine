"""One resumable, offline attempt per missing chronological physical-location transition."""
import argparse
import copy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import re
import sys
import time

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from scripts import app, infer
from scripts.collect_data import atomic_json, capture_interval, resolve_image


def digest(value):
    """Identify exact persisted bytes."""
    return hashlib.sha256(value).hexdigest()


def snapshot(root, manifest_path):
    """Bind UI inventory to the exact atomic manifest bytes it actually observed."""
    for _ in range(3):
        raw = manifest_path.read_bytes()
        catalog = app.read_catalog(root)
        if catalog.get('manifest') == json.loads(raw):
            return raw, catalog
    raise ValueError('Manifest changed during inventory; rerun to obtain a consistent snapshot')


def plan(catalog, config, name, manifest_hash):
    """Use unchanged UI identity/order rules; exclude only unresolved chronological pairs."""
    jobs, reused, skipped = [], [], []
    manifest = catalog['manifest']
    for place in catalog['locations']:
        rows = place['rows']
        for index, (a, b) in enumerate(zip(rows, rows[1:])):
            ids = [a['id'], b['id']]
            common = dict(location_id=place['id'], location=place['name'], image_ids=ids,
                          captures=[r.get('capture') for r in (a, b)])
            result = catalog.get('schema3_results', {}).get('|'.join(ids + ['on', 'on']))
            if result and result['harness'] == infer.harness.VERSION:
                reused.append(dict(common, result=result['result']))
                continue
            try:
                bounds = [capture_interval(r['capture']) for r in (a, b)]
                if bounds[1][0] <= bounds[0][1]:
                    raise ValueError('Overlapping capture dates; display order is not established capture order')
                if any('conflicting capture' in place['chronology_notes'].get(r['id'], '') for r in (a,b)):
                    raise ValueError('Identical image bytes have conflicting capture records')
            except (ValueError, KeyError, TypeError) as exc:
                skipped.append(dict(common, reason=str(exc)))
                continue
            candidates = [(len(s['image_ids']), s['id'], s, i) for s in manifest['sequences']
                          for i in range(len(s['image_ids'])-1) if s['image_ids'][i:i+2] == ids]
            if candidates:
                _, _, sequence, start = min(candidates, key=lambda item: item[:2])
                location = next(p for p in manifest['locations'] if p['id'] == sequence['location_id'])
            else:
                full_ids = [r['id'] for r in rows]
                sequence = dict(id='physical-window-'+digest(json.dumps(full_ids).encode())[:16],
                    location_id=place['id'], image_ids=full_ids, origin='derived_physical_location',
                    source_sequence_ids=place['sequence_ids'],
                    notes='Inference scope derived from the physical registry; not a manifest sequence.')
                location, start = dict(id=place['id'], name=place['name']), index
            job_id = digest(json.dumps(ids).encode())[:20]
            jobs.append(dict(common, id=job_id, sequence=copy.deepcopy(sequence), location_metadata=location,
                start_index=start, state='pending', output=f'{name}-{job_id}.json',
                priority=[-int(place['coverage']['on:on']['valid'] > 0),
                          -int(a.get('source') == b.get('source') == 'phenocam'), place['id'], index]))
    jobs.sort(key=lambda j: j.pop('priority'))
    return dict(campaign_version=2, generated_output_schema_version=3, result_schema_version=4, campaign=name, created_at=datetime.now(timezone.utc).isoformat(),
        candidate_supervision_only=True, config=config, harness=infer.harness.identity(),
        manifest_sha256=manifest_hash, total_transitions=len(jobs)+len(reused)+len(skipped),
        reused=reused, skipped=skipped, jobs=jobs, initial_coverage=app.coverage_report(catalog))


def prepare(job, config, manifest, manifest_hash, root):
    """Load verified selected pixels; retain the original full capture snapshot for provenance."""
    records = {r['id']: r for r in manifest['images']}
    current = json.loads((root / config['manifest']).read_bytes())
    current_records = {r['id']: r for r in current['images']}
    observations = []
    for image_id in job['sequence']['image_ids']:
        row = records[image_id]
        if current_records.get(image_id) != row:
            raise ValueError('Planned observation changed or disappeared: '+image_id)
        image = None
        if image_id in job['image_ids']:
            _, path = resolve_image(root, image_id, observation=row, manifest=manifest)
            with Image.open(path) as source:
                image = source.convert('RGB')
        observations.append(dict(metadata=row, image=image))
    effective = dict(config, sequences=[job['sequence']['id']], start_index=job['start_index'], image_count=2)
    bundle = dict(location=job['location_metadata'], sequences=[job['sequence']],
                  observations=observations, manifest_sha256=manifest_hash)
    selected, mapping, messages = infer.prepare_request(bundle, effective)
    if list(mapping.values()) != job['image_ids']:
        raise ValueError('Planned window membership changed')
    return effective, (bundle, selected, mapping, messages)


def record_result(job, path, summary):
    """Recover a saved attempt only when its exact campaign provenance matches."""
    raw = path.read_bytes()
    result = json.loads(raw)
    if (result['image_ids'] != job['image_ids'] or result['sequence'] != job['sequence'] or
        result['manifest']['sha256'] != summary['manifest_sha256'] or result['harness'] != summary['harness'] or
        result['model_visible_messages'] != job['model_visible_messages'] or
        result['model']['requested_revision'] != summary['config']['revision'] or
        result['metadata_mode'] != 'on' or result['temporal_profile_mode'] != 'on'):
        raise ValueError('Saved campaign attempt provenance mismatch')
    validation = infer.harness.parse_response(result['raw_response'], result['alias_map']) if result['raw_response'] is not None else None
    if result['status'] == 'valid' and (not validation or not validation['valid'] or validation['output'] != result['output']):
        raise ValueError('Saved campaign validation mismatch')
    job.update(state=result['status'], sha256=digest(raw), inference_seconds=result['inference_seconds'],
               input_tokens=result.get('input_tokens'), generated_tokens=result.get('generated_tokens'),
               validation=result['validation'])


def statistics(summary):
    """Count attempts separately from reused coverage and uncertain interrupted calls."""
    jobs = summary['jobs']
    states = {s: sum(j['state'] == s for j in jobs) for s in ('pending','started','valid','invalid','runtime_error','unusable_input','interrupted')}
    generated = states['valid'] + states['invalid']
    return dict(states=states, planned=len(jobs), attempted=sum(j['state'] != 'pending' for j in jobs),
        structural_validity_rate=states['valid']/generated if generated else None,
        inference_seconds=sum(j.get('inference_seconds') or 0 for j in jobs),
        input_tokens=sum(j.get('input_tokens') or 0 for j in jobs),
        generated_tokens=sum(j.get('generated_tokens') or 0 for j in jobs))


def execute(summary, summary_path, manifest, root, *, adapter_factory=infer.Qwen3VLAdapter, runtime_factory=infer.runtime_info):
    """Reuse one loaded model; journal before generation and never retry an uncertain call."""
    if summary.get('campaign_version') != 2 or summary.get('harness') != infer.harness.identity():
        raise ValueError('Historical campaign is read-only; use a new explicit temporal-v4 campaign name')
    output = infer.paths(summary['config'])[2]
    for job in summary['jobs']:
        path = output / job['output']
        if job['state'] == 'started':
            if path.exists():
                record_result(job, path, summary)
            else:
                job.update(state='interrupted', reason='Started call has no saved response; not repeated automatically.')
        elif job['state'] in ('valid', 'invalid', 'runtime_error', 'unusable_input'):
            if not path.exists() or digest(path.read_bytes()) != job['sha256']:
                raise ValueError('Completed attempt changed or disappeared: '+str(path))
        elif job['state'] == 'pending' and path.exists():
            raise ValueError('Unjournaled output already exists: '+str(path))
    atomic_json(summary_path, summary)
    pending = [j for j in summary['jobs'] if j['state'] == 'pending']
    if not pending:
        return
    started = time.perf_counter()
    print(f'Loading cached model once for {len(pending)} pending attempts...', flush=True)
    adapter = adapter_factory(summary['config'])
    load_seconds = time.perf_counter()-started
    runtime = runtime_factory(adapter)
    summary.setdefault('sessions', []).append(dict(started_at=datetime.now(timezone.utc).isoformat(),
                                                   load_seconds=load_seconds, runtime=runtime))
    try:
        for job in pending:
            config, request = prepare(job, summary['config'], manifest, summary['manifest_sha256'], root)
            job.update(state='started', started_at=datetime.now(timezone.utc).isoformat(),
                       model_visible_messages=infer.harness.message_record(request[3]))
            atomic_json(summary_path, summary)
            path, result = infer.execute_request(config, request, adapter, runtime, load_seconds,
                                                 output_path=output/job['output'])
            record_result(job, path, summary)
            stats = statistics(summary)
            summary['statistics'] = stats
            remaining = stats['states']['pending']
            done = stats['attempted']
            average = stats['inference_seconds']/max(1, stats['states']['valid']+stats['states']['invalid'])
            elapsed = time.perf_counter()-started
            summary['sessions'][-1]['elapsed_seconds'] = elapsed
            atomic_json(summary_path, summary)
            print(f"{done}/{len(summary['jobs'])} | {job['location']} | "
                  f"{job['captures'][0]['value']} → {job['captures'][1]['value']} | "
                  f"valid {stats['states']['valid']} invalid {stats['states']['invalid']} | "
                  f"elapsed {elapsed/60:.1f}m ETA {remaining*average/60:.1f}m | {path.name}", flush=True)
            if result['status'] == 'runtime_error':
                break
    finally:
        summary['statistics'] = statistics(summary)
        summary['sessions'][-1]['elapsed_seconds'] = time.perf_counter()-started
        atomic_json(summary_path, summary)


def main(argv=None):
    """Freeze or resume a bounded inventory; no collector, approval or training actions."""
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--campaign', required=True)
    parser.add_argument('--plan-only', action='store_true')
    args, remaining = parser.parse_known_args(argv)
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}', args.campaign):
        raise ValueError('Campaign name must be a simple portable identifier')
    config, inspect = infer.read_config(remaining)
    if inspect or config['harness'] != infer.harness.VERSION or config['metadata'] != 'on' or infer.profile_mode(config) != 'on':
        raise ValueError('Campaign requires temporal-v4, metadata ON and profile ON')
    config.update(local_files_only=True, temporal_profile='on', image_count=2)
    root, manifest_path, output = infer.paths(config)
    if manifest_path != root/'collected/manifest.json' or output != root/'inference':
        raise ValueError('Campaign uses the existing unified manifest and inference directory')
    directory = output/'campaigns'/args.campaign
    if (directory/'summary.json').exists():
        saved = json.loads((directory/'summary.json').read_bytes())
        if saved.get('campaign_version') != 2 or saved.get('harness') != infer.harness.identity():
            raise ValueError('Historical campaign is read-only; use a new explicit temporal-v4 campaign name')
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/'campaign.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        summary_path, snapshot_path = directory/'summary.json', directory/'manifest.json'
        implementation = {Path(p).name: digest(Path(p).read_bytes()) for p in (__file__, infer.__file__)}
        if summary_path.exists():
            summary = json.loads(summary_path.read_bytes())
            raw = snapshot_path.read_bytes()
            if (summary['config'] != config or summary['manifest_sha256'] != digest(raw) or
                summary['harness'] != infer.harness.identity() or summary['implementation'] != implementation):
                raise ValueError('Resume configuration, implementation, harness or snapshot changed')
        else:
            raw, catalog = snapshot(root, manifest_path)
            summary = plan(catalog, config, args.campaign, digest(raw))
            summary['implementation'] = implementation
            snapshot_path.write_bytes(raw)
            atomic_json(summary_path, summary)
        print(json.dumps(dict(total=summary['total_transitions'], reused=len(summary['reused']),
                              planned=len(summary['jobs']), skipped=len(summary['skipped']))), flush=True)
        if not args.plan_only:
            execute(summary, summary_path, json.loads(raw), root)
            summary['final_coverage'] = app.coverage_report(app.read_catalog(root))
            summary['statistics'] = statistics(summary)
            atomic_json(summary_path, summary)
            print(json.dumps(summary['statistics']), flush=True)
        print('Campaign summary: '+str(summary_path), flush=True)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('Interrupted; resume with the identical command. An uncertain in-flight call will not be repeated.', file=sys.stderr)
        raise SystemExit(130)
