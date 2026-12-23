#!/usr/bin/env python3
"""Collect fixed or discovered temporal targets; load_observations serves inference.

Single foreground writer. Original validation samples are read-only. Source
alignment is provisional; collection never grants training approval.
"""
from __future__ import annotations

import argparse
import calendar
import copy
import hashlib
import html
import io
import json
import math
import os
import re
import tempfile
import time
from bisect import bisect_left
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, UnidentifiedImageError


class CollectionError(ValueError):
    """An actionable item/configuration failure, safe to include in the summary."""


HOSTS = {
    'phenocam.nau.edu': 'phenocam', 'www.nps.gov': 'nps',
    'www.loc.gov': 'loc', 'wwws.loc.gov': 'loc', 'tile.loc.gov': 'loc',
    'commons.wikimedia.org': 'commons', 'upload.wikimedia.org': 'commons',
    'thumb.wikimedia.org': 'commons',
}
SOURCE_NAMES = {'PhenoCam': 'phenocam', 'USGS/NPS repeat photography': 'nps',
                'Wikimedia Commons': 'commons', 'Library of Congress': 'loc'}
RENDITIONS = {'phenocam': 'original_jpeg', 'nps': 'provider_webp_1300',
              'loc': 'largest_jpeg_at_most_1280px', 'commons': 'thumbnail_width_1280'}
MONTHS = 'January February March April May June July August September October November December'.split()


def require(condition, message):
    if not condition:
        raise CollectionError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(value):
    require(isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', value)
            and '..' not in value, 'Invalid identifier/path component')
    return value


def within(root, path):
    """Resolve paths, including symlinks, but permit sample references within root."""
    path = Path(path)
    require(path.resolve().is_relative_to(Path(root).resolve()), 'Path escapes data root')
    return path


def allowed_url(url):
    parts = urlsplit(url)
    require(parts.scheme == 'https' and parts.hostname in HOSTS and
            not parts.username and not parts.password and parts.port in (None, 443),
            'Only approved HTTPS provider URLs are supported')
    return HOSTS[parts.hostname]


class ProviderRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(allowed_url(newurl) == allowed_url(req.full_url), 'Cross-provider redirect refused')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class HttpClient:
    """Bounded stdlib HTTP with per-provider pacing and run-local metadata cache."""

    def __init__(self, config, opener=None, sleep=time.sleep, clock=time.monotonic):
        self.limits = config['limits']
        self.user_agent = config['user_agent']
        self.opener = opener or build_opener(ProviderRedirects())
        self.sleep, self.clock = sleep, clock
        self.last_request, self.cache, self.blocked = {}, {}, set()
        self.transferred = self.image_requests = self.requests = self.metadata_requests = self.metadata_bytes = 0
        self.discovery_by_provider = {}
        self.discovery_allowances = {}

    def get(self, url, *, image=False):
        provider = allowed_url(url)
        require(provider not in self.blocked, f'{provider}: rate limited; retry later')
        if not image and url in self.cache:
            return self.cache[url]
        require(self.transferred < self.limits['max_download_bytes'], 'Run transfer limit reached')
        cap = self.limits['max_image_bytes' if image else 'max_metadata_bytes']
        attempts = self.limits['max_attempts']
        for attempt in range(attempts):
            require(self.requests < self.limits.get('max_requests', math.inf), 'Run request limit reached')
            if not image:
                require(self.metadata_requests < self.limits.get('max_discovery_requests', math.inf), 'Discovery request budget reached; download reserve preserved')
                require(self.metadata_bytes < self.limits.get('max_discovery_bytes', math.inf), 'Discovery transfer budget reached')
                require(self.discovery_by_provider.get(provider, 0) < self.discovery_allowances.get(provider, math.inf), 'Provider discovery share exhausted')
                self.metadata_requests += 1
                self.discovery_by_provider[provider] = self.discovery_by_provider.get(provider, 0) + 1
            wait = self.limits['min_request_interval_seconds'] - (
                self.clock() - self.last_request.get(provider, -1e20))
            if wait > 0:
                self.sleep(wait)
            self.last_request[provider] = self.clock()
            self.requests += 1
            if image:
                self.image_requests += 1
            try:
                request = Request(url, headers={'User-Agent': self.user_agent,
                                               'Accept-Encoding': 'identity'})
                with self.opener.open(request, timeout=self.limits['timeout_seconds']) as response:
                    allowed_url(response.geturl())
                    require(response.headers.get('Content-Encoding', 'identity') == 'identity',
                            'Unexpected compressed response; refusing unbounded decompression')
                    body = bytearray()
                    while True:
                        remaining = min(cap - len(body), self.limits['max_download_bytes'] - self.transferred)
                        if not image:
                            remaining = min(remaining, self.limits.get('max_discovery_bytes', math.inf) - self.metadata_bytes)
                        chunk = response.read(min(65536, max(0, remaining) + 1))
                        if not chunk:
                            break
                        self.transferred += len(chunk)
                        if not image:
                            self.metadata_bytes += len(chunk)
                            require(self.metadata_bytes <= self.limits.get('max_discovery_bytes', math.inf), 'Discovery transfer budget reached')
                        body.extend(chunk)
                        require(len(body) <= cap, 'Response exceeds per-file byte limit')
                        require(self.transferred <= self.limits['max_download_bytes'], 'Run transfer limit reached')
                result = bytes(body)
                if not image:
                    self.cache[url] = result
                return result
            except HTTPError as error:
                error.close()
                if error.code == 429:
                    self.blocked.add(provider)
                    raise CollectionError(f'{provider}: HTTP 429; Retry-After={error.headers.get("Retry-After", "unspecified")}') from error
                if error.code != 408 and error.code < 500:
                    raise CollectionError(f'{provider}: HTTP {error.code}; not retried') from error
                reason = f'HTTP {error.code}'
            except (URLError, TimeoutError, OSError, HTTPException) as error:
                reason = str(error.reason if isinstance(error, URLError) else error)
            if attempt + 1 < attempts:
                self.sleep(self.limits['retry_delays_seconds'][attempt])
        raise CollectionError(f'{provider}: failed after {attempts} attempts ({reason})')

    def json(self, url):
        try:
            data = json.loads(self.get(url))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise CollectionError('Expected JSON; received invalid response or HTML challenge') from error
        if isinstance(data, dict) and 'error' in data:
            error = data['error']
            code = error.get('code', 'unknown') if isinstance(error, dict) else 'unknown'
            raise CollectionError(f'Provider API error: {code}')
        return data

    def text(self, url):
        return self.get(url).decode('utf-8')


def capture(value, raw, evidence, uncertainty='', tz=None):
    precision = {4: 'year', 7: 'month', 10: 'day'}.get(len(value), 'unknown')
    result = dict(value=value, precision=precision, timezone=tz, raw=raw,
                  evidence_url=evidence, uncertainty=uncertainty)
    capture_interval(result)
    return result


def capture_interval(info):
    """Return inclusive date bounds; reject fake precision and unknown chronology."""
    value, precision = info['value'], info['precision']
    require(isinstance(value, str), 'Capture date is unknown')
    if precision == 'year' and re.fullmatch(r'\d{4}', value):
        return date(int(value), 1, 1), date(int(value), 12, 31)
    if precision == 'month' and re.fullmatch(r'\d{4}-\d{2}', value):
        year, month = map(int, value.split('-'))
        return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    require(precision == 'day' and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value), 'Ambiguous capture date/precision')
    return date.fromisoformat(value), date.fromisoformat(value)


def clean_text(value):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', str(value))).split())


def targets(source):
    return source.get('target_dates', source.get('items', []))


def target_key(source, target):
    identity = target if isinstance(target, str) else target.get('id', target.get('item_id', target.get('page_id')))
    return f"{source['source']}:{source.get('location_id', target.get('location_id') if isinstance(target, dict) else '')}:{identity}"


def selection_signature(source, target):
    common = {k: v for k, v in source.items() if k not in ('items', 'target_dates', 'max_images', 'priority')}
    return digest(json.dumps([common, target], sort_keys=True).encode())


def read_config(path):
    """Validate the small supported source schema before creating any output."""
    return validate_config(json.loads(Path(path).read_text()))


