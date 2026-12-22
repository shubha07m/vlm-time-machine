"""Four offline groups: parsers/config, failures, reuse/storage, sequence loading."""
import contextlib
import copy
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

from scripts import collect_data as c

PILOT = Path(__file__).resolve().parents[1] / 'configs' / 'collection_pilot.json'


def jpeg(color=0):
    stream = io.BytesIO()
    Image.new('RGB', (16, 16), (color * 7 % 256, color * 3 % 256, color * 11 % 256)).save(stream, format='JPEG')
    return stream.getvalue()


def small_config(count=3, site='harvard', year=2024):
    config = json.loads(PILOT.read_text())
    source = config['sources'][0]
    source.update(location_id=site, location_name=site.title(), max_images=count,
                  metadata_url=f'https://phenocam.nau.edu/api/cameras/?Sitename__iexact={site}&format=json',
                  discovery_url=f'https://phenocam.nau.edu/api/middayimages/{site}/?format=json',
                  source_page=f'https://phenocam.nau.edu/webcam/sites/{site}/',
                  target_dates=[f'{year}-01-{n:02d}' for n in range(1, count + 1)])
    config['sources'] = [source]
    config['limits'].update(max_images=count, max_image_bytes=4096, max_metadata_bytes=4096,
                            max_download_bytes=200000, max_data_bytes=250000,
                            max_pixels=1000, min_short_edge=8)
    return config


class OfflineClient:
    """No sockets: synthetic camera metadata and tiny generated photographs."""
    def __init__(self, config):
        self.source = config['sources'][0]
        self.image_requests = self.transferred = 0
        self.calls = []

    def json(self, url):
        self.calls.append(url)
        s = self.source
        if url == s['metadata_url']:
            return {'results': [{'Sitename': s['location_id'], 'Lat': 1, 'Lon': 2, 'utc_offset': 0,
                                 'sitemetadata': {'site_acknowledgements': 'Fixture credit'}}]}
        return [{'imgdate': day, 'imgpath': f'/data/archive/{s["location_id"]}/{day[:4]}/{day[5:7]}/{s["location_id"]}_{day.replace("-", "_")}_120000.jpg'} for day in s['target_dates']]

    def get(self, url, *, image=False):
        self.calls.append(url)
        assert image
        self.image_requests += 1
        data = jpeg(int(Path(url).name.split('_')[-2]))
        self.transferred += len(data)
        return data


class NoNetwork:
    blocked = set()
    image_requests = transferred = 0
    def __getattr__(self, name):
        raise AssertionError('Unexpected network/discovery: ' + name)


class TemporaryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def run_collect(self, config, root, client):
        with contextlib.redirect_stdout(io.StringIO()):
            return c.collect(config, root, client)


class ParsingAndConfiguration(TemporaryTest):
    def test_parameters_are_configuration_only(self):
        config = small_config(25, 'offline-other-site', 2023)
        file = self.base / 'config.json'
        file.write_text(json.dumps(config))
        loaded = c.read_config(file)
        result = self.run_collect(loaded, self.base / 'changed-root', OfflineClient(loaded))
        self.assertEqual((result['downloaded'], result['failed']), (25, 0))
        manifest = json.loads(Path(result['manifest']).read_text())
        self.assertEqual(manifest['locations'][0]['id'], 'offline-other-site')
        self.assertEqual(manifest['images'][0]['capture']['value'], '2023-01-01')
        self.assertEqual(manifest['image_limits']['max_image_bytes'], 4096)
        self.assertEqual(manifest['image_limits']['min_short_edge'], 8)
        self.assertEqual(len(c.load_observations(result['manifest'], location_id='offline-other-site')['observations']), 25)
        limited = small_config(1, 'different-site', 2022)
        limited['limits']['max_data_bytes'] = 1
        self.assertEqual(self.run_collect(limited, self.base / 'tiny-budget', OfflineClient(limited))['failed'], 1)

    def test_pheno_identity_and_nearest_date(self):
        config = small_config(1)
        s = config['sources'][0]
        client = OfflineClient(config)
        self.assertEqual(c.discover_phenocam(s, '2024-01-03', client)['capture']['value'], '2024-01-01')
        with self.assertRaises(c.CollectionError):
            c.discover_phenocam(s, '2024-02-01', client)
        with patch.object(client, 'json', return_value={'results': [{'Sitename': 'wrong'}]}):
            with self.assertRaises(c.CollectionError):
                c.discover_phenocam(s, '2024-01-01', client)

    def test_nps_caption_belongs_to_its_image(self):
        s = json.loads(PILOT.read_text())['sources'][1]
        a, b = s['items'][:2]
        body = '<div class="ImageComparison">' + ''.join(f'<img src="{x["download_url"]}">' for x in [a, b])
        body += '<div class="ImageComparison__Caption col-sm-6">Swiftcurrent August 5, 2015 Credit: USGS McKeon</div>'
        body += '<div class="ImageComparison__Caption col-sm-6">Swiftcurrent August 30, 2025 Credit: NPS Lombardi</div>'
        class Client:
            def text(self, _): return body
        self.assertEqual(c.discover_nps(s, b, Client())['capture']['value'], b['capture_date'])
        bad = dict(b, capture_date=a['capture_date'])
        with self.assertRaises(c.CollectionError):
            c.discover_nps(s, bad, Client())

    def test_loc_year_is_not_indexing_day(self):
        s = json.loads(PILOT.read_text())['sources'][2]; t = s['items'][0]
        data = {'item': {'id': f'https://www.loc.gov/item/{t["item_id"]}/', 'date': '1915-01-01',
                         'created_published': ['1915.'], 'rights_information': 'No known restrictions; Harris & Ewing'},
                'resources': [{'files': [[{'mimetype': 'image/jpeg', 'width': 1024,
                                           'url': 'https://tile.loc.gov/storage-services/service/pnp/hec/07000/07003v.jpg'}]]}]}
        class Client:
            def json(self, _): return data
        row = c.discover_loc(s, t, Client())
        self.assertEqual((row['capture']['value'], row['capture']['precision']), ('1915', 'year'))
        data['item']['created_published'] = ['1915 January.']
        with self.assertRaises(c.CollectionError): c.discover_loc(s, t, Client())

    def test_commons_revision_and_photo_rights(self):
        s = json.loads(PILOT.read_text())['sources'][3]; t = s['items'][0]
        revision = int(t['reviewed_revision_url'].split('=')[-1])
        info = {'thumburl': 'https://upload.wikimedia.org/example.jpg', 'thumbwidth': 1280,
                'extmetadata': {k: {'value': v} for k, v in {'LicenseShortName': t['expected_license'],
                               'DateTimeOriginal': t['expected_capture_date'], 'LicenseUrl': 'https://creativecommons.org/licenses/by-sa/3.0/', 'Credit': 'Own work'}.items()}}
        page = {'title': 'File:Example photo.jpg', 'revisions': [{'revid': revision}], 'imageinfo': [info]}
        class Client:
            def json(self, _): return {'query': {'pages': {str(t['page_id']): page}}}
        self.assertEqual(c.discover_commons(s, t, Client())['license'], t['expected_license'])
        self.assertEqual(c.discover_commons(s, t, Client())['title'], 'File:Example photo.jpg')
        info['extmetadata']['LicenseShortName']['value'] = 'Public domain'
        with self.assertRaises(c.CollectionError): c.discover_commons(s, t, Client())
        info['extmetadata']['LicenseShortName']['value'] = t['expected_license']
        page['revisions'][0]['revid'] += 1
        with self.assertRaises(c.CollectionError): c.discover_commons(s, t, Client())


