#!/usr/bin/env python3
"""Collect the configured pilot; import load_observations for direct VLM inputs.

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
import os
import re
import tempfile
import time
from datetime import date, datetime, timezone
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
        self.transferred = self.image_requests = 0

    def get(self, url, *, image=False):
        provider = allowed_url(url)
        require(provider not in self.blocked, f'{provider}: rate limited; retry later')
        if not image and url in self.cache:
            return self.cache[url]
        require(self.transferred < self.limits['max_download_bytes'], 'Run transfer limit reached')
        cap = self.limits['max_image_bytes' if image else 'max_metadata_bytes']
        attempts = self.limits['max_attempts']
        for attempt in range(attempts):
            wait = self.limits['min_request_interval_seconds'] - (
                self.clock() - self.last_request.get(provider, -1e20))
            if wait > 0:
                self.sleep(wait)
            self.last_request[provider] = self.clock()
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
                        chunk = response.read(min(65536, max(0, remaining) + 1))
                        if not chunk:
                            break
                        self.transferred += len(chunk)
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
        require(not isinstance(data, dict) or 'error' not in data, 'Provider returned an API error')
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
    config = json.loads(Path(path).read_text())
    require(config.get('schema_version') == 1, 'Unsupported config schema')
    safe_name(config['campaign_id'])
    require(isinstance(config.get('user_agent'), str) and '\n' not in config['user_agent'], 'Invalid User-Agent')
    limits = config['limits']
    for key in ('max_images', 'max_download_bytes', 'max_data_bytes', 'max_image_bytes',
                'max_metadata_bytes', 'max_pixels', 'min_short_edge', 'timeout_seconds', 'max_attempts'):
        require(type(limits.get(key)) is int and limits[key] > 0, f'Invalid limit: {key}')
    require(1 <= limits['max_attempts'] <= 3 and 0 < limits['timeout_seconds'] <= 60, 'Unbounded timeout/retries')
    require(limits['min_request_interval_seconds'] >= 7, 'Provider interval must be at least seven seconds')
    delays = limits['retry_delays_seconds']
    require(len(delays) >= limits['max_attempts'] - 1 and all(0 <= x <= 60 for x in delays), 'Invalid retry delays')
    require(config.get('training_approved') is False, 'Collection does not approve training')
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
    locations = {}
    for row in images:
        locations.setdefault(row['location_id'], dict(id=row['location_id'], name=row['location_name'], coordinates=row.get('coordinates')))
    sequences, warnings = build_sequences(images, previous)
    image_limits = {k: limits[k] for k in ('max_image_bytes', 'max_pixels', 'min_short_edge')}
    return dict(schema_version=2, campaign_id=campaign_id, updated_at=now(), image_limits=image_limits,
                locations=list(locations.values()), images=images, sequences=sequences), warnings


def validate_record(record, *, require_capture=True):
    """Validate provenance; explicit sequence loading alone permits missing dates."""
    for field in ('id', 'source_id', 'location_id', 'rendition', 'source_page', 'metadata_url',
                  'download_url', 'creator', 'license', 'license_url', 'license_evidence_url'):
        require(bool(record.get(field)), f'Missing metadata: {field}')
    require(record['source'] in DISCOVER and record['training_status'] == 'hold', 'Unsupported source/training status')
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


def collect(config, data_root, client=None):
    """Return a summary, retaining partial successes; never launch sources outside config."""
    root = Path(data_root).expanduser().resolve()
    output = within(root, root / 'collected')
    manifest_path = within(root, output / 'manifest.json')
    limits = config['limits']
    client = client or HttpClient(config)
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if previous:
        require(previous.get('schema_version') == 2 and previous.get('campaign_id') == config['campaign_id'], 'Existing manifest belongs to another schema/campaign')
        require(len({r['id'] for r in previous['images']}) == len(previous['images']), 'Duplicate manifest IDs')
    sample_path = within(root, root / 'inference_test' / 'manifest.json')
    samples = json.loads(sample_path.read_text()).get('images', []) if sample_path.exists() else []
    images, errors = [], []
    summary = dict(downloaded=0, reused=0, skipped=0, failed=0, failures=errors)
    configured_keys = {target_key(s, t) for s in config['sources'] for t in targets(s)}
    require(all(r.get('target_key') in configured_keys for r in previous.get('images', [])), 'Existing campaign has targets absent from config; use a separate data root')
    for row in previous.get('images', []):
        try:
            validate_record(row)
            validate_local(row, output, root, limits)
            images.append(row)
        except (CollectionError, OSError, KeyError, ValueError) as error:
            print(f'RECHECK {row.get("id", "unknown")}: {error}', flush=True)
    require(len(images) <= limits['max_images'], 'Existing manifest exceeds image cap')
    require(sum(r['bytes'] for r in images) <= limits['max_data_bytes'], 'Existing manifest exceeds referenced-image budget')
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
                require(len(images) < limits['max_images'], 'Campaign image limit reached')
                record = reuse_sample(source, target, samples, sample_path.parent, root, limits)
                if record:
                    validate_record(record)
                    action = 'reused'
                else:
                    try:
                        record = DISCOVER[source['source']](source, target, client)
                    except (KeyError, IndexError, TypeError) as error:
                        raise CollectionError(f'{source["source"]}: metadata shape changed ({type(error).__name__})') from error
                    validate_record(record)
                    require(record['id'] not in {r['id'] for r in images}, 'Two targets selected the same observation')
                    data = client.get(record['download_url'], image=True)
                    details = inspect_image(data, limits)
                    record.update({k: details[k] for k in ('bytes', 'sha256', 'width', 'height')})
                    record['retrieved_at'] = now()
                    duplicate = next((r for r in images if r['sha256'] == details['sha256']), None)
                    if duplicate:
                        record['path'] = duplicate['path']
                    else:
                        # A valid pre-existing path is never overwritten with different bytes.
                        path = within(root, output / source['source'] / safe_name(record['location_id']) / (record['id'] + '.' + details['extension']))
                        if path.exists():
                            require(path.is_file() and path.stat().st_size == len(data) and digest(path.read_bytes()) == details['sha256'], 'Existing destination differs; review it before retrying')
                        else:
                            require(sum(r['bytes'] for r in images) + len(data) <= limits['max_data_bytes'], 'Stored-image budget exceeded')
                            path.parent.mkdir(parents=True, exist_ok=True)
                            fd, temporary = tempfile.mkstemp(prefix='.download-', suffix='.part', dir=path.parent)
                            try:
                                with os.fdopen(fd, 'wb') as stream:
                                    stream.write(data)
                                os.replace(temporary, path)
                            finally:
                                if os.path.exists(temporary):
                                    os.unlink(temporary)
                        record['path'] = Path(os.path.relpath(path, output)).as_posix()
                    action = 'downloaded'
                require(record['id'] not in {r['id'] for r in images}, 'Duplicate image identity')
                require(sum(r['bytes'] for r in images) + record['bytes'] <= limits['max_data_bytes'], 'Referenced-image budget exceeded')
                candidate_images = images + [record]
                manifest, _ = manifest_for(candidate_images, config['campaign_id'], previous, limits)
                atomic_json(manifest_path, manifest)
                images = candidate_images
                summary[action] += 1
                print(f'{action.upper()} {key}', flush=True)
            except (CollectionError, OSError, ValueError) as error:
                errors.append(dict(target=key, reason=str(error)))
                print(f'FAILED {key}: {error}', flush=True)
    manifest, warnings = manifest_for(images, config['campaign_id'], previous, limits)
    atomic_json(manifest_path, manifest)
    summary.update(failed=len(errors), images=len(images), sequences=len(manifest['sequences']),
                   warnings=warnings, image_requests=client.image_requests,
                   transferred_bytes=client.transferred, manifest=str(manifest_path))
    return summary


def load_observations(manifest_path, *, sequence_id=None, location_id=None):
    """Load a sequence/location into RGB PIL images plus trusted metadata/review flags.

    Returns {location, sequences, observations:[{metadata, image}]}. The complete
    data root (collected + referenced validation samples) is the portable unit.
    """
    require((sequence_id is None) != (location_id is None), 'Select exactly one sequence or location')
    path = Path(manifest_path).resolve()
    data = json.loads(path.read_text())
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
    return dict(location=location, sequences=sequences, observations=observations)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='configs/collection_pilot.json')
    parser.add_argument('--data-root', help='Overrides VLM_DATA_DIR and the configured default')
    args = parser.parse_args(argv)
    try:
        config = read_config(args.config)
        root = args.data_root or os.environ.get(config.get('data_root_env', 'VLM_DATA_DIR')) or config['data_root_default']
        summary = collect(config, root)
        print(json.dumps(summary, indent=2))
        return 1 if summary['failed'] else 0
    except KeyboardInterrupt:
        print('Interrupted. Rerun the same command; completed manifest entries will be reused.')
        return 130
    except (CollectionError, OSError, ValueError, KeyError, TypeError) as error:
        print(f'Collection stopped: {error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
