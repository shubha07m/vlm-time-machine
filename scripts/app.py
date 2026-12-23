"""Read-only local visual explorer for collected photographs and saved VLM results."""
import argparse
import hashlib
import base64
import html
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_data import capture_interval, load_observations, resolve_image, result_registry, physical_location
from scripts.vlm_harness_v3 import result_harness
from scripts import temporal_profile as temporal

READ_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError)
CONDITIONS = [('Context + timing', 'on:on'), ('Context only', 'on:off'), ('Images only', 'off:off')]


def date_label(row):
    """Show recorded capture precision without inventing a date or duration."""
    capture = row.get('capture') or {}
    return capture.get('value') or 'Date unknown'


def chronological(rows):
    """Order by known capture interval; leave uncertain ties stable and unknowns last."""
    def key(row):
        try:
            return (0, capture_interval(row['capture'])[0])
        except READ_ERRORS:
            return (1, '')
    return sorted(rows, key=key)


def timeline_order(rows):
    """Sort date intervals for display and label overlapping/unknown capture order."""
    bounds, notes = {}, {}
    for row in rows:
        try:
            bounds[row['id']] = capture_interval(row['capture'])
        except READ_ERRORS:
            notes[row['id']] = 'Capture date unknown; placement at the end is display order, not capture order.'
    ordered = sorted(rows, key=lambda r: (0, bounds[r['id']][0], r['id']) if r['id'] in bounds else (1, r['id']))
    cluster, end = [], None
    def mark():
        if len(cluster) > 1:
            notes.update({i: 'Dates overlap or share a day; this is display order, not capture order.' for i in cluster})
    for row in ordered:
        if row['id'] not in bounds:
            continue
        low, high = bounds[row['id']]
        if end is None or low > end:
            mark(); cluster = []; end = high
        cluster.append(row['id']); end = max(end, high)
    mark()
    return ordered, notes


def coverage_for(rows, results, invalid_pairs, condition):
    """Count exact directed adjacent endpoints; validity is not factual correctness."""
    ids = [r['id'] for r in rows]
    keys = ['|'.join((a, b, condition.replace(':', '|'))) for a, b in zip(ids, ids[1:])]
    valid = sum(k in results for k in keys)
    invalid = sum(k not in results and k in invalid_pairs for k in keys)
    total = len(keys)
    return dict(valid=valid, total=total, invalid=invalid, missing=total-valid-invalid,
                fraction=valid/total if total else 0,
                comparable=sum(results.get(k, {}).get('status') == 'good' for k in keys),
                status='complete' if total and valid == total else 'partial' if valid else 'pending')


def rank_locations(locations, condition='on:on'):
    """Prefer explicitly reviewed demos, then coverage/comparability; never infer approval."""
    def key(place):
        coverage = place['coverage'][condition]
        quality = {'recommended': 2, 'unreviewed': 1, 'limited': 0}.get(place.get('demo_quality'), 1) if condition == 'on:on' else 1
        if not coverage['valid']:
            quality = -1
        return (-quality, -coverage['fraction'], -coverage['valid'], -coverage['comparable'],
                -int(place.get('meaningful_timing', False)), place['name'].casefold(), place['id'])
    return sorted(locations, key=key)


def location_label(place, condition):
    """Show structural coverage for the currently selected saved inference condition."""
    c = place['coverage'][condition]
    return f"{place['name']} · {len(place['rows'])} photos · {c['valid']}/{c['total']} analyzed · {c['status']}"