class Response(io.BytesIO):
    headers = {'Content-Encoding': 'identity'}
    def geturl(self): return 'https://phenocam.nau.edu/test'


class Opener:
    def __init__(self, responses): self.responses, self.calls = list(responses), 0
    def open(self, *args, **kwargs):
        self.calls += 1
        value = self.responses.pop(0)
        if isinstance(value, Exception): raise value
        return Response(value)


class FailureHandling(TemporaryTest):
    def test_transient_retry_is_bounded_and_429_stops(self):
        config = small_config(1)
        opener = Opener([TimeoutError('temporary'), b'{}'])
        client = c.HttpClient(config, opener=opener, sleep=lambda _: None, clock=lambda: 0)
        self.assertEqual(client.json('https://phenocam.nau.edu/test'), {})
        self.assertEqual(opener.calls, 2)
        opener = Opener([TimeoutError('fail')] * 3)
        client = c.HttpClient(config, opener=opener, sleep=lambda _: None, clock=lambda: 0)
        with self.assertRaises(c.CollectionError): client.get('https://phenocam.nau.edu/test')
        self.assertEqual(opener.calls, 3)
        opener = Opener([HTTPError('https://phenocam.nau.edu/test', 429, 'slow', {'Retry-After': '120'}, None)])
        client = c.HttpClient(config, opener=opener, sleep=lambda _: None)
        for _ in range(2):
            with self.assertRaises(c.CollectionError): client.get('https://phenocam.nau.edu/test')
        self.assertEqual(opener.calls, 1)

    def test_bad_images_bodies_and_paths_fail(self):
        config = small_config(1)
        with self.assertRaises(c.CollectionError): c.inspect_image(b'<html>challenge</html>', config['limits'])
        with self.assertRaises(c.CollectionError): c.inspect_image(jpeg()[:-20], config['limits'])
        client = c.HttpClient(config, opener=Opener([b'x' * 4097]), sleep=lambda _: None)
        with self.assertRaises(c.CollectionError): client.get('https://phenocam.nau.edu/test')
        client = c.HttpClient(config, opener=Opener([b'{"error": {"code":"busy"}}']), sleep=lambda _: None)
        with self.assertRaises(c.CollectionError): client.json('https://phenocam.nau.edu/test')
        limited = copy.deepcopy(config)
        limited['limits']['max_download_bytes'] = 20
        client = c.HttpClient(limited, opener=Opener([b'x' * 30]), sleep=lambda _: None)
        with self.assertRaises(c.CollectionError): client.get('https://phenocam.nau.edu/test')
        with self.assertRaises(c.CollectionError): client.get('https://phenocam.nau.edu/another')
        self.assertEqual(client.opener.calls, 1)
        with self.assertRaises(c.CollectionError): c.within(self.base, self.base / '../escape')
        (self.base / 'link').symlink_to(self.base.parent, target_is_directory=True)
        with self.assertRaises(c.CollectionError): c.within(self.base, self.base / 'link/escape')
        with self.assertRaises(c.CollectionError): c.allowed_url('https://unapproved.invalid/a.jpg')


