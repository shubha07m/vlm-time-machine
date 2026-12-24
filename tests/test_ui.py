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
from scripts import temporal_profile as tp, research_results as historical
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

    def legacy_result(self, mode='on', status='good'):
        ids = [r['id'] for r in self.rows[:2]]
        output = dict(schema_version=1, image_ids=['I01', 'I02'], persistent_elements=[], changes=[],
            uncertainties=[dict(image_ids=['I01', 'I02'], description='Fixture uncertainty')],
            pair_suitability=[dict(from_image_id='I01', to_image_id='I02', status=status, reason='Fixture comparison limits')],
            transition_captions=[dict(from_image_id='I01', to_image_id='I02', text='Exact saved ' + mode + ' caption')])
        mapping = dict(zip(output['image_ids'], ids))
        raw = json.dumps(output)
        parsed = historical.parse_historical(raw, mapping, 1)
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

    def legacy_temporal_result(self, profile='on', count=2):
        result = self.legacy_result()
        rows = self.rows[:count]
        ids = [r['id'] for r in rows]; aliases = h.image_aliases(count)
        output = copy.deepcopy(result['parsed_output'])
        output.update(schema_version=2, image_ids=aliases, temporal_interpretation=dict(image_ids=aliases,
            evidence=[dict(image_id=a, description='Synthetic foliage evidence.') for a in aliases],
            observed_pattern='A visible foliage difference, not proof of recurrence.', transformation_type='seasonal'))
        for field in ('pair_suitability', 'transition_captions'):
            output[field] = [dict(output[field][0], from_image_id=a, to_image_id=b) for a,b in zip(aliases,aliases[1:])]
        mapping = dict(zip(aliases,ids));raw=json.dumps(output); parsed=historical.parse_historical(raw,mapping,2)
        result.update(result_schema_version=3, generated_output_schema_version=2, harness=dict(version='temporal-v3',sha256=historical.HISTORICAL_IDENTITIES['temporal-v3']),
            image_ids=ids, alias_map=mapping, observations=rows, raw_response=raw,
            parsed_output=parsed['parsed_output'], output=parsed['output'], temporal_profile_mode=profile,
            effective_config=dict(metadata='on', harness='temporal-v3', temporal_profile=profile),
            **tp.temporal_metadata(dict(observations=[dict(metadata=r) for r in self.rows]),
                                   [dict(metadata=r) for r in rows]))
        c.atomic_json(self.root/'inference'/('v3-'+profile+'.json'),result)
        return result

    def result(self, mode='on', status='good', profile=None, count=2, filename=None):
        from tests.test_schema3 import answer
        profile = profile or ('on' if mode == 'on' else 'off')
        rows = self.rows[:count]; ids = [r['id'] for r in rows]
        output = answer(count)
        for t in output['transitions']:
            t.update(caption='Exact saved ' + mode + ' caption', suitability=status)
            if status != 'good': t['limitation_tags'] = ['viewpoint_shift']
            if status == 'unsuitable':
                t.update(change_present='indeterminate', change_types=[], persistent_elements=[])
        mapping = dict(zip(h.image_aliases(count), ids)); raw = json.dumps(output)
        parsed = h.parse_response(raw, mapping)
        self.assertTrue(parsed['valid'], parsed['errors'])
        result = dict(status='valid', validation=dict(valid=True), result_schema_version=4,
            generated_output_schema_version=3, harness=h.identity(), response_origin='vlm',
            metadata_mode=mode, temporal_profile_mode=profile, alias_map=mapping,
            image_ids=ids, observations=rows, sequence=self.sequence,
            manifest=dict(path='collected/manifest.json', sha256=c.digest(self.path.read_bytes())),
            raw_response=raw, parsed_output=parsed['parsed_output'], output=parsed['output'],
            model=dict(id='synthetic'), created_at='2026-01-01T00:00:00Z',
            effective_config=dict(metadata=mode, harness=h.VERSION, temporal_profile=profile),
            **tp.temporal_metadata(dict(observations=[dict(metadata=r) for r in self.rows]),
                                   [dict(metadata=r) for r in rows]))
        c.atomic_json(self.root/'inference'/(filename or mode+'.json'), result)
        return result

    def temporal_result(self, profile='on', count=2):
        return self.result(profile=profile, count=count, filename='v3-'+profile+'.json')

    def test_unique_known_physical_places_keep_every_sequence(self):
        duplicate=copy.deepcopy(self.sequence);duplicate['id']='alternate-membership'
        self.manifest['sequences'].append(duplicate)
        self.manifest['physical_locations']={r['id']:'known-site' for r in self.rows}
        c.atomic_json(self.path,self.manifest)
        catalog=app.read_catalog(self.root)
        self.assertEqual(len(catalog['locations']),1)
        self.assertEqual(len(catalog['locations'][0]['sequence_ids']),2)
        self.assertEqual({s['id'] for s in catalog['sequences']},{self.sequence['id'],'alternate-membership'})

    def test_stale_or_unrecognized_selection_stays_inside_current_place(self):
        catalog=dict(sequences=[dict(id='old-sequence',location_id='old-place'),
                                dict(id='new-sequence',location_id='new-place')])
        self.assertEqual(app.select_sequence(catalog,'new-place','old-sequence'),'new-sequence')
        self.assertEqual(app.select_sequence(catalog,'new-place','new-sequence'),'new-sequence')
        self.assertIsNone(app.select_sequence(catalog,'unrecognized','old-sequence'))

    def test_similar_names_and_coordinates_do_not_merge_distinct_locations(self):
        extra=[]
        for row in self.rows:
            other=copy.deepcopy(row);other['id']+='-other';other['location_id']='distinct-site'
            other['location_name']=self.manifest['locations'][0]['name']
            extra.append(other)
        self.manifest['images'].extend(extra)
        self.manifest['locations'].append(dict(self.manifest['locations'][0],id='distinct-site'))
        self.manifest['sequences'].append(dict(self.sequence,id='different-site',location_id='distinct-site',
                                               image_ids=[r['id'] for r in extra]))
        c.atomic_json(self.path,self.manifest)
        self.assertEqual(len(app.read_catalog(self.root)['locations']),2)

    def test_schema3_variants_and_pair_scoped_interpretation(self):
        self.temporal_result('on',count=3)
        self.temporal_result('off',count=2)
        catalog=app.read_catalog(self.root)
        a=app.make_payload(self.root,catalog,self.sequence['id'],profile='on')
        b=app.make_payload(self.root,catalog,self.sequence['id'],profile='off')
        self.assertEqual(a['pairs']['0:1']['interpretation']['image_ids'],[r['id'] for r in self.rows[:2]])
        self.assertEqual(b['pairs']['0:1']['interpretation']['image_ids'],[r['id'] for r in self.rows[:2]])
        self.assertEqual(a['sequence_profile']['observation_count'],3)
        self.assertEqual(a['comparison_profiles']['0:1']['observation_count'],2)
        # Schema 3 interpretation belongs to its exact pair, even in a shorter display sequence.
        short=copy.deepcopy(self.sequence);short['id']='short';short['image_ids']=short['image_ids'][:2]
        self.manifest['sequences'].append(short);c.atomic_json(self.path,self.manifest)
        short_payload=app.make_payload(self.root,app.read_catalog(self.root),'short',profile='on')
        self.assertIsNotNone(short_payload['pairs']['0:1']['interpretation'])
        self.assertTrue(short_payload['pairs']['0:1']['caption'])

    def test_bad_temporal_provenance_hidden_and_details_collapsed(self):
        r=self.temporal_result()
        r['temporal_profiles']['selected_window']['duration_days']=-123
        c.atomic_json(self.root/'inference/v3-on.json',r)
        catalog=app.read_catalog(self.root)
        p=app.make_payload(self.root,catalog,self.sequence['id'],profile='on')
        self.assertFalse(p['pairs'])
        self.assertTrue(p['frames'][0]['image'])
        template=Path('scripts/ui_viewer.html').read_text()
        self.assertIn('<details id="reasoning-details">',template)
        self.assertNotIn('<details open',template)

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

    def test_current_results_and_data_root_relocation(self):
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

    def test_location_journey_unions_active_photos_and_keeps_sequences(self):
        original=copy.deepcopy(self.manifest)
        self.manifest['sequences']=[dict(self.sequence,image_ids=self.sequence['image_ids'][:2]),
            dict(self.sequence,id='overlap',image_ids=self.sequence['image_ids'][1:])]
        c.atomic_json(self.path,self.manifest)
        catalog=app.read_catalog(self.root);journey=catalog['journeys'][0]
        self.assertEqual([r['id'] for r in journey['rows']],[r['id'] for r in self.rows])
        self.assertEqual(len(catalog['sequences']),2)
        self.assertEqual(app.select_sequence(catalog,journey['location_id'],None),journey['id'])
        payload=app.make_payload(self.root,catalog,journey['id'],profile='on')
        self.assertEqual(len(payload['frames']),3)
        self.assertEqual(payload['coverage']['total'],2)
        # A photograph without any internal sequence still belongs to its place.
        self.manifest['sequences']=[];c.atomic_json(self.path,self.manifest)
        self.assertEqual(len(app.read_catalog(self.root)['journeys'][0]['rows']),3)

    def test_verified_duplicate_identity_not_names_or_claimed_hashes(self):
        duplicate=copy.deepcopy(self.rows[0]);duplicate['id']='duplicate-observation'
        self.manifest['images'].append(duplicate);c.atomic_json(self.path,self.manifest)
        catalog=app.read_catalog(self.root);journey=catalog['journeys'][0]
        self.assertEqual(len(journey['rows']),3)
        self.assertIn(duplicate['id'],journey['duplicates'][self.rows[0]['id']])
        # Metadata claiming equal bytes is insufficient when the actual path differs.
        duplicate['path']=self.rows[1]['path'];c.atomic_json(self.path,self.manifest)
        self.assertEqual(len(app.read_catalog(self.root)['journeys'][0]['rows']),4)

    def test_ambiguous_chronology_is_display_order_not_capture_order(self):
        rows=[dict(id='day-b',capture=dict(value='2024-06-01',precision='day')),
              dict(id='year',capture=dict(value='2024',precision='year')),
              dict(id='day-a',capture=dict(value='2024-06-01',precision='day')),
              dict(id='unknown',capture=None)]
        ordered,notes=app.timeline_order(rows)
        self.assertEqual([r['id'] for r in ordered],['year','day-a','day-b','unknown'])
        self.assertEqual(set(notes),{r['id'] for r in rows})
        self.assertIn('not capture order',notes['day-a'])
        self.assertIn('unknown',notes['unknown'].lower())
        self.assertEqual(rows[0]['id'],'day-b')

    def test_coverage_exact_endpoints_conditions_invalid_and_missing(self):
        result=self.temporal_result('on')
        catalog=app.read_catalog(self.root);p=catalog['locations'][0]
        self.assertEqual(p['coverage']['on:on']['valid'],1)
        self.assertEqual(p['coverage']['on:on']['total'],2)
        self.assertEqual(p['coverage']['off:off']['status'],'pending')
        self.assertEqual(p['coverage']['on:on']['status'],'partial')
        # A failed second pair is distinct from missing analysis, never valid coverage.
        result.update(image_ids=[r['id'] for r in self.rows[1:]],observations=self.rows[1:],
                      alias_map=dict(zip(['I01','I02'],[r['id'] for r in self.rows[1:]])),status='invalid',
                      validation=dict(valid=False),raw_response='invalid JSON')
        c.atomic_json(self.root/'inference/failed.json',result)
        coverage=app.read_catalog(self.root)['locations'][0]['coverage']['on:on']
        self.assertEqual((coverage['valid'],coverage['invalid'],coverage['missing']),(1,1,0))
        reverse=app.coverage_for(list(reversed(self.rows)),catalog['results'],{},'on:on')
        self.assertEqual(reverse['valid'],0)

    def test_demo_ranking_uses_coverage_and_bound_semantic_review(self):
        def place(name,valid,total,quality='unreviewed'):
            return dict(id=name,name=name,coverage={'on:on':dict(valid=valid,total=total,
                fraction=valid/total,comparable=valid)},demo_quality=quality)
        ranked=app.rank_locations([place('pending',0,11),place('partial',3,11),
                                  place('questionable',4,4,'limited'),place('complete',2,2)],'on:on')
        self.assertEqual(ranked[0]['id'],'complete')
        self.assertNotEqual(ranked[0]['demo_quality'],'recommended')
        self.assertEqual(app.rank_locations([place('complete',2,2),place('reviewed',1,1,'recommended')],'on:on')[0]['id'],'reviewed')

    def test_semantic_demo_report_is_bound_to_images_and_result_bytes(self):
        self.temporal_result('on',count=3)
        catalog=app.read_catalog(self.root);place=catalog['locations'][0]
        path=self.root/'inference/v3-on.json'
        report=dict(report_type='demo_preparation',locations=[dict(physical_location_id=place['id'],
            image_ids=[r['id'] for r in self.rows],recommendation='recommended',
            reviewed_results=[dict(path=path.name,sha256=c.digest(path.read_bytes()))],limitations='Fixture demo review only')])
        c.atomic_json(self.root/'inference/demo_report.json',report)
        self.assertEqual(app.read_catalog(self.root)['locations'][0]['demo_quality'],'recommended')
        report['locations'][0]['image_ids'].reverse();c.atomic_json(self.root/'inference/demo_report.json',report)
        self.assertEqual(app.read_catalog(self.root)['locations'][0]['demo_quality'],'unreviewed')

    def test_new_intervening_photo_does_not_inherit_old_transition_coverage(self):
        self.temporal_result('on',count=3)
        row=copy.deepcopy(self.rows[0]);row['id']+='-intervening';row['path']=self.rows[1]['path']
        # Deliberately unverified duplicate claim stays visible rather than hidden.
        self.manifest['images'].append(row);c.atomic_json(self.path,self.manifest)
        catalog=app.read_catalog(self.root);place=catalog['locations'][0]
        self.assertEqual(place['coverage']['on:on']['total'],3)
        self.assertLess(place['coverage']['on:on']['valid'],2)
        payload=app.make_payload(self.root,catalog,place['journey_id'],profile='on')
        self.assertTrue(all(len(r['window_image_ids']) == 2 for r in payload['pairs'].values()))
        self.assertEqual(app.coverage_report(catalog)[0]['photographs'],4)

    def test_verified_duplicate_conflicting_dates_remain_explicit(self):
        row=copy.deepcopy(self.rows[0]);row['id']='same-bytes-conflicting-date'
        row['capture']=dict(row['capture'],value='2025-01-01')
        self.manifest['images'].append(row);c.atomic_json(self.path,self.manifest)
        journey=app.read_catalog(self.root)['journeys'][0]
        self.assertEqual(len(journey['rows']),3)
        self.assertIn('conflicting capture records',journey['chronology_notes'][self.rows[0]['id']])

    def test_nonobject_result_and_null_mode_remain_unavailable(self):
        for value in ([], None, dict(metadata_mode=None, status='invalid')):
            c.atomic_json(self.root/'inference/bad.json',value)
            catalog=app.read_catalog(self.root)
            self.assertEqual(len(catalog['journeys'][0]['rows']),3)
            self.assertFalse(catalog['results'])

    def test_data_boundary_imports_no_model_stack(self):
        code="from scripts import app; import sys; assert not {'torch','transformers','scripts.infer','scripts.vlm_adapter','scripts.research_results'} & sys.modules.keys()"
        subprocess.run([sys.executable,'-c',code],check=True,capture_output=True)

    def test_historical_results_never_fill_missing_or_invalid_current_results(self):
        old = self.legacy_temporal_result()
        self.assertTrue(historical.read_output(old))
        catalog = app.read_catalog(self.root)
        self.assertFalse(catalog['results'])
        self.assertEqual(catalog['locations'][0]['coverage']['on:on']['missing'], 2)
        current = self.result(filename='current.json')
        catalog = app.read_catalog(self.root)
        report = app.coverage_report(catalog)[0]
        self.assertNotIn('historical_coverage', report)
        self.assertEqual(report['coverage']['on:on']['valid'], 1)
        self.assertEqual(next(iter(catalog['results'].values()))['generated_schema'], 3)
        current.update(status='invalid', validation=dict(valid=False), raw_response='{')
        c.atomic_json(self.root/'inference/current.json', current)
        catalog = app.read_catalog(self.root)
        self.assertFalse(catalog['results'])
        self.assertEqual(catalog['locations'][0]['coverage']['on:on']['invalid'], 1)
        payload = self.payload()
        self.assertTrue(all(f['image'] for f in payload['frames']))
        self.assertEqual(payload['analysis_states']['0:1'], 'invalid')
        self.assertEqual(payload['analysis_states']['1:2'], 'missing')
        with self.assertRaises(ValueError): app.read_output(old)

    def test_missing_default_context_does_not_select_an_ablation(self):
        self.result(profile='off')
        self.assertFalse(self.payload()['pairs'])
        catalog = app.read_catalog(self.root)
        self.assertIn('0:1', app.make_payload(self.root, catalog, self.sequence['id'], profile='off')['pairs'])

    def test_chronology_unavailable_is_distinct_from_missing_and_invalid(self):
        self.rows[1]['capture'] = copy.deepcopy(self.rows[0]['capture'])
        c.atomic_json(self.path, self.manifest)
        catalog = app.read_catalog(self.root)
        p = app.make_payload(self.root, catalog, self.sequence['id'])
        self.assertEqual(p['analysis_states']['0:1'], 'chronology')
        self.assertEqual(p['coverage']['chronology_unresolved'], 1)
        self.assertEqual(p['coverage']['missing'], 1)


if __name__=='__main__':
    unittest.main()