def add_journeys(root, manifest, sequences, locations, results, invalid_pairs):
    """Build read-only physical journeys from all active records, preserving source groups."""
    places = {p['id']: p for p in manifest['locations']}
    groups = {p['id']: dict(p, rows=[]) for p in locations.values()}
    for row in manifest['images']:
        physical = manifest.get('physical_locations', {}).get(row['id']) or physical_location(row)
        name = places.get(row['location_id'], {}).get('name') or row.get('location_name') or physical
        group = groups.setdefault(physical, dict(id=physical, name=name, sequence_ids=[], rows=[]))
        group['rows'].append(row)
    journeys = []
    try:
        report = json.loads((root/'inference/demo_report.json').read_bytes())
        reviews = report['locations'] if report.get('report_type') == 'demo_preparation' else []
    except READ_ERRORS:
        reviews = []
    for place in groups.values():
        if not place['rows']:
            continue
        identities, duplicates, unique = {}, {}, []
        for row in place['rows']:
            identity = None
            try:
                resolve_image(root, row['id'], observation=row, manifest=manifest)
                identity = tuple(row[k] for k in ('sha256', 'bytes', 'width', 'height'))
            except READ_ERRORS:
                pass  # Unverified bytes never justify hiding a record as a duplicate.
            if identity is not None and identity in identities:
                duplicates.setdefault(identities[identity], []).append(row['id'])
            else:
                unique.append(row)
                if identity is not None:
                    identities[identity] = row['id']
        ordered, notes = timeline_order(unique)
        for row in ordered:
            copies = [r for r in place['rows'] if r['id'] in duplicates.get(row['id'], [])]
            if any(r.get('capture') != row.get('capture') for r in copies):
                notes[row['id']] = 'Identical image bytes have conflicting capture records; displayed date is not resolved.'
        place.update(rows=ordered, chronology_notes=notes, demo_quality='unreviewed', demo_limitations='',
                     coverage={option: coverage_for(ordered, results, invalid_pairs, option) for _, option in CONDITIONS})
        timing = profile_for(ordered, 'full_sequence')
        place['meaningful_timing'] = bool(timing and any((g['days'] or 0) > 0 for g in timing['adjacent_intervals']))
        ids = [r['id'] for r in ordered]
        for review in reviews:
            if review.get('physical_location_id') != place['id'] or review.get('image_ids') != ids:
                continue
            try:
                reviewed = review['reviewed_results']
                current_files = {results[k]['result'] for a, b in zip(ids, ids[1:])
                                 if (k := '|'.join((a, b, 'on', 'on'))) in results}
                if not reviewed or not all(Path(r['path']).name == r['path'] and
                    hashlib.sha256((root/'inference'/r['path']).read_bytes()).hexdigest() == r['sha256'] for r in reviewed):
                    continue
                if not current_files <= {r['path'] for r in reviewed} or (not current_files and review['recommendation'] == 'recommended'):
                    continue
                if review['recommendation'] in ('recommended', 'limited'):
                    place.update(demo_quality=review['recommendation'], demo_limitations=review.get('limitations', ''))
            except READ_ERRORS:
                continue
        journey = dict(id='place:'+place['id'], location_id=place['id'], name=place['name'],
            rows=ordered, chronology_notes=notes, duplicates=duplicates,
            sequence=dict(id='place:'+place['id'], image_ids=ids, review_status='pending', alignment='unknown',
                          notes='Read-only physical-location journey; internal sequence memberships are preserved.'))
        place['journey_id'] = journey['id']; journeys.append(journey)
    return journeys, rank_locations([p for p in groups.values() if p['rows']])


def coverage_report(catalog):
    """Return a portable read-only coverage snapshot for every physical journey/mode."""
    report = []
    for place in catalog['locations']:
        ids = [r['id'] for r in place['rows']]
        available = {r['mode']+':'+r['profile'] for k, r in catalog['results'].items() if set(k.split('|')[:2]) <= set(ids)}
        report.append(dict(physical_location_id=place['id'], name=place['name'], photographs=len(ids),
            image_ids=ids, coverage=place['coverage'], available_conditions=sorted(available),
            adjacent_analyzed_conditions=[k for k, v in place['coverage'].items() if v['valid']],
            chronology_ambiguities=len(place['chronology_notes']),
            temporal_profile=profile_for(place['rows'], 'full_sequence')))
    return report


def profile_for(rows, scope):
    """Compute display metadata from the catalog snapshot; malformed dates stay unavailable."""
    try:
        return temporal.build_profile(temporal.capture_inputs([dict(metadata=r) for r in rows]), scope)
    except READ_ERRORS:
        return None