class ReuseAndStorage(TemporaryTest):
    def test_second_run_reuses_without_any_http(self):
        config = small_config(3); root = self.base / 'data'
        first = self.run_collect(config, root, OfflineClient(config))
        before = json.loads(Path(first['manifest']).read_text())
        before['sequences'][0].update(review_status='accepted', reviewer='test', reviewed_at='2026-12-21')
        before['images'][0].update(training_status='approved', training_review={
            'status': 'approved', 'reviewer': 'fixture', 'reviewed_at': '2026-12-21', 'evidence': 'Synthetic fixture'})
        before['images'][1]['training_status'] = 'rejected'
        c.atomic_json(Path(first['manifest']), before)
        second = self.run_collect(config, root, NoNetwork())
        after = json.loads(Path(second['manifest']).read_text())
        self.assertEqual((second['skipped'], second['image_requests'], second['failed']), (3, 0, 0))
        self.assertEqual([r['id'] for r in before['images']], [r['id'] for r in after['images']])
        self.assertEqual(after['sequences'][0]['review_status'], 'accepted')
        self.assertEqual(after['images'], before['images'])
        changed = copy.deepcopy(config)
        changed['limits']['max_data_bytes'] = 1
        with self.assertRaises(c.CollectionError):
            self.run_collect(changed, root, NoNetwork())

    def test_v1_samples_are_referenced_unchanged(self):
        config = small_config(1); fresh = self.base / 'fresh'
        result = self.run_collect(config, fresh, OfflineClient(config))
        row = json.loads(Path(result['manifest']).read_text())['images'][0]
        root = self.base / 'reuse'; samples = root / 'inference_test'; samples.mkdir(parents=True)
        body = (fresh / 'collected' / row['path']).read_bytes()
        (samples / 'original.jpg').write_bytes(body)
        old = dict(row, source='PhenoCam', capture_time_raw=row['capture']['value'], path='original.jpg')
        (samples / 'manifest.json').write_text(json.dumps({'schema_version': 1, 'images': [old]}))
        old_manifest = (samples / 'manifest.json').read_bytes()
        reused = self.run_collect(config, root, NoNetwork())
        new = json.loads(Path(reused['manifest']).read_text())['images'][0]
        self.assertEqual((reused['reused'], reused['failed']), (1, 0))
        self.assertEqual(Path(new['path']).parent, Path('images'))
        self.assertEqual(new['id'], row['id'])
        self.assertEqual((samples / 'manifest.json').read_bytes(), old_manifest)
        self.assertEqual((samples / 'original.jpg').read_bytes(), body)
        moved = self.base / 'moved'; shutil.move(root, moved)
        self.assertEqual(len(c.load_observations(moved / 'collected/manifest.json', location_id='harvard')['observations']), 1)

    def test_atomic_replacement_preserves_previous_json_on_failure(self):
        path = self.base / 'manifest.json'; path.write_text('{"old":true}\n')
        with patch.object(c.os, 'replace', side_effect=OSError('write failed')):
            with self.assertRaises(OSError): c.atomic_json(path, {'new': True})
        self.assertEqual(json.loads(path.read_text()), {'old': True})
        self.assertEqual(list(self.base.glob('*.part')), [])


class SequencesAndLoading(TemporaryTest):
    def test_chronology_direct_loading_and_duplicate_bytes(self):
        config = small_config(3); config['sources'][0]['target_dates'].reverse()
        result = self.run_collect(config, self.base / 'data', OfflineClient(config))
        manifest = json.loads(Path(result['manifest']).read_text())
        sequence = manifest['sequences'][0]
        bundle = c.load_observations(result['manifest'], sequence_id=sequence['id'])
        self.assertEqual([r['metadata']['capture']['value'] for r in bundle['observations']], ['2024-01-01', '2024-01-02', '2024-01-03'])
        self.assertTrue(all(r['image'].mode == 'RGB' for r in bundle['observations']))
        self.assertEqual(sequence['alignment_basis'], 'provisional_source_assessment')
        self.assertEqual(sequence['review_status'], 'pending')
        self.assertTrue(all(r['training_status'] == 'hold' for r in manifest['images']))
        rows = manifest['images']
        rows[1]['sha256'] = rows[0]['sha256']
        sequences, _ = c.build_sequences(rows, {})
        self.assertEqual(len(sequences[0]['image_ids']), 2)
        rows[2]['capture'] = rows[1]['capture']
        self.assertFalse(c.build_sequences(rows, {})[0])



ELASTIC = PILOT.with_name('collection.json')


def elastic_config(images=6, locations=2):
    config = json.loads(ELASTIC.read_text())
    config['sources'] = [x for x in config['sources'] if x['source'] == 'phenocam']
    config['elastic'].update(start_date='2024-01-01', end_date='2024-12-31', interval_days=30, max_catalog_pages=20, max_candidates=100)
    config['limits'].update(max_images=images, max_image_bytes=4096, max_pixels=1000,
                            min_short_edge=8, max_data_bytes=2000000)
    config['elastic'].update(max_locations=locations, images_per_location=3)
    return config