def validate_config(config):
    """Validate fixed targets or bounded elastic discovery settings."""
    require(config.get('schema_version') == 1, 'Unsupported config schema')
    safe_name(config['campaign_id'])
    require(isinstance(config.get('user_agent'), str) and '\n' not in config['user_agent'], 'Invalid User-Agent')
    limits = config['limits']
    if 'max_requests' in limits:
        require(type(limits['max_requests']) is int and limits['max_requests'] > 0, 'Invalid request limit')
    for key in ('max_images', 'max_download_bytes', 'max_data_bytes', 'max_image_bytes',
                'max_metadata_bytes', 'max_pixels', 'min_short_edge', 'timeout_seconds', 'max_attempts'):
        require(type(limits.get(key)) is int and limits[key] > 0, f'Invalid limit: {key}')
    require(1 <= limits['max_attempts'] <= 3 and 0 < limits['timeout_seconds'] <= 60, 'Unbounded timeout/retries')
    require(limits['min_request_interval_seconds'] >= 7, 'Provider interval must be at least seven seconds')
    delays = limits['retry_delays_seconds']
    require(len(delays) >= limits['max_attempts'] - 1 and all(0 <= x <= 60 for x in delays), 'Invalid retry delays')
    require(config.get('training_approved') is False, 'Collection does not approve training')
    require(config.get('mode', 'fixed') in ('fixed', 'elastic'), 'Unknown collection mode')
    if config.get('mode') == 'elastic':
        settings = config['elastic']
        for key in ('max_locations', 'images_per_location', 'interval_days', 'max_catalog_pages', 'max_candidates'):
            require(type(settings.get(key)) is int and settings[key] > 0, f'Invalid elastic setting: {key}')
        require(type(settings.get('min_observations', 2)) is int and
                settings['images_per_location'] >= settings.get('min_observations', 2) >= 2, 'Temporal collection needs at least two images')
        require(settings.get('max_images_per_physical_location', 12) >= settings['images_per_location'], 'Per-location sampling exceeds physical-location cap')
        require(type(settings['nearest_day_tolerance']) is int and settings['nearest_day_tolerance'] >= 0, 'Invalid date tolerance')
        distance = settings['min_location_distance_km']
        require(type(distance) in (int, float) and math.isfinite(distance) and distance >= 0, 'Invalid location distance')
        require(date.fromisoformat(settings['start_date']) <= date.fromisoformat(settings['end_date']), 'Reversed date range')
        names = [s['source'] for s in config['sources']]
        require(names and len(names) == len(set(names)) and all(n in RENDITIONS for n in names), 'Unknown/duplicate elastic source')
        for source in config['sources']:
            name = source['source']
            require(source['rendition'] == RENDITIONS[name], 'Unsupported source rendition')
            if name == 'phenocam':
                require(source['expected_license'] == 'CC BY 4.0', 'Unsupported PhenoCam rights')
                require(allowed_url(source['catalog_url']) == name and urlsplit(source['catalog_url']).path == '/api/cameras/', 'Expected PhenoCam camera catalogue URL')
            elif name == 'commons':
                require(source['api_url'] == 'https://commons.wikimedia.org/w/api.php', 'Expected Commons API')
            elif name == 'loc':
                require(source['catalog_url'] == 'https://www.loc.gov/collections/harris-ewing/', 'Only verified Harris & Ewing discovery is supported')
            else:
                require(allowed_url(source['source_page']) == 'nps' and urlsplit(source['source_page']).path.endswith('.htm'), 'Expected NPS comparison page')
        subjects = settings.get('subjects', [])
        require(isinstance(subjects, list), 'Expected subject list')
        seen = set()
        for subject in subjects:
            safe_name(subject['id'])
            require(subject['id'] not in seen and isinstance(subject['name'], str) and subject['name'].strip(), 'Duplicate/empty physical subject')
            seen.add(subject['id'])
            require(subject.get('sources') and all(n in ('commons', 'loc') for n in subject['sources']), 'Subject discovery supports Commons/LOC')
            for key in ('country', 'region', 'city', 'query', 'category'):
                require(isinstance(subject.get(key, ''), str), 'Invalid subject field: ' + key)
        for key in ('country', 'region', 'city', 'query'):
            require(isinstance(settings.get(key, ''), str), 'Invalid preference: ' + key)
        return config
    names, keys, total = set(), set(), 0
    for source in config['sources']:
        name = source['source']
        require(name in RENDITIONS and name not in names, 'Unknown or duplicate source')
        names.add(name)
        require(source['rendition'] == RENDITIONS[name], 'Unsupported source rendition')
        require(len(targets(source)) == source['max_images'] > 0, 'Target count must match source cap')
        total += source['max_images']
        if name == 'phenocam':
            require(type(source['nearest_day_tolerance']) is int and source['nearest_day_tolerance'] >= 0, 'Invalid date tolerance')
            require(source['expected_license'] == 'CC BY 4.0', 'Unreviewed PhenoCam imagery license')
        for target in targets(source):
            key = target_key(source, target)
            require(key not in keys, 'Duplicate target')
            keys.add(key)
            safe_name(source.get('location_id', target.get('location_id') if isinstance(target, dict) else ''))
            if name == 'phenocam':
                date.fromisoformat(target)
            elif name == 'nps':
                date.fromisoformat(target['capture_date'])
                require(target['creator'].startswith(('USGS ', 'NPS ')), 'Unreviewed agency credit')
            elif name == 'loc':
                require(re.fullmatch(r'\d{4}', target['capture_year']), 'Expected catalog year')
            else:
                date.fromisoformat(target['expected_capture_date'])
                require(target['expected_license'].startswith(('CC BY ', 'CC BY-SA ')), 'Unreviewed photo license')
    require(total <= limits['max_images'] and total > 0, 'Targets exceed campaign cap')
    return config


def base_record(source, target, native_id, url, when, creator, credit, license_name, license_url, evidence_url):
    name = source['source']
    native_id = str(native_id)
    stem = Path(native_id).stem if name == 'phenocam' else native_id
    image_id = f'{name}-{safe_name(stem)}-{safe_name(source["rendition"])}'
    location_id = source.get('location_id', target.get('location_id') if isinstance(target, dict) else '')
    return dict(id=image_id, source=name, source_id=native_id, rendition=source['rendition'],
                target_key=target_key(source, target), selection_signature=selection_signature(source, target),
                location_id=location_id, location_name=source.get('location_name', target.get('location_name', location_id) if isinstance(target, dict) else location_id),
                coordinates=None, source_page=source.get('source_page', f'https://www.loc.gov/item/{native_id}/'),
                metadata_url=when['evidence_url'], download_url=url, capture=when,
                creator=creator, credit=credit, license=license_name, license_url=license_url,
                license_evidence_url=evidence_url, training_status='hold',
                rights_notes='Source-specific reuse terms apply; collection is not training approval.')


def discover_phenocam(source, target, client):
    """One camera, one midday index; choose a date within the configured tolerance."""
    camera = client.json(source['metadata_url'])['results']
    require(len(camera) == 1 and camera[0]['Sitename'] == source['location_id'], 'Camera identity mismatch')
    camera = camera[0]
    entries = client.json(source['discovery_url'])
    return phenocam_record(source, target, camera, entries)


def phenocam_record(source, target, camera, entries):
    """Validate a midday filename and build the same provenance in either mode."""
    wanted = date.fromisoformat(target)
    nearby = sorted((abs((date.fromisoformat(x['imgdate']) - wanted).days), x['imgdate'], x['imgpath']) for x in entries)
    require(nearby and nearby[0][0] <= source['nearest_day_tolerance'], f'No midday observation near {target}')
    _, day, path = nearby[0]
    filename = Path(path).name
    expected = f"{source['location_id']}_{day.replace('-', '_')}_"
    require(path.startswith(f'/data/archive/{source["location_id"]}/{day[:4]}/{day[5:7]}/')
            and filename.startswith(expected) and re.fullmatch(re.escape(expected) + r'\d{6}\.jpg', filename),
            'Archive filename/date/site mismatch')
    offset = camera.get('utc_offset')
    when = capture(day, filename, source['discovery_url'],
                   'Filename/overlay seconds differ in validated samples; day precision, camera clock not calibrated.',
                   f'UTC{offset:+03d}:00 (fixed site offset)' if isinstance(offset, int) else None)
    record = base_record(source, target, filename, urljoin(source['metadata_url'], path), when,
                         'PhenoCam Network / ' + source['location_id'],
                         'PhenoCam Network; ' + camera['sitemetadata']['site_acknowledgements'],
                         source['expected_license'], 'https://creativecommons.org/licenses/by/4.0/', source['license_evidence_url'])
    record['coordinates'] = dict(lat=camera['Lat'], lon=camera['Lon'], role='site', evidence_url=source['metadata_url'])
    record['metadata_url'] = source['metadata_url']
    return record


def discover_nps(source, target, client):
    """Bind each configured asset to its own left/right caption, not nearby text."""
    page = client.text(source['source_page'])
    asset = Path(urlsplit(target['download_url']).path).stem
    blocks = re.split(r'<div\s+class="ImageComparison">', page)[1:]
    block = next((x for x in blocks if asset in x), None)
    require(block is not None, 'NPS asset no longer on caption page')
    urls = re.findall(r'<img\s+src="([^"]+)"', block)
    index = next((i for i, u in enumerate(urls) if asset in u), None)
    captions = re.findall(r'<div class="ImageComparison__Caption col-sm-6">(.*?)</div>', block, re.S)
    require(index is not None and index < len(captions), 'NPS caption layout changed')
    caption = clean_text(captions[index])
    when = date.fromisoformat(target['capture_date'])
    printed = f'{MONTHS[when.month - 1]} {when.day}, {when.year}'
    require(printed in caption and 'Credit: ' + target['creator'] in caption
            and target['location_id'].lower() in caption.lower(), 'NPS caption/date/agency mismatch')
    record = base_record(source, target, asset, target['download_url'],
                         capture(target['capture_date'], caption, source['source_page']),
                         target['creator'], target['creator'], target['expected_license'],
                         source['license_evidence_urls'][0], source['license_evidence_urls'][0])
    record['rights_notes'] = 'Selected agency-authored work; US public domain is not a worldwide rights warranty.'
    return record


