"""Read-only local visual explorer for collected photographs and saved VLM results."""
import argparse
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
from scripts.collect_data import capture_interval, load_observations, resolve_image, result_registry
from scripts import vlm_harness as harness

READ_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError)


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


def read_catalog(data_root, previous=None):
    """Read an atomic registry snapshot; retain the last usable view on refresh failure."""
    root = Path(data_root).expanduser().resolve()
    try:
        manifest = json.loads((root / 'collected/manifest.json').read_text())
        if manifest.get('schema_version') != 2:
            raise ValueError('Unsupported collection manifest')
        images = {r['id']: r for r in manifest['images']}
        places = {r['id']: r for r in manifest['locations']}
        sequences = []
        for seq in manifest['sequences']:
            rows = chronological([images[i] for i in seq['image_ids'] if i in images])
            if not rows:
                continue
            place = places.get(seq['location_id'], {})
            name = place.get('name') or rows[0].get('location_name') or 'Unnamed place'
            geography = rows[0].get('geography', {})
            city = geography.get('city')
            if city and city != 'unknown' and city.casefold() not in name.casefold():
                name += ', ' + city
            label = f"{name} · {date_label(rows[0])} → {date_label(rows[-1])} · {len(rows)} photos · {seq['id']}"
            sequences.append(dict(id=seq['id'], name=name, label=label, rows=rows, sequence=seq))
        sequences.sort(key=lambda s: (s['name'].casefold(), s['label']))
    except READ_ERRORS:
        return dict(previous or dict(sequences=[], results={}), notice='Collection temporarily unavailable. Your last selection is retained; refresh again shortly.')
    results, ignored = {}, 0
    for path in sorted((root / 'inference').glob('*.json')):
        try:
            saved = json.loads(path.read_text())
            if saved.get('status') != 'valid' or saved.get('validation', {}).get('valid') is not True:
                raise ValueError('Invalid saved result')
            if saved.get('generated_output_schema_version') != 1 or saved.get('metadata_mode') not in ('on', 'off'):
                raise ValueError('Unsupported output contract')
            mapping = saved['alias_map']
            if list(mapping.values()) != saved['image_ids'] or [r['id'] for r in saved['observations']] != saved['image_ids']:
                raise ValueError('Inconsistent image references')
            parsed = harness.parse_response(saved['raw_response'], mapping)
            if not parsed['valid'] or parsed['output'] != saved['output'] or parsed['parsed_output'] != saved['parsed_output']:
                raise ValueError('Inconsistent saved analysis')
            result_registry(saved, root)  # Includes historical paths and actual image integrity.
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
                    created_at=saved.get('created_at', ''), mode=saved['metadata_mode'])
                key = '|'.join((a, b, saved['metadata_mode']))
                if key not in results or (item['created_at'], item['result']) > (results[key]['created_at'], results[key]['result']):
                    results[key] = item
        except READ_ERRORS + (StopIteration,):
            ignored += 1
    notice = f"{len(sequences)} sequences · {len(images)} photographs · Local, precomputed analysis"
    if ignored:
        notice += f' · {ignored} unavailable or invalid analysis file(s) hidden'
    return dict(sequences=sequences, results=results, notice=notice)