class ElasticClient:
    """Synthetic API pages/indexes; every image request remains in memory."""
    def __init__(self, sites=40, fail_image=False):
        self.image_requests = self.transferred = 0
        self.calls, self.blocked = [], set()
        self.fail_image = fail_image
        self.cameras = [dict(Sitename=f'camera{i:02d}', Lat=30 + i / 10, Lon=-100,
                             sitemetadata={'site_acknowledgements': 'Fixture acknowledgement'}) for i in range(sites)]

    def json(self, url):
        self.calls.append(url)
        if '/api/cameras/' in url:
            if 'page=2' in url:
                return dict(results=self.cameras[20:], next=None)
            return dict(results=self.cameras[:20] + self.cameras[:1],
                        next='https://phenocam.nau.edu/api/cameras/?page=2&format=json')
        site = url.split('/middayimages/')[1].split('/')[0]
        days = [(c.date(2024, 1, 1) + c.timedelta(days=30 * i)).isoformat() for i in range(13)]
        return [dict(imgdate=day, imgpath=f'/data/archive/{site}/{day[:4]}/{day[5:7]}/{site}_{day.replace("-", "_")}_120000.jpg') for day in days]

    def get(self, url, *, image=False):
        assert image
        self.image_requests += 1
        if self.fail_image:
            self.fail_image = False
            raise c.CollectionError('Synthetic transient image failure')
        data = jpeg(int(Path(url).name.split('_')[-3]) + int(Path(url).name.split('_')[0][-2:]) * 17)
        self.transferred += len(data)
        return data


