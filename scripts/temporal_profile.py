"""Deterministic profiles of recorded calendar dates, never transformation labels."""
import copy
import hashlib
import inspect
import json
from pathlib import Path
from statistics import median

from scripts.collect_data import capture_interval

VERSION = 'calendar-v1'
SCHEMA_VERSION = 1


def identity():
    """Cover this implementation and the reused source date interpretation."""
    body = Path(__file__).read_bytes() + inspect.getsource(capture_interval).encode()
    return dict(version=VERSION, sha256=hashlib.sha256(body).hexdigest())


def capture_inputs(observations):
    """Snapshot only canonical identity and original capture metadata for replay."""
    return [dict(image_id=o['metadata']['id'], capture=copy.deepcopy(o['metadata'].get('capture')))
            for o in observations]


def inputs_digest(inputs):
    """Hash the exact structured capture projection independent of JSON whitespace."""
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode()).hexdigest()


def build_profile(inputs, scope):
    """Describe a sequence/window without sorting, repairing dates or guessing precision."""
    if scope not in ('full_sequence', 'selected_window'):
        raise ValueError('Invalid temporal profile scope')
    ids = [r['image_id'] for r in inputs]
    if any(not isinstance(i, str) or not i for i in ids) or len(ids) != len(set(ids)):
        raise ValueError('Profile requires unique ordered image IDs')
    bounds, day_dates, partial, issues = [], [], 0, []
    for row in inputs:
        capture = row.get('capture') or {}
        value, precision = capture.get('value'), capture.get('precision')
        known = isinstance(value, str) and value.strip() not in ('', 'unknown') and precision in ('day', 'month', 'year')
        interval = capture_interval(capture) if known else None
        bounds.append(interval)
        day_dates.append(interval[0] if interval and precision == 'day' else None)
        partial += bool(interval and precision != 'day')
        if not interval:
            issues.append(dict(image_ids=[row['image_id']], reason='Capture date or precision unavailable.'))
        elif precision != 'day':
            issues.append(dict(image_ids=[row['image_id']], reason=f'Recorded {precision} precision; bounds do not quantify source uncertainty.'))
        qualifier = capture.get('uncertainty')
        if qualifier and qualifier != 'unknown':
            issues.append(dict(image_ids=[row['image_id']], reason=qualifier))
    intervals, gaps = [], []
    repeated, contradictory, overlapping = 0, False, False
    for i in range(max(0, len(ids) - 1)):
        a, b = bounds[i:i+2]
        days = (day_dates[i+1] - day_dates[i]).days if day_dates[i] and day_dates[i+1] else None
        item = dict(from_image_id=ids[i], to_image_id=ids[i+1], days=days)
        if a and b:
            limits = [(b[0] - a[1]).days, (b[1] - a[0]).days]
            if days is None:
                item['bounds_days'] = limits
            contradictory |= limits[1] < 0
            overlapping |= limits[0] <= 0
        if days == 0:
            repeated += 1
            issues.append(dict(image_ids=ids[i:i+2], reason='Same recorded day; exposure order within that day is unknown.'))
        if a and b and (b[1] - a[0]).days < 0:
            issues.append(dict(image_ids=ids[i:i+2], reason='Recorded dates contradict the supplied order.'))
        intervals.append(item)
        gaps.append(days)
    complete = bool(inputs) and all(bounds)
    exact = complete and all(d is not None for d in day_dates)
    positive = bool(gaps) and all(g is not None and g > 0 for g in gaps)
    middle = median(gaps) if positive else None
    uncertain = not complete or partial or repeated or contradictory
    regularity = ('uncertain' if uncertain else 'insufficient' if len(gaps) < 3 else
                  'regular' if 10 * (max(gaps) - min(gaps)) <= middle else 'irregular')
    result = dict(schema_version=SCHEMA_VERSION, scope=scope, image_ids=ids,
        observation_count=len(ids), known_date_count=sum(b is not None for b in bounds),
        missing_date_count=sum(b is None for b in bounds), partial_date_count=partial,
        duration_days=(max(day_dates) - min(day_dates)).days if exact else None,
        adjacent_intervals=intervals, median_gap_days=middle, sampling_regularity=regularity,
        repeated_day_pairs=repeated, order_status='contradictory' if contradictory else
            'uncertain' if not complete or overlapping or len(ids) < 2 else 'strict', date_issues=issues)
    if complete and partial:
        lows, highs = [b[0] for b in bounds], [b[1] for b in bounds]
        result['duration_bounds_days'] = [max(0, (max(lows)-min(highs)).days),
                                          (max(highs)-min(lows)).days if len(ids) > 1 else 0]
    return result


def profile_mode(config):
    """Resolve auto without allowing date-derived context into metadata OFF or v2."""
    requested = config.get('temporal_profile', 'auto')
    supported = config.get('harness', 'temporal-v2') == 'temporal-v3' and config['metadata'] == 'on'
    if requested not in ('auto', 'on', 'off') or requested == 'on' and not supported:
        raise ValueError('Temporal profile ON requires temporal-v3 and metadata ON')
    return ('on' if supported else 'off') if requested == 'auto' else requested


def temporal_metadata(bundle, selected):
    """Preserve both scopes and the original full-sequence capture-input snapshot."""
    inputs = capture_inputs(bundle['observations'])
    return dict(temporal_profiles=dict(full_sequence=build_profile(inputs, 'full_sequence'),
                                      selected_window=build_profile(capture_inputs(selected), 'selected_window')),
                temporal_provenance=dict(schema_version=SCHEMA_VERSION, computation=identity(),
                                         inputs=inputs, inputs_sha256=inputs_digest(inputs)))


def validate_temporal_result(result, manifest=None):
    """Verify saved arithmetic, scope, source projections and effective mode for v3."""
    if result.get('result_schema_version') != 3 or result.get('generated_output_schema_version') != 2:
        raise ValueError('Unsupported temporal result schema')
    mode = result['metadata_mode']
    config = result['effective_config']
    if mode not in ('on', 'off') or config['metadata'] != mode or config['harness'] != 'temporal-v3':
        raise ValueError('Temporal metadata/harness mode mismatch')
    if result['temporal_profile_mode'] != profile_mode(config):
        raise ValueError('Temporal profile mode mismatch')
    provenance = result['temporal_provenance']
    inputs = provenance['inputs']
    if [r['image_id'] for r in inputs] != result['sequence']['image_ids']:
        raise ValueError('Full-sequence capture snapshot membership mismatch')
    index = {r['image_id']: r for r in inputs}
    selected = [dict(metadata=r) for r in result['observations']]
    if [r['metadata']['id'] for r in selected] != result['image_ids']:
        raise ValueError('Temporal selected image order mismatch')
    for row in capture_inputs(selected):
        if index.get(row['image_id']) != row:
            raise ValueError('Selected capture differs from original snapshot')
    if manifest is not None:
        current = {r['id']: r for r in manifest['images']}
        for row in inputs:
            if row['image_id'] not in current or current[row['image_id']].get('capture') != row['capture']:
                raise ValueError('Full-sequence capture provenance differs from registry')
    bundle = dict(observations=[dict(metadata=dict(id=r['image_id'], capture=r['capture'])) for r in inputs])
    expected = temporal_metadata(bundle, selected)
    if provenance != expected['temporal_provenance'] or result['temporal_profiles'] != expected['temporal_profiles']:
        raise ValueError('Temporal profile/provenance mismatch')
