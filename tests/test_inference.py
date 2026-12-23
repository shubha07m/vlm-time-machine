"""Focused offline checks for configuration, task isolation and result handling."""
import io
import copy
import hashlib
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from scripts import infer, vlm_harness as h, vlm_adapter as a
from scripts import collect_data as c


def valid_output():
    return {'schema_version': 1, 'image_ids': ['I01', 'I02'],
            'persistent_elements': [{'description': 'Ridge.', 'evidence': [
                {'image_id': 'I01', 'description': 'Ridge above trees.'},
                {'image_id': 'I02', 'description': 'Same ridge.'}]}],
            'changes': [{'description': 'Foliage.', 'from_image_id': 'I01', 'to_image_id': 'I02',
                         'evidence': [{'image_id': 'I01', 'description': 'Bare branches.'},
                                      {'image_id': 'I02', 'description': 'Green leaves.'}]}],
            'uncertainties': [],
            'pair_suitability': [{'from_image_id': 'I01', 'to_image_id': 'I02',
                                 'status': 'good', 'reason': 'Shared ridge.'}],
            'transition_captions': [{'from_image_id': 'I01', 'to_image_id': 'I02',
                                    'text': 'The canopy becomes green.'}]}


def bundle():
    image = Image.new('RGB', (32, 32), 'green')
    image.info['caption'] = 'SECRET historical change'
    image.filename = '/SECRET/1999.jpg'
    return {'manifest_sha256': hashlib.sha256(b'{}').hexdigest(),
            'sequences': [{'id': 'SECRET-place', 'image_ids': ['SECRET-1999', 'SECRET-2001'],
                           'alignment': 'strong', 'review_status': 'pending', 'notes': 'SECRET assessment'}],
            'location': {'id': 'SECRET-place', 'name': 'SECRET name'},
            'observations': [{'metadata': {'id': 'SECRET-' + year, 'capture': {'value': year},
                                           'path': '../inference_test/SECRET.jpg', 'credit': 'SECRET person'},
                              'image': image} for year in ('1999', '2001')]}


def source_bundle():
    """Known source-specific sentinels; pixels are synthetic, not a dataset dependency."""
    result = bundle()
    result['location'] = {'id': 'harvard', 'name': 'EMS Tower, Harvard Forest, Petersham, Massachusetts',
                          'coordinates': {'lat': 42.5378, 'lon': -72.1715}}
    result['sequences'][0].update(id='phenocam-harvard-2024', alignment='strong',
                                  review_status='pending', notes='Prior tree-loss assessment')
    for index, (row, day) in enumerate(zip(result['observations'], ('2024-03-15', '2024-06-15'))):
        image_id = f'phenocam-harvard_{day.replace("-", "_")}_115905-original_jpeg'
        row['metadata'].update(id=image_id, capture={'value': day, 'precision': 'day',
            'uncertainty': 'Camera clock not calibrated.', 'raw': 'PRIVATE_RAW_CAPTURE',
            'evidence_url': 'https://phenocam.nau.edu/date-evidence'},
            coordinates={'lat': 42.5378, 'lon': -72.1715}, source_id=image_id + '.jpg',
            viewpoint='Prior north-facing alignment', pair_suitability='Previously rejected pair',
            title='Private source caption', creator='PhenoCam Network', license='CC BY 4.0',
            path='../inference_test/' + image_id + '.jpg')
        row['image'].filename = row['metadata']['path']
        row['image'].info.update(row['metadata'])
        row['image'].getexif()[270] = 'Harvard Forest 2024-03-15; 42.5378, -72.1715'
    result['sequences'][0]['image_ids'] = [o['metadata']['id'] for o in result['observations']]
    return result