class ElasticCollection(TemporaryTest):
    def test_official_http_pagination_keeps_all_requests_https(self):
        base = 'https://phenocam.nau.edu/api/cameras/?format=json'
        # Exact next link returned by the live HTTPS catalogue (1096 camera records).
        returned = 'http://phenocam.nau.edu/api/cameras/?format=json&limit=10&offset=10'
        secure = returned.replace('http:', 'https:', 1)
        class Client(ElasticClient):
            def json(self, url):
                c.allowed_url(url)  # No HTTP request may reach the client.
                if '/api/cameras/' in url:
                    self.calls.append(url)
                    return (dict(results=self.cameras[:1], next=returned) if url == base
                            else dict(results=self.cameras[1:2], next=None))
                return super().json(url)
        client = Client()
        report = c.elastic(elastic_config(), self.base / 'preview', preview=True, client=client)
        self.assertEqual(report['proposed_locations'], 2)
        self.assertIn(secure, client.calls)
        self.assertNotIn(returned, client.calls)
        self.assertEqual(client.image_requests, 0)
        self.assertEqual(c.phenocam_catalog_url(base, '?format=json&limit=10&offset=10'), secure)
        for rejected in (returned, 'https://evil.invalid/api/cameras/',
                         'http://phenocam.nau.edu:8000/api/cameras/',
                         'http://user:password@phenocam.nau.edu/api/cameras/',
                         'http://phenocam.nau.edu/data/archive/example.jpg',
                         'https://phenocam.nau.edu/api/cameras/#fragment',
                         'https://www.nps.gov/api/cameras/'):
            with self.subTest(rejected=rejected), self.assertRaises(c.CollectionError):
                if rejected == returned:
                    c.allowed_url(rejected)  # Global HTTPS validation remains strict.
                else:
                    c.phenocam_catalog_url(base, rejected)
        with self.assertRaises(c.CollectionError):
            c.ProviderRedirects().redirect_request(c.Request(base), None, 302, '', {}, returned)

    def test_sizes_preview_and_diversity(self):
        for size, sites in ((100, 10), (300, 30)):
            config = elastic_config(size, sites)
            config['elastic']['images_per_location'] = 10
            client = ElasticClient()
            root = self.base / str(size)
            report = c.elastic(config, root, preview=True, client=client)
            self.assertEqual((report['proposed_images'], report['proposed_locations']), (size, sites))
            self.assertEqual(client.image_requests, 0)
            self.assertFalse(root.exists())
            self.assertEqual(len({x['location_id'] for x in report['locations']}), sites)
            self.assertTrue(all(len(s['image_ids']) >= 2 for x in report['locations'] for s in x['sequences']))
            self.assertIsNone(report['estimated_image_bytes'])
            self.assertEqual(report['image_bytes_upper_bound'], size * 4096)

    def test_sampling_duplicates_precision_and_limits(self):
        settings = elastic_config()['elastic']
        entries = ElasticClient().json('https://phenocam.nau.edu/api/middayimages/camera00/?format=json')
        dates = c.sample_dates(entries + entries, settings, 10)
        self.assertEqual(len(dates), len(set(dates)))
        self.assertEqual(dates[0], '2024-01-01')
        self.assertEqual(c.sample_dates(entries, settings, 1), [])
        settings.update(start_date='2024-01-02', end_date='2024-02-02', nearest_day_tolerance=2)
        self.assertEqual(c.sample_dates(entries, settings, 3), [])  # No out-of-range fallback date.
        config = elastic_config(5, 10)
        report = c.elastic(config, self.base / 'preview', preview=True, client=ElasticClient())
        self.assertEqual(report['proposed_images'], 5)
        self.assertEqual(report['proposed_locations'], 2)
        config['elastic']['min_location_distance_km'] = 10000
        report = c.elastic(config, self.base / 'preview', preview=True, client=ElasticClient())
        self.assertEqual(report['proposed_locations'], 1)
        self.assertGreater(report['shortfall'], 0)

    def test_frozen_plan_recovery_and_manifest_loading(self):
        config = elastic_config()
        root = self.base / 'campaign'
        with contextlib.redirect_stdout(io.StringIO()):
            first = c.elastic(config, root, client=ElasticClient(fail_image=True))
        self.assertEqual(first['failed'], 1)
        plan = json.loads((root / 'collected/manifest.json').read_text())['collection_requests']
        class ImagesOnly(ElasticClient):
            def json(self, url): raise AssertionError('Frozen plan must avoid rediscovery')
        client = ImagesOnly()
        with contextlib.redirect_stdout(io.StringIO()):
            second = c.elastic(config, root, client=client)
        self.assertEqual((second['downloaded'], second['skipped'], second['failed']), (1, 5, 0))
        self.assertEqual(json.loads((root / 'collected/manifest.json').read_text())['collection_requests'], plan)
        manifest = json.loads(Path(second['manifest']).read_text())
        self.assertEqual(manifest['schema_version'], 2)
        for sequence in manifest['sequences']:
            bundle = c.load_observations(second['manifest'], sequence_id=sequence['id'])
            self.assertGreaterEqual(len(bundle['observations']), 2)
            self.assertTrue(all(x['metadata']['training_status'] == 'hold' for x in bundle['observations']))
        with contextlib.redirect_stdout(io.StringIO()):
            third = c.elastic(config, root, client=NoNetwork())
        self.assertEqual((third['skipped'], third['image_requests']), (6, 0))
        config['limits']['max_images'] = 100
        report = c.elastic(config, root, preview=True, client=ElasticClient())
        self.assertFalse(report['saved_plan'])

    def test_budget_shortfall_and_pilot_protection(self):
        config = elastic_config()
        config['limits']['max_data_bytes'] = 1
        with contextlib.redirect_stdout(io.StringIO()):
            result = c.elastic(config, self.base / 'budget', client=ElasticClient())
        self.assertEqual(result['images'], 0)
        self.assertEqual(result['failed'], 6)
        config['limits']['max_data_bytes'] = 2000000
        with contextlib.redirect_stdout(io.StringIO()):
            recovered = c.elastic(config, self.base / 'budget', client=ElasticClient())
        self.assertEqual((recovered['failed'], recovered['images']), (0, 6))
        root = self.base / 'pilot'
        (root / 'collected').mkdir(parents=True)
        (root / 'collected/manifest.json').write_text('{"campaign_id":"pilot-001"}')
        with self.assertRaises(c.CollectionError): c.elastic(config, root, client=NoNetwork())
        self.assertFalse((root / 'collection_plan.json').exists())

    def test_pagination_failures_and_bounds(self):
        config = elastic_config(300, 30)
        config['elastic'].update(max_catalog_pages=1, max_candidates=2, images_per_location=10)
        plan = c.discover_elastic(config, ElasticClient())
        self.assertTrue(any('truncated' in i['reason'] for i in plan['report']['issues']))
        self.assertEqual(plan['report']['proposed_images'], 20)
        class Broken(ElasticClient):
            def json(self, url):
                if 'middayimages' in url:
                    raise c.CollectionError('Fixture unavailable')
                return super().json(url)
        plan = c.discover_elastic(config, Broken())
        self.assertEqual(plan['report']['proposed_images'], 0)
        self.assertEqual(sum(i['reason'] == 'Fixture unavailable' for i in plan['report']['issues']), 2)
        class Loop(ElasticClient):
            def json(self, url): return dict(results=[], next=url)
        config['elastic']['max_catalog_pages'] = 2
        self.assertTrue(any('Repeated' in i['reason'] for i in c.discover_elastic(config, Loop())['report']['issues']))

    def test_cli_and_configuration(self):
        for size, count in ((100, 10), (300, 30)):
            config, root, preview = c.collection_args(['--mode', 'elastic', '--source', 'phenocam',
                '--max-images', str(size), '--max-locations', str(count), '--images-per-location', '10',
                '--data-root', '/tmp/portable-campaign', '--start-date', '2024-01-01',
                '--end-date', '2024-12-31', '--interval-days', '30', '--max-data-bytes', '1000000', '--preview'])
            self.assertEqual(config['limits']['max_images'], size)
            self.assertEqual(config['elastic']['max_locations'], count)
            self.assertEqual(root, '/tmp/portable-campaign')
            self.assertTrue(preview)
        fixed, _, preview = c.collection_args(['--config', str(PILOT)])
        self.assertEqual(fixed, json.loads(PILOT.read_text()))
        self.assertFalse(preview)
        for args in (['--count', '0'], ['--mode', 'fixed', '--source', 'commons'],
                     ['--mode', 'elastic', '--images-per-location', '1'],
                     ['--mode', 'elastic', '--interval-days', '0']):
            with self.assertRaises(c.CollectionError): c.collection_args(args)

    def test_rate_limit_stops_discovery_before_images(self):
        class RateLimited(ElasticClient):
            def json(self, url):
                if 'middayimages' in url:
                    self.blocked.add('phenocam')
                    raise c.CollectionError('phenocam: HTTP 429')
                return super().json(url)
        client = RateLimited()
        root = self.base / 'limited'
        report = c.elastic(elastic_config(), root, preview=True, client=client)
        self.assertEqual(report['image_requests'], 0)
        self.assertIn('429', report['issues'][0]['reason'])
        self.assertFalse(root.exists())
        with self.assertRaises(c.CollectionError): c.elastic(elastic_config(), root, client=RateLimited())


