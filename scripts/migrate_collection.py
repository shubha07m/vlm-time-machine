"""One-time, offline consolidation; originals retire only after registry verification."""
import argparse
import base64
import copy
import json
from pathlib import Path
import sys

from PIL import Image

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import collect_data as c


def verify_registry(root, manifest):
    """Check all stored bytes, aliases, sequence membership and archived documents."""
    root = Path(root).resolve()
    rows = manifest['images'] + manifest.get('retained_images', [])
    ids = {r['id'] for r in rows}
    c.require(len(ids) == len(rows), 'Duplicate consolidated image ID')
    for row in rows:
        c.require(Path(row['path']).parent == Path('images'), 'Image outside flat directory')
        c.validate_local(row, root / 'collected', root, manifest['image_limits'])
    for item in manifest.get('legacy_assets', []):
        filename = c.within(root, root / 'collected' / item['path'])
        c.require(c.digest(filename.read_bytes()) == item['sha256'], 'Preserved artifact checksum mismatch')
    c.require(all(i in ids for i in manifest.get('image_aliases', {}).values()), 'Dangling legacy alias')
    active_ids = {r['id'] for r in manifest['images']}
    for sequence in manifest['sequences']:
        c.require(set(sequence['image_ids']) <= active_ids, 'Dangling sequence member')
    for doc in manifest.get('legacy_documents', {}).values():
        body = doc['text'].encode('utf-8') if 'text' in doc else base64.b64decode(doc['base64'])
        c.require(c.digest(body) == doc['sha256'], 'Archived document checksum mismatch')
    return dict(observations=len(manifest['images']), retained_images=len(manifest.get('retained_images', [])),
                unique_photo_files=len({r['path'] for r in rows}), sequences=len(manifest['sequences']),
                aliases=len(manifest.get('image_aliases', {})))


