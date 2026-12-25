"""Convert one explicitly approved inference record to portable multimodal JSONL."""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
import tempfile

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_data import digest, require, validate_local, within, result_registry, physical_location
from scripts.infer import prepare_request, frame_quality
from scripts.vlm_harness import result_harness, validate_temporal_result


def reviewed(record):
    """Require an attributable human approval, never infer it from JSON validity."""
    require(record.get('status') == 'approved', 'Explicit approval required')
    for key in ('reviewer', 'reviewed_at'):
        require(isinstance(record.get(key), str) and record[key].strip(), f'Missing review {key}')



def rights_context(row):
    """Bind scoped authorization to the original image, license and attribution."""
    return {k: copy.deepcopy(row.get(k)) for k in
            ('id', 'sha256', 'source', 'source_page', 'license', 'license_url',
             'license_evidence_url', 'creator', 'credit')}


def scoped_rights(review, rows, split):
    """Accept explicit per-review authorization without changing the collection registry."""
    authorization = review.get('data_use_authorization')
    if authorization is None:
        return None
    reviewed(authorization)
    require(authorization['reviewer'] == review['reviewer'] and
            authorization['reviewed_at'] == review['reviewed_at'], 'Authorization reviewer/time mismatch')
    require(isinstance(authorization.get('intended_use'), str) and authorization['intended_use'].strip(),
            'Intended data use is required')
    require(authorization.get('split') == split, 'Authorization partition mismatch')
    require(review.get('target_sha256') == digest(review['accepted_response'].encode()),
            'Approved target checksum mismatch')
    require(authorization.get('images') == [rights_context(r) for r in rows],
            'Authorized image or license provenance changed')
    require(all(r.get('training_status') != 'rejected' for r in rows), 'Registry rights rejection blocks authorization')
    return dict(status='approved', reviewer=review['reviewer'], reviewed_at=review['reviewed_at'],
                evidence='Explicit reviewer authorization for: ' + authorization['intended_use'],
                scope='this reviewed example and partition', authorization=copy.deepcopy(authorization))


def partition_location(rows, split_plan, expected_split, manifest):
    """Bind declared splits to registry physical identity and prevent cross-split reuse."""
    require(expected_split in ('train', 'validation', 'test'), 'Invalid requested partition')
    require(split_plan.get('schema_version') == 1, 'Unsupported split plan')
    groups = {}
    for entry in split_plan['locations'].values():
        group, split = entry['physical_location_id'], entry['split']
        require(isinstance(group, str) and group.strip() and split in ('train', 'validation', 'test'), 'Invalid location split')
        require(group not in groups or groups[group] == split, 'Physical location crosses dataset splits')
        groups[group] = split
    identities = {}
    for row in manifest['images']:
        key = row['source'] + ':' + row['location_id']
        if key not in split_plan['locations']:
            continue
        declared = split_plan['locations'][key]
        actual = manifest.get('physical_locations', {}).get(row['id']) or physical_location(row)
        require(declared['physical_location_id'] == actual, 'Partition physical location differs from registry')
        identity = row['sha256']
        require(identity not in identities or identities[identity] == declared['split'], 'Image identity crosses dataset splits')
        identities[identity] = declared['split']
    selected = set()
    for row in rows:
        key = row['source'] + ':' + row['location_id']
        require(key in split_plan['locations'], 'Unresolved physical location: ' + key)
        entry = split_plan['locations'][key]
        require(entry['split'] == expected_split, 'Declared location partition differs from requested split')
        selected.add(entry['physical_location_id'])
    require(len(selected) == 1, 'A temporal training example must share one physical location')
    return selected.pop()


def convert(result_path, review_path, split_path, data_root, *, split='train'):
    """Validate approval/integrity and copy saved text, replacing size audits with paths."""
    root = Path(data_root).expanduser().resolve()
    result_path = within(root, Path(result_path).expanduser().resolve())
    result_bytes = result_path.read_bytes()
    result = json.loads(result_bytes)
    review_bytes, split_bytes = Path(review_path).read_bytes(), Path(split_path).read_bytes()
    review, split_plan = json.loads(review_bytes), json.loads(split_bytes)
    require(review.get('schema_version') == 1, 'Unsupported response review schema')
    reviewed(review)
    require(review.get('source_result_sha256') == digest(result_bytes), 'Review is not bound to this result')
    return _prepare(result_path, result_bytes, result, review, split_plan, root, split,
                    digest(review_bytes), digest(split_bytes))


def inspect_candidate(result_path, split_plan, data_root, *, split='train', target=None):
    """Check converter inputs without inventing approval or authorizing image use.

    This pending record is deliberately not an approved dataset export. Conversion
    still requires the unchanged public approval gate above.
    """
    root = Path(data_root).expanduser().resolve()
    path = within(root, Path(result_path).expanduser().resolve())
    raw = path.read_bytes(); result = json.loads(raw)
    record = _prepare(path, raw, result, None, split_plan, root, split, None, None, target)
    record['status'] = 'pending'
    return record


