"""Offline campaign planning, shared execution and at-most-once recovery checks."""
import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import app, collect_data as c, infer, infer_campaign as campaign
from tests.test_collect_data import small_config, OfflineClient
from tests.test_schema3 import answer as temporal_answer


class FakeAdapter:
    revision = 'fixture-revision'
    identifier, version, device, dtype = 'qwen3_vl', '1', 'cpu', 'float32'
    calls = 0
    def generate(self, messages):
        self.calls += 1
        raw = json.dumps(temporal_answer()) if self.calls == 1 else '{broken'
        return raw, dict(inference_seconds=1.5, input_tokens=50, generated_tokens=20)


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        config = small_config(3)
        with redirect_stdout(io.StringIO()):
            c.collect(config, self.root, OfflineClient(config))
        self.path = self.root/'collected/manifest.json'
        # Nonuniform synthetic frames: collection fixtures themselves test solid JPEG handling.
        from PIL import Image
        manifest = json.loads(self.path.read_bytes())
        for i,row in enumerate(manifest['images']):
            path = self.path.parent/row['path']
            image=Image.new('RGB',(16,16),(30+i*20,40,50));image.putpixel((0,0),(230,180,90));image.save(path)
            info=c.inspect_image(path.read_bytes(),manifest['image_limits']);info.pop('extension');row.update(info)
        c.atomic_json(self.path,manifest)
        self.raw, self.catalog = campaign.snapshot(self.root, self.path)
        self.manifest = json.loads(self.raw)
        self.config = infer.read_config(['--data-root', str(self.root), '--local-files-only', '--temporal-profile', 'on'])[0]
        self.summary = campaign.plan(self.catalog, self.config, 'fixture', campaign.digest(self.raw))
        self.summary_path = self.root/'inference/campaigns/fixture/summary.json'
        self.summary_path.parent.mkdir(parents=True)

    def execute(self, adapter=None):
        adapter = adapter or FakeAdapter()
        factory = lambda config: adapter
        with redirect_stdout(io.StringIO()):
            campaign.execute(self.summary, self.summary_path, self.manifest, self.root,
                             adapter_factory=factory, runtime_factory=lambda _: {'fixture': True})
        return adapter

    def test_ui_inventory_native_and_derived_windows(self):
        self.assertEqual(self.summary['total_transitions'], 2)
        self.assertEqual(len(self.summary['jobs']), 2)
        native = self.summary['jobs'][0]
        config, request = campaign.prepare(native, self.config, self.manifest, campaign.digest(self.raw), self.root)
        self.assertEqual(list(request[2].values()), native['image_ids'])
        self.assertEqual(request[0]['manifest_sha256'], campaign.digest(self.raw))
        modified = copy.deepcopy(self.catalog)
        modified['manifest']['sequences'][0]['image_ids'] = [self.manifest['images'][0]['id'],self.manifest['images'][2]['id']]
        derived = campaign.plan(modified,self.config,'derived',campaign.digest(self.raw))
        self.assertTrue(all(j['sequence']['origin']=='derived_physical_location' for j in derived['jobs']))
        self.summary = derived
        self.execute()
        refreshed = app.read_catalog(self.root)
        self.assertEqual(sum(p['coverage']['on:on']['valid'] for p in refreshed['locations']),1)
        saved=json.loads((self.root/'inference'/derived['jobs'][0]['output']).read_bytes())
        infer.validate_temporal_result(saved,self.manifest)
        self.assertEqual(saved['temporal_profiles']['full_sequence']['observation_count'],3)

    def test_chronology_skip_and_partial_bounds(self):
        catalog=copy.deepcopy(self.catalog)
        rows=catalog['locations'][0]['rows']
        rows[1]['capture']=copy.deepcopy(rows[0]['capture'])
        plan=campaign.plan(catalog,self.config,'same',campaign.digest(self.raw))
        self.assertEqual(len(plan['skipped']),1)
        self.assertEqual(len(plan['jobs']),1)
        for i,r in enumerate(rows):
            r['capture']=dict(value=str(1900+i),precision='year')
        self.assertEqual(len(campaign.plan(catalog,self.config,'years',campaign.digest(self.raw))['jobs']),2)
        rows[-1]['capture']=dict(value=None,precision='unknown')
        self.assertEqual(len(campaign.plan(catalog,self.config,'unknown',campaign.digest(self.raw))['skipped']),1)

    def test_only_valid_active_condition_reused(self):
        ids=self.summary['jobs'][0]['image_ids']
        key='|'.join(ids+['on','on'])
        self.catalog['schema3_results'][key]=dict(harness='temporal-v4',result='old.json',mode='on',profile='on')
        planned=campaign.plan(self.catalog,self.config,'reuse',campaign.digest(self.raw))
        self.assertEqual(len(planned['reused']),1)
        self.catalog['schema3_results'][key]['harness']='temporal-v3'
        self.assertFalse(campaign.plan(self.catalog,self.config,'old',campaign.digest(self.raw))['reused'])

    def test_one_model_valid_invalid_and_no_repeat_on_resume(self):
        adapter=self.execute()
        self.assertEqual(adapter.calls,2)
        self.assertEqual(campaign.statistics(self.summary)['states']['valid'],1)
        self.assertEqual(campaign.statistics(self.summary)['states']['invalid'],1)
        self.assertEqual(json.loads((self.root/'inference'/self.summary['jobs'][1]['output']).read_bytes())['raw_response'],'{broken')
        self.execute(adapter)
        self.assertEqual(adapter.calls,2)
        refreshed=app.read_catalog(self.root)
        self.assertEqual(refreshed['locations'][0]['coverage']['on:on']['valid'],1)
        self.assertEqual(refreshed['locations'][0]['coverage']['on:on']['invalid'],1)

    def test_interrupted_and_saved_before_ledger_recovery(self):
        adapter=self.execute()
        self.summary['jobs'][0]['state']='started'
        self.summary['jobs'][1]['state']='started'
        (self.root/'inference'/self.summary['jobs'][1]['output']).unlink()
        self.execute(adapter)
        self.assertEqual(adapter.calls,2)
        self.assertEqual(self.summary['jobs'][0]['state'],'valid')
        self.assertEqual(self.summary['jobs'][1]['state'],'interrupted')
        self.summary['jobs'][0]['sha256']='tampered'
        with self.assertRaises(ValueError): self.execute(adapter)

    def test_snapshot_additions_preserved_changes_rejected_and_no_overwrite(self):
        manifest=copy.deepcopy(self.manifest)
        manifest['notes']='Concurrent unrelated addition'
        c.atomic_json(self.path,manifest)
        job=self.summary['jobs'][0]
        config,request=campaign.prepare(job,self.config,self.manifest,campaign.digest(self.raw),self.root)
        self.assertEqual(request[0]['manifest_sha256'],campaign.digest(self.raw))
        output=self.root/'existing.json';output.write_text('keep')
        adapter=FakeAdapter()
        with self.assertRaises(FileExistsError):
            infer.execute_request(config,request,adapter,{},0,output_path=output)
        self.assertEqual(adapter.calls,0)
        manifest['images'][0]['capture']['value']='1900-01-01'
        c.atomic_json(self.path,manifest)
        with self.assertRaises(ValueError):
            campaign.prepare(job,self.config,self.manifest,campaign.digest(self.raw),self.root)
        with patch.object(app,'read_catalog',return_value={'manifest':{}}):
            with self.assertRaises(ValueError): campaign.snapshot(self.root,self.path)

    def test_historical_campaign_refused_before_writing_or_loading_model(self):
        historical = dict(self.summary, campaign_version=1,
                          harness=dict(version='temporal-v3', sha256='historical'))
        c.atomic_json(self.summary_path,historical)
        before={p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with self.assertRaisesRegex(ValueError,'Historical campaign'):
            campaign.main(['--campaign','fixture','--data-root',str(self.root)])
        with self.assertRaisesRegex(ValueError,'Historical campaign'):
            campaign.execute(historical,self.summary_path,self.manifest,self.root,
                             adapter_factory=lambda _:self.fail('Model must not load'))
        self.assertEqual(before,{p:p.read_bytes() for p in before})

    def test_blank_frame_no_generation_and_terminal_resume(self):
        job=self.summary['jobs'][0]
        config,request=campaign.prepare(job,self.config,self.manifest,campaign.digest(self.raw),self.root)
        from PIL import Image
        request[1][0]['image']=Image.new('RGB',(16,16),'black')
        adapter=FakeAdapter()
        _,r=infer.execute_request(config,request,adapter,{},0)
        self.assertEqual(adapter.calls,0)
        self.assertEqual(r['status'],'unusable_input')
        self.assertEqual(r['response_origin'],'application_input_check')
        self.assertIsNone(r['raw_response']);self.assertIsNone(r['output'])


if __name__=='__main__':
    unittest.main()
