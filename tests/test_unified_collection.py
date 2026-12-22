"""Unified storage, routing, bounded additions and lossless offline migration."""
import copy
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import collect_data as c, migrate_collection as migration, infer
from tests.test_collect_data import small_config, OfflineClient, NoNetwork, ArchiveClient, diverse_config, jpeg


class UnifiedCollection(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def collect(self, config, root=None, client=None):
        with redirect_stdout(io.StringIO()):
            return c.collect(config, root or self.root, client or OfflineClient(config))

    def test_simple_cli_routes_query_to_physical_scenes(self):
        for query, count, sources, ids in (
            ('Kolkata India', 50, ['commons'], {'victoria-memorial-kolkata', 'park-street-kolkata', 'kumartuli-kolkata'}),
            ('Park Street Kolkata Christmas', 20, ['commons'], {'park-street-kolkata'}),
            ('India festivals', 100, ['commons'], {'park-street-kolkata', 'kumartuli-kolkata'})):
            config, root, preview = c.collection_args(['--query', query, '--count', str(count), '--preview'])
            jobs, searched, skipped = c.discovery_routes(config)
            self.assertEqual(config['limits']['max_images'], count)
            self.assertEqual(root, 'data')
            self.assertTrue(preview)
            self.assertEqual([x['source'] for x in searched], sources)
            self.assertEqual({subject['id'] for _, subject in jobs}, ids)
            self.assertTrue(all(x['reason'] for x in skipped))
            self.assertLess(config['limits']['max_discovery_requests'], config['limits']['max_requests'])
        config, _, _ = c.collection_args(['--count', '300'])
        self.assertEqual(len(c.discovery_routes(config)[1]), 4)
        self.assertEqual(config['elastic']['max_images_per_physical_location'], 12)
        config['elastic']['query'] = 'Unconfigured place'
        self.assertEqual(c.discovery_routes(config)[0], [])

    def test_incremental_fixed_additions_flat_storage_and_resumption(self):
        first = small_config(2)
        a = self.collect(first)
        original = json.loads(Path(a['manifest']).read_text())
        second = small_config(2, site='other')
        b = self.collect(second)
        manifest = json.loads(Path(b['manifest']).read_text())
        self.assertEqual((b['new_observations'], b['images']), (2, 4))
        self.assertEqual(manifest['images'][:2], original['images'])
        self.assertTrue(all(Path(r['path']).parent == Path('images') for r in manifest['images']))
        # Same synthetic bytes at different source IDs share files, never merge IDs.
        self.assertEqual(len(list((self.root / 'collected/images').iterdir())), 2)
        result = self.collect(first, client=NoNetwork())
        self.assertEqual((result['new_observations'], result['skipped'], result['image_requests']), (0, 2, 0))
        for sequence in original['sequences']:
            self.assertIn(sequence, manifest['sequences'])

    def test_general_balancing_and_physical_location_cap(self):
        config = diverse_config(('commons', 'loc'), images=4)
        commons = config['sources'][0]
        # Synthetic archive responses for two geographical regions and two providers.
        def records(source, subject, config, client, issues):
            name = source['source']
            rows = []
            for i in range(12):
                target = dict(id=f'{subject["id"]}-{i}')
                r = c.base_record(source, target, str(i) + subject['id'],
                    'https://upload.wikimedia.org/x.jpg' if name == 'commons' else 'https://tile.loc.gov/x.jpg',
                    c.capture(f'2000-01-{i+1:02d}', '', 'https://www.loc.gov/'), 'Creator', '', 'CC BY 4.0', 'license', 'evidence')
                r['discovery_target'] = target
                rows.append(r)
            return rows
        config['elastic']['images_per_location'] = 2
        with patch.object(c, 'discover_commons_elastic', side_effect=records), patch.object(c, 'discover_loc_elastic', side_effect=records):
            plan = c.discover_elastic(config, NoNetwork())
        self.assertEqual({r['source'] for r in plan['records'].values()}, {'commons', 'loc'})
        self.assertEqual(set(plan['report']['geographical_coverage']), {'India', 'United States'})
        existing = []
        for r in plan['records'].values():
            for i in range(6):
                existing.append(dict(r, id=r['id'] + '-' + str(i)))
        with patch.object(c, 'discover_commons_elastic', side_effect=records), patch.object(c, 'discover_loc_elastic', side_effect=records):
            next_plan = c.discover_elastic(config, NoNetwork(), dict(images=existing))
        self.assertTrue(all(x['physical_location_id'] not in {r['location_id'] for r in existing} for x in next_plan['report']['locations']))
        self.assertTrue(all(len(s['image_ids']) >= 2 for x in plan['report']['locations'] for s in x['sequences']))

    def test_discovery_budget_leaves_image_retrieval_capacity(self):
        config, _, _ = c.collection_args(['--count', '2', '--max-requests', '4'])
        class Response(io.BytesIO):
            headers = {}
            def geturl(self): return 'https://phenocam.nau.edu/test'
        class Opener:
            def open(self, request, timeout): return Response(b'{}')
        client = c.HttpClient(config, opener=Opener(), sleep=lambda _: None, clock=lambda: 0)
        client.get('https://phenocam.nau.edu/test?a')
        client.get('https://phenocam.nau.edu/test?b')
        with self.assertRaisesRegex(c.CollectionError, 'Discovery request budget'):
            client.get('https://phenocam.nau.edu/test?c')
        client.get('https://phenocam.nau.edu/test?image', image=True)
        self.assertEqual((client.metadata_requests, client.image_requests, client.requests), (2, 1, 3))

    def test_resuming_frozen_plan_rechecks_current_physical_capacity(self):
        self.collect(small_config(3))
        config = small_config(4)
        config['elastic'] = dict(max_images_per_physical_location=3)
        source = config['sources'][0]
        candidate = c.discover_phenocam(source, source['target_dates'][-1], OfflineClient(config))
        with redirect_stdout(io.StringIO()):
            result = c.collect(config, self.root, NoNetwork(), planned_records={candidate['target_key']: candidate})
        self.assertEqual((result['images'], result['new_observations'], result['image_requests']), (3, 0, 0))
        self.assertIn('Physical-location image limit', result['failures'][0]['reason'])

    def test_configured_sequence_minimum_applies_to_each_camera_year(self):
        config, _, _ = c.collection_args(['--count', '5'])
        settings = config['elastic']
        settings.update(min_observations=3, start_date='2023-01-01', end_date='2024-01-03', nearest_day_tolerance=0)
        entries = [dict(imgdate=day) for day in ('2023-01-01', '2023-01-02', '2024-01-01', '2024-01-02', '2024-01-03')]
        self.assertEqual(c.sample_dates(entries, settings, 5), ['2024-01-01', '2024-01-02', '2024-01-03'])
        settings['min_observations'] = 3.5
        with self.assertRaises(c.CollectionError):
            c.validate_config(config)

    def legacy_fixture(self):
        result = self.collect(small_config(2))
        path = Path(result['manifest'])
        manifest = json.loads(path.read_text())
        manifest.pop('storage_version')
        manifest['campaign_id'] = 'pilot'
        for i, row in enumerate(manifest['images']):
            old = path.parent / row['path']
            destination = path.parent / 'phenocam/site' / f'{i}.jpg'
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(old, destination)
            row['path'] = destination.relative_to(path.parent).as_posix()
        (path.parent / 'images').rmdir()
        c.atomic_json(path, manifest)
        samples = self.root / 'inference_test'
        samples.mkdir()
        first = manifest['images'][0]
        shutil.copyfile(path.parent / first['path'], samples / 'sample.jpg')
        duplicate = dict(first, id='legacy-sample', source='PhenoCam', path='sample.jpg', capture_time_raw=first['capture']['value'])
        body = jpeg(80)
        (samples / 'uncertain.jpg').write_bytes(body)
        extra = dict(id='uncertain-capture', source='Digitraffic', source_id='legacy-native', path='uncertain.jpg',
                     capture_time_raw=None, training_status='candidate_only; not cleared', **c.inspect_image(body, small_config(2)['limits']))
        extra.pop('extension')
        c.atomic_json(samples / 'manifest.json', dict(schema_version=1, images=[duplicate, extra], sequences=[]))
        (samples / 'contact_sheet.html').write_text('<img src="sample.jpg">')
        return manifest

    def test_migration_preserves_identity_bytes_reviews_and_portability(self):
        before = self.legacy_fixture()
        inventory = {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(migration.migrate(self.root)['retained_images'], 1)
        self.assertFalse((self.root / 'collected/images').exists())
        with patch.object(c, 'HttpClient', side_effect=AssertionError('Migration must be offline')):
            summary = migration.migrate(self.root, apply=True, retire=True)
        self.assertEqual((summary['observations'], summary['retained_images'], summary['unique_photo_files']), (2, 1, 3))
        registry = json.loads((self.root / 'collected/manifest.json').read_text())
        self.assertEqual(registry['sequences'], before['sequences'])
        self.assertEqual(registry['retained_images'][0]['training_status'], 'candidate_only; not cleared')
        self.assertFalse((self.root / 'inference_test').exists())
        for entry in registry['migration']['inventory']:
            if 'destination' in entry:
                self.assertEqual((self.root / entry['destination']).read_bytes(), inventory[entry['path']])
            else:
                self.assertEqual(registry['legacy_documents'][entry['path']]['text'].encode(), inventory[entry['path']])
        self.assertEqual(c.resolve_image(self.root, 'legacy-sample')[0]['id'], before['images'][0]['id'])
        relocated = self.root / 'moved-root'
        relocated.mkdir()
        shutil.move(self.root / 'collected', relocated / 'collected')
        self.assertEqual(len(c.load_observations(relocated / 'collected/manifest.json', sequence_id=before['sequences'][0]['id'])['observations']), 2)
        c.resolve_image(relocated, 'uncertain-capture')

    def test_migration_conflict_refuses_before_writes_and_copy_interruption_resumes(self):
        before = self.legacy_fixture()
        duplicate_root = self.root / 'elastic/conflict/collected'
        duplicate_root.mkdir(parents=True)
        row = copy.deepcopy(before['images'][0])
        shutil.copyfile(self.root / 'collected' / row['path'], duplicate_root / 'x.jpg')
        row['path'] = 'x.jpg'
        row['license'] = 'CONFLICT'
        bad = dict(before, images=[row], sequences=[])
        c.atomic_json(duplicate_root / 'manifest.json', bad)
        with self.assertRaisesRegex(c.CollectionError, 'Conflicting records'):
            migration.migrate(self.root, apply=True)
        self.assertFalse((self.root / 'collected/images').exists())
        shutil.rmtree(self.root / 'elastic')  # Only this test's synthetic conflict.
        with patch.object(c, 'atomic_json', side_effect=OSError('interrupted publication')):
            with self.assertRaises(OSError): migration.migrate(self.root, apply=True)
        self.assertTrue((self.root / 'inference_test/sample.jpg').exists())
        summary = migration.migrate(self.root, apply=True, retire=True)
        self.assertEqual(summary['observations'], 2)
        self.assertTrue(migration.migrate(self.root, apply=True, retire=True)['already_migrated'])

    def test_sequence_listing_and_all_sources_use_same_runner(self):
        first = self.collect(small_config(2))
        config, mode = infer.read_config(['--data-root', str(self.root), '--list-sequences'])
        with redirect_stdout(io.StringIO()) as output:
            infer.run(config, mode, adapter_factory=lambda _: self.fail('Model loaded'))
        self.assertEqual(len(json.loads(output.getvalue())), 1)
        config, _ = infer.read_config(['--data-root', str(self.root), '--sequence', 'all'])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(infer.run(config, True, adapter_factory=lambda _: self.fail('Model loaded')), 0)


if __name__ == '__main__':
    unittest.main()