def _prepare(result_path, result_bytes, result, review, split_plan, root, split,
             review_hash, split_hash, target=None):
    """Shared provenance/pixel/prompt checks for pending inspection and conversion."""
    harness = result_harness(result)
    require(result.get('response_origin') == 'vlm', 'Application input checks are not VLM supervision')
    mode = result['metadata_mode']
    require(mode in ('on', 'off') and result['effective_config']['metadata'] == mode, 'Metadata mode mismatch')
    ids, mapping = result['image_ids'], result['alias_map']
    require(list(mapping) == harness.image_aliases(len(ids)) and list(mapping.values()) == ids and len(set(ids)) == len(ids),
            'Invalid alias mapping or image order')
    original = harness.parse_response(result['raw_response'], mapping)
    require(original['valid'] == result.get('validation', {}).get('valid') and
            original['parsed_output'] == result['parsed_output'] and original['output'] == result['output'] and
            result['status'] == ('valid' if original['valid'] else 'runtime_error' if result['raw_response'] is None else 'invalid'),
            'Saved response or reference mapping is inconsistent')
    accepted = review['accepted_response'] if review is not None else target if target is not None else result['raw_response']
    require(isinstance(accepted, str), 'Accepted response must be exact alias-based JSON text')
    parsed = harness.parse_response(accepted, mapping)
    require(parsed['valid'], 'Accepted response violates the alias-based output contract')
    manifest_path, manifest_bytes, manifest = result_registry(result, root)
    validate_temporal_result(result, manifest)
    index = {row['id']: row for row in manifest['images']}
    observations = result['observations']
    require([row['id'] for row in observations] == ids, 'Observation order mismatch')
    sequence = next((s for s in manifest['sequences'] if s['id'] == result['sequence']['id']), None)
    require(sequence is not None and sequence['image_ids'] == result['sequence']['image_ids'], 'Unresolved/changed sequence')
    require(any(sequence['image_ids'][i:i + len(ids)] == ids for i in range(len(sequence['image_ids']))), 'Images are not a contiguous sequence window')
    scoped = scoped_rights(review, [index[i] for i in ids], split) if review is not None else None
    loaded, images, current = [], [], []
    for alias, row in zip(mapping, observations):
        require(row['id'] in index, 'Unresolved image reference')
        stored = index[row['id']]
        require(stored.get('training_status') != 'rejected', 'Registry rights rejection blocks supervision')
        rights = None
        if review is not None:
            require(scoped is not None or stored.get('training_status') == 'approved', 'Image is not approved for training')
            rights = scoped if scoped is not None else stored.get('training_review', {})
            reviewed(rights)
            require(isinstance(rights.get('evidence'), str) and rights['evidence'].strip(), 'Missing training-rights evidence')
        filename, _ = validate_local(stored, manifest_path.parent, root, manifest['image_limits'])
        from PIL import Image
        with Image.open(filename) as image:
            loaded.append(dict(metadata=row, image=image.convert('RGB')))
        images.append(dict(alias=alias, image_id=row['id'], path=filename.resolve().relative_to(root).as_posix(),
                           sha256=row['sha256'], training_review=copy.deepcopy(rights)))
        current.append(stored)
    physical = partition_location(current, split_plan, split, manifest)
    quality = [dict(image_id=row['metadata']['id'], **frame_quality(row['image'])) for row in loaded]
    require(quality == result['frame_quality'], 'Frame quality provenance differs from actual pixels')
    require(all(row['status'] != 'confirmed_blank' for row in quality), 'Blank frames cannot supply VLM supervision')
    # Check parity with the identified harness, but emit the saved text, never rebuilt text.
    bundle = dict(observations=loaded, location=result['location'])
    _, expected_mapping, canonical = prepare_request(bundle, dict(start_index=0, image_count=len(ids), metadata=mode,
        harness=harness.VERSION, temporal_profile=result.get('temporal_profile_mode', 'off')))
    require(expected_mapping == mapping and harness.message_record(canonical) == result['model_visible_messages'],
            'Saved model-visible messages do not match the identified harness/context')
    messages = copy.deepcopy(result['model_visible_messages'])
    image_index = 0
    for message in messages:
        for block in message['content']:
            if block['type'] == 'image':
                block.clear()
                block.update(type='image', path=images[image_index]['path'])
                image_index += 1
    require(image_index == len(ids), 'Image placement/count mismatch')
    messages.append(dict(role='assistant', content=[dict(type='text', text=accepted)]))
    provenance = {key: copy.deepcopy(result[key]) for key in
                  ('model', 'harness', 'adapter', 'effective_config', 'sequence', 'location', 'observations', 'manifest',
                   'raw_response', 'status', 'validation', 'response_origin', 'frame_quality')}
    provenance.update(source_result=dict(path=result_path.relative_to(root).as_posix(), sha256=digest(result_bytes)),
                      current_manifest_sha256=digest(manifest_bytes), response_review=review,
                      review_sha256=review_hash, split_plan=split_plan, split_plan_sha256=split_hash)
    if result['result_schema_version'] == 4:
        provenance.update({k: copy.deepcopy(result[k]) for k in
                           ('temporal_profiles', 'temporal_provenance', 'temporal_profile_mode')})
    return dict(schema_version=1, generated_output_schema_version=harness.OUTPUT_SCHEMA_VERSION,
                metadata_mode=mode, temporal_profile_mode=result.get('temporal_profile_mode', 'off'), messages=messages,
                image_ids=ids, alias_map=mapping, images=images, split=split,
                physical_location_id=physical, provenance=provenance)


def write_example(path, example):
    """Publish one JSONL line atomically without replacing any existing dataset."""
    path = Path(path)
    require(not path.exists(), 'Output already exists; choose a new JSONL path')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.sft-', suffix='.part', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(json.dumps(example, ensure_ascii=False, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)  # Same-filesystem atomic create; never clobber another writer.
    finally:
        os.unlink(temporary)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('result', 'review', 'split-plan', 'output'):
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--split', choices=('train', 'validation', 'test'), default='train')
    parser.add_argument('--data-root', default=os.environ.get('VLM_DATA_DIR', 'data'))
    args = parser.parse_args(argv)
    try:
        example = convert(args.result, args.review, args.split_plan, args.data_root, split=args.split)
        output = within(Path(args.data_root).expanduser().resolve(), Path(args.output).expanduser().resolve())
        write_example(output, example)
        print(f'Saved one approved example: {output}')
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'Conversion stopped: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