class ConfigurationTests(unittest.TestCase):
    def test_metadata_default_and_cli(self):
        self.assertEqual(infer.read_config([])[0]['metadata'], 'on')
        self.assertEqual(infer.read_config(['--metadata', 'off'])[0]['metadata'], 'off')
        with tempfile.TemporaryDirectory() as tmp:
            config = json.loads(infer.CONFIG.read_text())
            config['metadata'] = 'off'
            path = Path(tmp) / 'config.json'
            path.write_text(json.dumps(config))
            self.assertEqual(infer.read_config(['--config', str(path)])[0]['metadata'], 'off')
            self.assertEqual(infer.read_config(['--config', str(path), '--metadata', 'on'])[0]['metadata'], 'on')
            config['metadata'] = True
            path.write_text(json.dumps(config))
            with self.assertRaises(ValueError):
                infer.read_config(['--config', str(path)])

    def test_overrides_and_paths(self):
        with patch.dict('os.environ', {'VLM_DATA_DIR': '/tmp/vlm-test-root'}):
            c, _ = infer.read_config(['--device', 'cpu', '--dtype', 'float32', '--sequence', 'other',
                                      '--max-new-tokens', '512', '--local-files-only'])
            self.assertEqual(c['data_root'], '/tmp/vlm-test-root')
            self.assertEqual(c['sequences'], ['other'])
            self.assertEqual(c['max_new_tokens'], 512)
            self.assertTrue(c['local_files_only'])
            self.assertEqual(infer.paths(c)[1], Path('/tmp/vlm-test-root/collected/manifest.json').resolve())
            c, _ = infer.read_config(['--data-root', '/tmp/explicit'])
            self.assertEqual(c['data_root'], '/tmp/explicit')
            c['output_dir'] = '../escape'
            with self.assertRaises(ValueError):
                infer.paths(c)

    def test_invalid_configuration(self):
        for args in (['--image-count', '1'], ['--max-new-tokens', '0'], ['--device', 'bogus'],
                     ['--harness', 'missing'], ['--min-pixels', '999999'], ['--temperature', 'nan']):
            with self.subTest(args=args), self.assertRaises(ValueError):
                infer.read_config(args)

    def test_runtime_selection_and_override(self):
        torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False),
                                backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda: True)))
        self.assertEqual(a.select_runtime(torch, 'auto', 'auto'), ('mps', 'float16'))
        self.assertEqual(a.select_runtime(torch, 'cpu', 'auto'), ('cpu', 'float32'))
        with self.assertRaises(ValueError):
            a.select_runtime(torch, 'cuda', 'auto')


class HarnessTests(unittest.TestCase):
    def test_metadata_isolation_and_order(self):
        c, _ = infer.read_config(['--metadata', 'off'])
        selected, mapping, messages = infer.prepare_request(bundle(), c)
        audit = '\n'.join(b['text'] for m in messages for b in m['content'] if b['type'] == 'text')
        for forbidden in ('SECRET', '1999', '2001', '.jpg', 'inference_test'):
            self.assertNotIn(forbidden, audit)
        self.assertEqual(list(mapping), ['I01', 'I02'])
        images = [b['image'] for m in messages for b in m['content'] if b['type'] == 'image']
        self.assertEqual(images[0].tobytes(), selected[0]['image'].tobytes())
        self.assertEqual(images[0].info, {})
        self.assertFalse(hasattr(images[0], 'filename'))
        with self.assertRaises(ValueError):
            h.build_messages(images, metadata='off', location_name='SECRET')
        c['start_index'] = 1
        with self.assertRaises(ValueError):
            infer.prepare_request(bundle(), c)

    def test_strict_validation_and_resolution(self):
        mapping = {'I01': 'canonical-date-1999', 'I02': 'canonical-date-2001'}
        output = valid_output()
        # Text coincidentally equal to an alias must not be rewritten.
        output['transition_captions'][0]['text'] = 'I01'
        result = h.parse_response(json.dumps(output), mapping)
        self.assertTrue(result['valid'])
        self.assertEqual(result['output']['image_ids'], list(mapping.values()))
        self.assertEqual(result['output']['transition_captions'][0]['text'], 'I01')
        mutations = [lambda x: x.update(extra='bad'), lambda x: x.update(schema_version=True),
            lambda x: x['image_ids'].reverse(), lambda x: x['pair_suitability'].clear(),
            lambda x: x['changes'][0]['evidence'].pop(),
            lambda x: x['persistent_elements'][0]['evidence'].pop(),
            lambda x: x['transition_captions'][0].update(text='x' * 161),
            lambda x: x['changes'][0].update(to_image_id='unknown'),
            lambda x: x['changes'][0].update(to_image_id='I01'),
            lambda x: x['uncertainties'].append({'image_ids': ['I03'], 'description': 'Unknown.'})]
        for mutate in mutations:
            candidate = valid_output()
            mutate(candidate)
            result = h.parse_response(json.dumps(candidate), mapping)
            self.assertFalse(result['valid'])
            self.assertIsNone(result['output'])
            self.assertEqual(result['parsed_output'], candidate)
        for raw in ('```json\n{}\n```', '{"x":1,"x":2}', '{"x":NaN}', 'truncated {', '[]'):
            self.assertFalse(h.parse_response(raw, mapping)['valid'])

    def test_longer_sequence(self):
        output = valid_output()
        output['image_ids'].append('I03')
        for field in ('pair_suitability', 'transition_captions'):
            extra = dict(output[field][0], from_image_id='I02', to_image_id='I03')
            output[field].append(extra)
        h.validate(output, ['I01', 'I02', 'I03'])
        output['transition_captions'][1]['from_image_id'] = 'I01'
        with self.assertRaises(ValueError):
            h.validate(output, ['I01', 'I02', 'I03'])