def profile_summary(profile):
    """Describe nominal capture span without interpreting the transformation."""
    if profile is None:
        return 'Capture timing unavailable'
    days = profile['duration_days']
    bounds = profile.get('duration_bounds_days')
    span = (f'{days:,} calendar days' if days is not None else
            f'{bounds[0]:,}–{bounds[1]:,} calendar days (partial dates)' if bounds else 'duration unavailable')
    return f"{profile['observation_count']} photographs · {span}"


def select_sequence(catalog, physical, requested):
    """Resolve stale dependent-dropdown values against this catalog and physical place."""
    ids = [s['id'] for s in catalog['sequences'] if s['location_id'] == physical]
    journey = next((s['id'] for s in catalog.get('journeys', []) if s['location_id'] == physical), None)
    if journey:
        return requested if requested in ids else journey
    return requested if requested in ids else ids[0] if ids else None


def read_catalog(data_root, previous=None):
    """Read an atomic registry snapshot; retain the last usable view on refresh failure."""
    root = Path(data_root).expanduser().resolve()
    try:
        manifest = json.loads((root / 'collected/manifest.json').read_text())
        if manifest.get('schema_version') != 2:
            raise ValueError('Unsupported collection manifest')
        images = {r['id']: r for r in manifest['images']}
        places = {r['id']: r for r in manifest['locations']}
        sequences, locations = [], {}
        for seq in manifest['sequences']:
            # Keep the exact sequence order used by inference, including uncertain dates.
            rows = [images.get(i, dict(id=i, capture=None)) for i in seq['image_ids']]
            if not rows:
                continue
            place = places.get(seq['location_id'], {})
            name = place.get('name') or rows[0].get('location_name') or 'Unnamed place'
            geography = rows[0].get('geography', {})
            city = geography.get('city')
            if city and city != 'unknown' and city.casefold() not in name.casefold():
                name += ', ' + city
            label = f"{name} · {date_label(rows[0])} → {date_label(rows[-1])} · {len(rows)} photos · {seq['id']}"
            known = {manifest.get('physical_locations', {}).get(r['id']) or
                     (physical_location(r) if r.get('source') and r.get('location_id') else None) for r in rows}
            physical = next(iter(known)) if len(known) == 1 and None not in known else 'unresolved-sequence:' + seq['id']
            group_name = name.split('Glacier', 1)[0] + 'Glacier' if physical.startswith('nps-glacier-') else name
            locations.setdefault(physical, dict(id=physical, name=group_name, sequence_ids=[]))['sequence_ids'].append(seq['id'])
            sequences.append(dict(id=seq['id'], location_id=physical, name=name, label=label, rows=rows, sequence=seq))
        sequences.sort(key=lambda s: (s['name'].casefold(), s['label']))
    except READ_ERRORS:
        return dict(previous or dict(sequences=[], locations=[], results={}), notice='Collection temporarily unavailable. Your last selection is retained; refresh again shortly.')
    results, invalid_pairs, ignored = {}, {}, 0
    for path in sorted((root / 'inference').glob('*.json')):
        if path.name == 'demo_report.json':
            continue
        saved = {}
        try:
            saved = json.loads(path.read_text())
            if saved.get('status') != 'valid' or saved.get('validation', {}).get('valid') is not True:
                raise ValueError('Invalid saved result')
            if saved.get('metadata_mode') not in ('on', 'off'):
                raise ValueError('Unsupported output contract')
            if saved.get('result_schema_version', 2) not in (2, 3):
                raise ValueError('Unsupported result envelope')
            harness = result_harness(saved, exact=False)
            mapping = saved['alias_map']
            if list(mapping.values()) != saved['image_ids'] or [r['id'] for r in saved['observations']] != saved['image_ids']:
                raise ValueError('Inconsistent image references')
            parsed = harness.parse_response(saved['raw_response'], mapping)
            if not parsed['valid'] or parsed['output'] != saved['output'] or parsed['parsed_output'] != saved['parsed_output']:
                raise ValueError('Inconsistent saved analysis')
            _, _, registry = result_registry(saved, root)
            if saved.get('result_schema_version') == 3:
                temporal.validate_temporal_result(saved, registry)
            output = saved['output']
            for suitability in output['pair_suitability']:
                a, b = suitability['from_image_id'], suitability['to_image_id']
                caption = next(c for c in output['transition_captions'] if (c['from_image_id'], c['to_image_id']) == (a, b))
                pair = {a, b}
                item = dict(status=suitability['status'], reason=suitability['reason'], caption=caption['text'],
                    persistent=[p for p in output['persistent_elements'] if pair <= {e['image_id'] for e in p['evidence']}],
                    changes=[p for p in output['changes'] if (p['from_image_id'], p['to_image_id']) == (a, b)],
                    uncertainties=[p['description'] for p in output['uncertainties'] if pair.intersection(p['image_ids'])],
                    result=path.name, model=saved.get('model', {}).get('id', saved.get('effective_config', {}).get('model_id', 'Saved model')),
                    created_at=saved.get('created_at', ''), mode=saved['metadata_mode'],
                    profile=saved.get('temporal_profile_mode', 'off'), window_image_ids=saved['image_ids'],
                    interpretation=output.get('temporal_interpretation'), harness=harness.VERSION)
                key = '|'.join((a, b, item['mode'], item['profile']))
                if key not in results or (item['created_at'], item['result']) > (results[key]['created_at'], results[key]['result']):
                    results[key] = item
        except READ_ERRORS + (StopIteration,):
            ignored += 1
            if not isinstance(saved, dict):
                saved = {}
            ids = saved.get('image_ids', [])
            mode, setting = saved.get('metadata_mode'), saved.get('temporal_profile_mode', 'off')
            condition = f'{mode}:{setting}'
            if isinstance(ids, list) and all(isinstance(i, str) and i in images for i in ids) and condition in dict((v, k) for k, v in CONDITIONS):
                for a, b in zip(ids, ids[1:]):
                    invalid_pairs.setdefault('|'.join((a, b, condition.replace(':', '|'))), []).append(path.name)
    notice = f"{len(sequences)} sequences · {len(images)} photographs · Local, precomputed analysis"
    if ignored:
        notice += f' · {ignored} unavailable or invalid analysis file(s) hidden'
    journeys, locations = add_journeys(root, manifest, sequences, locations, results, invalid_pairs)
    return dict(sequences=sequences, journeys=journeys, locations=locations, manifest=manifest,
                results=results, invalid_pairs=invalid_pairs, notice=notice)


