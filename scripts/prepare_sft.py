"""Inspect saved Schema 3 candidates and optionally import a pending, disjoint pool."""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import os
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import convert_sft, review_sft, vlm_harness
from scripts.collect_data import digest, physical_location, require, result_registry, within


def diverse_order(rows):
    """Deterministic location balance, rare labels/gaps, then fewer shared endpoints.

    Teacher labels guide review ordering only; they are never accepted as ground truth.
    Every candidate remains available, including the densely sampled daily observations.
    """
    def features(row):
        days = row['duration_days']
        gap = 'unknown' if days is None else 'daily' if days <= 2 else 'short' if days < 60 else 'seasonal' if days < 366 else 'multi-year'
        return (gap, row['suitability'], row['change_present'], tuple(row['change_types']))
    remaining = sorted(rows, key=lambda r:r['id'])
    frequency = Counter(features(r) for r in remaining)
    locations, images = Counter(), Counter()
    out = []
    while remaining:
        row = min(remaining, key=lambda r:(locations[r['physical_location_id']], frequency[features(r)],
                  sum(images[h] for h in r['image_hashes']), r['id']))
        remaining.remove(row); out.append(row)
        locations[row['physical_location_id']] += 1; images.update(row['image_hashes'])
    return out


def prepare(root, config, *, publish=False):
    root = Path(root).expanduser().resolve()
    state = json.loads((root/'training/review/current/state.json').read_text())
    plan = copy.deepcopy(state['split_plan'])
    assignments = {v['physical_location_id']:v['split'] for v in plan['locations'].values()}
    for location, split in config['location_assignments'].items():
        require(location not in assignments or assignments[location]==split, 'Existing location assignment cannot change')
        assignments[location] = split
    existing = {r['source_result']['path']:r for r in state['candidates']}
    sources, exclusions = [], []
    for path in sorted((root/'inference').glob('*.json')):
        result = json.loads(path.read_text())
        try: vlm_harness.result_harness(result)
        except (ValueError, KeyError, TypeError): continue
        if not result.get('validation', {}).get('valid'): continue
        relative = path.relative_to(root).as_posix()
        if result.get('metadata_mode')!='on' or result.get('temporal_profile_mode')!='on':
            exclusions.append(dict(path=relative,reason='Not the declared context-ON condition')); continue
        _, _, manifest = result_registry(result,root)
        selected = [next(r for r in manifest['images'] if r['id']==i) for i in result['image_ids']]
        for image in selected:
            physical = manifest.get('physical_locations',{}).get(image['id']) or physical_location(image)
            split = assignments.setdefault(physical, config['default_partition'])
            plan['locations'][image['source']+':'+image['location_id']] = dict(physical_location_id=physical,split=split)
        sources.append((path,result,physical,split))
    candidates, seen = [], {}
    # Existing personally approved targets win duplicate attempts; otherwise earliest
    # recorded creation time then path. Never select on output quality or speed.
    sources.sort(key=lambda v:(0 if existing.get(v[0].relative_to(root).as_posix(),{}).get('status')=='approved' else 1,
                               str(v[1].get('created_at','')),v[0].as_posix()))
    for path,result,physical,split in sources:
        relative = path.relative_to(root).as_posix(); old = existing.get(relative)
        try:
            require(len(result['image_ids'])==2,'Two-image windows required')
            example = convert_sft.inspect_candidate(path,plan,root,split=split,target=old['target'] if old else None)
            pair = tuple(i['sha256'] for i in example['images'])
            if pair in seen:
                exclusions.append(dict(path=relative,reason='Equivalent ordered image checksums',selected=seen[pair])); continue
            seen[pair] = relative
            transition = vlm_harness.decode_json(result['raw_response'])['transitions'][0]
            candidates.append(dict(id=digest(path.read_bytes()),path=relative,sha256=digest(path.read_bytes()),
                physical_location_id=physical,split=split,image_hashes=list(pair),image_ids=result['image_ids'],
                duration_days=result['temporal_profiles']['selected_window']['duration_days'],
                suitability=transition['suitability'],change_present=transition['change_present'],change_types=transition['change_types'],
                review_status=old['status'] if old else 'pending',already_approved=bool(old and old['status']=='approved')))
        except (ValueError,KeyError,TypeError,StopIteration,OSError) as exc:
            exclusions.append(dict(path=relative,physical_location_id=physical,reason=str(exc)))
    ordered = []; counts = {}
    for split in review_sft.SPLITS:
        rows = [r for r in candidates if r['split']==split]
        approved = [r for r in rows if r['already_approved']]
        ranked = approved+diverse_order([r for r in rows if not r['already_approved']])
        for i,row in enumerate(ranked): row.update(priority=i+1)
        ordered.extend(ranked)
        counts[split] = dict(eligible=len(rows),already_approved=len(approved),
                            pending=sum(r['review_status']=='pending' for r in rows),
                            rejected=sum(r['review_status']=='rejected' for r in rows),
                            percent=100*len(rows)/len(candidates) if candidates else 0,
                            locations=dict(sorted(Counter(r['physical_location_id'] for r in rows).items())))
    report = dict(policy='Existing approved source first, otherwise earliest creation/path; deduplicate ordered image SHA256. '
                  'Freeze whole physical locations; balanced review priority favors rare gaps/teacher labels and fewer shared endpoints. '
                  'New targets and image-use authorization remain pending. No derived-sequence validation relaxation.',
                  valid_schema3_records=len(sources)+sum(e['reason']=='Not the declared context-ON condition' for e in exclusions),
                  counts=counts,split_plan=plan,candidates=ordered,exclusions=exclusions,
                  limitation='Teacher labels are unreviewed. T0 admixpasture is previously inspected and retained in test; disclose this exposure.')
    if publish:
        store = review_sft.ReviewStore(root)
        store.import_results([(root/r['path'],r['split']) for r in ordered])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',default='configs/sft_review.json')
    parser.add_argument('--data-root',default=os.environ.get('VLM_DATA_DIR','data'))
    parser.add_argument('--import-pending',action='store_true',help='Atomically publish pending candidates; never approve')
    parser.add_argument('--report',default='training/preparation/local.json',help='Data-root-relative audit output')
    args = parser.parse_args()
    root = Path(args.data_root).resolve()
    report = prepare(root,json.loads(Path(args.config).read_text()),publish=args.import_pending)
    output = within(root, root/args.report); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(report['counts'],indent=2)); print('Audit:',output)


if __name__ == '__main__': main()