def diverse_config(names=('commons',), images=4):
    config = json.loads((PILOT.parent / 'collection.json').read_text())
    config['sources'] = [s for s in config['sources'] if s['source'] in names]
    config['limits'].update(max_images=images, max_image_bytes=4096, min_short_edge=8, max_pixels=1000)
    config['elastic'].update(max_catalog_pages=2, max_candidates=4, images_per_location=2)
    config['elastic']['subjects'] = config['elastic']['subjects'][:3]
    return config


def commons_page(identity=1, day='2014-12-20', name='Victoria Memorial'):
    wiki = '{{Information\n|description=' + name + '\n|date=' + day + '\n|source={{own}}\n}}\n{{self|cc-by-sa-4.0}}'
    meta = {k: {'value': v} for k, v in dict(DateTimeOriginal=day, LicenseShortName='CC BY-SA 4.0',
        LicenseUrl='https://creativecommons.org/licenses/by-sa/4.0/', Artist='Photographer',
        Credit='Own work', ImageDescription=name + ' source narrative').items()}
    return dict(pageid=identity, title='File:' + name + str(identity) + '.jpg',
        revisions=[dict(revid=100 + identity, slots={'main': {'*': wiki}})],
        imageinfo=[dict(mime='image/jpeg', thumbwidth=1280, thumburl=f'https://upload.wikimedia.org/{identity}.jpg',
                       descriptionurl=f'https://commons.wikimedia.org/wiki/File:{identity}.jpg', extmetadata=meta)])


class ArchiveClient:
    image_requests = transferred = 0
    def __init__(self):
        self.blocked, self.calls = set(), []
    def json(self, url):
        self.calls.append(url)
        params = c.parse_qs(c.urlsplit(url).query)
        name = 'Park Street' if 'Mother Teresa' in params.get('gcmtitle', [''])[0] else 'Victoria Memorial'
        offset = 10 if name == 'Park Street' else 0
        if not any(k in params for k in ('gcmcontinue', 'gsroffset')):
            pages = [commons_page(1 + offset, name=name)]
            continuation = ({'gcmcontinue': 'next', 'continue': 'gcmcontinue||'} if 'gcmtitle' in params
                            else {'gsroffset': 10, 'continue': 'gsroffset||'})
        else:
            pages = [commons_page(1 + offset, name=name), commons_page(2 + offset, '2014-12-25', name)]
            continuation = {}
        return dict(query={'pages': {str(p['pageid']): p for p in pages}}, **({'continue': continuation} if continuation else {}))
    def get(self, url, *, image=False):
        assert image
        self.image_requests += 1
        data = jpeg(int(Path(c.urlsplit(url).path).stem))
        self.transferred += len(data)
        return data