def image_uri(image):
    """Encode a bounded display copy in memory; never write thumbnails into the dataset."""
    copy = image.convert('RGB')
    copy.thumbnail((1440, 1000), Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    copy.save(stream, format='JPEG', quality=90)
    return 'data:image/jpeg;base64,' + base64.b64encode(stream.getvalue()).decode('ascii')


def make_payload(data_root, catalog, sequence_id, mode='on', seconds=3.5, fade=1.0, profile=None):
    """Join exact canonical transition endpoints to a sequence, without fabricating analysis."""
    sequence = next((s for s in catalog['sequences'] + catalog.get('journeys', []) if s['id'] == sequence_id), None)
    if not sequence:
        return dict(error='No photographs available yet. Refresh after collection saves a sequence.')
    root = Path(data_root).expanduser().resolve()
    loaded = {}
    try:
        if sequence_id.startswith('place:'):
            raise ValueError('Derived journey uses canonical registry references')
        bundle = load_observations(root / 'collected/manifest.json', sequence_id=sequence_id)
        loaded = {r['metadata']['id']: r['image'] for r in bundle['observations']}
    except READ_ERRORS:
        pass  # A single temporarily unavailable image must not hide its neighbours.
    frames = []
    for row in sequence['rows']:
        image = loaded.get(row['id'])
        try:
            if image is None:
                _, path = resolve_image(root, row['id'], observation=row, manifest=catalog.get('manifest'))
                with Image.open(path) as original:
                    image = original.convert('RGB')
            uri = image_uri(image)
        except READ_ERRORS:
            uri = None
        finally:
            if image is not None:
                image.close()
        frames.append(dict(id=row['id'], date=date_label(row), precision=(row.get('capture') or {}).get('precision', 'unknown'),
            chronology_note=sequence.get('chronology_notes', {}).get(row['id'], ''),
            date_uncertainty=(row.get('capture') or {}).get('uncertainty', ''), image=uri,
            creator=row.get('creator', ''), credit=row.get('credit', ''), source=row.get('source', ''),
            source_url=row.get('source_page', ''), license=row.get('license', ''), license_url=row.get('license_url', '')))
    for image in loaded.values():
        image.close()
    pairs, comparisons = {}, {}
    available_modes, conditions = set(), set()
    frame_ids = [f['id'] for f in frames]
    for i, a in enumerate(frames):
        for j, b in enumerate(frames[i + 1:], i + 1):
            comparisons[f'{i}:{j}'] = profile_for([sequence['rows'][i], sequence['rows'][j]], 'selected_window')
            for option in ('on', 'off'):
                for setting in ('off', 'on'):
                    result = catalog['results'].get('|'.join((a['id'], b['id'], option, setting)))
                    if result:
                        available_modes.add(option); conditions.add(option + ':' + setting)
                        if option == mode and (profile is None or profile == setting):
                            result = dict(result)
                            result['collection_rejected'] = any(
                                (s['sequence'].get('review_status') == 'rejected' or s['sequence'].get('alignment') == 'unsuitable')
                                and (a['id'], b['id']) in list(zip(s['sequence']['image_ids'], s['sequence']['image_ids'][1:]))
                                for s in catalog['sequences'])
                            window = result['window_image_ids']
                            contiguous = any(frame_ids[k:k+len(window)] == window for k in range(len(frame_ids)))
                            if not contiguous:
                                result['interpretation'] = None
                            else:
                                dates = [frames[frame_ids.index(image_id)]['date'] for image_id in window]
                                result['interpretation_scope'] = f"{len(window)} photographs · {dates[0]} → {dates[-1]}"
                            pairs[f'{i}:{j}'] = result
    seq = sequence['sequence']
    condition = mode + ':' + (profile or 'off')
    place = next((p for p in catalog['locations'] if p['id'] == sequence['location_id']), {})
    return dict(name=sequence['name'], sequence_id=sequence_id, frames=frames, pairs=pairs, mode=mode,
        available_modes=sorted(available_modes), available_conditions=sorted(conditions),
        profile_mode=profile, sequence_profile=profile_for(sequence['rows'], 'full_sequence'),
        sequence_summary=profile_summary(profile_for(sequence['rows'], 'full_sequence')),
        comparison_profiles=comparisons, seconds=seconds, fade=fade,
        coverage=coverage_for(sequence['rows'], catalog['results'], catalog.get('invalid_pairs', {}), condition),
        invalid_pairs={f'{i}:{i+1}': catalog.get('invalid_pairs', {}).get('|'.join((a['id'], b['id'], condition.replace(':', '|'))), [])
                       for i, (a, b) in enumerate(zip(frames, frames[1:]))},
        demo_quality=place.get('demo_quality', 'unreviewed'), demo_limitations=place.get('demo_limitations', ''),
        review=seq.get('review_status', 'unknown'), alignment=seq.get('alignment', 'unknown'), notes=seq.get('notes', ''),
        notice=catalog['notice'])


def viewer_html(payload):
    """Isolate the local player; all untrusted text is JSON data rendered with textContent."""
    template = Path(__file__).with_name('ui_viewer.html').read_text()
    data = json.dumps(payload, ensure_ascii=True).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    document = template.replace('/*PAYLOAD*/null', data)
    return '<iframe title="Time Machine viewer" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" ' \
           'style="width:100%;height:1150px;border:0;background:#f6f4ee;border-radius:20px" srcdoc="' + html.escape(document, quote=True) + '"></iframe>'


def build_app(data_root, seconds=3.5, fade=1.0):
    """Create a private Gradio shell; playback and comparison stay entirely in the browser."""
    os.environ.setdefault('GRADIO_ANALYTICS_ENABLED', 'False')
    import gradio as gr
    initial = read_catalog(data_root)
    def sequence_choices(catalog, physical):
        journey = next((s for s in catalog.get('journeys', []) if s['location_id'] == physical), None)
        choices, seen = ([('All photographs at this place', journey['id'])] if journey else []), {}
        for s in catalog['sequences']:
            if s['location_id'] != physical:
                continue
            label = f"{date_label(s['rows'][0])} → {date_label(s['rows'][-1])} · {len(s['rows'])} photographs"
            seen[label] = seen.get(label, 0) + 1
            choices.append((label + (f' · alternative {seen[label]}' if seen[label] > 1 else ''), s['id']))
        return choices
    def preferred_condition(catalog, selected):
        seq = next((s for s in catalog['sequences'] + catalog.get('journeys', []) if s['id'] == selected), None)
        rows = seq['rows'] if seq else []
        return max((key for _, key in CONDITIONS), key=lambda k: coverage_for(rows, catalog['results'], {}, k)['valid'])
    def location_choices(catalog, option):
        return [(location_label(p, option), p['id']) for p in rank_locations(catalog['locations'], option)]
    first = initial['locations'][0] if initial['locations'] else None
    physical = first['id'] if first else None
    selected = first['journey_id'] if first else None
    condition = preferred_condition(initial, selected)
    css = '''.gradio-container {max-width:1440px!important;background:#f6f4ee!important; padding:clamp(12px,2vw,28px)!important}
    .gradio-container .main {padding:0!important} #viewer .html-container {padding:0!important}
    body {background:#f6f4ee} footer {display:none!important} #masthead {border-bottom:1px solid #d7dbd2;padding:0 0 22px;margin-bottom:10px}
    #masthead p {color:#60726a;font-size:12px;letter-spacing:3px;text-transform:uppercase}
    #masthead h1 {font-family:Georgia,serif;font-size:clamp(29px,3vw,38px);letter-spacing:-1px;font-weight:normal;color:#173c32;margin:8px 0}
    #masthead span {color:#5f6d65;font-size:15px} #viewer {padding:0!important;border:0!important}
    '''
    resize = '''window.addEventListener('message', event => {
      const frame = element.querySelector('iframe');
      if (frame && event.source === frame.contentWindow && event.data?.type === 'vlm-height'
          && Number.isFinite(event.data.height)) frame.style.height = Math.max(300, Math.min(20000, event.data.height + 24)) + 'px';
    });
    const measure = () => element.querySelector('iframe')?.contentWindow?.postMessage({type:'vlm-measure'}, '*');
    watch('value', measure); measure();'''
    with gr.Blocks(title='Down the Live Memory Lane', analytics_enabled=False) as demo:
        gr.HTML('<div id="masthead"><p>VLM Time Machine / Private collection</p><h1>Down the Live Memory Lane</h1><span>Real photographs. Familiar places. A different moment in time.</span></div>')
        state = gr.State(initial)
        with gr.Row():
            location = gr.Dropdown(location_choices(initial, condition), value=physical,
                                   label='Find a place · saved analysis coverage', filterable=True, scale=6, elem_id='location-select')
            refresh = gr.Button('↻ Refresh collection', scale=1, elem_id='refresh-collection')
        with gr.Accordion('Advanced · photograph groups and saved analysis', open=False):
            sequence = gr.Dropdown(sequence_choices(initial, physical), value=selected, label='Internal photograph group',
                                   filterable=True, elem_id='sequence-select')
            analysis_choice = gr.Radio(CONDITIONS, value=condition, label='Use a saved explanation', elem_id='analysis-choice')
            gr.Markdown('Context includes recorded dates and location. Timing adds a computed temporal summary. '
                        'These options select existing results; no model runs here.')
        notice = gr.Markdown(initial['notice'])
        def show(catalog, chosen, option, physical=None):
            if physical is not None:
                chosen = select_sequence(catalog, physical, chosen)
            if option not in [value for _, value in CONDITIONS]:
                option = preferred_condition(catalog, chosen)
            mode, profile = option.split(':')
            return viewer_html(make_payload(data_root, catalog, chosen, mode, seconds, fade, profile))
        viewer = gr.HTML(show(initial, selected, condition), elem_id='viewer', js_on_load=resize)
        def choose_place(catalog, physical, previous):
            choices = sequence_choices(catalog, physical)
            chosen = select_sequence(catalog, physical, previous)
            option = preferred_condition(catalog, chosen)
            return (gr.Dropdown(choices=choices, value=chosen), gr.Radio(value=option), show(catalog, chosen, option),
                    gr.Dropdown(choices=location_choices(catalog, option), value=physical))
        def choose_sequence(catalog, physical, chosen):
            chosen = select_sequence(catalog, physical, chosen)
            option = preferred_condition(catalog, chosen)
            return gr.Radio(value=option), show(catalog, chosen, option), gr.Dropdown(choices=location_choices(catalog, option), value=physical)
        def choose_condition(catalog, chosen, option, physical):
            if option not in dict((v, k) for k, v in CONDITIONS):
                option = 'on:on'
            return show(catalog, chosen, option, physical), gr.Dropdown(choices=location_choices(catalog, option), value=physical)
        def reload(catalog, physical, chosen, option):
            updated = read_catalog(data_root, catalog)
            place_ids = [p['id'] for p in updated['locations']]
            if physical not in place_ids:
                physical = place_ids[0] if place_ids else None
            choices = sequence_choices(updated, physical)
            ids = [value for _, value in choices]
            if chosen not in ids:
                chosen = ids[0] if ids else None
                option = preferred_condition(updated, chosen)
            return (updated, gr.Dropdown(choices=location_choices(updated, option), value=physical),
                    gr.Dropdown(choices=choices, value=chosen), gr.Radio(value=option), updated['notice'], show(updated, chosen, option))
        # Queued values may belong to the previous dropdown choices. Validate against
        # our catalog/place instead of Gradio's already-replaced component choices.
        event = dict(concurrency_id='viewer', concurrency_limit=1, trigger_mode='always_last', preprocess=False)
        location.input(choose_place, [state, location, sequence], [sequence, analysis_choice, viewer, location], **event)
        sequence.input(choose_sequence, [state, location, sequence], [analysis_choice, viewer, location], **event)
        analysis_choice.input(choose_condition, [state, sequence, analysis_choice, location], [viewer, location], **event)
        refresh.click(reload, [state, location, sequence, analysis_choice],
                      [state, location, sequence, analysis_choice, notice, viewer], concurrency_id='viewer', concurrency_limit=1, preprocess=False)
    return demo, css, gr.themes.Base(primary_hue='teal', neutral_hue='stone', font=['system-ui'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('VLM_DATA_DIR', 'data'))
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--seconds', type=float, default=3.5, help='Hold each photograph before advancing')
    parser.add_argument('--crossfade', type=float, default=1.0, help='Crossfade seconds for good pairs only')
    parser.add_argument('--coverage', action='store_true', help='Print exact adjacent-transition coverage without launching the UI')
    args = parser.parse_args(argv)
    if args.coverage:
        print(json.dumps(coverage_report(read_catalog(args.data_root)), indent=2))
        return
    if not 1 <= args.seconds <= 15 or not 0.2 <= args.crossfade <= 3:
        parser.error('seconds must be 1–15 and crossfade 0.2–3')
    # All runtime caches live outside the read-only dataset and repository.
    with tempfile.TemporaryDirectory(prefix='vlm-ui-') as cache:
        os.environ['GRADIO_TEMP_DIR'] = cache
        demo, css, theme = build_app(args.data_root, args.seconds, args.crossfade)
        demo.launch(server_name='127.0.0.1', server_port=args.port, share=False, css=css, theme=theme,
                    allowed_paths=[], blocked_paths=[str(Path(args.data_root).resolve())], inbrowser=False)


if __name__ == '__main__':
    main()
