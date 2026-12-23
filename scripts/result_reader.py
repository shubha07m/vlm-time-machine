"""Read-only historical validation and one display representation; never builds prompts."""
import copy
from scripts import vlm_harness as active, temporal_profile

HISTORICAL_IDENTITIES = {
    'temporal-v2': '8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975',
    'temporal-v3': '67a95cc751565ae9e785d904f0c14e87477c0056e7ca68b23b00fc39d88a1421',
}


def validate_legacy_base(output, aliases):
    """Reject malformed structure/references; this cannot establish visual truth."""
    def check(ok, reason):
        if not ok:
            raise ValueError(reason)

    def keys(obj, names):
        check(isinstance(obj, dict) and set(obj) == set(names.split()), 'Unexpected object keys')

    def text(value, maximum=500):
        check(isinstance(value, str) and bool(value.strip()) and len(value) <= maximum, 'Invalid text length/type')

    def array(value):
        check(isinstance(value, list) and len(value) <= 20, 'Expected array of at most 20 items')

    def refs(value):
        check(isinstance(value, list) and bool(value), 'Expected nonempty image references')
        check(all(isinstance(v, str) and v in aliases for v in value), 'Unknown image reference')
        check(len(set(value)) == len(value), 'Duplicate image reference')

    def pair(obj):
        a, b = obj['from_image_id'], obj['to_image_id']
        check(isinstance(a, str) and isinstance(b, str) and a in aliases and b in aliases,
              'Unknown transition reference')
        check(aliases.index(a) < aliases.index(b), 'Transition must go forward')
        return a, b

    def evidence(items):
        array(items)
        for e in items:
            keys(e, 'image_id description')
            refs([e['image_id']])
            text(e['description'])
        return {e['image_id'] for e in items}

    check(len(aliases) == len(set(aliases)) and len(aliases) >= 2, 'Invalid input IDs')
    keys(output, 'schema_version image_ids persistent_elements changes uncertainties pair_suitability transition_captions')
    check(type(output['schema_version']) is int and output['schema_version'] == 1, 'Invalid schema version')
    check(output['image_ids'] == aliases, 'image_ids must match input order')
    for name in ('persistent_elements', 'changes', 'uncertainties', 'pair_suitability', 'transition_captions'):
        array(output[name])
    for obj in output['persistent_elements']:
        keys(obj, 'description evidence')
        text(obj['description'])
        check(len(evidence(obj['evidence'])) >= 2, 'Persistent claim needs two images')
    for obj in output['changes']:
        keys(obj, 'description from_image_id to_image_id evidence')
        text(obj['description'])
        endpoints = pair(obj)
        check(set(endpoints) <= evidence(obj['evidence']), 'Change needs evidence at both endpoints')
    for obj in output['uncertainties']:
        keys(obj, 'image_ids description')
        refs(obj['image_ids'])
        text(obj['description'])
    adjacent = list(zip(aliases, aliases[1:]))
    for name in ('pair_suitability', 'transition_captions'):
        pairs = []
        for obj in output[name]:
            if name == 'pair_suitability':
                keys(obj, 'from_image_id to_image_id status reason')
                check(obj['status'] in ('good', 'limited', 'unsuitable'), 'Invalid suitability')
                text(obj['reason'])
            else:
                keys(obj, 'from_image_id to_image_id text')
                text(obj['text'], 160)
            pairs.append(pair(obj))
        check(len(pairs) == len(adjacent) and set(pairs) == set(adjacent), 'Need exactly one record per adjacent pair')