def discover_loc(source, target, client):
    url = source['metadata_url_template'].format(item_id=target['item_id'])
    data = client.json(url)
    item = data['item']
    require(urlsplit(item['id']).path.rstrip('/').endswith('/' + target['item_id']), 'LOC item identity mismatch')
    raw = ' '.join(item.get('created_published', []))
    require(re.fullmatch(r'\[?' + re.escape(target['capture_year']) + r'\]?\.?', raw.strip()), 'LOC capture year changed/ambiguous')
    rights = clean_text(item.get('rights_information', ''))
    require('No known restrictions' in rights and 'Harris & Ewing' in rights, 'LOC collection rights mismatch')
    files = [f for resource in data.get('resources', []) for group in resource.get('files', []) for f in group
             if f.get('mimetype') == 'image/jpeg' and 0 < f.get('width', 0) <= 1280]
    require(files, 'LOC item has no supported JPEG rendition')
    image = max(files, key=lambda x: x['width'])
    file_id = Path(urlsplit(image['url']).path).stem.rstrip('rv')
    record = base_record(source, target, target['item_id'], image['url'],
                         capture(target['capture_year'], raw, url, 'Catalog year assertion; normalized January 1 is not a capture day.'),
                         'Harris & Ewing', f'Library of Congress, Prints & Photographs Division; Harris & Ewing; LC-DIG-hec-{file_id}',
                         'No known restrictions; Harris & Ewing expired copyrights', source['license_evidence_url'], source['license_evidence_url'])
    record['rights_notes'] = rights + '; privacy/publicity rights may apply; training review pending.'
    record['title'] = item.get('title', '')
    return record


def discover_commons(source, target, client):
    params = dict(action='query', pageids=target['page_id'], prop='imageinfo|revisions',
                  iiprop='url|extmetadata|commonmetadata', iiurlwidth=1280,
                  rvprop='ids|timestamp|content', rvslots='main', format='json')
    url = source['api_url'] + '?' + urlencode(params)
    pages = client.json(url)['query']['pages']
    page = pages[str(target['page_id'])]
    revision = page['revisions'][0]
    reviewed_id = int(parse_qs(urlsplit(target['reviewed_revision_url']).query)['oldid'][0])
    require(revision['revid'] == reviewed_id, 'Commons revision changed; renew date/photo-license review')
    info = page['imageinfo'][0]
    meta = info['extmetadata']
    license_name = clean_text(meta.get('LicenseShortName', {}).get('value', ''))
    raw = clean_text(meta.get('DateTimeOriginal', {}).get('value', ''))
    require(license_name == target['expected_license'], 'Commons photograph license mismatch')
    require(raw.startswith(target['expected_capture_date']), 'Commons capture date missing or changed')
    require(info.get('thumburl') and info.get('thumbwidth') == 1280, 'Commons thumbnail rendition mismatch')
    record = base_record(source, target, str(target['page_id']), info['thumburl'],
                         capture(target['expected_capture_date'], raw, target['reviewed_revision_url'], 'Contributor-asserted capture date; timezone unknown.'),
                         target['creator'], clean_text(meta.get('Credit', {}).get('value', '')),
                         license_name, meta['LicenseUrl']['value'], target['reviewed_revision_url'])
    record['source_page'] = target['source_page']
    record['metadata_url'] = url
    record['source_revision_url'] = target['reviewed_revision_url']
    record['title'] = page.get('title', '')
    record['rights_notes'] = 'Reviewed photograph revision; preserve attribution and applicable share-alike obligations. Training on hold.'
    return record


DISCOVER = {'phenocam': discover_phenocam, 'nps': discover_nps,
            'loc': discover_loc, 'commons': discover_commons}


def inspect_image(data, limits):
    """Decode bounded JPEG/WebP bytes without changing original files."""
    require(0 < len(data) <= limits['max_image_bytes'], 'Invalid image byte size')
    try:
        with Image.open(io.BytesIO(data)) as image:
            require(image.format in ('JPEG', 'WEBP'), 'Expected JPEG or WebP image')
            width, height = image.size
            require(width * height <= limits['max_pixels'], 'Image exceeds pixel limit')
            require(min(width, height) >= limits['min_short_edge'], 'Image below minimum dimensions')
            image.load()
            return dict(bytes=len(data), sha256=digest(data), width=width, height=height,
                        extension='jpg' if image.format == 'JPEG' else 'webp')
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise CollectionError(f'Image decoding failed: {error}') from error


def validate_local(record, base, root, limits):
    require(not Path(record['path']).is_absolute(), 'Manifest path must be relative')
    path = within(root, base / record['path'])
    require(path.is_file() and path.stat().st_size <= limits['max_image_bytes'], 'Missing/oversized local image')
    details = inspect_image(path.read_bytes(), limits)
    require(all(record[k] == details[k] for k in ('bytes', 'sha256', 'width', 'height')), 'Local image integrity mismatch')
    return path, details


def reuse_sample(source, target, rows, sample_base, root, limits):
    """Normalize only compatible v1 sample records; never modify their manifest."""
    name = source['source']
    for old in rows:
        if SOURCE_NAMES.get(old.get('source')) != name:
            continue
        raw = old.get('capture_time_raw') or ''
        native = str(old.get('source_id', ''))
        if name == 'phenocam':
            matches = raw[:10] == target and native.startswith(source['location_id'] + '_' + target.replace('-', '_') + '_') and old.get('license') == source['expected_license']
            day = target
        elif name == 'nps':
            matches = native == Path(urlsplit(target['download_url']).path).stem and raw == target['capture_date'] and old.get('download_url') == target['download_url'] and old.get('creator') == target['creator'] and old.get('license') == target['expected_license']
            day = target['capture_date']
        elif name == 'loc':
            matches = native == target['item_id'] and raw == target['capture_year'] and old.get('creator') == 'Harris & Ewing' and old.get('license_evidence_url') == source['license_evidence_url']
            day = target['capture_year']
        else:
            matches = native == str(target['page_id']) and raw[:10] == target['expected_capture_date'] and old.get('license') == target['expected_license'] and old.get('creator') == target['creator'] and old.get('source_revision_url') == target['reviewed_revision_url'] and old.get('width') == 1280
            day = target['expected_capture_date']
        if not matches:
            continue
        try:
            path, details = validate_local(old, sample_base, root, limits)
            evidence = old.get('metadata_url', old.get('source_revision_url', old['source_page']))
            record = base_record(source, target, native, old['download_url'],
                                 capture(day, raw, evidence, old.get('capture_uncertainty', 'Source-asserted capture date.'), old.get('capture_timezone')),
                                 old['creator'], old['credit'], old['license'], old['license_url'],
                                 old.get('license_evidence_url', old.get('source_revision_url', old['source_page'])))
            for key in ('source_page', 'source_revision_url', 'coordinates', 'rights_advisory', 'title',
                        'viewpoint', 'pair_suitability'):
                if key in old:
                    record[key] = old[key]
            record.update({k: details[k] for k in ('bytes', 'sha256', 'width', 'height')})
            record['path'] = Path(os.path.relpath(path, root / 'collected')).as_posix()
            record['retrieved_at'] = old['retrieved_at']
            return record
        except (CollectionError, KeyError, OSError, ValueError):
            # A corrupt/insufficient optional sample must not prevent fresh retrieval.
            continue
    return None


