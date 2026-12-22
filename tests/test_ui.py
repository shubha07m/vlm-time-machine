"""Read-only UI integration using synthetic images/results; no server or VLM needed."""
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from scripts import app, collect_data as c, vlm_harness as h
from scripts.migrate_collection import migrate
from tests.test_collect_data import small_config, OfflineClient


class UITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        config = small_config(3)
        with redirect_stdout(io.StringIO()):
            c.collect(config, self.root, OfflineClient(config))
        self.path = self.root / 'collected/manifest.json'
        self.manifest = json.loads(self.path.read_text())
        self.rows = self.manifest['images']
        self.sequence = self.manifest['sequences'][0]
        (self.root / 'inference').mkdir()

    def result(self, mode='on', status='good'):
        ids = [r['id'] for r in self.rows[:2]]
        output = dict(schema_version=1, image_ids=['I01', 'I02'], persistent_elements=[], changes=[],
            uncertainties=[dict(image_ids=['I01', 'I02'], description='Fixture uncertainty')],
            pair_suitability=[dict(from_image_id='I01', to_image_id='I02', status=status, reason='Fixture comparison limits')],
            transition_captions=[dict(from_image_id='I01', to_image_id='I02', text='Exact saved ' + mode + ' caption')])
        mapping = dict(zip(output['image_ids'], ids))
        raw = json.dumps(output)
        parsed = h.parse_response(raw, mapping)
        result = dict(status='valid', validation=dict(valid=True), generated_output_schema_version=1,
            metadata_mode=mode, alias_map=mapping, image_ids=ids, observations=self.rows[:2],
            sequence=self.sequence, manifest=dict(path='collected/manifest.json', sha256=c.digest(self.path.read_bytes())),
            raw_response=raw, parsed_output=parsed['parsed_output'], output=parsed['output'],
            model=dict(id='synthetic'), created_at='2026-01-01T00:00:00Z')
        c.atomic_json(self.root / 'inference' / (mode + '.json'), result)
        return result

    def payload(self, mode='on'):
        catalog = app.read_catalog(self.root)
        return app.make_payload(self.root, catalog, self.sequence['id'], mode)

    def test_canonical_pair_matching_modes_and_missing_transition(self):
        self.result('on');self.result('off')
        for mode in ('on','off'):
            p = self.payload(mode)
            self.assertEqual(len(p['frames']), 3)
            self.assertTrue(all(f['image'].startswith('data:image/jpeg;base64,') for f in p['frames']))
            self.assertEqual(p['pairs']['0:1']['caption'], 'Exact saved ' + mode + ' caption')
            self.assertEqual(p['available_modes'], ['off','on'])
            self.assertNotIn('1:2', p['pairs'])
        # Results remain associated with endpoints even when a sequence uses another ID.
        self.sequence['id'] = 'renamed-sequence'
        self.manifest['sequences'] = [self.sequence]
        c.atomic_json(self.path, self.manifest)
        self.assertIn('0:1', self.payload()['pairs'])

    def test_invalid_and_inconsistent_results_never_hide_photographs(self):
        original = self.result()
        for change in (dict(status='invalid'), dict(raw_response='not JSON'), dict(output={}), dict(alias_map={'I01':'wrong','I02':'wrong'})):
            c.atomic_json(self.root / 'inference/on.json', dict(original, **change))
            catalog=app.read_catalog(self.root)
            self.assertEqual(catalog['results'], {})
            self.assertIn('hidden', catalog['notice'])
            self.assertEqual(len(self.payload()['frames']), 3)
        (self.root / 'inference/on.json').write_text('{partial')
        self.assertEqual(app.read_catalog(self.root)['results'], {})

    def test_suitability_and_collection_review_are_preserved_without_scores(self):
        for status in ('good', 'limited', 'unsuitable'):
            self.result(status=status)
            p=self.payload()
            self.assertEqual(p['pairs']['0:1']['status'],status)
            self.assertNotIn('confidence',p['pairs']['0:1'])
            self.assertEqual(p['review'],'pending')
        (self.root/'inference/on.json').unlink()
        self.assertEqual(self.payload()['pairs'],{})

    def test_missing_image_keeps_available_neighbours(self):
        self.result()
        (self.path.parent/self.rows[1]['path']).unlink()
        p=self.payload()
        self.assertIsNone(p['frames'][1]['image'])
        self.assertTrue(p['frames'][0]['image'])
        self.assertTrue(p['frames'][2]['image'])
        self.assertEqual(p['pairs'],{})

    def test_refresh_keeps_snapshot_then_discovers_new_sequences(self):
        before=app.read_catalog(self.root)
        good=self.path.read_bytes()
        self.path.write_text('{temporarily unavailable')
        failed=app.read_catalog(self.root,before)
        self.assertEqual(failed['sequences'],before['sequences'])
        self.assertIn('temporarily unavailable',failed['notice'])
        self.path.write_bytes(good)
        config=small_config(2,site='new-place')
        with redirect_stdout(io.StringIO()): c.collect(config,self.root,OfflineClient(config))
        updated=app.read_catalog(self.root,before)
        self.assertEqual(len(updated['sequences']),len(before['sequences'])+1)

    def test_historical_results_and_data_root_relocation(self):
        self.manifest.pop('storage_version')
        c.atomic_json(self.path,self.manifest)
        self.result()
        old=(self.root/'inference/on.json').read_bytes()
        migrate(self.root,apply=True,retire=True)
        self.assertEqual((self.root/'inference/on.json').read_bytes(),old)
        moved=self.root/'moved'
        moved.mkdir()
        for name in ('collected','inference'): shutil.move(self.root/name,moved/name)
        catalog=app.read_catalog(moved)
        p=app.make_payload(moved,catalog,self.sequence['id'])
        self.assertEqual(p['pairs']['0:1']['caption'],'Exact saved on caption')
        self.assertTrue(p['frames'][0]['image'])

    def test_read_only_rendering_and_untrusted_text_encoding(self):
        self.result()
        before={p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        p=self.payload()
        p['name']='</script><script>evil()</script>'
        document=app.viewer_html(p)
        self.assertNotIn('&lt;script&gt;evil()',document)
        self.assertIn('\\u003c/script',document)
        self.assertIn('sandbox=',document)
        self.assertEqual({p.relative_to(self.root):p.read_bytes() for p in self.root.rglob('*') if p.is_file()},before)

    def test_dates_keep_precision_and_unknowns(self):
        rows=[dict(id='unknown',capture=None),dict(id='year',capture=dict(value='1915',precision='year')),
              dict(id='day',capture=dict(value='2024-03-15',precision='day'))]
        self.assertEqual([r['id'] for r in app.chronological(rows)],['year','day','unknown'])
        self.assertEqual(app.date_label(rows[1]),'1915')
        self.assertEqual(app.date_label(rows[0]),'Date unknown')

    def test_data_boundary_imports_no_model_stack(self):
        code="from scripts import app; import sys; assert not {'torch','transformers','scripts.infer','scripts.vlm_adapter'} & sys.modules.keys()"
        subprocess.run([sys.executable,'-c',code],check=True,capture_output=True)


if __name__=='__main__':
    unittest.main()
