"""Read and project the active Schema 3 contract without loading a model."""
from scripts import vlm_harness as active


def read_output(saved, registry=None):
    """Validate stored Schema 3 analysis and its exact provenance."""
    schema = saved.get('generated_output_schema_version')
    mapping = saved['alias_map']
    ids = saved['image_ids']
    if list(mapping) != active.image_aliases(len(ids)) or list(mapping.values()) != ids or len(set(ids)) != len(ids):
        raise ValueError('Invalid saved alias mapping')
    if [r['id'] for r in saved['observations']] != ids:
        raise ValueError('Inconsistent saved observation order')
    if schema != 3:
        raise ValueError('Active analysis requires Schema 3')
    active.result_harness(saved)
    active.validate_temporal_result(saved, registry)
    parsed = active.parse_response(saved['raw_response'],mapping)
    if (not parsed['valid'] or parsed['output'] != saved['output'] or parsed['parsed_output'] != saved['parsed_output']):
        raise ValueError('Inconsistent saved analysis')
    return parsed['output']


def display_transitions(saved, output):
    """Project pair-scoped Schema 3 analysis into display-only fields."""
    if saved['generated_output_schema_version'] != 3:
        raise ValueError('Active display requires Schema 3')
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