def atomic_json(path, document):
    """Replace JSON atomically on the same filesystem; clean only our temp file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.manifest-', suffix='.part', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(document, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def build_sequences(images, previous):
    """Build only strictly ordered, distinct-byte sequences; preserve unchanged reviews."""
    groups, sequences, warnings = {}, [], []
    previous_images = {x['id']: x for x in previous.get('images', [])}
    previous_sequences = {x['id']: x for x in previous.get('sequences', [])}
    for row in images:
        group = f"{row['source']}-{row['location_id']}"
        if row['source'] == 'phenocam':
            group += '-' + row['capture']['value'][:4]
        groups.setdefault(group, []).append(row)
    for group, rows in sorted(groups.items()):
        rows = sorted(rows, key=lambda r: (capture_interval(r['capture'])[0], r['id']))
        unique, hashes = [], set()
        for row in rows:
            if row['sha256'] not in hashes:
                unique.append(row)
                hashes.add(row['sha256'])
        if len(unique) < 2:
            continue
        if any(capture_interval(a['capture'])[1] >= capture_interval(b['capture'])[0]
               for a, b in zip(unique, unique[1:])):
            warnings.append(f'{group}: overlapping capture dates; no ordered sequence')
            continue
        strong = unique[0]['source'] in ('phenocam', 'nps')
        sequence = dict(id=group, location_id=unique[0]['location_id'], image_ids=[r['id'] for r in unique],
                        alignment='strong' if strong else 'approximate', alignment_basis='provisional_source_assessment',
                        review_status='pending', notes=('Shared site/published viewpoint; season, weather and camera shifts can confound change.' if strong else 'Same landmark; framing and visible faces differ.'))
        old = previous_sequences.get(group, {})
        relevant = ('sha256', 'capture', 'license', 'credit', 'source_revision_url', 'location_id')
        if old.get('image_ids') == sequence['image_ids'] and all(
                all(previous_images.get(r['id'], {}).get(k) == r.get(k) for k in relevant) for r in unique):
            for field in ('review_status', 'reviewer', 'reviewed_at', 'notes', 'alignment', 'alignment_basis'):
                if field in old:
                    sequence[field] = old[field]
        sequences.append(sequence)
    return sequences, warnings


def manifest_for(images, campaign_id, previous, limits):
    """Update one registry while retaining prior sequence memberships and provenance."""
    locations = {x['id']: x for x in previous.get('locations', [])}
    for row in images:
        locations.setdefault(row['location_id'], dict(id=row['location_id'], name=row['location_name'], coordinates=row.get('coordinates')))
    generated, warnings = build_sequences(images, previous)
    sequences = {x['id']: copy.deepcopy(x) for x in previous.get('sequences', [])}
    for sequence in generated:
        old = sequences.get(sequence['id'])
        if old and old['image_ids'] != sequence['image_ids']:
            sequence['id'] += '-' + digest(json.dumps(sequence['image_ids']).encode())[:12]
        sequences.setdefault(sequence['id'], sequence)
    image_limits = {k: limits[k] for k in ('max_image_bytes', 'max_pixels', 'min_short_edge')}
    # Existing images remain loadable when a later request uses stricter download limits.
    for key, value in previous.get('image_limits', {}).items():
        image_limits[key] = min(value, image_limits[key]) if key == 'min_short_edge' else max(value, image_limits[key])
    result = copy.deepcopy(previous)
    result.update(schema_version=2, storage_version=1, campaign_id='unified', updated_at=now(), image_limits=image_limits,
                  locations=list(locations.values()), images=images, sequences=list(sequences.values()))
    return result, warnings


def store_image(root, data, extension):
    """Publish exact bytes at a flat content-addressed path; never overwrite conflicts."""
    root = Path(root).resolve()
    path = within(root, root / 'collected/images' / (digest(data) + '.' + extension))
    if path.exists():
        require(path.read_bytes() == data, 'Content-addressed destination conflicts with source bytes')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix='.download-', suffix='.part', dir=path.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    return path.relative_to(root / 'collected').as_posix()


def resolve_image(data_root, image_id, *, observation=None, manifest=None):
    """Resolve canonical/legacy IDs through the registry and verify the actual bytes."""
    root = Path(data_root).expanduser().resolve()
    manifest = manifest or json.loads((root / 'collected/manifest.json').read_text())
    canonical = manifest.get('image_aliases', {}).get(image_id, image_id)
    index = {r['id']: r for r in manifest['images'] + manifest.get('retained_images', [])}
    require(canonical in index, 'Unresolved image reference: ' + image_id)
    record = index[canonical]
    if observation is not None:
        require(observation['id'] == image_id and all(record[k] == observation[k] for k in ('sha256', 'bytes', 'width', 'height')),
                'Historical image identity/integrity conflict')
    filename, _ = validate_local(record, root / 'collected', root, manifest['image_limits'])
    return record, filename


def result_registry(result, data_root):
    """Resolve an unchanged historical result; only recorded path relocation is allowed."""
    root = Path(data_root).expanduser().resolve()
    relative = result['manifest']['path']
    require(not Path(relative).is_absolute(), 'Manifest path must be data-root relative')
    original = within(root, root / relative)
    unified = root / 'collected/manifest.json'
    manifest_path = unified if unified.exists() else original
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    require(manifest.get('schema_version') == 2, 'Expected collection manifest v2')
    if manifest.get('storage_version') != 1:
        require(original == manifest_path, 'Unresolved historical manifest')
    snapshots = manifest.get('legacy_documents', {})
    snapshot = snapshots.get(relative)
    relocated = snapshot and snapshot['sha256'] == result['manifest']['sha256']
    historical = json.loads(snapshot['text']) if relocated else None
    index = {r['id']: r for r in manifest['images']}
    require(len(index) == len(manifest['images']), 'Duplicate manifest image IDs')
    ignore = ('path', 'training_status', 'training_review')
    unchanged = lambda row: {k: v for k, v in row.items() if k not in ignore}
    for row in result['observations']:
        require(row['id'] in index, 'Unresolved image reference')
        stored = index[row['id']]
        require(unchanged(row) == unchanged(stored), 'Image metadata changed since inference')
        if row['path'] != stored['path'] or original != manifest_path:
            old = next((r for r in (historical or {}).get('images', []) if r['id'] == row['id']), None)
            recorded = dict(manifest_path=relative, manifest_sha256=result['manifest']['sha256'],
                            image_id=row['id'], path=row['path'], sha256=row['sha256'])
            require(recorded in manifest.get('legacy_references', []) or
                    old is not None and unchanged(old) == unchanged(row) and old['path'] == row['path'],
                    'Unrecorded historical image relocation')
        validate_local(stored, manifest_path.parent, root, manifest['image_limits'])
    return manifest_path, manifest_bytes, manifest


def validate_record(record, *, require_capture=True):
    """Validate provenance; explicit sequence loading alone permits missing dates."""
    for field in ('id', 'source_id', 'location_id', 'rendition', 'source_page', 'metadata_url',
                  'download_url', 'creator', 'license', 'license_url', 'license_evidence_url'):
        require(bool(record.get(field)), f'Missing metadata: {field}')
    require(record['source'] in DISCOVER and record['training_status'] in ('hold', 'approved', 'rejected'), 'Unsupported source/training status')
    safe_name(record['id'])
    safe_name(record['location_id'])
    require(allowed_url(record['download_url']) == record['source'], 'Image URL belongs to another provider')
    info = record.get('capture')
    if require_capture:
        require(isinstance(info, dict), 'Capture date is unknown')
        capture_interval(info)
    elif info is not None:
        require(isinstance(info, dict), 'Invalid capture metadata')
        value, precision = info.get('value'), info.get('precision')
        require(value is None or isinstance(value, str), 'Invalid capture date')
        require(precision in (None, '', 'unknown', 'day', 'month', 'year'), 'Invalid capture precision')
        if value and value.strip() not in ('', 'unknown') and precision in ('day', 'month', 'year'):
            capture_interval(info)


def collect(config, data_root, client=None, *, planned_records=None):
    """Return a summary, retaining partial successes; never launch sources outside config."""
    root = Path(data_root).expanduser().resolve()
    output = within(root, root / 'collected')
    manifest_path = within(root, output / 'manifest.json')
    limits = config['limits']
    client = client or HttpClient(config)
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if previous:
        require(previous.get('schema_version') == 2, 'Unsupported existing manifest schema')
        require(previous.get('storage_version') == 1, 'Migrate the existing dataset before adding observations')
        require(len({r['id'] for r in previous['images']}) == len(previous['images']), 'Duplicate manifest IDs')
    sample_path = within(root, root / 'inference_test' / 'manifest.json')
    samples = json.loads(sample_path.read_text()).get('images', []) if sample_path.exists() else []
    images, errors = [], []
    summary = dict(downloaded=0, reused=0, skipped=0, failed=0, failures=errors)
    for row in previous.get('images', []):
        validate_record(row)
        validate_local(row, output, root, previous.get('image_limits', limits))
        images.append(row)
    stored_rows = images + previous.get('retained_images', []) + previous.get('legacy_assets', [])
    stored_bytes = sum({r['path']: r['bytes'] for r in stored_rows}.values())
    stored_hashes = {r['sha256'] for r in stored_rows}
    require(stored_bytes <= limits['max_data_bytes'], 'Existing image storage exceeds configured limit')
    added = 0
    sources = sorted(config['sources'], key=lambda s: s.get('priority', 0))
    for source in sources:
        for target in targets(source):
            key = target_key(source, target)
            try:
                existing = next((r for r in images if r['target_key'] == key), None)
                if existing:
                    require(existing['selection_signature'] == selection_signature(source, target), 'Configuration changed for existing observation; review before reuse')
                    summary['skipped'] += 1
                    print(f'SKIP {key}: validated local image', flush=True)
                    continue
                require(added < limits['max_images'], 'New-observation count limit reached')
                if planned_records is not None and planned_records[key]['id'] not in {r['id'] for r in images}:
                    # Another request may have added images since this plan was frozen.
                    place = physical_location(planned_records[key])
                    occupied = sum((previous.get('physical_locations', {}).get(r['id']) or physical_location(r)) == place
                                   for r in images + previous.get('retained_images', []))
                    require(occupied < config['elastic'].get('max_images_per_physical_location', 12),
                            'Physical-location image limit reached; frozen plan cannot add this observation')
                record = reuse_sample(source, target, samples, sample_path.parent, root, limits)
                if record and planned_records is not None and record['id'] != planned_records[key]['id']:
                    record = None
                if record and planned_records is not None:
                    # Reuse verified pixels while retaining this plan's exact source context.
                    local = {k: record[k] for k in ('path', 'bytes', 'sha256', 'width', 'height', 'retrieved_at')}
                    record = dict(copy.deepcopy(planned_records[key]), **local)
                if record:
                    validate_record(record)
                    action = 'reused'
                else:
                    try:
                        record = (copy.deepcopy(planned_records[key]) if planned_records is not None
                                  else DISCOVER[source['source']](source, target, client))
                        require(record['target_key'] == key and record['selection_signature'] == selection_signature(source, target), 'Discovery plan target mismatch')
                    except (KeyError, IndexError, TypeError) as error:
                        raise CollectionError(f'{source["source"]}: metadata shape changed ({type(error).__name__})') from error
                    validate_record(record)
                    duplicate_id = next((r for r in images if r['id'] == record['id']), None)
                    if duplicate_id:
                        require(all(duplicate_id.get(k) == record.get(k) for k in ('source', 'source_id', 'rendition', 'capture', 'license', 'license_url')),
                                'Conflicting metadata for existing image identity')
                        summary['skipped'] += 1
                        continue
                    data = client.get(record['download_url'], image=True)
                    details = inspect_image(data, limits)
                    record.update({k: details[k] for k in ('bytes', 'sha256', 'width', 'height')})
                    record['retrieved_at'] = now()
                    unique_bytes = 0 if details['sha256'] in stored_hashes else len(data)
                    require(stored_bytes + unique_bytes <= limits['max_data_bytes'], 'Stored-image budget exceeded')
                    record['path'] = store_image(root, data, details['extension'])
                    stored_bytes += unique_bytes
                    action = 'downloaded'
                require(record['id'] not in {r['id'] for r in images}, 'Duplicate image identity')
                if action == 'reused':
                    filename = within(root, (output / record['path']).resolve())
                    data = filename.read_bytes()
                    details = inspect_image(data, limits)
                    unique_bytes = 0 if record['sha256'] in stored_hashes else len(data)
                    require(stored_bytes + unique_bytes <= limits['max_data_bytes'], 'Stored-image budget exceeded')
                    record['path'] = store_image(root, data, details['extension'])
                    stored_bytes += unique_bytes
                candidate_images = images + [record]
                manifest, _ = manifest_for(candidate_images, config['campaign_id'], previous, limits)
                atomic_json(manifest_path, manifest)
                images = candidate_images
                stored_hashes.add(record['sha256'])
                summary[action] += 1
                added += 1
                print(f'{action.upper()} {key}', flush=True)
            except (CollectionError, OSError, ValueError) as error:
                errors.append(dict(target=key, reason=str(error)))
                print(f'FAILED {key}: {error}', flush=True)
    manifest, warnings = manifest_for(images, config['campaign_id'], previous, limits)
    atomic_json(manifest_path, manifest)
    summary.update(failed=len(errors), images=len(images), new_observations=added, sequences=len(manifest['sequences']),
                   warnings=warnings, image_requests=client.image_requests,
                   requests=vars(client).get('requests', 0), discovery_requests=vars(client).get('metadata_requests', 0),
                   download_requests=client.image_requests, transferred_bytes=client.transferred, manifest=str(manifest_path))
    return summary


def load_observations(manifest_path, *, sequence_id=None, location_id=None):
    """Load a sequence/location into RGB PIL images plus trusted metadata/review flags.

    Returns {location, sequences, observations:[{metadata, image}]}. The complete
    unified data root (manifest + flat images) is the portable unit.
    """
    require((sequence_id is None) != (location_id is None), 'Select exactly one sequence or location')
    path = Path(manifest_path).resolve()
    manifest_bytes = path.read_bytes()
    data = json.loads(manifest_bytes)
    require(data.get('schema_version') == 2, 'Expected collection manifest v2')
    images = {r['id']: r for r in data['images']}
    require(len(images) == len(data['images']), 'Duplicate image IDs')
    sequences = data['sequences']
    if sequence_id is not None:
        chosen = next((s for s in sequences if s['id'] == sequence_id), None)
        require(chosen is not None, 'Unknown sequence ID')
        location_id = chosen['location_id']
        require(all(i in images for i in chosen['image_ids']), 'Sequence references a missing image')
        rows = [images[i] for i in chosen['image_ids']]
        sequences = [chosen]
    else:
        rows = sorted((r for r in images.values() if r['location_id'] == location_id), key=lambda r: capture_interval(r['capture'])[0])
        sequences = [s for s in sequences if s['location_id'] == location_id]
    location = next((x for x in data['locations'] if x['id'] == location_id), None)
    require(rows and (location is not None or sequence_id is not None), 'Unknown/empty location')
    observations = []
    for row in rows:
        validate_record(row, require_capture=sequence_id is None)
        filename, _ = validate_local(row, path.parent, path.parent.parent, data['image_limits'])
        with Image.open(filename) as image:
            rgb = image.convert('RGB')
        observations.append(dict(metadata=copy.deepcopy(row), image=rgb))
    return dict(location=location, sequences=sequences, observations=observations,
                manifest_sha256=digest(manifest_bytes))


def sample_dates(entries, settings, cap):
    """Choose unique nearest midday dates on a start-anchored grid; omit lone years."""
    start, end = (date.fromisoformat(settings[k]) for k in ('start_date', 'end_date'))
    available = sorted({date.fromisoformat(row['imgdate']) for row in entries
                        if start <= date.fromisoformat(row['imgdate']) <= end})
    selected = []
    wanted = start
    while wanted <= end:
        index = bisect_left(available, wanted)
        nearby = sorted((abs((available[i] - wanted).days), available[i], i)
                        for i in (index - 1, index) if 0 <= i < len(available))
        if nearby and nearby[0][0] <= settings['nearest_day_tolerance']:
            selected.append(available.pop(nearby[0][2]).isoformat())
        if (end - wanted).days < settings['interval_days']:
            break
        wanted += timedelta(days=settings['interval_days'])
    # The existing manifest groups PhenoCam by camera/year. Never plan singletons.
    result = []
    for year in sorted({day[:4] for day in selected}):
        group = sorted(day for day in selected if day[:4] == year)[:cap - len(result)]
        if len(group) >= settings.get('min_observations', 2):
            result.extend(group)
    return result


def site_distance(a, b):
    """Great-circle kilometres for approximate catalogue location diversity only."""
    lat1, lat2 = math.radians(a['Lat']), math.radians(b['Lat'])
    dlat, dlon = lat2 - lat1, math.radians(b['Lon'] - a['Lon'])
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(1, max(0, value))))


def phenocam_catalog_url(base, link):
    """Normalize the official API's HTTP pagination links without requesting HTTP."""
    parts = urlsplit(urljoin(base, link))
    if parts.scheme == 'http' and parts.netloc == 'phenocam.nau.edu' and parts.path == '/api/cameras/':
        parts = parts._replace(scheme='https')
    url = parts.geturl()
    require(allowed_url(url) == 'phenocam' and parts.path == '/api/cameras/' and not parts.fragment,
            'Unexpected catalogue pagination URL')
    return url


