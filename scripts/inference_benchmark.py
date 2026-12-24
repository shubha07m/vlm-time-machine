"""Retrospective contract comparison from frozen campaign ledgers; never runs inference."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import vlm_harness as h, research_results
from scripts.collect_data import resolve_image, result_registry

SETTINGS = ('model_id', 'revision', 'adapter', 'device', 'dtype', 'attention', 'min_pixels',
            'max_pixels', 'max_new_tokens', 'do_sample', 'temperature', 'top_p', 'use_cache',
            'seed', 'image_count', 'metadata', 'temporal_profile')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signature(record):
    """Require recorded provenance; no wildcards for absent runtime/settings/weights."""
    config = record['effective_config']
    model = record['model']
    for field in ('device','dtype','platform','machine','dependencies'):
        if record['runtime'][field] is None:
            raise ValueError('Missing runtime provenance: '+field)
    if config.get('adapter_path') and not record['runtime'].get('lora_adapter'):
        raise ValueError('Missing LoRA checkpoint identity')
    if not model.get('resolved_revision'):
        raise ValueError('Missing resolved checkpoint revision')
    return dict(image_ids=record['image_ids'],
                images=[{k: r[k] for k in ('id', 'sha256', 'bytes', 'width', 'height')} for r in record['observations']],
                model=model, adapter=record['adapter'], lora=record['runtime'].get('lora_adapter'),
                settings={k: config[k] for k in SETTINGS}, runtime=record['runtime'],
                grid=record['image_grid_thw'], pixels=record['pixel_values_shape'],
                temporal_profiles=record['temporal_profiles'], temporal_provenance=record['temporal_provenance'],
                location=record['location'], captures=[r['capture'] for r in record['observations']],
                metadata_mode=record['metadata_mode'], temporal_profile_mode=record['temporal_profile_mode'])


def select(ledger):
    """Original nominated attempts before explicit reuse; earliest start/path breaks duplicates."""
    candidates = [(j, 'attempt', j['output']) for j in ledger['jobs']]
    candidates += [(r, 'reuse', r['result']) for r in ledger['reused']]
    selected, exclusions = {}, []
    for row, origin, path in sorted(candidates, key=lambda v: (v[1] != 'attempt', v[0].get('started_at', ''), v[2])):
        key = tuple(row['image_ids'])
        if key in selected:
            exclusions.append(dict(path=path, image_ids=list(key), reason='Duplicate nomination; original attempt/start/path policy'))
        else:
            selected[key] = dict(row=row, origin=origin, path=path)
    return selected, exclusions


def measure(record):
    raw, mapping = record['raw_response'], record['alias_map']
    try:
        h.decode_json(raw)
        strict_json = True
    except (ValueError, TypeError):
        strict_json = False
    schema = record['generated_output_schema_version']
    parsed = h.parse_response(raw, mapping) if schema == 3 else research_results.parse_historical(raw, mapping, schema)
    if parsed['valid'] != record['validation']['valid'] or parsed['valid'] != (record['status'] == 'valid'):
        raise ValueError('Archived validity disagrees with recomputed contract validation')
    return dict(strict_json=strict_json, valid=parsed['valid'], errors=parsed['errors'],
                input_tokens=record['input_tokens'], output_tokens=record['generated_tokens'],
                seconds=record['inference_seconds'])


def aggregate(rows):
    result = dict(n=len(rows), strict_json_valid=sum(r['strict_json'] for r in rows),
                  structural_valid=sum(r['valid'] for r in rows), failures=sum(not r['valid'] for r in rows))
    for key in ('input_tokens', 'output_tokens', 'seconds'):
        values = [r[key] for r in rows]
        result[key] = dict(total=sum(values), mean=statistics.mean(values) if values else None,
                           median=statistics.median(values) if values else None)
    return result


def paired(rows):
    old, new = aggregate([r['old'] for r in rows]), aggregate([r['new'] for r in rows])
    transitions = Counter(('valid' if r['old']['valid'] else 'invalid') + '_to_' +
                          ('valid' if r['new']['valid'] else 'invalid') for r in rows)
    changes = {}
    for key in ('input_tokens', 'output_tokens', 'seconds'):
        delta = [r['new'][key]-r['old'][key] for r in rows]
        changes[key] = dict(mean=statistics.mean(delta) if delta else None,
                            median=statistics.median(delta) if delta else None,
                            relative_reduction=1-new[key]['total']/old[key]['total'] if old[key]['total'] else None)
    return dict(n=len(rows), old=old, new=new, transitions=dict(transitions), paired_new_minus_old=changes,
                failure_rate_reduction=1-new['failures']/old['failures'] if old['failures'] else None)


def analyze(root, old_path, new_path):
    root = Path(root).resolve()
    ledgers = [json.loads(Path(p).read_bytes()) for p in (old_path, new_path)]
    selected, excluded, records, verified = [], [], {}, set()
    for label, ledger, expected_schema in zip(('old', 'new'), ledgers, (2, 3)):
        chosen, duplicates = select(ledger); selected.append(chosen)
        excluded.extend(dict(side=label, **r) for r in duplicates)
        for entry in chosen.values():
            path = root/'inference'/entry['path']
            record = json.loads(path.read_bytes())
            if entry['row'].get('sha256') and sha(path) != entry['row']['sha256']:
                raise ValueError(f'Ledger checksum mismatch: {path}')
            if record['image_ids'] != entry['row']['image_ids'] or record['generated_output_schema_version'] != expected_schema:
                raise ValueError(f'Ledger endpoints/schema mismatch: {path}')
            # Verify actual bytes against every historical observation, including invalid outputs.
            for observation in record['observations']:
                identity = (observation['id'], observation['sha256'])
                if identity not in verified:
                    resolve_image(root, observation['id'], observation=observation)
                    verified.add(identity)
            _, _, registry = result_registry(record, root)
            if expected_schema == 3:
                h.result_harness(record); h.validate_temporal_result(record, registry)
            else:
                if record['harness'] != dict(version='temporal-v3', sha256=research_results.HISTORICAL_IDENTITIES['temporal-v3']):
                    raise ValueError('Unknown historical harness')
                research_results.temporal_profile.validate_temporal_result(record, registry)
            record_signature = signature(record)
            records[entry['path']] = record
            entry.update(sha256=sha(path), measurement=measure(record), signature=record_signature)
    matches = []
    for key in sorted(set(selected[0]) | set(selected[1])):
        a, b = (side.get(key) for side in selected)
        if a is None or b is None:
            excluded.append(dict(image_ids=list(key), reason='Pair absent from other campaign', paths=[v['path'] for v in (a,b) if v]))
            continue
        mismatch = [k for k in a['signature'] if a['signature'][k] != b['signature'][k]]
        if mismatch:
            excluded.append(dict(image_ids=list(key), reason='Provenance mismatch', fields=mismatch, paths=[a['path'],b['path']]))
            continue
        matches.append(dict(image_ids=list(key), image_sha256=[r['sha256'] for r in a['signature']['images']],
                            old_path=a['path'], new_path=b['path'], old_sha256=a['sha256'], new_sha256=b['sha256'],
                            old_origin=a['origin'], new_origin=b['origin'], old=a['measurement'], new=b['measurement']))
    nominated = set(records)
    # Inventory outside the predeclared population: never substitute favorable later attempts.
    for path in sorted((root/'inference').glob('*.json')):
        if path.name not in nominated:
            excluded.append(dict(path=path.name, reason='Not nominated by either frozen campaign ledger'))
    operational = []
    for ledger, chosen in zip(ledgers, selected):
        attempts = [measure(json.loads((root/'inference'/j['output']).read_bytes())) for j in ledger['jobs']]
        totals = aggregate(attempts)
        recorded = ledger['statistics']
        if (recorded['attempted'] != totals['n'] or recorded['input_tokens'] != totals['input_tokens']['total']
                or recorded['generated_tokens'] != totals['output_tokens']['total']
                or abs(recorded['inference_seconds']-totals['seconds']['total']) > 1e-6
                or recorded['states']['valid'] != totals['structural_valid']
                or recorded['states']['invalid'] != totals['failures']):
            raise ValueError('Campaign summary disagrees with underlying attempts')
        operational.append(dict(campaign=ledger['campaign'], total_transitions=ledger['total_transitions'],
                                reused=len(ledger['reused']), skipped=ledger['skipped'], attempts=totals,
                                runtime_errors=sum(j['state']=='runtime_error' for j in ledger['jobs']),
                                model_load_seconds=sorted({records[j['output']]['model_load_seconds'] for j in ledger['jobs']}),
                                sessions=[{k:v for k,v in s.items() if k in ('elapsed_seconds','started_at','finished_at')} for s in ledger['sessions']]))
    pilot = [r for r in matches if r['new_path'] in ('episode015b-train.json','episode015b-validation.json','episode015b-test.json')]
    return dict(policy='Frozen ledger nomination; original attempt before explicit reuse; earliest start/path for duplicates; exact recorded provenance; include invalid outputs.',
                sources=[dict(path=str(Path(p).relative_to(root)) if Path(p).is_relative_to(root) else str(p),sha256=sha(Path(p))) for p in (old_path,new_path)],
                verified_image_identities=len(verified), provenance=next(iter(selected[0].values()))['signature'],
                matched=paired(matches), both_new_attempts=paired([r for r in matches if r['old_origin']==r['new_origin']=='attempt']),
                pilot=paired(pilot), origin_counts=dict(Counter(r['old_origin']+'_'+r['new_origin'] for r in matches)),
                campaigns=operational, exclusions=excluded, pairs=matches)


def plots(report, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                         'svg.fonttype':'path','svg.hashsalt':'vlm-time-machine-schema-comparison','savefig.facecolor':'white'})
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    summary = report['matched']; colors = ['#9b7561','#207664']
    fig, axes = plt.subplots(1,3,figsize=(12,3.7),layout='constrained')
    for ax, title, values, unit in zip(axes, ['Mean generation latency','Mean generated tokens','Structural validity'],
        [[summary[s]['seconds']['mean'] for s in ('old','new')], [summary[s]['output_tokens']['mean'] for s in ('old','new')],
         [100*summary[s]['structural_valid']/summary['n'] for s in ('old','new')]], ['seconds','tokens','percent']):
        ax.bar(['Schema 2','Schema 3'],values,color=colors,width=.55)
        ax.set(title=title,ylabel=unit,ylim=(0,105 if unit=='percent' else max(values)*1.23))
        for i,v in enumerate(values): ax.text(i,v+max(values)*.035,f'{v:.2f}',ha='center',weight='bold')
        ax.grid(axis='y',alpha=.15); ax.set_axisbelow(True)
    fig.suptitle(f"Same {summary['n']} image pairs · recorded provenance matched · invalid outputs included",fontsize=13)
    fig.savefig(output/'inference-comparison.svg',metadata={'Date':None}); plt.close(fig)
    fig, axes = plt.subplots(1,2,figsize=(9,4),layout='constrained')
    for ax,key,title in zip(axes,['seconds','output_tokens'],['Generation latency (seconds)','Generated tokens']):
        a=[r['old'][key] for r in report['pairs']]; b=[r['new'][key] for r in report['pairs']]
        limit=max(a+b)*1.05;ax.scatter(a,b,s=18,alpha=.55,color=colors[1],edgecolors='none')
        ax.plot([0,limit],[0,limit],color='#999999',linestyle='--',linewidth=1,label='Equal cost')
        ax.set(xlim=(0,limit),ylim=(0,limit),xlabel='Schema 2',ylabel='Schema 3',title=title);ax.legend(frameon=False)
    fig.suptitle('Each point is the same ordered pair of photographs',fontsize=13)
    fig.savefig(output/'inference-paired.svg',metadata={'Date':None});plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root',type=Path,default=Path('data'))
    parser.add_argument('--old-campaign',default='inference/campaigns/episode014/summary.json')
    parser.add_argument('--new-campaign',default='inference/campaigns/schema3-collection/summary.json')
    parser.add_argument('--output',type=Path,default=Path('data/benchmarks/schema-optimization.json'))
    parser.add_argument('--plots',type=Path,help='Optional directory for intentional documentation figures')
    args=parser.parse_args();root=args.data_root.resolve()
    report=analyze(root,root/args.old_campaign,root/args.new_campaign)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    if args.plots: plots(report,args.plots)
    print(json.dumps({k:report[k] for k in ('matched','both_new_attempts','pilot','origin_counts')},indent=2))


if __name__=='__main__': main()
