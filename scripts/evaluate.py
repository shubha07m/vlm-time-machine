"""Reusable deterministic Schema 3 evaluation; semantic judgments remain unscored."""
import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import vlm_harness as harness
from scripts.sft_dataset import input_messages, target_text


def reference_checks(value, aliases):
    """Separate reference/structure checks from full contract validity."""
    try:
        transitions = value['transitions']
        if not isinstance(transitions, list) or len(transitions) != len(aliases)-1:
            return False, False
        references, evidence = True, True
        for t, a, b in zip(transitions, aliases, aliases[1:]):
            try:
                references &= t['from_image_id'] == a and t['to_image_id'] == b
                references &= [item['image_id'] for item in t['evidence']] == [a,b]
                references &= all(item['image_ids'] == [a,b] for item in t['persistent_elements'])
            except (KeyError, TypeError): references = False
            try:
                ev = t['evidence']
                evidence &= isinstance(ev, list) and len(ev) == 2
                evidence &= all(set(item) == {'image_id','description'} and item['image_id'] == endpoint
                                and isinstance(item['description'], str) and bool(item['description'].strip())
                                and len(item['description']) <= 200 for item,endpoint in zip(ev,[a,b]))
            except (KeyError, TypeError): evidence = False
        return bool(references), bool(evidence)
    except (KeyError, TypeError, AttributeError):
        return False, False


def label_metrics(predicted, reference):
    tp, fp, fn = len(predicted & reference), len(predicted-reference), len(reference-predicted)
    precision = tp/(tp+fp) if tp+fp else (1.0 if not reference else 0.0)
    recall = tp/(tp+fn) if tp+fn else (1.0 if not predicted else 0.0)
    return dict(predicted=sorted(predicted), reference=sorted(reference), tp=tp, fp=fp, fn=fn,
                precision=precision, recall=recall, f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 1.0,
                exact_match=predicted == reference)


def score_prediction(raw, example, stats):
    aliases = list(example['alias_map'])
    parsed = harness.parse_response(raw, example['alias_map'])
    try: harness.decode_json(raw); syntax = True
    except (ValueError, TypeError): syntax = False
    refs, evidence = reference_checks(parsed['parsed_output'], aliases)
    reference = harness.decode_json(target_text(example))
    harness.validate(reference, aliases)
    valid = parsed['valid']
    comparisons = []
    for i, expected in enumerate(reference['transitions']):
        predicted = parsed['parsed_output']['transitions'][i] if valid else None
        comparisons.append(dict(
            suitability_agreement=predicted['suitability'] == expected['suitability'] if valid else None,
            change_presence_agreement=predicted['change_present'] == expected['change_present'] if valid else None,
            change_types=label_metrics(set(predicted['change_types']), set(expected['change_types']))) if valid else
            dict(suitability_agreement=None, change_presence_agreement=None, change_types=None))
    # Index labels by transition so larger windows do not collapse distinct changes.
    reference_set = {f'{i}:{v}' for i,t in enumerate(reference['transitions']) for v in t['change_types']}
    predicted_set = {f'{i}:{v}' for i,t in enumerate(parsed['parsed_output']['transitions']) for v in t['change_types']} if valid else set()
    types = label_metrics(predicted_set, reference_set) if valid else dict(predicted=None, reference=sorted(reference_set),
                tp=0, fp=0, fn=len(reference_set), precision=None, recall=None, f1=None, exact_match=None)
    return dict(raw_prediction=raw, json_valid=syntax, schema_valid=valid,
                image_references_valid=refs, evidence_structure_valid=evidence, errors=parsed['errors'],
                suitability_agreement=all(c['suitability_agreement'] for c in comparisons) if valid else None,
                change_presence_agreement=all(c['change_presence_agreement'] for c in comparisons) if valid else None,
                change_types=types, transitions=comparisons, **stats,
                human_review=dict(visual_grounding=None, temporal_appropriateness=None,
                                  unsupported_claims=None, internal_consistency=None))


def summarize(rows):
    n = len(rows)
    if not n: raise ValueError('No evaluation attempts')
    valid = [r for r in rows if r['schema_valid']]
    out = dict(attempts=n, valid=len(valid), invalid=n-len(valid), semantic_scored=0,
               runtime_errors=sum(bool(r.get('runtime_error')) for r in rows),
               denominator_policy='Validity and agreement rates include every attempt; invalid outputs count as disagreement. '
               'Multi-label macro precision/recall/F1 are conditional on valid outputs; invalid attempts remain explicit. '
               'Both label sets empty scores 1; only one empty scores 0. Human fields remain null until reviewed.')
    for key in ('json_valid','schema_valid','image_references_valid','evidence_structure_valid'):
        out[key+'_rate'] = sum(r[key] for r in rows)/n
    out['suitability_all_attempt_accuracy'] = sum(r['suitability_agreement'] is True for r in rows)/n
    out['change_presence_all_attempt_accuracy'] = sum(r['change_presence_agreement'] is True for r in rows)/n
    out['change_types_exact_all_attempt_accuracy'] = sum(r['change_types']['exact_match'] is True for r in rows)/n
    for metric in ('precision','recall','f1'):
        out['change_types_valid_macro_'+metric] = sum(r['change_types'][metric] for r in valid)/len(valid) if valid else None
    out['change_types_scored_attempts'] = len(valid)
    out['change_types_counts'] = {k:sum(r['change_types'][k] for r in valid) for k in ('tp','fp','fn')}
    for key in ('input_tokens','generated_tokens','inference_seconds'):
        values = [r[key] for r in rows if isinstance(r.get(key), (float,int))]
        out[key+'_measured_attempts'] = len(values)
        out[key+'_total'] = sum(values) if values else None
        out[key+'_mean'] = sum(values)/len(values) if values else None
    return out


def generate_predictions(adapter, examples, root, output, before_example=None, after_example=None):
    rows = []
    adapter.model.eval()
    with Path(output).open('x') as stream:
        for index, example in enumerate(examples):
            if before_example:before_example(index)
            messages = input_messages(example, root)
            try:
                raw, stats = adapter.generate(messages)
            except Exception as exc:
                raw, stats = None, dict(runtime_error=f'{type(exc).__name__}: {exc}')
            row = score_prediction(raw, example, stats)
            row.update(image_ids=example['image_ids'], physical_location_id=example['physical_location_id'])
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+'\n'); stream.flush()
            if after_example:after_example(index,row)
            rows.append(row)
    return summarize(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predictions', required=True, help='Saved base/adapted predictions JSONL')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in Path(args.predictions).read_text().splitlines() if line.strip()]
    with Path(args.output).open('x') as stream: json.dump(summarize(rows), stream, indent=2, allow_nan=False)


if __name__ == '__main__': main()