def discover_phenocam_elastic(config, client):
    """Metadata-only bounded camera discovery; freeze exact records for later reuse."""
    settings, template = config['elastic'], config['sources'][0]
    url, seen, cameras, issues = template['catalog_url'], set(), {}, []
    for _ in range(settings['max_catalog_pages']):
        if not url:
            break
        require(url not in seen, 'Repeated catalogue pagination URL')
        require(allowed_url(url) == 'phenocam' and urlsplit(url).path == '/api/cameras/', 'Unexpected catalogue pagination URL')
        seen.add(url)
        page = client.json(url)
        require(isinstance(page, dict) and isinstance(page.get('results'), list), 'Camera catalogue shape changed')
        for camera in page['results']:
            site = safe_name(camera['Sitename'])
            if site in cameras:
                require(cameras[site] == camera, 'Conflicting duplicate camera metadata')
            cameras[site] = camera
        url = phenocam_catalog_url(url, page['next']) if page.get('next') else None
    expanded = copy.deepcopy(config)
    expanded['sources'] = []
    records, chosen, locations = {}, [], []
    inspected = 0
    for site, camera in sorted(cameras.items()):
        remaining = config['limits']['max_images'] - len(records)
        if len(chosen) >= settings['max_locations'] or remaining < 2 or inspected >= settings['max_candidates']:
            break
        inspected += 1
        try:
            text = json.dumps(camera, ensure_ascii=False).casefold()
            if any(settings.get(k) and settings[k].casefold() not in text for k in ('country', 'region', 'city', 'query')):
                continue
            require(all(type(camera.get(k)) in (int, float) and math.isfinite(camera[k])
                        and abs(camera[k]) <= bound for k, bound in (('Lat', 90), ('Lon', 180))), 'Missing/invalid site coordinates')
            if any(site_distance(camera, other) < settings['min_location_distance_km'] for other in chosen):
                continue
            source = {k: v for k, v in template.items() if k != 'catalog_url'}
            source.update(location_id=site, location_name=site,
                          metadata_url='https://phenocam.nau.edu/api/cameras/?' + urlencode({'Sitename__iexact': site, 'format': 'json'}),
                          discovery_url=f'https://phenocam.nau.edu/api/middayimages/{site}/?format=json',
                          source_page=f'https://phenocam.nau.edu/webcam/sites/{site}/',
                          nearest_day_tolerance=0, tie_break='earlier_date_then_source_id')
            entries = client.json(source['discovery_url'])
            require(isinstance(entries, list), 'Midday index shape changed')
            dates = sample_dates(entries, settings, min(settings['images_per_location'], remaining))
            if not dates:
                issues.append(dict(location=site, reason='No two sampled dates in a shared year'))
                continue
            source.update(target_dates=dates, max_images=len(dates))
            proposed = [phenocam_record(source, day, camera, entries) for day in dates]
            for row in proposed:
                validate_record(row)
            require(len({r['id'] for r in proposed}) == len(proposed), 'Duplicate selected observation')
            records.update({r['target_key']: r for r in proposed})
            chosen.append(camera)
            expanded['sources'].append(source)
            locations.append(dict(location_id=site, dates=dates, images=len(dates),
                                  sequences=[dict(id=f'phenocam-{site}-{year}',
                                                  image_ids=[r['id'] for r in proposed if r['capture']['value'].startswith(year)])
                                             for year in sorted({d[:4] for d in dates})]))
        except (CollectionError, KeyError, TypeError, ValueError) as error:
            issues.append(dict(location=site, reason=str(error)))
            if 'phenocam' in getattr(client, 'blocked', set()):
                break
    report = dict(mode='elastic', source='phenocam', requested_max_images=config['limits']['max_images'],
                  proposed_images=len(records), proposed_locations=len(locations), locations=locations,
                  estimated_image_bytes=None, image_bytes_upper_bound=len(records) * config['limits']['max_image_bytes'],
                  max_data_bytes=config['limits']['max_data_bytes'], max_download_bytes=config['limits']['max_download_bytes'],
                  catalogue_truncated=bool(url), cameras_inspected=inspected, issues=issues,
                  shortfall=config['limits']['max_images'] - len(records))
    return dict(schema_version=1, request=config, expanded_config=expanded, records=records, report=report)