def parse_historical(raw, mapping, schema):
    """Validate archived contracts without retaining any legacy generation instructions."""
    parsed = None
    try:
        if schema not in (1, 2):
            raise ValueError('Unsupported historical output schema')
        parsed = active.decode_json(raw)
        base = copy.deepcopy(parsed)
        if schema == 2:
            if not isinstance(base, dict) or type(base.get('schema_version')) is not int or base['schema_version'] != 2:
                raise ValueError('Invalid historical schema')
            interpretation = base.pop('temporal_interpretation', None)
            base['schema_version'] = 1
            active.require_keys(interpretation, 'image_ids evidence observed_pattern transformation_type')
            if interpretation['image_ids'] != list(mapping):
                raise ValueError('Invalid historical window')
            active.require_text(interpretation['observed_pattern'], 500)
            category = interpretation['transformation_type']
            if category not in ('seasonal','construction_progress','historical_transformation','event_related','environmental','other','indeterminate'):
                raise ValueError('Invalid historical category')
            evidence = interpretation['evidence']
            if not isinstance(evidence,list) or len(evidence)>20:
                raise ValueError('Invalid historical evidence')
            for item in evidence:
                active.require_keys(item, 'image_id description')
                if not isinstance(item['image_id'],str) or item['image_id'] not in mapping:
                    raise ValueError('Invalid historical evidence reference')
                active.require_text(item['description'],500)
            if category != 'indeterminate' and len({e['image_id'] for e in evidence}) < 2:
                raise ValueError('Historical interpretation needs two images')
            if category == 'indeterminate' and not base.get('uncertainties'):
                raise ValueError('Historical indeterminate needs uncertainty')
        validate_legacy_base(base, list(mapping))
        return dict(valid=True, errors=[], parsed_output=parsed, output=active.resolve_references(parsed,mapping))
    except (ValueError,TypeError,KeyError) as exc:
        return dict(valid=False,errors=[str(exc)],parsed_output=parsed,output=None)


def read_output(saved, registry=None):
    """Validate current or historical stored analysis, preserving its original identity."""
    schema = saved.get('generated_output_schema_version')
    mapping = saved['alias_map']
    ids = saved['image_ids']
    if list(mapping) != active.image_aliases(len(ids)) or list(mapping.values()) != ids or len(set(ids)) != len(ids):
        raise ValueError('Invalid saved alias mapping')
    if [r['id'] for r in saved['observations']] != ids:
        raise ValueError('Inconsistent saved observation order')
    if schema == 3:
        active.result_harness(saved)
        active.validate_temporal_result(saved, registry)
        parsed = active.parse_response(saved['raw_response'],mapping)
    else:
        version = {1:'temporal-v2',2:'temporal-v3'}.get(schema)
        if version is None or saved.get('result_schema_version',2) != {1:2,2:3}[schema]:
            raise ValueError('Unsupported historical envelope')
        identity = saved.get('harness')
        if identity is not None and identity != dict(version=version,sha256=HISTORICAL_IDENTITIES[version]):
            raise ValueError('Unknown historical harness identity')
        if schema == 2:
            temporal_profile.validate_temporal_result(saved,registry)
        parsed = parse_historical(saved['raw_response'],mapping,schema)
    if (not parsed['valid'] or parsed['output'] != saved['output'] or parsed['parsed_output'] != saved['parsed_output']):
        raise ValueError('Inconsistent saved analysis')
    return parsed['output']


def display_transitions(saved, output):
    """Project each contract into display-only fields; never convert legacy supervision."""
    if saved['generated_output_schema_version'] == 3:
        for t in output['transitions']:
            yield dict(from_image_id=t['from_image_id'],to_image_id=t['to_image_id'],
                status=t['suitability'],reason='; '.join(t['limitation_tags']).replace('_',' ') or 'No comparison limitation recorded.',
                caption=t['caption'],persistent=t['persistent_elements'],
                changes=[dict(description=kind.replace('_',' ')) for kind in t['change_types']],
                evidence=t['evidence'],change_present=t['change_present'],limitation_tags=t['limitation_tags'],
                uncertainties=[t['uncertainty']] if t['uncertainty'] else [],
                interpretation=dict(observed_pattern=t['temporal_interpretation'],evidence=t['evidence'],
                                    image_ids=[t['from_image_id'],t['to_image_id']]),
                window_image_ids=[t['from_image_id'],t['to_image_id']],generated_schema=3)
    else:
        for suitability in output['pair_suitability']:
            a,b=suitability['from_image_id'],suitability['to_image_id'];pair={a,b}
            caption=next(c for c in output['transition_captions'] if (c['from_image_id'],c['to_image_id'])==(a,b))
            yield dict(from_image_id=a,to_image_id=b,status=suitability['status'],reason=suitability['reason'],caption=caption['text'],
                persistent=[p for p in output['persistent_elements'] if pair <= {e['image_id'] for e in p['evidence']}],
                changes=[p for p in output['changes'] if (p['from_image_id'],p['to_image_id'])==(a,b)],
                uncertainties=[p['description'] for p in output['uncertainties'] if pair.intersection(p['image_ids'])],
                evidence=[],change_present=None,limitation_tags=[],interpretation=output.get('temporal_interpretation'),
                window_image_ids=saved['image_ids'],generated_schema=saved['generated_output_schema_version'])