class ContextTests(unittest.TestCase):
    def test_dates_precision_elapsed_and_missing(self):
        def context(values, name=None):
            return json.loads(h.format_context(values, name))
        def capture(value, precision='day', **extra):
            return dict(value=value, precision=precision, **extra)
        for values, days in [
            ([capture('2024-03-15'), capture('2024-06-15')], 92),
            ([capture('2024-02-28'), capture('2024-03-01')], 2),
            ([capture('2024-03-01'), capture('2024-03-01')], 0),
            ([capture('2024-03-01'), capture('2024-02-28')], -2),
            ([capture('1915', 'year'), capture('1917', 'year')], 'unavailable'),
            ([capture('2024-03', 'month'), capture('2024-06-15')], 'unavailable'),
            ([capture('2024-03-15', 'unknown'), capture('2024-06-15')], 'unavailable'),
            ([capture(None), capture('2024-06-15')], 'unavailable'),
        ]:
            with self.subTest(values=values):
                result = context(values)
                self.assertEqual(result['elapsed_days'][0]['days'], days)
                self.assertEqual(result, context(values))
                for supplied, actual in zip(values, result['captures']):
                    self.assertEqual(actual['capture_date'], supplied['value'] or 'unknown')
                    self.assertEqual(actual['precision'], supplied['precision'])
        result = context([{}, None], '')
        self.assertEqual(result['location_name'], 'unknown')
        self.assertEqual(result['captures'][0], {'image_id': 'I01', 'capture_date': 'unknown',
                                                'precision': 'unknown', 'uncertainty': 'unknown'})
        result = context([capture('1915', 'year', uncertainty='Approximate catalog year.'),
                          capture('1917', 'year')], 'Lincoln Memorial')
        self.assertEqual(result['captures'][0]['uncertainty'], 'Approximate catalog year.')
        self.assertNotIn('1915-01-01', json.dumps(result))
        for bad in [capture('2023-02-29'), capture('2024', 'day'), capture('2024-13', 'month'),
                    capture('0000', 'year'), capture('2024', 'minute'), {'value': '2024', 'caption': 'excluded'}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                context([bad, {}])

    def test_metadata_modes_at_adapter_boundary(self):
        class Inputs(dict):
            def to(self, device):
                return self
        class Processor:
            def apply_chat_template(self, messages, **kwargs):
                self.messages = messages  # Actual adapter argument, not message_record().
                return '\n'.join(b['text'] for m in messages for b in m['content'] if b['type'] == 'text')
            def __call__(self, **kwargs):
                self.arguments = kwargs
                return Inputs(pixel_values=object(), image_grid_thw=[[1, 2, 2], [1, 2, 2]])
        source = source_bundle()
        for mode in ('on', 'off'):
            config, _ = infer.read_config(['--metadata', mode])
            observations, mapping, messages = infer.prepare_request(source, config)
            processor = Processor()
            a.prepare_inputs(processor, messages, 'cpu')
            text = processor.arguments['text'][0]
            self.assertIs(processor.messages, messages)
            self.assertEqual(list(mapping), ['I01', 'I02'])
            self.assertIn('application supplies these observations in chronological order', text)
            excluded = ['strong', 'pending', 'Prior tree-loss assessment', 'Prior north-facing alignment',
                        'Previously rejected pair', 'Private source caption', 'PhenoCam Network',
                        'CC BY 4.0', '42.5378', '-72.1715', 'PRIVATE_RAW_CAPTURE',
                        'https://phenocam.nau.edu/date-evidence', 'phenocam-harvard-2024']
            excluded += [row['metadata'][key] for row in observations for key in ('id', 'source_id', 'path')]
            for value in excluded:
                self.assertNotIn(value, text)
            for image, row in zip(processor.arguments['images'], observations):
                self.assertEqual(image.tobytes(), row['image'].tobytes())
                self.assertEqual(image.info, {})
                self.assertEqual(dict(image.getexif()), {})
                self.assertFalse(hasattr(image, 'filename'))
            contextual = ['2024-03-15', '2024-06-15', source['location']['name'], 'Camera clock not calibrated.']
            for value in contextual:
                if mode == 'on':
                    self.assertIn(value, text)
                else:
                    self.assertNotIn(value, text)
            if mode == 'on':
                self.assertIn('"days": 92', text)
            else:
                self.assertNotIn('Application-supplied context:', text)
            # Changing every prior judgment cannot change either mode's messages.
            changed = copy.deepcopy(source)
            changed['sequences'][0].update(alignment='poor', review_status='rejected', notes='Changed judgment')
            for row in changed['observations']:
                row['metadata'].update(viewpoint='Other view', pair_suitability='Other assessment')
            _, _, other = infer.prepare_request(changed, config)
            self.assertEqual(text, '\n'.join(b['text'] for m in other for b in m['content'] if b['type'] == 'text'))

    def test_missing_context_through_loader_and_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'collected'
            base.mkdir()
            rows = []
            for i in range(2):
                path = base / f'image-{i}.jpg'
                Image.new('RGB', (16, 16), (i * 80, 20, 30)).save(path)
                data = path.read_bytes()
                rows.append(dict(id=f'phenocam-test-{i}', source='phenocam', source_id=str(i),
                    location_id='missing-name', rendition='original_jpeg', source_page='source',
                    metadata_url='metadata', download_url='https://phenocam.nau.edu/image.jpg',
                    creator='creator', license='license', license_url='license', license_evidence_url='license',
                    training_status='hold', path=path.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                    width=16, height=16))
            rows[1]['capture'] = {'value': None, 'precision': 'day', 'uncertainty': 'Capture date unavailable.'}
            manifest = dict(schema_version=2, images=rows, locations=[],
                sequences=[dict(id='ordered', location_id='missing-name', image_ids=[r['id'] for r in rows])],
                image_limits=dict(max_image_bytes=4096, max_pixels=1024, min_short_edge=8))
            path = base / 'manifest.json'
            path.write_text(json.dumps(manifest))
            original = path.read_bytes()
            loaded = c.load_observations(path, sequence_id='ordered')
            self.assertIsNone(loaded['location'])
            self.assertEqual([o['metadata'] for o in loaded['observations']], rows)
            for mode in ('on', 'off'):
                config, _ = infer.read_config(['--metadata', mode])
                _, _, messages = infer.prepare_request(loaded, config)
                text = messages[1]['content'][0]['text']
                if mode == 'on':
                    context = json.loads(text.split('Application-supplied context:\n')[1])
                    self.assertEqual(context['location_name'], 'unknown')
                    self.assertEqual(context['captures'][0]['capture_date'], 'unknown')
                    self.assertEqual(context['captures'][1]['precision'], 'day')
                    self.assertEqual(context['elapsed_days'][0]['days'], 'unavailable')
            self.assertEqual(original, path.read_bytes())
            with self.assertRaises((ValueError, TypeError)):
                c.validate_record(rows[1])  # Collection still requires a known date.
            rows[0]['capture'] = {'value': '1915', 'precision': 'unknown'}
            rows[1]['capture'] = {'value': '1917', 'precision': 'year'}
            manifest['locations'] = [{'id': 'missing-name'}]
            path.write_text(json.dumps(manifest))
            loaded = c.load_observations(path, sequence_id='ordered')
            config, _ = infer.read_config(['--metadata', 'on'])
            _, _, messages = infer.prepare_request(loaded, config)
            context = json.loads(messages[1]['content'][0]['text'].split('Application-supplied context:\n')[1])
            self.assertEqual(context['captures'][0]['capture_date'], '1915')
            self.assertEqual(context['captures'][0]['precision'], 'unknown')
            self.assertEqual(context['elapsed_days'][0]['days'], 'unavailable')
            self.assertEqual(context['location_name'], 'unknown')


class AdapterAndStorageTests(unittest.TestCase):
    def test_adapter_uses_pixels_and_model_template(self):
        class Inputs(dict):
            def to(self, device):
                self.device = device
                return self
        class Processor:
            def apply_chat_template(self, messages, **kwargs):
                self.messages = messages
                return 'MODEL TEMPLATE'
            def __call__(self, **kwargs):
                self.received = kwargs
                return Inputs(pixel_values=object(), image_grid_thw=[[1, 2, 2], [1, 2, 2]], token_type_ids=[])
        processor = Processor()
        _, _, messages = infer.prepare_request(bundle(), infer.read_config([])[0])
        inputs = a.prepare_inputs(processor, messages, 'cpu')
        self.assertEqual(processor.received['text'], ['MODEL TEMPLATE'])
        self.assertEqual(len(processor.received['images']), 2)
        self.assertNotIn('token_type_ids', inputs)
        self.assertEqual(inputs.device, 'cpu')

    def test_save_valid_invalid_and_runtime_failure(self):
        class Adapter:
            identifier, version = 'test', '1'
            device, dtype, revision = 'cpu', 'float32', 'resolved-test-revision'
            torch = SimpleNamespace(version=SimpleNamespace(cuda=None))
            def __init__(self, config):
                pass
            def generate(self, messages):
                if isinstance(self.response, Exception):
                    raise self.response
                return self.response, {'inference_seconds': 0.1}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'collected').mkdir()
            manifest = root / 'collected/manifest.json'
            manifest.write_text('{}')
            config, _ = infer.read_config(['--data-root', tmp, '--sequence', 'SECRET-place', '--harness', 'temporal-v2'])
            for response, expected in [(json.dumps(valid_output()), 'valid'), ('{', 'invalid'),
                                       (RuntimeError('device failed'), 'runtime_error')]:
                Adapter.response = response
                with patch.object(infer, 'load_observations', return_value=bundle()), \
                     patch.object(infer.importlib.metadata, 'version', return_value='test'), redirect_stdout(io.StringIO()):
                    code = infer.run(config, adapter_factory=Adapter)
                self.assertEqual(code, 0 if expected == 'valid' else 1)
            files = sorted((root / 'inference').glob('*.json'))
            self.assertEqual(len(files), 3)
            results = [json.loads(p.read_text()) for p in files]
            self.assertEqual([r['status'] for r in results], ['valid', 'invalid', 'runtime_error'])
            self.assertEqual(results[0]['observations'], [o['metadata'] for o in bundle()['observations']])
            self.assertEqual(results[0]['sequence'], bundle()['sequences'][0])
            self.assertEqual(results[0]['location'], bundle()['location'])
            self.assertEqual(results[0]['metadata_mode'], 'on')
            self.assertEqual(results[0]['result_schema_version'], 2)
            self.assertEqual(results[0]['generated_output_schema_version'], 1)
            self.assertEqual(results[0]['harness'], h.identity())
            self.assertEqual(results[0]['output']['image_ids'], ['SECRET-1999', 'SECRET-2001'])
            self.assertEqual(results[1]['raw_response'], '{')
            self.assertIsNone(results[1]['output'])
            config['metadata'] = 'off'
            Adapter.response = json.dumps(valid_output())
            with patch.object(infer, 'load_observations', return_value=bundle()), \
                 patch.object(infer.importlib.metadata, 'version', return_value='test'), redirect_stdout(io.StringIO()):
                self.assertEqual(infer.run(config, adapter_factory=Adapter), 0)
            off = json.loads(sorted((root / 'inference').glob('*.json'))[-1].read_text())
            self.assertEqual(off['metadata_mode'], 'off')
            self.assertEqual(off['effective_config']['metadata'], 'off')
            for key in ('observations', 'sequence', 'location', 'alias_map', 'harness', 'adapter', 'model'):
                self.assertEqual(off[key], results[0][key])
            self.assertEqual(manifest.read_text(), '{}')


if __name__ == '__main__':
    unittest.main()