def source_context(record, text, *, license_name, license_url):
    """Keep source narrative separate from capture metadata and generated answers."""
    record['contextual_text'] = [dict(kind='source_description', text=clean_text(text),
        source_url=record['source_page'], revision_url=record.get('source_revision_url'),
        retrieved_at=now(), license=license_name, license_url=license_url,
        uncertainty='Source assertion; not verified visual evidence or a supervision target.')]
    return record


def subject_matches(subject, settings):
    """Preferences filter configured places; they are not inferred geolocation."""
    return all(not settings.get(k) or settings[k].casefold() in subject.get(k, '').casefold()
               for k in ('country', 'region', 'city'))


def archive_sample(rows, settings, cap):
    """Retain disjoint date intervals separated by the requested minimum day gap."""
    start, end = (date.fromisoformat(settings[k]) for k in ('start_date', 'end_date'))
    selected, identities = [], set()
    for row in sorted(rows, key=lambda r: (capture_interval(r['capture'])[0], r['id'])):
        low, high = capture_interval(row['capture'])
        if low < start or high > end or row['id'] in identities:
            continue
        if selected and (low - capture_interval(selected[-1]['capture'])[1]).days < settings['interval_days']:
            continue
        selected.append(row)
        identities.add(row['id'])
        if len(selected) >= cap:
            break
    return selected if len(selected) >= 2 else []


def commons_candidate(source, subject, page, metadata_url):
    """Accept only explicit own-work CC photographs with unambiguous source dates."""
    info, revision = page['imageinfo'][0], page['revisions'][0]
    meta = info['extmetadata']
    value = lambda key: clean_text(meta.get(key, {}).get('value', ''))
    wiki = revision['slots']['main']['*']
    require(info.get('mime') == 'image/jpeg' and info.get('thumbwidth') == 1280, 'Unsupported photo rendition')
    require(re.search(r'\{\{\s*Information\s*\|', wiki, re.I) and
            re.search(r'\|\s*source\s*=\s*\{\{own\}\}', wiki, re.I) and
            not re.search(r'\{\{\s*(?:artwork|photograph)\b', wiki, re.I), 'Not an explicit own-work photograph')
    license_name = value('LicenseShortName')
    match = re.fullmatch(r'CC BY(-SA)? ([1-4]\.0|2\.5)', license_name)
    require(match is not None, 'Unsupported/ambiguous photograph license')
    license_template = 'cc-by' + ('-sa' if match[1] else '') + '-' + match[2]
    licenses = re.findall(r'\{\{\s*self\s*\|\s*([^{}]+)\}\}', wiki, re.I)
    require(len(licenses) == 1 and licenses[0].strip().lower() == license_template,
            'Photograph license needs individual review')
    raw = value('DateTimeOriginal')
    dated = re.fullmatch(r'(\d{4}(?:-\d{2}(?:-\d{2})?)?)(?:[ T]\d{2}:\d{2}:\d{2})?', raw)
    require(dated is not None, 'Missing/ambiguous capture date; upload date is not a substitute')
    date_field = re.search(r'\|\s*date\s*=\s*([^\n|}]+)', wiki, re.I)
    require(date_field is not None and date_field[1].strip() == raw, 'Capture-date sources disagree')
    require(subject['name'].casefold() in (page['title'] + ' ' + value('ImageDescription')).casefold(),
            'Named physical subject absent from title/description')
    revision_url = 'https://commons.wikimedia.org/w/index.php?oldid=' + str(revision['revid'])
    target = dict(page_id=page['pageid'], source_page=info['descriptionurl'], expected_capture_date=dated[1],
                  expected_license=license_name, creator=value('Artist'), reviewed_revision_url=revision_url)
    record = base_record(source, target, page['pageid'], info['thumburl'],
        capture(dated[1], raw, revision_url, 'Contributor-asserted capture date; timezone unknown.'),
        value('Artist'), value('Credit'), license_name, value('LicenseUrl'), revision_url)
    record.update(source_page=info['descriptionurl'], source_revision_url=revision_url,
                  metadata_url=metadata_url, title=page['title'], discovery_target=target,
                  rights_notes='Own-work CC claim cross-checked against file revision; depicted works, people and actual viewpoint still require review. Training hold.')
    return source_context(record, value('ImageDescription'), license_name='Commons description text: CC BY-SA 4.0; embedded material may differ',
                          license_url='https://commons.wikimedia.org/wiki/Commons:Licensing')


def discover_commons_elastic(source, subject, config, client, issues):
    """Bounded official category/search pagination; never follow image URLs here."""
    settings = config['elastic']
    params = dict(action='query', prop='imageinfo|revisions', iiprop='url|size|mime|extmetadata',
                  iiurlwidth=1280, rvprop='ids|content', rvslots='main', format='json')
    if subject.get('category'):
        params.update(generator='categorymembers', gcmtitle='Category:' + subject['category'].removeprefix('Category:'), gcmtype='file', gcmlimit=10)
    else:
        query = subject.get('query') or ' '.join(filter(None, (subject['name'], subject.get('city'), subject.get('country'))))
        params.update(generator='search', gsrsearch=query, gsrnamespace=6, gsrlimit=10)
    rows, seen, continuation, visited = [], set(), {}, set()
    for _ in range(settings['max_catalog_pages']):
        url = source['api_url'] + '?' + urlencode(dict(params, **continuation))
        require(url not in visited, 'Repeated Commons pagination')
        visited.add(url)
        data = client.json(url)
        for page in data.get('query', {}).get('pages', {}).values():
            if page['pageid'] in seen:
                continue
            if len(seen) >= settings['max_candidates']:
                break
            seen.add(page['pageid'])
            try:
                row = commons_candidate(source, subject, page, url)
                validate_record(row)
                rows.append(row)
            except (CollectionError, KeyError, TypeError, ValueError, IndexError) as error:
                issues.append(dict(source='commons', item=page.get('pageid'), reason=str(error)))
        continuation = data.get('continue', {})
        require(set(continuation) <= {'continue', 'gcmcontinue', 'gsroffset'}, 'Unexpected Commons continuation')
        if not continuation or len(seen) >= settings['max_candidates']:
            break
    if continuation:
        issues.append(dict(source='commons', location=subject['id'], reason='Catalogue/candidate bound reached; discovery truncated'))
    return rows