def image_uri(image):
    """Encode a bounded display copy in memory; never write thumbnails into the dataset."""
    copy = image.convert('RGB')
    copy.thumbnail((1440, 1000), Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    copy.save(stream, format='JPEG', quality=90)
    return 'data:image/jpeg;base64,' + base64.b64encode(stream.getvalue()).decode('ascii')


def make_payload(data_root, catalog, sequence_id, mode='on', seconds=3.5, fade=1.0):
    """Join exact canonical transition endpoints to a sequence, without fabricating analysis."""
    sequence = next((s for s in catalog['sequences'] if s['id'] == sequence_id), None)
    if not sequence:
        return dict(error='No photographs available yet. Refresh after collection saves a sequence.')
    root = Path(data_root).expanduser().resolve()
    loaded = {}
    try:
        bundle = load_observations(root / 'collected/manifest.json', sequence_id=sequence_id)
        loaded = {r['metadata']['id']: r['image'] for r in bundle['observations']}
    except READ_ERRORS:
        pass  # A single temporarily unavailable image must not hide its neighbours.
    frames = []
    for row in sequence['rows']:
        image = loaded.get(row['id'])
        try:
            if image is None:
                _, path = resolve_image(root, row['id'], observation=row)
                with Image.open(path) as original:
                    image = original.convert('RGB')
            uri = image_uri(image)
        except READ_ERRORS:
            uri = None
        finally:
            if image is not None:
                image.close()
        frames.append(dict(id=row['id'], date=date_label(row), precision=(row.get('capture') or {}).get('precision', 'unknown'),
            date_uncertainty=(row.get('capture') or {}).get('uncertainty', ''), image=uri,
            creator=row.get('creator', ''), credit=row.get('credit', ''), source=row.get('source', ''),
            source_url=row.get('source_page', ''), license=row.get('license', ''), license_url=row.get('license_url', '')))
    for image in loaded.values():
        image.close()
    pairs = {}
    available_modes = set()
    for i, a in enumerate(frames):
        for j, b in enumerate(frames[i + 1:], i + 1):
            for option in ('on', 'off'):
                result = catalog['results'].get('|'.join((a['id'], b['id'], option)))
                if result:
                    available_modes.add(option)
                    if option == mode:
                        pairs[f'{i}:{j}'] = result
    seq = sequence['sequence']
    return dict(name=sequence['name'], sequence_id=sequence_id, frames=frames, pairs=pairs, mode=mode,
        available_modes=sorted(available_modes), seconds=seconds, fade=fade,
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
    choices = [(s['label'], s['id']) for s in initial['sequences']]
    first = next((s['id'] for s in initial['sequences'] if s['id'] == 'phenocam-harvard-2024'), choices[0][1] if choices else None)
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
            location = gr.Dropdown(choices, value=first, label='Find a place or sequence', filterable=True, scale=5)
            metadata = gr.Radio([('Context ON', 'on'), ('Context OFF', 'off')], value='on', label='Saved analysis', scale=2)
            refresh = gr.Button('↻ Refresh collection', scale=1)
        notice = gr.Markdown(initial['notice'])
        viewer = gr.HTML(viewer_html(make_payload(data_root, initial, first, seconds=seconds, fade=fade)), elem_id='viewer', js_on_load=resize)
        def show(catalog, selected, mode):
            return viewer_html(make_payload(data_root, catalog, selected, mode, seconds, fade))
        def reload(catalog, selected, mode):
            updated = read_catalog(data_root, catalog)
            ids = [s['id'] for s in updated['sequences']]
            selected = selected if selected in ids else (ids[0] if ids else None)
            return updated, gr.Dropdown(choices=[(s['label'], s['id']) for s in updated['sequences']], value=selected), updated['notice'], show(updated, selected, mode)
        location.input(show, [state, location, metadata], viewer, concurrency_id='viewer', concurrency_limit=1, trigger_mode='always_last')
        metadata.input(show, [state, location, metadata], viewer, concurrency_id='viewer', concurrency_limit=1, trigger_mode='always_last')
        refresh.click(reload, [state, location, metadata], [state, location, notice, viewer], concurrency_id='viewer', concurrency_limit=1)
    return demo, css, gr.themes.Base(primary_hue='teal', neutral_hue='stone', font=['system-ui'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('VLM_DATA_DIR', 'data'))
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--seconds', type=float, default=3.5, help='Hold each photograph before advancing')
    parser.add_argument('--crossfade', type=float, default=1.0, help='Crossfade seconds for good pairs only')
    args = parser.parse_args(argv)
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
