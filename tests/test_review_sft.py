"""Standalone review uses synthetic approvals only; real candidates stay pending."""
import json
import unittest
from unittest.mock import patch

from tests import test_sft as fixtures
from scripts import review_sft as review
from scripts import collect_data as c


class ReviewTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.ConversionTests('test_current_exact_parity_three_conditions_and_curated_order')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        example = fixture.example()
        self.root = fixture.root
        self.result_path = fixture.result_path
        self.target = fixture.review['accepted_response']
        for row in fixture.manifest['images']:
            row['training_status'] = 'hold'
            row.pop('training_review', None)
        c.atomic_json(fixture.manifest_path, fixture.manifest)
        self.original_manifest = fixture.manifest_path.read_bytes()
        self.original_result = self.result_path.read_bytes()
        self.store = review.ReviewStore(self.root)
        self.store.import_result(self.result_path, 'train', self.target)
        self.key = self.store.state()['candidates'][0]['id']

    def decide(self, action, **kwargs):
        row = self.store.get(self.key)
        return self.store.decide(self.key, action, review.token(row), 'Fixture reviewer', 'Local training and evaluation', **kwargs)

    def exported(self, split='train'):
        return [json.loads(line) for line in (self.store.current / (split+'.jsonl')).read_text().splitlines()]

    def test_approve_converter_eligible_and_idempotent(self):
        self.decide('approve')
        self.assertEqual(self.store.get(self.key)['status'], 'approved')
        self.assertEqual(len(self.exported()), 1)
        self.assertEqual(self.exported()[0]['messages'][-1]['content'][0]['text'], self.target)
        self.decide('approve')
        self.assertEqual(len(self.exported()), 1)
        self.assertEqual((self.root/'collected/manifest.json').read_bytes(), self.original_manifest)
        self.assertEqual(self.result_path.read_bytes(), self.original_result)
        self.assertEqual(review.ReviewStore(self.root).get(self.key)['status'], 'approved')

    def test_no_change_preserves_evidence_and_requires_explicit_approval(self):
        row=self.store.get(self.key); _,result=self.store.source(row)
        original=json.loads(row['target'])
        draft,fields=review.no_change_target(row['target'],result)
        corrected=json.loads(draft); old=original['transitions'][0]; new=corrected['transitions'][0]
        self.assertEqual(new['change_present'],'no'); self.assertEqual(new['change_types'],[])
        for field in ('from_image_id','to_image_id','suitability','limitation_tags','evidence','persistent_elements','uncertainty'):
            self.assertEqual(new[field],old[field])
        self.assertIn('92 calendar days',new['caption'])
        self.assertIn('92 calendar days',new['temporal_interpretation'])
        self.assertNotIn('leaf development',draft)
        self.assertFalse(fields)
        self.decide('edit',target=draft)
        self.assertEqual(self.store.get(self.key)['status'],'pending')
        self.assertIsNone(self.store.get(self.key)['approval']); self.assertEqual(self.exported(),[])
        self.decide('approve')
        self.assertEqual(self.exported()[0]['messages'][-1]['content'][0]['text'],draft)
        self.assertEqual(self.result_path.read_bytes(),self.original_result)

    def test_no_change_flags_retained_change_claims_without_rewriting_them(self):
        row=self.store.get(self.key); _,result=self.store.source(row)
        target=json.loads(row['target']); t=target['transitions'][0]
        t['evidence'][1]['description']='Vegetation has grown denser.'
        t['persistent_elements'][0]['description']='The tower grew taller.'
        t['uncertainty']='The cause of the growth is unknown.'
        draft,fields=review.no_change_target(json.dumps(target),result)
        self.assertEqual(fields,['evidence[1].description','persistent_elements[0].description','uncertainty'])
        new=json.loads(draft)['transitions'][0]
        for key in ('evidence','persistent_elements','uncertainty'): self.assertEqual(new[key],t[key])
        self.assertEqual(self.exported(),[])

    def test_no_change_rejects_unsuitable_unreadable_and_invalid_targets(self):
        row=self.store.get(self.key); _,result=self.store.source(row)
        target=json.loads(row['target']); t=target['transitions'][0]
        t.update(suitability='unsuitable',change_present='indeterminate',change_types=[],persistent_elements=[],limitation_tags=['low_overlap'])
        with self.assertRaisesRegex(ValueError,'comparable'):review.no_change_target(json.dumps(target),result)
        t.update(suitability='limited',limitation_tags=['unreadable_frame'])
        with self.assertRaisesRegex(ValueError,'readable'):review.no_change_target(json.dumps(target),result)
        with self.assertRaisesRegex(ValueError,'Target contract'):review.no_change_target('{}',result)

    def test_no_change_duration_precision_and_limited_uncertainty(self):
        import copy
        from scripts import vlm_harness
        row=self.store.get(self.key); _,result=self.store.source(row)
        target=json.loads(row['target']); t=target['transitions'][0]
        t.update(suitability='limited',limitation_tags=['exposure_difference'],uncertainty='Exposure limits comparison.')
        # Arithmetic is separately validated; these fixtures exercise presentation.
        with patch.object(vlm_harness,'validate_temporal_result'):
            for days,wording in [(1,'1 calendar day'),(0,'same recorded calendar date'),(None,'elapsed interval is unavailable')]:
                source=copy.deepcopy(result); source['temporal_profiles']['selected_window']['duration_days']=days
                draft,fields=review.no_change_target(json.dumps(target),source)
                new=json.loads(draft)['transitions'][0]
                self.assertIn(wording,new['temporal_interpretation'])
                self.assertEqual(new['uncertainty'],t['uncertainty']);self.assertEqual(new['suitability'],'limited')
                self.assertFalse(fields)
        result['temporal_profiles']['selected_window']['duration_days']=999
        with self.assertRaises(ValueError):review.no_change_target(json.dumps(target),result)

    def test_reject_skip_edit_and_restart(self):
        self.decide('skip');self.assertEqual(self.store.get(self.key)['status'], 'pending')
        self.decide('approve');self.decide('reject')
        self.assertEqual(self.exported(), [])
        self.assertEqual(self.store.get(self.key)['status'], 'rejected')
        target=json.loads(self.target);target['transitions'][0]['caption']='A reviewed caption.'
        self.decide('edit', target=json.dumps(target))
        self.assertEqual(self.store.get(self.key)['status'], 'pending')
        self.decide('approve');self.decide('edit', target=self.target)
        self.assertEqual(self.exported(), [])
        self.assertEqual(review.ReviewStore(self.root).get(self.key)['status'], 'pending')

    def test_invalid_target_and_stale_tab_cannot_approve(self):
        old=review.token(self.store.get(self.key))
        self.decide('edit',target='{"transitions":[]}')
        with self.assertRaisesRegex(ValueError,'transition|contract'):
            self.decide('approve')
        with self.assertRaisesRegex(ValueError,'changed'):
            self.store.decide(self.key,'approve',old,'Reviewer','Training')
        self.assertEqual(self.exported(), [])

    def test_image_tamper_revokes_export_on_refresh(self):
        self.decide('approve')
        image=self.root/self.exported()[0]['images'][0]['path']
        image.write_bytes(b'changed image')
        self.store.refresh()
        self.assertEqual(self.exported(), [])
        self.assertEqual(self.store.get(self.key)['status'], 'pending')
        self.assertTrue(self.store.get(self.key)['blocker'])
        with self.assertRaises(ValueError):self.decide('approve')

    def test_target_tamper_revokes_checksum_bound_approval(self):
        self.decide('approve')
        path=self.store.current/'state.json';state=json.loads(path.read_text())
        state['candidates'][0]['target']+=' '
        c.atomic_json(path,state)
        self.store.refresh()
        self.assertEqual(self.exported(), [])

    def test_partition_leakage_and_old_contract_rejected(self):
        with self.assertRaisesRegex(ValueError,'partition'):
            self.store.import_result(self.result_path,'test',self.target)
        r=json.loads(self.original_result);r['harness']['version']='temporal-v3'
        bad=self.root/'inference/old.json';c.atomic_json(bad,r)
        with self.assertRaises(ValueError):self.store.import_result(bad,'validation',self.target)

    def test_bulk_requires_explicit_reviewed_selection_and_unchanged_target(self):
        with self.assertRaisesRegex(ValueError,'reviewed'):
            self.store.bulk_approve([self.key],'Fixture reviewer','Training')
        self.decide('mark_reviewed')
        self.decide('edit',target=self.target+' ')
        with self.assertRaisesRegex(ValueError,'reviewed'):
            self.store.bulk_approve([self.key],'Fixture reviewer','Training')
        self.decide('mark_reviewed')
        self.store.bulk_approve([self.key],'Fixture reviewer','Training')
        self.assertEqual(len(self.exported()),1)

    def test_bad_prompt_and_changed_source_block_approval(self):
        r=json.loads(self.original_result);r['model_visible_messages'][0]['content'][0]['text']='tampered'
        self.result_path.write_text(json.dumps(r))
        with self.assertRaisesRegex(ValueError,'changed|checksum'):
            self.decide('approve')
        self.assertEqual(self.exported(),[])

    def test_publication_failure_keeps_previous_consistent_snapshot(self):
        original=self.store.current.resolve()
        with patch.object(review.os,'replace',side_effect=OSError('simulated publication failure')):
            with self.assertRaises(OSError):self.decide('approve')
        self.assertEqual(self.store.current.resolve(),original)
        self.assertEqual(self.store.get(self.key)['status'],'pending')
        self.assertEqual(self.exported(),[])

    def test_pending_jsonl_import_is_idempotent_and_active_only(self):
        state=self.store.state()
        record=dict(schema_version=1,generated_output_schema_version=3,split='train',
            messages=[dict(role='assistant',content=[dict(type='text',text=self.target)])],
            provenance=dict(source_result=state['candidates'][0]['source_result']))
        p=self.root/'pending.jsonl';p.write_text(json.dumps(record)+'\n')
        self.store.import_jsonl(p);self.store.import_jsonl(p)
        self.assertEqual(len(self.store.state()['candidates']),1)
        record['generated_output_schema_version']=2;p.write_text(json.dumps(record)+'\n')
        with self.assertRaises(ValueError):self.store.import_jsonl(p)

    def test_archive_bytes_and_local_links(self):
        packet=self.root/'training/t0_review';packet.mkdir(parents=True,exist_ok=True)
        (packet/'review.html').write_text('<a href="audit.json">audit</a>')
        (packet/'audit.json').write_bytes(b'{"old":true}\n')
        (packet/'candidates.pending.jsonl').write_text('{"generated_output_schema_version":2}\n')
        before={p.name:p.read_bytes() for p in packet.iterdir() if p.is_file()}
        review.archive_historical(self.root)
        for name,raw in before.items():
            self.assertEqual((packet/'historical_schema2'/name).read_bytes(),raw)
        self.assertFalse((packet/'audit.json').exists())
        self.assertIn('historical_schema2/review.html',(packet/'review.html').read_text())

    def test_all_partitions_export_through_converter(self):
        # Independent fixture roots exercise explicit partition dispatch without inventing locations.
        for split in ('validation','test'):
            other=self.root/('case-'+split);other.mkdir()
            import shutil
            shutil.copytree(self.root/'collected',other/'collected')
            (other/'inference').mkdir();dest=other/'inference/result.json';dest.write_bytes(self.original_result)
            store=review.ReviewStore(other);store.import_result(dest,split,self.target)
            row=store.state()['candidates'][0]
            store.decide(row['id'],'approve',review.token(row),'Fixture reviewer','Evaluation')
            self.assertEqual(len((store.current/(split+'.jsonl')).read_text().splitlines()),1)
            self.assertEqual((store.current/'train.jsonl').read_text(),'')

    def test_forged_prompt_import_still_fails_converter_parity(self):
        result=json.loads(self.original_result)
        result['model_visible_messages'][0]['content'][0]['text']='altered prompt'
        path=self.root/'inference/altered.json';c.atomic_json(path,result)
        key=self.store.import_result(path,'train',self.target);row=self.store.get(key)
        with self.assertRaisesRegex(ValueError,'model-visible'):
            self.store.decide(key,'approve',review.token(row),'Reviewer','Training')
        self.assertEqual(self.store.get(key)['status'],'pending')

    def test_rights_rejection_and_authorization_tamper(self):
        self.decide('approve')
        path=self.store.current/'state.json';state=json.loads(path.read_text())
        state['candidates'][0]['approval']['data_use_authorization']['images'][0]['license']='invented'
        c.atomic_json(path,state);self.store.refresh()
        self.assertEqual(self.exported(),[])
        manifest_path=self.root/'collected/manifest.json';manifest=json.loads(manifest_path.read_text())
        manifest['images'][0]['training_status']='rejected';c.atomic_json(manifest_path,manifest)
        with self.assertRaisesRegex(ValueError,'rights rejection'):self.decide('approve')

    def test_pair_display_uses_real_profile_and_embedded_images(self):
        body,details=review.candidate_html(self.store,self.store.get(self.key))
        self.assertEqual(body.count('<img '),2)
        self.assertIn('92 nominal calendar days',body)
        self.assertEqual(json.loads(details)['original_response'],json.loads(self.original_result)['raw_response'])

    def test_actual_editor_preserves_exact_target_whitespace(self):
        demo,_=review.build_app(self.store)
        editor=next(c for c in demo.blocks.values() if getattr(c,'elem_id',None)=='review-target')
        self.assertEqual(editor.preprocess(editor.postprocess(self.target)),self.target)

    def test_three_disjoint_locations_make_t0_ready(self):
        import copy
        from contextlib import redirect_stdout
        import io
        from PIL import Image
        from scripts import infer
        manifest_path=self.root/'collected/manifest.json'
        manifest=json.loads(manifest_path.read_text())
        new_ids=[]
        for number,split in enumerate(('validation','test'),1):
            rows=[]
            for original in manifest['images'][:2]:
                row=copy.deepcopy(original)
                row.update(id=split+'-'+row['id'],location_id='fixture-'+split,path=split+'-'+row['path'])
                filename=manifest_path.parent/row['path']
                with Image.open(manifest_path.parent/original['path']) as source:
                    image=source.convert('RGB');image.putpixel((5,5),(number*60,30,200));image.save(filename)
                row.update(c.inspect_image(filename.read_bytes(),manifest['image_limits']));row.pop('extension',None)
                rows.append(row)
            combined,_=c.manifest_for(manifest['images']+rows,'fixture',{},manifest['image_limits'])
            c.atomic_json(manifest_path,combined);manifest=combined
            sequence=next(s for s in manifest['sequences'] if rows[0]['id'] in s['image_ids'])
            config,_=infer.read_config(['--data-root',str(self.root),'--sequence',sequence['id']])
            bundle=c.load_observations(manifest_path,sequence_id=sequence['id'])
            observations,mapping,messages=infer.prepare_request(bundle,config)
            raw=json.loads(self.original_result)['raw_response']
            class FixtureAdapter:
                identifier,version,device,dtype,revision='fixture','1','cpu','float32','fixture-revision'
                def generate(self,messages):return raw,dict(inference_seconds=0.01)
            with redirect_stdout(io.StringIO()):
                path,_=infer.execute_request(config,(bundle,observations,mapping,messages),FixtureAdapter(),{},0)
            new_ids.append(self.store.import_result(path,split,self.target))
        for key in [self.key,*new_ids]:
            row=self.store.get(key)
            self.store.decide(key,'approve',review.token(row),'Fixture reviewer','Training and evaluation')
        self.assertEqual(self.store.state()['exports'],dict(train=1,validation=1,test=1))
        self.assertIn('T0 ready',self.store.summary())
