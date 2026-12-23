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
from scripts.collect_data import digest, require, validate_local, within, result_registry
from scripts.infer import prepare_request
from scripts.vlm_harness_v3 import result_harness
from scripts.temporal_profile import validate_temporal_result


def reviewed(record):
    """Require an attributable human approval, never infer it from JSON validity."""
    require(record.get('status') == 'approved', 'Explicit approval required')
    for key in ('reviewer', 'reviewed_at'):
        require(isinstance(record.get(key), str) and record[key].strip(), f'Missing review {key}')


def training_location(rows, split_plan):
    """Enforce one physical location and disjoint registered train/evaluation groups."""
    require(split_plan.get('schema_version') == 1, 'Unsupported split plan')
    groups = {}
    for entry in split_plan['locations'].values():
        group, split = entry['physical_location_id'], entry['split']
        require(isinstance(group, str) and group.strip() and split in ('train', 'validation', 'test'), 'Invalid location split')
        require(group not in groups or groups[group] == split, 'Physical location crosses dataset splits')
        groups[group] = split
    selected = set()
    for row in rows:
        key = row['source'] + ':' + row['location_id']
        require(key in split_plan['locations'], 'Unresolved physical location: ' + key)
        entry = split_plan['locations'][key]
        require(entry['split'] == 'train', 'Evaluation location cannot become a training example')
        selected.add(entry['physical_location_id'])
    require(len(selected) == 1, 'A temporal training example must share one physical location')
    return selected.pop()


def convert(result_path, review_path, split_path, data_root):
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
    harness = result_harness(result)
    require(result.get('status') == 'valid' and result.get('validation', {}).get('valid') is True, 'Invalid inference result')
    mode = result['metadata_mode']
    require(mode in ('on', 'off') and result['effective_config']['metadata'] == mode, 'Metadata mode mismatch')
    ids, mapping = result['image_ids'], result['alias_map']
    require(list(mapping) == harness.image_aliases(len(ids)) and list(mapping.values()) == ids and len(set(ids)) == len(ids),
            'Invalid alias mapping or image order')
    original = harness.parse_response(result['raw_response'], mapping)
    require(original['valid'] and original['parsed_output'] == result['parsed_output'] and original['output'] == result['output'],
            'Saved response or reference mapping is inconsistent')
    accepted = review['accepted_response']
    require(isinstance(accepted, str), 'Accepted response must be exact alias-based JSON text')
    parsed = harness.parse_response(accepted, mapping)
    require(parsed['valid'], 'Accepted response violates the alias-based output contract')
    if harness.OUTPUT_SCHEMA_VERSION == 2:
        require(list(parsed['parsed_output']['temporal_interpretation']) ==
                ['image_ids', 'evidence', 'observed_pattern', 'transformation_type'],
                'Curated targets must retain evidence-first interpretation field order')
    manifest_path, manifest_bytes, manifest = result_registry(result, root)
    if result['result_schema_version'] == 3:
        validate_temporal_result(result, manifest)
    index = {row['id']: row for row in manifest['images']}
    observations = result['observations']
    require([row['id'] for row in observations] == ids, 'Observation order mismatch')
    sequence = next((s for s in manifest['sequences'] if s['id'] == result['sequence']['id']), None)
    require(sequence is not None and sequence['image_ids'] == result['sequence']['image_ids'], 'Unresolved/changed sequence')
    require(any(sequence['image_ids'][i:i + len(ids)] == ids for i in range(len(sequence['image_ids']))), 'Images are not a contiguous sequence window')
    loaded, images, current = [], [], []
    for alias, row in zip(mapping, observations):
        require(row['id'] in index, 'Unresolved image reference')
        stored = index[row['id']]
        require(stored.get('training_status') == 'approved', 'Image is not approved for training')
        rights = stored.get('training_review', {})
        reviewed(rights)
        require(isinstance(rights.get('evidence'), str) and rights['evidence'].strip(), 'Missing training-rights evidence')
        filename, _ = validate_local(stored, manifest_path.parent, root, manifest['image_limits'])
        from PIL import Image
        with Image.open(filename) as image:
            loaded.append(dict(metadata=row, image=image.convert('RGB')))
        images.append(dict(alias=alias, image_id=row['id'], path=filename.resolve().relative_to(root).as_posix(),
                           sha256=row['sha256'], training_review=copy.deepcopy(rights)))
        current.append(stored)
    physical_location = training_location(current, split_plan)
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
                  ('model', 'harness', 'adapter', 'effective_config', 'sequence', 'location', 'observations', 'manifest')}
    provenance.update(source_result=dict(path=result_path.relative_to(root).as_posix(), sha256=digest(result_bytes)),
                      current_manifest_sha256=digest(manifest_bytes), response_review=review,
                      review_sha256=digest(review_bytes), split_plan=split_plan, split_plan_sha256=digest(split_bytes))
    if result['result_schema_version'] == 3:
        provenance.update({k: copy.deepcopy(result[k]) for k in
                           ('temporal_profiles', 'temporal_provenance', 'temporal_profile_mode')})
    return dict(schema_version=1, generated_output_schema_version=harness.OUTPUT_SCHEMA_VERSION,
                metadata_mode=mode, temporal_profile_mode=result.get('temporal_profile_mode', 'off'), messages=messages,
                image_ids=ids, alias_map=mapping, images=images, split='train',
                physical_location_id=physical_location, provenance=provenance)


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
    parser.add_argument('--data-root', default=os.environ.get('VLM_DATA_DIR', 'data'))
    args = parser.parse_args(argv)
    try:
        example = convert(args.result, args.review, args.split_plan, args.data_root)
        output = within(Path(args.data_root).expanduser().resolve(), Path(args.output).expanduser().resolve())
        write_example(output, example)
        print(f'Saved one approved example: {output}')
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'Conversion stopped: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