def discover_loc_elastic(source, subject, config, client, issues):
    """Search the verified Harris & Ewing collection; retain exact catalogue years."""
    settings, rows, seen = config['elastic'], [], set()
    query = subject.get('query') or subject['name']
    for number in range(1, settings['max_catalog_pages'] + 1):
        url = source['catalog_url'] + '?' + urlencode(dict(fo='json', q=query, c=10, sp=number))
        data = client.json(url)
        for candidate in data.get('results', []):
            item = candidate.get('item', {})
            identity = str(item.get('id', ''))
            if identity in seen:
                continue
            if len(seen) >= settings['max_candidates']:
                break
            seen.add(identity)
            try:
                safe_name(identity)
                require(subject['name'].casefold() in candidate.get('title', '').casefold(), 'Named physical subject absent from title')
                raw = item.get('created_published', '')
                match = re.fullmatch(r'\[?(\d{4})\]?\.?', raw.strip())
                require(match is not None, 'Ambiguous catalogue year; normalized search date ignored')
                target = dict(item_id=identity, capture_year=match[1])
                row = discover_loc(source, target, client)
                row['discovery_target'] = target
                source_context(row, row['title'], license_name='LOC catalogue description; item rights advisory retained separately',
                               license_url='https://www.loc.gov/legal/')
                validate_record(row)
                rows.append(row)
            except (CollectionError, KeyError, TypeError, ValueError, IndexError) as error:
                issues.append(dict(source='loc', item=identity, reason=str(error)))
                if 'loc' in getattr(client, 'blocked', set()):
                    return rows
        if not data.get('pagination', {}).get('next'):
            break
        if len(seen) >= settings['max_candidates'] or number == settings['max_catalog_pages']:
            issues.append(dict(source='loc', reason='Catalogue/candidate bound reached; discovery truncated'))
            break
    return rows


def discover_nps_elastic(template, config, client, issues):
    """Discover published left/right pairs, keeping separate viewpoints separate."""
    page = client.text(template['source_page'])
    blocks = re.split(r'<div\s+class="ImageComparison">', page)[1:]
    settings = config['elastic']
    for block in blocks[:settings['max_candidates']]:
        try:
            urls = re.findall(r'<img\s+src="([^"]+)"', block)[:2]
            captions = [clean_text(x) for x in re.findall(r'<div class="ImageComparison__Caption col-sm-6">(.*?)</div>', block, re.S)[:2]]
            require(len(urls) == len(captions) == 2, 'NPS comparison layout changed')
            parts = []
            for caption in captions:
                match = re.search(r'(' + '|'.join(MONTHS) + r') (\d{1,2}), (\d{4})', caption)
                require(match is not None, 'NPS date needs individual review')
                prefix = re.sub(r'^(Left|Right) image\s*', '', caption[:match.start()])
                prefix = re.sub(r'\b(?:photographed|on)\b', '', prefix, flags=re.I).strip()
                prefix = ' '.join(prefix.split())
                credit = re.search(r'Credit: ((?:USGS|NPS) .+)$', caption)
                require(credit is not None, 'NPS photograph lacks agency credit')
                parts.append((prefix, date(int(match[3]), MONTHS.index(match[1]) + 1, int(match[2])).isoformat(), credit[1]))
            require(parts[0][0].casefold() == parts[1][0].casefold(), 'NPS pair viewpoint descriptions disagree')
            if settings.get('query') and settings['query'].casefold() not in parts[0][0].casefold():
                continue
            # Prefix-derived identity is independent of selected dates and page ordering.
            location = 'view-' + digest((template['source_page'] + parts[0][0].casefold()).encode())[:16]
            source = dict(template, location_id=location, location_name=parts[0][0])
            rows = []
            for url, caption, (_, day, creator) in zip(urls, captions, parts):
                url = urljoin(template['source_page'], html.unescape(url))
                require(allowed_url(url) == 'nps' and urlsplit(url).path.startswith('/common/uploads/'), 'Unexpected NPS asset URL')
                query = parse_qs(urlsplit(url).query)
                require(query.get('format') == ['webp'] and query.get('maxWidth') == ['1300'], 'Unsupported NPS rendition')
                asset = Path(urlsplit(url).path).stem
                target = dict(id=asset, download_url=url, capture_date=day, creator=creator,
                              expected_license='U.S. public domain (agency-authored work)')
                row = base_record(source, target, asset, url, capture(day, caption, template['source_page']),
                    creator, creator, 'U.S. public domain (agency-authored work)', template['license_evidence_urls'][0], template['license_evidence_urls'][0])
                row['discovery_target'] = target
                source_context(row, caption, license_name='Agency caption; third-party exceptions require review', license_url=template['license_evidence_urls'][0])
                validate_record(row)
                rows.append(row)
            yield source, rows
        except (CollectionError, KeyError, TypeError, ValueError, IndexError) as error:
            issues.append(dict(source='nps', reason=str(error)))


def query_tokens(value):
    """Literal word matching against configured scene/coverage descriptors, not geocoding."""
    return set(re.findall(r'[^\W_]+', value.casefold()))


def discovery_routes(config):
    """Route a broad query to named scenes; never label an entire city as one pair."""
    settings = config['elastic']
    wanted = query_tokens(settings.get('query', ''))
    jobs, searched, skipped = [], [], []
    for template in config['sources']:
        name = template['source']
        if name in ('commons', 'loc'):
            subjects = [x for x in settings.get('subjects', []) if name in x['sources'] and subject_matches(x, settings)
                        and wanted <= query_tokens(' '.join(str(x.get(k, '')) for k in ('name', 'country', 'region', 'city', 'tags')))]
            if subjects:
                jobs.extend((template, subject) for subject in subjects)
            else:
                skipped.append(dict(source=name, reason='No configured physical scene matches query/geography; arbitrary city/event grouping is not supported'))
                continue
        else:
            coverage = query_tokens(' '.join(str(template.get(k, '')) for k in ('country', 'region', 'city', 'tags')))
            if wanted and not wanted <= coverage or not subject_matches(template, settings):
                skipped.append(dict(source=name, reason='Provider catalogue/published-page coverage does not support this query/geography'))
                continue
            jobs.append((template, None))
        searched.append(dict(source=name, reason='General diversity discovery' if not wanted else 'Matching configured scenes/provider coverage'))
    # Interleave providers before visiting the second subject of any one provider.
    ordered = []
    while jobs:
        for name in RENDITIONS:
            job = next((j for j in jobs if j[0]['source'] == name), None)
            if job is not None:
                ordered.append(job)
                jobs.remove(job)
    return ordered, searched, skipped


def physical_location(row):
    """Use explicit scene identity; known NPS viewpoints share their named glacier."""
    if row['source'] == 'nps':
        name = re.match(r'(.*?) Glacier', row['location_name'], re.I)
        if name:
            return 'nps-glacier-' + name[1].casefold().replace(' ', '-')
    return row.get('physical_location_id') or row['location_id']