def migrate(data_root, *, apply=False, retire=False):
    """Inventory first, refuse conflicts, copy/verify, publish atomically, then retire."""
    root = Path(data_root).expanduser().resolve()
    path = root / 'collected/manifest.json'
    current = json.loads(path.read_text()) if path.exists() else {}
    if current.get('storage_version') == 1:
        c.require('migration' in current, 'Registry already unified; no migration inventory to retire')
        summary = verify_registry(root, current)
        if retire:
            retire_originals(root, current)
        return dict(summary, already_migrated=True)
    manifests = sorted(root.rglob('manifest.json'), key=lambda p: (p != path, str(p)))
    manifests = [p for p in manifests if p.relative_to(root).parts[0] not in ('inference', 'training')]
    docs = {p: json.loads(p.read_text()) for p in manifests}
    c.require(docs, 'No collection manifests found')
    limits = dict(max_image_bytes=4194304, max_pixels=40000000, min_short_edge=480)
    for doc in docs.values():
        for key, value in doc.get('image_limits', {}).items():
            limits[key] = min(limits[key], value) if key == 'min_short_edge' else max(limits[key], value)
    records, sequences, locations, aliases, retained = {}, {}, {}, {}, []
    physical = {}
    files, referenced = {}, set()
    for source, doc in docs.items():
        c.require(doc.get('schema_version') in (1, 2), 'Unsupported legacy manifest: ' + str(source))
        for old in doc['images']:
            filename, details = c.validate_local(old, source.parent, root, limits)
            referenced.add(filename.resolve())
            files[filename.resolve()] = (old['sha256'], details['extension'])
        if doc['schema_version'] != 2:
            continue
        for old in doc['images']:
            c.validate_record(old)
            row = copy.deepcopy(old)
            row['path'] = 'images/' + row['sha256'] + '.' + files[(source.parent / old['path']).resolve()][1]
            if row['id'] in records:
                c.require(records[row['id']] == row, 'Conflicting records for canonical ID: ' + row['id'])
            records[row['id']] = row
        for sequence in doc['sequences']:
            c.require(sequence['id'] not in sequences or sequences[sequence['id']] == sequence,
                      'Conflicting sequence: ' + sequence['id'])
            sequences[sequence['id']] = copy.deepcopy(sequence)
        for location in doc['locations']:
            c.require(location['id'] not in locations or locations[location['id']] == location,
                      'Conflicting location: ' + location['id'])
            locations[location['id']] = copy.deepcopy(location)
    physical.update({i: c.physical_location(r) for i, r in records.items()})
    for source, doc in docs.items():
        if doc['schema_version'] != 1:
            continue
        for old in doc['images']:
            matches = [r for r in records.values() if r['source'] == c.SOURCE_NAMES.get(old.get('source'))
                       and r['source_id'] == str(old.get('source_id')) and r['sha256'] == old['sha256']]
            c.require(len(matches) <= 1, 'Ambiguous validation-image identity')
            if matches:
                aliases[old['id']] = matches[0]['id']
            else:
                c.require(old['id'] not in records and not any(r['id'] == old['id'] for r in retained), 'Conflicting validation ID')
                row = copy.deepcopy(old)
                row['path'] = 'images/' + row['sha256'] + '.' + files[(source.parent / old['path']).resolve()][1]
                retained.append(row)  # Keep original status/date semantics; do not promote eligibility.
        known_places = {(r['source'], r.get('location_name')): physical[aliases[r['id']]]
                        for r in doc['images'] if r['id'] in aliases}
        for row in retained:
            physical[row['id']] = known_places.get((row['source'], row.get('location_name')),
                'legacy-location-' + c.digest(json.dumps([row['source'], row.get('location_name')]).encode())[:12])
        for old in doc.get('sequences', []):
            members = [aliases.get(i, i) for i in old['image_ids']]
            if not set(members) <= records.keys():
                continue  # Original sequence remains in the archived source document.
            sequence = copy.deepcopy(old)
            sequence.update(image_ids=members, location_id=records[members[0]]['location_id'],
                            review_status=old.get('status', 'pending'))
            c.require(sequence['id'] not in sequences, 'Conflicting legacy sequence ID')
            sequences[sequence['id']] = sequence
    # Every file below an obsolete collection tree is inventoried, including user artifacts.
    legacy_files = [p for folder in ('collected', 'inference_test', 'elastic') for p in (root / folder).rglob('*') if p.is_file() and not p.is_relative_to(root / 'collected/images')]
    documents, assets, inventory = {}, [], []
    for filename in sorted(legacy_files):
        body = filename.read_bytes()
        relative, checksum = filename.relative_to(root).as_posix(), c.digest(body)
        item = dict(path=relative, sha256=checksum, bytes=len(body))
        if filename.resolve() in referenced:
            item['destination'] = 'collected/images/' + checksum + '.' + files[filename.resolve()][1]
        elif filename.suffix.lower() in ('.jpg', '.jpeg', '.webp', '.png'):
            with Image.open(filename) as image:
                image.load()
                extension = {'JPEG': 'jpg', 'WEBP': 'webp', 'PNG': 'png'}[image.format]
            files[filename.resolve()] = (checksum, extension)
            destination = 'images/' + checksum + '.' + extension
            assets.append(dict(original_path=relative, path=destination, sha256=checksum, bytes=len(body)))
            item['destination'] = 'collected/' + destination
        else:
            try:
                document = dict(text=body.decode('utf-8'))
            except UnicodeError:
                document = dict(base64=base64.b64encode(body).decode('ascii'))
            documents[relative] = dict(document, sha256=checksum)
        inventory.append(item)
    result = dict(schema_version=2, storage_version=1, campaign_id='unified', updated_at=c.now(),
        image_limits=limits, images=list(records.values()), retained_images=retained,
        locations=list(locations.values()), sequences=list(sequences.values()), image_aliases=aliases, physical_locations=physical,
        legacy_documents=documents, legacy_assets=assets, legacy_references=[], collection_requests={},
        migration=dict(created_at=c.now(), inventory=inventory, retired=False,
            original_collections={str(p.relative_to(root)): [r['id'] for r in d['images']] for p, d in docs.items()},
            inference_results={p.relative_to(root).as_posix(): c.digest(p.read_bytes()) for p in (root / 'inference').glob('*.json')}))
    for relative in result['migration']['inference_results']:
        saved = json.loads((root / relative).read_text())
        for row in saved.get('observations', []):
            # Verify original paths before recording relocation authority for old results.
            original_manifest = c.within(root, root / saved['manifest']['path'])
            c.validate_local(row, original_manifest.parent, root, limits)
            current_row = records.get(row['id'])
            ignore = ('path', 'training_status', 'training_review')
            fields = lambda r: {k: v for k, v in r.items() if k not in ignore}
            c.require(current_row is not None and fields(row) == fields(current_row), 'Historical result metadata conflict')
            reference = dict(manifest_path=saved['manifest']['path'], manifest_sha256=saved['manifest']['sha256'],
                             image_id=row['id'], path=row['path'], sha256=row['sha256'])
            if reference not in result['legacy_references']:
                result['legacy_references'].append(reference)
    summary = dict(observations=len(records), retained_images=len(retained), unique_photo_files=len({v[0] for p, v in files.items() if p in referenced}),
                   sequences=len(sequences), aliases=len(aliases), inventoried_files=len(inventory))
    if not apply:
        return dict(summary, preview=True)
    expected_paths = {root / 'collected/images' / (h + '.' + e) for h, e in files.values()}
    existing_paths = set((root / 'collected/images').glob('*'))
    c.require(existing_paths <= expected_paths, 'Unregistered files in images/; review before migration')
    for filename, (checksum, extension) in files.items():
        body = filename.read_bytes()
        c.require(c.digest(body) == checksum, 'Source changed during migration')
        c.store_image(root, body, extension)
    verify_registry(root, result)
    # Validate historical references before the single manifest switch.
    for relative, checksum in result['migration']['inference_results'].items():
        saved = json.loads((root / relative).read_text())
        for row in saved.get('observations', []):
            c.resolve_image(root, row['id'], observation=row, manifest=result)
    c.atomic_json(path, result)
    for relative in result['migration']['inference_results']:
        c.result_registry(json.loads((root / relative).read_text()), root)
    if retire:
        retire_originals(root, result)
    return dict(summary, preview=False, retired=retire)


