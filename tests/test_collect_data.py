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
        c.atomic_json(Path(first['manifest']), before)
        second = self.run_collect(config, root, NoNetwork())
        after = json.loads(Path(second['manifest']).read_text())
        self.assertEqual((second['skipped'], second['image_requests'], second['failed']), (3, 0, 0))
        self.assertEqual([r['id'] for r in before['images']], [r['id'] for r in after['images']])
        self.assertEqual(after['sequences'][0]['review_status'], 'accepted')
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
        self.assertEqual(new['path'], '../inference_test/original.jpg')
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


if __name__ == '__main__':
    unittest.main()
