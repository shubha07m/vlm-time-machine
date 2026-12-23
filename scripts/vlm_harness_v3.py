"""Temporal-v3: evidence-first window interpretation over the frozen v2 contract."""
import copy
import hashlib
import json
import sys
from pathlib import Path

from scripts import vlm_harness as legacy, temporal_profile

VERSION = 'temporal-v3'
OUTPUT_SCHEMA_VERSION = 2
CATEGORIES = ('seasonal', 'construction_progress', 'historical_transformation',
              'event_related', 'environmental', 'other', 'indeterminate')
image_aliases = legacy.image_aliases
message_record = legacy.message_record
format_context = legacy.format_context

SYSTEM = legacy.SYSTEM + '''
Duration should influence reasoning, not dictate conclusions.
Interpret only the supplied image window. A temporal profile describes recorded
sampling, not the pace or continuity of physical change. Its nominal calendar days
are not calibrated exposure times; partial-date bounds describe precision only,
and source uncertainty still applies. Regular sampling does not prove recurrence.
Do not infer continuous progression, recurrence, causation or intermediate events
from sparse observations. Report contradictions and limitations in uncertainties.
Select one primary transformation category grounded in visible evidence and any
supplied context. Prefer seasonal over environmental when specific seasonal evidence
supports it. Historical transformation requires supported built or cultural change,
not merely long duration. Construction/progress and event-related interpretations
require corresponding visible evidence. Explain overlaps in observed_pattern.
Use other for supported changes outside the named categories, and indeterminate
when evidence is insufficient or conflicting, including no supported transformation.
First report image-linked evidence, then the observed pattern, then classification.
This output order is a task design, not a guarantee of correct reasoning.'''

INTERPRETATION = '''"temporal_interpretation":{"image_ids":["I01","I02"],
"evidence":[{"image_id":"I01","description":"..."},{"image_id":"I02","description":"..."}],
"observed_pattern":"...","transformation_type":"seasonal|construction_progress|historical_transformation|event_related|environmental|other|indeterminate"},
'''
CONTRACT = legacy.CONTRACT.replace('"schema_version":1', '"schema_version":2').replace(
    '"persistent_elements":', INTERPRETATION + '"persistent_elements":', 1) + '''
Exactly one temporal_interpretation object covers the entire supplied window.
Its image_ids must equal all supplied aliases in order. Request its fields in this
order: image_ids, evidence, observed_pattern, transformation_type. Every evidence
reference must belong to this window. A non-indeterminate category requires evidence
from at least two distinct images. An indeterminate category requires explanatory
uncertainty in uncertainties. Do not add confidence or another uncertainty field.
Use the existing uncertainties and pair_suitability fields for limitations.'''


def identity():
    """Hash all prompt/contract and profile-building dependencies, independently of models."""
    body = (Path(__file__).read_bytes() + Path(legacy.__file__).read_bytes()
            + temporal_profile.identity()['sha256'].encode())
    return dict(version=VERSION, sha256=hashlib.sha256(body).hexdigest())


def harness_for(version):
    """Explicitly select one of the two supported task contracts."""
    if version == legacy.VERSION:
        return legacy
    if version == VERSION:
        return sys.modules[__name__]
    raise ValueError('Unsupported harness version')


def result_harness(result, *, exact=True):
    """Check supported envelope/output combinations; training also requires v2 identity."""
    version = result.get('harness', {}).get('version')
    if not exact and result.get('generated_output_schema_version') == 1:
        return legacy  # Historical visualization accepted schema 1 without a current hash.
    task = harness_for(version)
    envelope = 2 if task is legacy else 3
    if (result.get('result_schema_version') != envelope
            or result.get('generated_output_schema_version') != task.OUTPUT_SCHEMA_VERSION
            or result.get('harness') != task.identity()):
        raise ValueError('Unsupported inference/output schema or harness version/hash')
    if envelope == 3:
        temporal_profile.validate_temporal_result(result)
    return task


def build_messages(images, *, metadata, captures=None, location_name=None, profile=None):
    """Keep A/B context and instructions identical; add only the optional profile block."""
    messages = legacy.build_messages(images, metadata=metadata, captures=captures, location_name=location_name)
    messages[0]['content'][0]['text'] = SYSTEM
    messages[1]['content'][0]['text'] = messages[1]['content'][0]['text'].replace(legacy.CONTRACT, CONTRACT, 1)
    if profile is not None:
        if metadata != 'on' or profile['scope'] != 'selected_window' or profile['image_ids'] != image_aliases(len(images)):
            raise ValueError('Profile must match the metadata ON input window')
        messages[1]['content'].insert(1, dict(type='text', text='Application-computed selected-window temporal profile:\n'
            + json.dumps(profile, ensure_ascii=False, indent=2, allow_nan=False)))
    return messages


def validate(output, aliases):
    """Enforce v2 requirements plus one scoped, evidenced interpretation; ignore key order."""
    if not isinstance(output, dict) or type(output.get('schema_version')) is not int or output['schema_version'] != 2:
        raise ValueError('Invalid schema version')
    base = copy.deepcopy(output)
    interpretation = base.pop('temporal_interpretation', None)
    base['schema_version'] = 1
    legacy.validate(base, aliases)
    if not isinstance(interpretation, dict) or set(interpretation) != {'image_ids', 'evidence', 'observed_pattern', 'transformation_type'}:
        raise ValueError('Expected exactly one temporal_interpretation with fixed keys')
    if interpretation['image_ids'] != aliases:
        raise ValueError('Interpretation must cover exact ordered window')
    category = interpretation['transformation_type']
    if not isinstance(category, str) or category not in CATEGORIES:
        raise ValueError('Unknown transformation category')
    pattern, evidence = interpretation['observed_pattern'], interpretation['evidence']
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern) > 500:
        raise ValueError('Invalid observed pattern')
    if not isinstance(evidence, list) or len(evidence) > 20:
        raise ValueError('Invalid interpretation evidence')
    for item in evidence:
        if (not isinstance(item, dict) or set(item) != {'image_id', 'description'}
                or not isinstance(item['image_id'], str) or item['image_id'] not in aliases
                or not isinstance(item['description'], str) or not item['description'].strip()
                or len(item['description']) > 500):
            raise ValueError('Invalid interpretation evidence reference/text')
    if category != 'indeterminate' and len({e['image_id'] for e in evidence}) < 2:
        raise ValueError('Interpretation requires evidence from two distinct images')
    if category == 'indeterminate' and not output['uncertainties']:
        raise ValueError('Indeterminate interpretation needs explanatory uncertainty')


def parse_response(raw, alias_map):
    """Reuse strict JSON decoding, then validate schema 2 before resolving references."""
    # V2's parser retains parsed data even when its schema validation fails.
    decoded = legacy.parse_response(raw, alias_map)
    parsed = decoded['parsed_output']
    try:
        if parsed is None:
            return decoded
        validate(parsed, list(alias_map))
        def resolve(value):
            if isinstance(value, list):
                return [resolve(v) for v in value]
            if isinstance(value, dict):
                return {k: alias_map[v] if k in ('image_id', 'from_image_id', 'to_image_id') else
                        [alias_map[i] for i in v] if k == 'image_ids' else resolve(v) for k, v in value.items()}
            return value
        return dict(valid=True, errors=[], parsed_output=parsed, output=resolve(parsed))
    except (ValueError, TypeError, KeyError) as exc:
        return dict(valid=False, errors=[str(exc)], parsed_output=parsed, output=None)