def retire_originals(root, manifest):
    """Delete only inventoried originals whose replacement or exact archive verifies."""
    verify_registry(root, manifest)
    for relative, checksum in manifest['migration']['inference_results'].items():
        c.require(c.digest((root / relative).read_bytes()) == checksum, 'Historical inference result changed')
        c.result_registry(json.loads((root / relative).read_text()), root)
    pending = []
    for item in manifest['migration']['inventory']:
        filename = c.within(root, root / item['path'])
        if item['path'] == 'collected/manifest.json' or not filename.exists():
            continue
        c.require(c.digest(filename.read_bytes()) == item['sha256'], 'Original changed; refusing retirement: ' + item['path'])
        if 'destination' in item:
            target = c.within(root, root / item['destination'])
            c.require(target.read_bytes() == filename.read_bytes(), 'Replacement differs; refusing retirement')
        else:
            c.require(item['path'] in manifest['legacy_documents'], 'Missing archived document')
        pending.append(filename)
    for filename in pending:
        filename.unlink()
    for folder in ('collected', 'inference_test', 'elastic'):
        base = root / folder
        for directory in sorted([p for p in base.rglob('*') if p.is_dir()], key=lambda p: len(p.parts), reverse=True):
            if directory != root / 'collected/images' and not any(directory.iterdir()):
                directory.rmdir()
        if folder != 'collected' and base.exists() and not any(base.iterdir()):
            base.rmdir()
    manifest['migration']['retired'] = True
    c.atomic_json(root / 'collected/manifest.json', manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default='data')
    parser.add_argument('--apply', action='store_true', help='Copy and verify, then publish the unified manifest')
    parser.add_argument('--retire', action='store_true', help='After verification, remove inventoried obsolete originals')
    args = parser.parse_args()
    try:
        c.require(not args.retire or args.apply, '--retire requires --apply')
        print(json.dumps(migrate(args.data_root, apply=args.apply, retire=args.retire), indent=2))
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'Migration stopped: {error}\n')


if __name__ == '__main__':
    main()
