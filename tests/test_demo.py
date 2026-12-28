import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from itertools import combinations
from scripts import vlm_harness, benchmark_metrics
import zipfile
from scripts import demo, app, benchmark_ui


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'samples'
        self.spec = json.loads((demo.ROOT / 'demo/bundle.json').read_text())
        self.bundle = (demo.ROOT / f"demo/samples-v{self.spec['version']}.zip").read_bytes()

    def test_every_selectable_pair_has_all_three_complete_predictions(self):
        demo.install(self.bundle, self.root, self.spec)
        catalog = app.read_catalog(self.root)
        self.assertEqual(self.spec['version'], 2)
        self.assertEqual(len(catalog['manifest']['images']), 7)
        self.assertEqual(len(catalog['locations']), 3)
        self.assertEqual({s['id'] for s in catalog['manifest']['sequences']},
                         {'nps-piegan', 'loc-lincoln-memorial', 'phenocam-acadia-2007'})
        self.assertEqual(len(catalog['results']), 5)
        self.assertFalse(catalog['invalid_pairs'])
        expected = set()
        for sequence in catalog['manifest']['sequences']:
            payload = app.make_payload(self.root, catalog, sequence['id'])
            self.assertEqual(len(payload['pairs']), len(list(combinations(sequence['image_ids'], 2))))
            self.assertEqual(set(payload['analysis_states'].values()), {'valid'})
            expected.update(combinations(sequence['image_ids'], 2))
        run = 'selected-demos-v2'
        pairs, models = benchmark_ui.selections(self.root, run)
        self.assertEqual(len(pairs), 5)
        self.assertEqual({key for _, key in models}, {'base_2b', 'bf16_e4', 'teacher_4b'})
        path = self.root / 'evaluation/benchmarks' / run
        manifest = json.loads((path/'manifest.json').read_text())
        actual = {tuple(i['image_id'] for i in ex['example']['images']) for ex in manifest['examples']}
        self.assertEqual(actual, expected)
        valid_count = 0
        for _, pair in pairs:
            for _, model in models:
                images, panel, _ = benchmark_ui.compare(self.root, run, pair, model, model, reference=True)
                self.assertIn('No human reference annotation', images)
                self.assertNotIn('None calendar days', images)
                self.assertNotIn('Prediction unavailable', panel)
                pred = json.loads((path/'models'/model/'predictions'/(pair+'.json')).read_text())
                self.assertTrue(pred['raw_prediction'])
                self.assertFalse(pred.get('runtime_error'))
                self.assertFalse(pred.get('reached_token_limit'))
                self.assertIn('Inference completed', panel)
                normalized = benchmark_metrics.normalize(pred['raw_prediction'])
                self.assertEqual(pred['normalized_prediction'], normalized)
                valid = vlm_harness.parse_response(normalized, {'I01':'earlier','I02':'later'})['valid']
                self.assertEqual(pred['normalized']['schema_valid'], valid)
                valid_count += valid
                if not valid:
                    self.assertEqual(model, 'base_2b')
                    self.assertEqual(pair, manifest['examples'][0]['id'])
                    transition = pred['normalized']['parsed_output']['transitions'][0]
                    self.assertEqual(len(transition['temporal_interpretation']), 208)
                    self.assertIn('208', panel)
                    self.assertIn('200', panel)
                    self.assertIn('unsupported', panel)
                    self.assertIn(transition['caption'], panel)
                    with zipfile.ZipFile(demo.ROOT/'demo/samples-v1.zip') as old:
                        name = next(n for n in old.namelist() if n.endswith('/base_2b/predictions/'+pair+'.json'))
                        self.assertEqual(old.read(name), (path/'models'/model/'predictions'/(pair+'.json')).read_bytes())
                    self.assertNotIn('Inference completed', benchmark_ui.panel(pred, 'Base 2B'))
        self.assertEqual(valid_count, 14)
        self.assertFalse((self.root / 'training').exists())
        for p in self.root.rglob('*.json'):
            self.assertNotIn('/Users/', p.read_text())
            self.assertNotIn('"training_review"', p.read_text())

    def test_year_precision_and_approximate_alignment_preserved(self):
        demo.install(self.bundle, self.root, self.spec)
        catalog = app.read_catalog(self.root)
        payload = app.make_payload(self.root, catalog, 'loc-lincoln-memorial')
        self.assertEqual([f['date'] for f in payload['frames']], ['1915','1917'])
        self.assertEqual([f['precision'] for f in payload['frames']], ['year','year'])
        self.assertEqual(payload['alignment'], 'approximate')
        self.assertIsNone(payload['comparison_profiles']['0:1']['duration_days'])
        self.assertEqual(payload['comparison_profiles']['0:1']['order_status'], 'strict')

    def test_default_upgrade_keeps_v1_and_private_data_unchanged(self):
        home = Path(self.tmp.name)/'checkout';(home/'demo').mkdir(parents=True)
        (home/'demo/bundle.json').write_text(json.dumps(self.spec))
        old = (demo.ROOT/'demo/samples-v1.zip').read_bytes()
        oldspec = {'bytes':len(old), 'sha256':hashlib.sha256(old).hexdigest()}
        oldroot = home/'.demo-data/v1';demo.install(old, oldroot, oldspec)
        original = {str(p.relative_to(oldroot)):p.read_bytes() for p in oldroot.rglob('*') if p.is_file()}
        (home/'data').mkdir();(home/'data/private.txt').write_text('keep')
        with patch.object(demo, 'ROOT', home), patch.object(demo.urllib.request, 'urlopen', return_value=io.BytesIO(self.bundle)) as download:
            demo.main(['--no-launch', '--ref', 'dev'])
        self.assertIn('/dev/demo/samples-v2.zip', download.call_args.args[0].full_url)
        self.assertTrue((home/'.demo-data/v2/DEMO_FILES.json').is_file())
        self.assertEqual(original, {str(p.relative_to(oldroot)):p.read_bytes() for p in oldroot.rglob('*') if p.is_file()})
        self.assertEqual((home/'data/private.txt').read_text(), 'keep')

    def test_fixed_demo_protocol_preserves_private_ablation_controls(self):
        demo.install(self.bundle, self.root, self.spec)
        for fixed, count in ((False, 3), (True, 1)):
            shell, _, _ = app.build_app(self.root, demo_protocol=fixed)
            try:
                component = next(c for c in shell.config['components'] if c['props'].get('elem_id') == 'analysis-choice')
                self.assertEqual(len(component['props']['choices']), count)
                self.assertEqual(component['props']['interactive'], not fixed)
                self.assertEqual(component['props']['value'], 'on:on')
            finally:
                shell.close()

    def test_existing_private_directory_unchanged(self):
        self.root.mkdir();sentinel=self.root/'private.txt';sentinel.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            demo.install(self.bundle, self.root, self.spec)
        self.assertEqual(list(self.root.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_text(), 'keep')

    def test_reuse_and_modified_file_rejected(self):
        demo.install(self.bundle, self.root, self.spec)
        self.assertEqual(demo.install(self.bundle, self.root, self.spec), self.root)
        (self.root/'SOURCES.md').write_text('edited')
        with self.assertRaisesRegex(ValueError, 'differs'):
            demo.install(self.bundle, self.root, self.spec)
        self.assertEqual((self.root/'SOURCES.md').read_text(), 'edited')

    def test_corrupt_download_rejected_before_write(self):
        with self.assertRaisesRegex(ValueError, 'checksum'):
            demo.install(self.bundle+b'x', self.root, self.spec)
        self.assertFalse(self.root.exists())

    def test_archive_traversal_and_symlinks_rejected(self):
        for name,mode in [('../escape',0o100644),('/absolute',0o100644),('link',0o120777)]:
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w') as z:
                info=zipfile.ZipInfo(name);info.external_attr=mode<<16;z.writestr(info,'x')
            blob=stream.getvalue();spec={'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()}
            with self.assertRaises(ValueError):demo.install(blob,self.root,spec)
            self.assertFalse(self.root.exists())


if __name__ == '__main__':unittest.main()