class DiverseCollection(TemporaryTest):
    def test_commons_live_shape_pagination_limits_and_context(self):
        config, client = diverse_config(), ArchiveClient()
        root = self.base / 'preview'
        report = c.elastic(config, root, preview=True, client=client)
        self.assertEqual((report['proposed_images'], report['proposed_locations']), (4, 2))
        self.assertEqual(client.image_requests, 0)
        self.assertFalse(root.exists())
        self.assertEqual(len(client.calls), 4)
        self.assertEqual(report['locations'][0]['dates'], ['2014-12-20', '2014-12-25'])
        config['limits']['max_images'] = 2
        plan = c.discover_elastic(config, ArchiveClient())
        self.assertEqual(len(plan['records']), 2)
        row = next(iter(plan['records'].values()))
        self.assertEqual(row['contextual_text'][0]['kind'], 'source_description')
        self.assertEqual(row['training_status'], 'hold')
        self.assertIn('oldid=', row['source_revision_url'])
        source = plan['expanded_config']['sources'][0]
        self.assertEqual(row['selection_signature'], c.selection_signature(source, source['items'][0]))

    def test_commons_rejects_ambiguous_dates_rights_and_wrong_subject(self):
        config = diverse_config()
        source = dict(config['sources'][0], location_id='victoria', location_name='Victoria Memorial')
        subject = config['elastic']['subjects'][0]
        for change in ('date', 'rights', 'artwork', 'own', 'subject', 'disagreement'):
            page = commons_page()
            wiki = page['revisions'][0]['slots']['main']
            if change == 'date': page['imageinfo'][0]['extmetadata']['DateTimeOriginal']['value'] = 'circa 2014'
            if change == 'rights': wiki['*'] = wiki['*'].replace('cc-by-sa-4.0', 'PD-old')
            if change == 'artwork': wiki['*'] += '{{Artwork|other work}}'
            if change == 'own': wiki['*'] = wiki['*'].replace('{{own}}', 'Unknown archive')
            if change == 'subject': page['title'] = 'File:Other.jpg'; page['imageinfo'][0]['extmetadata']['ImageDescription']['value'] = 'Other place'
            if change == 'disagreement': wiki['*'] = wiki['*'].replace('2014-12-20', '2015-12-20')
            with self.subTest(change=change), self.assertRaises(c.CollectionError):
                c.commons_candidate(source, subject, page, source['api_url'])
        for raw, precision in (('1910', 'year'), ('2014-12', 'month')):
            row = c.commons_candidate(source, subject, commons_page(day=raw), source['api_url'])
            self.assertEqual(row['capture']['precision'], precision)
            self.assertEqual(row['capture']['value'], raw)

    def test_archive_sampling_disjoint_precision_and_event_intervals(self):
        settings = diverse_config()['elastic']
        rows = [dict(id=str(i), capture=c.capture(d, d, 'https://www.loc.gov/'))
                for i, d in enumerate(('1910', '1910-06', '1911', '2014-12-20', '2014-12-25', '2014-12-25'))]
        chosen = c.archive_sample(rows, settings, 10)
        self.assertEqual([r['capture']['value'] for r in chosen], ['1910', '1911', '2014-12-20', '2014-12-25'])
        settings.update(start_date='2014-12-01', end_date='2014-12-31', interval_days=7)
        self.assertEqual(c.archive_sample(rows, settings, 10), [])

    def test_source_failure_does_not_block_others(self):
        config = diverse_config(('phenocam', 'commons'))
        config['sources'].reverse()
        class Client(ArchiveClient):
            def json(self, url):
                if 'phenocam' in url:
                    self.blocked.add('phenocam')
                    raise c.CollectionError('phenocam: HTTP 429; Retry-After=300')
                return super().json(url)
        client = Client()
        plan = c.discover_elastic(config, client)
        self.assertEqual(len(plan['records']), 4)
        self.assertTrue(any('429' in i['reason'] for i in plan['report']['issues']))
        self.assertEqual(client.image_requests, 0)

    def test_archive_resume_loader_and_no_context_in_model_messages(self):
        from scripts import infer, vlm_harness
        config = diverse_config(images=2)
        root = self.base / 'collection'
        with contextlib.redirect_stdout(io.StringIO()):
            result = c.elastic(config, root, client=ArchiveClient())
        self.assertEqual((result['downloaded'], result['failed']), (2, 0))
        saved = json.loads((root / 'collected/manifest.json').read_text())['collection_requests']
        with contextlib.redirect_stdout(io.StringIO()):
            result = c.elastic(config, root, client=NoNetwork())
        self.assertEqual((result['skipped'], result['image_requests']), (2, 0))
        self.assertEqual(json.loads((root / 'collected/manifest.json').read_text())['collection_requests'], saved)
        sequence_id = json.loads(Path(result['manifest']).read_text())['sequences'][0]['id']
        bundle = c.load_observations(result['manifest'], sequence_id=sequence_id)
        for mode in ('on', 'off'):
            inference_config, _ = infer.read_config(['--metadata', mode])
            selected, _, messages = infer.prepare_request(bundle, inference_config)
            text = '\n'.join(b['text'] for m in messages for b in m['content'] if b['type'] == 'text')
            self.assertNotIn('source narrative', text)
            self.assertIn('contextual_text', selected[0]['metadata'])
            self.assertTrue(all(not b['image'].info for m in messages for b in m['content'] if b['type'] == 'image'))
        self.assertEqual(bundle['observations'][0]['metadata']['training_status'], 'hold')

    def test_preferences_cli_and_broad_city_does_not_make_a_sequence(self):
        args = ['--config', str(PILOT.parent / 'collection.json'), '--source', 'commons,loc',
                '--country', 'India', '--region', 'West Bengal', '--city', 'Kolkata', '--max-requests', '12', '--preview']
        config, _, _ = c.collection_args(args)
        self.assertEqual([s['source'] for s in config['sources']], ['commons', 'loc'])
        self.assertEqual(config['limits']['max_requests'], 12)
        report = c.elastic(config, self.base / 'p', preview=True, client=ArchiveClient())
        self.assertEqual(report['proposed_locations'], 2)
        config['elastic']['subjects'] = []
        client = ArchiveClient()
        self.assertEqual(c.discover_elastic(config, client)['report']['proposed_images'], 0)
        self.assertEqual(client.calls, [])
        config, _, _ = c.collection_args(args + ['--query', 'Howrah Bridge'])
        self.assertEqual(config['elastic']['query'], 'Howrah Bridge')
        city_config, _, _ = c.collection_args(args + ['--query', 'Kolkata'])
        self.assertEqual(len(c.discovery_routes(city_config)[0]), 3)
        searched = diverse_config(images=2)
        searched['elastic']['query'] = 'Victoria Memorial'
        client = ArchiveClient()
        self.assertEqual(len(c.discover_elastic(searched, client)['records']), 2)
        self.assertIn('gcmtitle=', client.calls[0])
        self.assertIn('gcmcontinue=', client.calls[1])
        for value in (0, -1, True):
            config['limits']['max_requests'] = value
            with self.assertRaises(c.CollectionError): c.validate_config(config)

    def test_request_budget_counts_retries_and_cache_does_not_use_budget(self):
        config = diverse_config()
        config['limits']['max_requests'] = 1
        class SuccessOpener:
            calls = 0
            def open(self, request, timeout):
                self.calls += 1
                return Response(b'{}')
        opener = SuccessOpener()
        client = c.HttpClient(config, opener=opener, sleep=lambda _: None)
        url = 'https://phenocam.nau.edu/test'
        self.assertEqual(client.json(url), {})
        self.assertEqual(client.json(url), {})
        with self.assertRaisesRegex(c.CollectionError, 'request limit'):
            client.json(url + '?other')
        self.assertEqual(opener.calls, 1)
        self.assertEqual(client.requests, 1)
        failing = Opener([TimeoutError('retry')])
        client = c.HttpClient(config, opener=failing, sleep=lambda _: None)
        with self.assertRaisesRegex(c.CollectionError, 'request limit'):
            client.json(url)
        self.assertEqual(failing.calls, 1)

    def test_planned_sample_reuse_preserves_new_context(self):
        config = diverse_config(images=2)
        config['limits']['max_pixels'] = 50000
        plan = c.discover_elastic(config, ArchiveClient())
        root = self.base / 'reuse'
        samples = root / 'inference_test'
        samples.mkdir(parents=True)
        originals = []
        for index, row in enumerate(plan['records'].values()):
            stream = io.BytesIO()
            Image.new('RGB', (1280, 16), (index * 100, 0, 0)).save(stream, format='JPEG')
            body = stream.getvalue()
            path = f'{index}.jpg'
            (samples / path).write_bytes(body)
            details = c.inspect_image(body, config['limits'])
            old = dict(row, source='Wikimedia Commons', capture_time_raw=row['capture']['value'],
                       path=path, retrieved_at=c.now(), **{k: details[k] for k in ('bytes', 'sha256', 'width', 'height')})
            old.pop('contextual_text')
            originals.append(old)
        sample_manifest = samples / 'manifest.json'
        sample_manifest.write_text(json.dumps(dict(schema_version=1, images=originals)))
        original_bytes = sample_manifest.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()):
            result = c.collect(plan['expanded_config'], root, NoNetwork(), planned_records=plan['records'])
        self.assertEqual((result['reused'], result['failed'], result['image_requests']), (2, 0, 0))
        self.assertEqual(sample_manifest.read_bytes(), original_bytes)
        records = json.loads(Path(result['manifest']).read_text())['images']
        self.assertEqual(records[0]['contextual_text'], next(iter(plan['records'].values()))['contextual_text'])

    def test_nps_published_viewpoints_are_separate_and_credits_required(self):
        config = diverse_config(('nps',), images=6)
        def block(view, offset):
            body = '<div class="ImageComparison">'
            for i in range(2):
                body += f'<img src="/common/uploads/asset-{offset+i}.JPG?maxWidth=1300&amp;format=webp">'
            for year in (2015, 2025):
                body += f'<div class="ImageComparison__Caption col-sm-6">Grinnell Glacier from {view} Ridge on September 6, {year}. Credit: USGS Name</div>'
            return body
        class Client(ArchiveClient):
            def text(self, url): return block('Lower', 0) + block('Upper', 2) + block('Other', 4).replace('USGS Name', 'Unknown Photographer')
        plan = c.discover_elastic(config, Client())
        self.assertEqual((len(plan['records']), plan['report']['proposed_locations']), (4, 2))
        self.assertEqual(len({r['location_id'] for r in plan['records'].values()}), 2)
        self.assertTrue(any('agency credit' in i['reason'] for i in plan['report']['issues']))

    def test_loc_search_ignores_normalized_dates_and_ambiguous_years(self):
        config = diverse_config(('loc',), images=2)
        class Client(ArchiveClient):
            def json(self, url):
                if '/collections/' in url:
                    return dict(results=[dict(title='Lincoln Memorial', date='1910-01-01',
                        item=dict(id=str(100 + i), created_published=raw))
                        for i, raw in enumerate(('[between 1910 and 1920]', '1915.', '1917.'))])
                identity = c.urlsplit(url).path.split('/')[2]
                year = '1915' if identity == '101' else '1917'
                return dict(item=dict(id=f'https://www.loc.gov/item/{identity}/', created_published=[year + '.'],
                    rights_information='No known restrictions; Harris & Ewing'), resources=[dict(files=[[dict(mimetype='image/jpeg', width=1024,
                    url=f'https://tile.loc.gov/storage-services/service/pnp/hec/{identity}v.jpg')]])])
        plan = c.discover_elastic(config, Client())
        self.assertEqual([r['capture']['value'] for r in plan['records'].values()], ['1915', '1917'])
        self.assertTrue(all(r['capture']['precision'] == 'year' for r in plan['records'].values()))
        self.assertTrue(any('normalized' in i['reason'] for i in plan['report']['issues']))


if __name__ == '__main__':
    unittest.main()