def discover_elastic(config, client, previous=None):
    """Gather bounded candidates, then balance complete groups across sources/geography."""
    previous = previous or {}
    settings = config['elastic']
    jobs, searched, skipped = discovery_routes(config)
    if isinstance(client, HttpClient) and searched:
        share = max(1, client.limits.get('max_discovery_requests', 200) // len(searched))
        client.discovery_allowances = {entry['source']: share for entry in searched}
    pools, issues = [], []
    for template, subject in jobs:
        name = template['source']
        try:
            child = copy.deepcopy(config)
            child['elastic'].pop('query', None)
            if name == 'phenocam':
                child['sources'] = [template]
                plan = discover_phenocam_elastic(child, client)
                groups = [(s, [r for r in plan['records'].values() if r['location_id'] == s['location_id']]) for s in plan['expanded_config']['sources']]
                issues.extend(plan['report']['issues'])
                if plan['report']['catalogue_truncated']:
                    issues.append(dict(source=name, reason='Camera catalogue truncated by page bound'))
            elif name == 'nps':
                groups = list(discover_nps_elastic(template, child, client, issues))
            else:
                source = dict(template, location_id=subject['id'], location_name=subject['name'])
                discover = discover_commons_elastic if name == 'commons' else discover_loc_elastic
                groups = [(source, discover(source, subject, child, client, issues))]
            for source, rows in groups:
                geography = {k: (subject or template).get(k) or 'unknown' for k in ('country', 'region', 'city')}
                for row in rows:
                    row.setdefault('geography', dict(geography, basis='Configured discovery coverage; not independently geocoded'))
                pools.append((source, rows, geography))
        except (CollectionError, KeyError, TypeError, ValueError, IndexError) as error:
            issues.append(dict(source=name, reason=str(error)))
    existing = {r['id']: r for r in previous.get('images', [])}
    counts, source_counts, geo_counts = {}, {}, {}
    for row in list(existing.values()) + previous.get('retained_images', []):
        key = previous.get('physical_locations', {}).get(row['id']) or physical_location(row)
        counts[key] = counts.get(key, 0) + 1
        source_counts[row['source']] = source_counts.get(row['source'], 0) + 1
        country = row.get('geography', {}).get('country', 'unknown')
        geo_counts[country] = geo_counts.get(country, 0) + 1
    expanded = copy.deepcopy(config)
    expanded['sources'] = []
    records, locations = {}, []
    # Smallest represented source, then geography; stable tie-breaking is reproducible.
    while pools and len(records) < config['limits']['max_images'] and len(locations) < settings['max_locations']:
        pools.sort(key=lambda p: (source_counts.get(p[0]['source'], 0), geo_counts.get(p[2]['country'], 0), p[0]['location_id']))
        source, candidates, geography = pools.pop(0)
        remaining = config['limits']['max_images'] - len(records)
        candidates = [r for r in candidates if r['id'] not in existing and r['id'] not in {v['id'] for v in records.values()}]
        if not candidates:
            continue
        key = physical_location(candidates[0])
        cap = min(settings['images_per_location'], settings.get('max_images_per_physical_location', 12) - counts.get(key, 0), remaining)
        if cap < settings.get('min_observations', 2):
            issues.append(dict(source=source['source'], location=source['location_id'], reason='Insufficient new-image or physical-location capacity for a complete sequence'))
            continue
        if source['source'] == 'phenocam':
            allowed = sample_dates([dict(imgdate=r['capture']['value']) for r in candidates], settings, cap)
            rows = [r for r in candidates if r['capture']['value'] in allowed]
        else:
            rows = archive_sample(candidates, settings, cap)
        if len(rows) < settings.get('min_observations', 2):
            issues.append(dict(source=source['source'], location=source['location_id'], reason='No complete temporally sampled candidate sequence'))
            continue
        if source['source'] == 'phenocam':
            source['target_dates'] = [r['capture']['value'] for r in rows]
        else:
            source['items'] = [r.pop('discovery_target') for r in rows]
        source['max_images'] = len(rows)
        records.update({r['target_key']: r for r in rows})
        expanded['sources'].append(source)
        counts[key] = counts.get(key, 0) + len(rows)
        source_counts[source['source']] = source_counts.get(source['source'], 0) + len(rows)
        geo_counts[geography['country']] = geo_counts.get(geography['country'], 0) + len(rows)
        sequences, _ = build_sequences([dict(r, sha256=r['id']) for r in rows], {})
        locations.append(dict(source=source['source'], location_id=source['location_id'], physical_location_id=key,
            geography=geography, dates=[r['capture']['value'] for r in rows], images=len(rows),
            sequences=[dict(id=s['id'], image_ids=s['image_ids']) for s in sequences],
            suitability='Metadata-grouped candidates; visual comparison not verified'))
    report = dict(mode='elastic', sources_searched=searched, sources_skipped=skipped,
        requested_new_images=config['limits']['max_images'], proposed_images=len(records), proposed_locations=len(locations),
        locations=locations, issues=issues, shortfall=config['limits']['max_images'] - len(records),
        geographical_coverage=sorted({x['geography']['country'] for x in locations}),
        estimated_image_bytes=None, image_bytes_upper_bound=len(records) * config['limits']['max_image_bytes'],
        estimated_download_requests=len(records), max_data_bytes=config['limits']['max_data_bytes'],
        limitations=['Metadata grouping does not prove visual overlap.', 'Configured scene catalogue and provider bounds limit coverage.',
                    'Balancing is best-effort among eligible candidates; source or geography quotas are not guaranteed.'])
    return dict(schema_version=1, request=config, expanded_config=expanded, records=records, report=report)


def elastic(config, data_root, *, preview=False, client=None, new_batch=False):
    """Resume an embedded request in the one registry; count means new observations."""
    root = Path(data_root).expanduser().resolve()
    manifest_path = within(root, root / 'collected/manifest.json')
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    require(not previous or previous.get('storage_version') == 1, 'Migrate the existing dataset before collection')
    selection = [config['elastic'], config['sources'], config['limits']['max_images']]
    selection_hash = digest(json.dumps(selection, sort_keys=True).encode())
    saved = previous.get('collection_requests', {})
    matches = [p for p in saved.values() if p['selection_hash'] == selection_hash]
    plan = matches[-1] if matches and not new_batch else None
    client = client or HttpClient(config)
    if plan is None:
        plan = discover_elastic(config, client, previous)
        plan.update(selection_hash=selection_hash, created_at=now())
    completed = {r['id'] for r in previous.get('images', [])}
    pending = [r['id'] for r in plan['records'].values() if r['id'] not in completed]
    report = dict(plan['report'], saved_plan=bool(matches and not new_batch), remaining_new_images=len(pending),
        image_requests=client.image_requests, discovery_requests=vars(client).get('metadata_requests', 0),
        download_requests=client.image_requests, requests=vars(client).get('requests', 0), transferred_bytes=client.transferred,
        discovery_request_limit=config['limits'].get('max_discovery_requests'),
        download_request_reserve=config['limits'].get('max_requests', 0) - config['limits'].get('max_discovery_requests', 0))
    if preview:
        return report
    require(plan['records'], 'No complete temporal candidates discovered; no images requested')
    if not (matches and not new_batch):
        previous, _ = manifest_for(previous.get('images', []), 'unified', previous, config['limits'])
        request_id = selection_hash + '-' + str(len(previous.get('collection_requests', {})))
        previous.setdefault('collection_requests', {})[request_id] = plan
        atomic_json(manifest_path, previous)
    expanded = dict(plan['expanded_config'], limits=config['limits'], user_agent=config['user_agent'])
    result = collect(expanded, root, client, planned_records=plan['records'])
    result['discovery'] = report
    return result


def collection_args(argv=None):
    """Apply elastic CLI overrides; keep the fixed pilot command and config intact."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--mode', choices=('fixed', 'elastic'))
    parser.add_argument('--count', type=int, help='Maximum NEW observations (default from central config)')
    parser.add_argument('--new-batch', action='store_true', help='Discover another batch instead of resuming the matching request')
    parser.add_argument('--data-root', help='Overrides VLM_DATA_DIR and the configured default')
    parser.add_argument('--preview', action='store_true', help='Elastic metadata discovery only; no image requests or writes')
    parser.add_argument('--source', help='Comma-separated configured sources, or all')
    for key in ('max-images', 'max-locations', 'images-per-location', 'interval-days', 'max-download-bytes', 'max-data-bytes', 'max-requests'):
        parser.add_argument('--' + key, type=int)
    for key in ('start-date', 'end-date', 'campaign-id', 'country', 'region', 'city', 'query'):
        parser.add_argument('--' + key)
    args = parser.parse_args(argv)
    config_path = args.config or str(Path(__file__).resolve().parents[1] / 'configs' /
                                   ('collection_pilot.json' if args.mode == 'fixed' else 'collection.json'))
    config = json.loads(Path(config_path).read_text())
    if args.mode:
        config['mode'] = args.mode
    if args.count is not None:
        require(args.max_images is None, 'Use --count or --max-images, not both')
        args.max_images = args.count
    if args.new_batch:
        config['_new_batch'] = True
    overrides = {k: v for k, v in vars(args).items() if v is not None and k not in ('config', 'mode', 'data_root', 'preview', 'count', 'new_batch')}
    require(not overrides and not args.preview or config.get('mode') == 'elastic', 'Size/source overrides and preview require elastic mode')
    for key, value in overrides.items():
        if key in ('max_images', 'max_download_bytes', 'max_data_bytes', 'max_requests'):
            config['limits'][key] = value
        elif key == 'source':
            selected = [s['source'] for s in config['sources']] if value == 'all' else value.split(',')
            require(set(selected) <= {s['source'] for s in config['sources']}, 'Source absent from central config')
            config['sources'] = [s for s in config['sources'] if s['source'] in selected]
        elif key == 'campaign_id':
            config[key] = value
        else:
            config['elastic'][key] = value
    if config.get('mode') == 'elastic':
        limits = config['limits']
        require(limits['max_requests'] >= 2, 'Reserve requests for both discovery and image retrieval')
        limits['max_discovery_requests'] = min(limits.get('max_discovery_requests', 200), limits['max_requests'] // 2)
        limits['max_discovery_bytes'] = min(limits.get('max_discovery_bytes', 67108864), limits['max_download_bytes'] // 2)
    validate_config(config)
    root = args.data_root or os.environ.get(config.get('data_root_env', 'VLM_DATA_DIR')) or config['data_root_default']
    return config, root, args.preview


def main(argv=None):
    try:
        config, root, preview = collection_args(argv)
        summary = (elastic(config, root, preview=preview, new_batch=config.pop('_new_batch', False)) if config.get('mode') == 'elastic' else collect(config, root))
        print(json.dumps(summary, indent=2))
        return int(summary.get('failed', 0) > 0 or (preview and not summary['proposed_images']))
    except KeyboardInterrupt:
        print('Interrupted. Rerun the same command; completed manifest entries will be reused.')
        return 130
    except (CollectionError, OSError, ValueError, KeyError, TypeError) as error:
        print(f'Collection stopped: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
