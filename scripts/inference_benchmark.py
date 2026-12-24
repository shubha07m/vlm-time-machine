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
    """Visualize the unchanged matched population, including every invalid response."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    from matplotlib.patches import Rectangle
    import numpy as np

    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,
                         'axes.spines.top':False,'axes.spines.right':False,
                         'svg.fonttype':'path','svg.hashsalt':'vlm-time-machine-schema-comparison',
                         'savefig.facecolor':'white','text.color':'#183b34','axes.labelcolor':'#334b45'})
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    summary = report['matched']; old, new = '#9b7561', '#207664'
    fig, axes = plt.subplots(1,3,figsize=(12,4.1))
    fig.subplots_adjust(left=.085,right=.975,top=.57,bottom=.21,wspace=.62)
    fig.text(.025,.94,'Inference optimization before model fine-tuning',fontsize=17,weight='bold')
    fig.text(.025,.875,f"Same {summary['n']} matched pairs · recorded provenance matched · invalid outputs included",fontsize=11,color='#586b65')
    metrics = [
        ('Mean generation latency','seconds', [summary[s]['seconds']['mean'] for s in ('old','new')],
         summary['paired_new_minus_old']['seconds']['relative_reduction'], 'lower latency',lambda v:f'{v:.2f} s'),
        ('Mean generated tokens','tokens', [summary[s]['output_tokens']['mean'] for s in ('old','new')],
         summary['paired_new_minus_old']['output_tokens']['relative_reduction'], 'fewer tokens',lambda v:f'{v:.2f}'),
        ('Structural failures',f"invalid responses / {summary['n']}", [summary[s]['failures'] for s in ('old','new')],
         summary['failure_rate_reduction'], 'fewer failures',lambda v:str(v)),
    ]
    for ax,(title,unit,values,reduction,label,format_value) in zip(axes,metrics):
        ax.text(0,1.47,title,transform=ax.transAxes,fontsize=12,weight='bold')
        headline=f'{100*reduction:.1f}%' if reduction is not None else 'N/A'
        ax.text(0,1.15,headline,transform=ax.transAxes,fontsize=26,weight='bold',color=new)
        ax.text(0,.99,label,transform=ax.transAxes,fontsize=10,color='#586b65')
        ax.barh([1,0],values,color=[old,new],height=.43)
        maximum=max(values) or 1
        ax.set(yticks=[1,0],yticklabels=['Schema 2','Schema 3'],ylim=(-.6,1.65),
               xlim=(0,maximum*1.35),xlabel=unit)
        for y,v in zip([1,0],values):
            ax.text(v+maximum*.035,y,format_value(v),va='center',fontsize=11,weight='bold')
        ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color('#cbd4d0')
        ax.tick_params(axis='y',length=0,pad=8);ax.tick_params(axis='x',colors='#586b65',labelsize=9)
        ax.xaxis.set_major_locator(MaxNLocator(3));ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
    fig.text(.025,.04,f"Schema-valid: {summary['old']['structural_valid']}/{summary['n']} → {summary['new']['structural_valid']}/{summary['n']}   ·   Structural compliance does not establish semantic quality.",fontsize=10,color='#586b65')
    fig.savefig(output/'inference-comparison.svg',metadata={'Date':None});plt.close(fig)

    fig, axes = plt.subplots(1,3,figsize=(12,4.6),gridspec_kw={'width_ratios':[1,1,.8]})
    fig.subplots_adjust(left=.055,right=.98,top=.68,bottom=.22,wspace=.5)
    fig.text(.025,.94,'What changed for each photograph pair?',fontsize=17,weight='bold')
    fig.text(.025,.865,f"All {len(report['pairs'])} matched pairs · differences are Schema 3 minus Schema 2",fontsize=11,color='#586b65')
    for ax,key,title,unit in zip(axes[:2],['seconds','output_tokens'],['Generation latency','Generated tokens'],['seconds','tokens']):
        differences=np.array([r['new'][key]-r['old'][key] for r in report['pairs']])
        low,high=min(float(differences.min()),0),max(float(differences.max()),0)
        pad=max((high-low)*.06,1)
        # Zero is a bin edge, so lower/higher cost colors never mix across zero.
        edges=np.unique(np.append(np.linspace(low-pad,high+pad,19),0))
        counts,_,patches=ax.hist(differences,bins=edges,edgecolor='white',linewidth=.7)
        if int(counts.sum()) != summary['n']:
            raise ValueError('Histogram must retain the complete matched population')
        for patch,left in zip(patches,edges[:-1]):patch.set_facecolor(new if left<0 else old)
        median=statistics.median(differences)
        ax.axvline(0,color='#394a44',linewidth=1.2,zorder=4)
        ax.axvline(median,color=new,linestyle='--',linewidth=1.5,zorder=4)
        label=f'{median:+.2f} s' if key=='seconds' else f'{median:+.0f} tokens'
        ax.set_title(title,loc='left',fontsize=12,weight='bold',pad=37)
        ax.text(0,1.07,'Median '+label,transform=ax.transAxes,color=new,fontsize=12,weight='bold')
        ax.set(xlabel='Difference ('+unit+')',ylabel='Pairs',xlim=(edges[0],edges[-1]))
        ax.yaxis.set_major_locator(MaxNLocator(integer=True,nbins=4))
        ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
        ax.spines['left'].set_color('#cbd4d0');ax.spines['bottom'].set_color('#cbd4d0')
        ax.tick_params(labelsize=10)
    ax=axes[2];transitions=summary['transitions']
    ax.set_title('Structural validity',loc='left',fontsize=12,weight='bold',pad=37)
    ax.text(.5,1.07,'Schema 3 →',ha='center',transform=ax.transAxes,fontsize=11)
    for row,source in enumerate(('valid','invalid')):
        for col,target in enumerate(('valid','invalid')):
            value=transitions.get(source+'_to_'+target,0)
            ax.add_patch(Rectangle((col-.5,row-.5),1,1,facecolor='#e3f0eb' if target=='valid' else '#f3e5dd',edgecolor='white',linewidth=3))
            ax.text(col,row,str(value),ha='center',va='center',fontsize=23,weight='bold',color=new if target=='valid' else '#825740')
    ax.set(xlim=(-.5,1.5),ylim=(1.5,-.5),xticks=[0,1],xticklabels=['Valid','Invalid'],
           yticks=[0,1],yticklabels=['Valid','Invalid'],ylabel='Schema 2')
    ax.tick_params(length=0,pad=7);ax.set_aspect('equal')
    for spine in ax.spines.values():spine.set_visible(False)
    fig.text(.025,.06,'Negative = lower generation cost   ·   Solid line = zero change   ·   Dashed line = paired median',fontsize=10,color='#586b65')
    fig.text(.025,.015,'Matrix cells count all four validity outcomes; regressions are retained.',fontsize=10,color='#586b65')
    fig.savefig(output/'inference-paired.svg',metadata={'Date':None});plt.close(fig)
    # Matplotlib leaves trailing spaces in path data; keep generated diffs clean.
    for name in ('inference-comparison.svg','inference-paired.svg'):
        path=output/name
        path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')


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
