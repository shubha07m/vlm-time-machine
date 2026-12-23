"""Synthetic approvals only: exact saved messages, image integrity and split gates."""
import copy
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from types import SimpleNamespace

from PIL import Image
from scripts import collect_data as c, infer, vlm_harness as h, convert_sft as sft


class ConversionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest_path = self.root / 'collected/manifest.json'
        self.manifest_path.parent.mkdir()
        source = json.loads(Path('configs/collection_pilot.json').read_text())['sources'][0]
        self.limits = dict(max_image_bytes=4096, max_pixels=1024, min_short_edge=8)
        rows = []
        for i, day in enumerate(('2024-03-15', '2024-06-15')):
            filename = f'harvard_{day.replace("-", "_")}_120000.jpg'
            path = self.manifest_path.parent / filename
            image=Image.new('RGB', (16, 16), (i * 100, 80, 10));image.putpixel((0,0),(230,100,60));image.save(path)
            row = c.base_record(source, day, filename, 'https://phenocam.nau.edu/example.jpg',
                                c.capture(day, day, source['discovery_url']), 'Fixture creator',
                                'Fixture attribution', 'CC BY 4.0', 'https://creativecommons.org/licenses/by/4.0/',
                                source['license_evidence_url'])
            row.update(c.inspect_image(path.read_bytes(), self.limits), path=filename, retrieved_at='2026-01-01')
            row.pop('extension')
            rows.append(row)
        self.manifest, _ = c.manifest_for(rows, 'synthetic', {}, self.limits)
        c.atomic_json(self.manifest_path, self.manifest)
        self.split_path = self.root / 'splits.json'
        self.split = dict(schema_version=1, locations={'phenocam:harvard': dict(physical_location_id='harvard', split='train'),
                           'other:harvard-view': dict(physical_location_id='harvard', split='train')})
        c.atomic_json(self.split_path, self.split)
        self.review_path = self.root / 'review.json'

    def example(self, mode='on', version='temporal-v4', profile='auto'):
        from tests.test_schema3 import answer
        output = answer()
        raw = json.dumps(output, indent=2, ensure_ascii=False)
        class Adapter:
            identifier, version, device, dtype, revision = 'fixture', '1', 'cpu', 'float32', 'fixture-revision'
            torch = SimpleNamespace(version=SimpleNamespace(cuda=None))
            def __init__(self, config): pass
            def generate(self, messages): return raw, {'inference_seconds': 0.01}
        config, _ = infer.read_config(['--data-root', str(self.root), '--sequence', 'phenocam-harvard-2024',
            '--metadata', mode, '--harness', version, '--temporal-profile', profile])
        with patch.object(infer.importlib.metadata, 'version', return_value='fixture'), redirect_stdout(io.StringIO()):
            self.assertEqual(infer.run(config, adapter_factory=Adapter), 0)
        self.result_path = sorted((self.root / 'inference').glob('*.json'))[-1]
        self.result = json.loads(self.result_path.read_text())
        # Approval is a separate synthetic review; accepted text need not equal raw text.
        output['transitions'][0]['caption'] = 'Reviewed visual evidence — no claim of change.'
        accepted = json.dumps(output, ensure_ascii=False, indent=4) + '\n'
        self.review = dict(schema_version=1, status='approved', reviewer='Synthetic fixture reviewer',
                           reviewed_at='2026-12-21T00:00:00Z', source_result_sha256=c.digest(self.result_path.read_bytes()),
                           accepted_response=accepted)
        c.atomic_json(self.review_path, self.review)
        for row in self.manifest['images']:
            row['training_status'] = 'approved'
            row['training_review'] = dict(status='approved', reviewer='Synthetic rights reviewer', reviewed_at='2026-12-21T00:00:00Z',
                                          evidence='Synthetic test image created in this fixture.')
        c.atomic_json(self.manifest_path, self.manifest)
        return sft.convert(self.result_path, self.review_path, self.split_path, self.root)

    def convert(self):
        return sft.convert(self.result_path, self.review_path, self.split_path, self.root)

    def test_current_exact_parity_three_conditions_and_curated_order(self):
        for mode, profile in [('on', 'on'), ('on', 'off'), ('off', 'off')]:
            example = self.example(mode, 'temporal-v4', profile)
            self.assertEqual(example['generated_output_schema_version'], 3)
            self.assertEqual(example['temporal_profile_mode'], profile)
            for saved, converted in zip(self.result['model_visible_messages'], example['messages']):
                self.assertEqual(saved['role'], converted['role'])
                self.assertEqual(len(saved['content']), len(converted['content']))
                for a, b in zip(saved['content'], converted['content']):
                    if a['type'] == 'text': self.assertEqual(a, b)
            self.assertEqual(example['messages'][-1]['content'][0]['text'], self.review['accepted_response'])
            self.assertEqual(example['provenance']['temporal_profiles'], self.result['temporal_profiles'])
        # Key order is a generation preference, not a structural conversion gate.
        accepted = json.loads(self.review['accepted_response'])
        accepted['transitions'][0] = dict(reversed(list(accepted['transitions'][0].items())))
        self.review['accepted_response'] = json.dumps(accepted)
        c.atomic_json(self.review_path, self.review)
        self.convert()

    def test_current_tampered_profile_and_source_provenance_rejected(self):
        self.example('on', 'temporal-v4')
        for key in ('temporal_profiles', 'temporal_provenance'):
            changed = copy.deepcopy(self.result); changed[key] = {}
            c.atomic_json(self.result_path, changed)
            c.atomic_json(self.review_path, dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes())))
            with self.assertRaises((ValueError, KeyError)): self.convert()
        changed = copy.deepcopy(self.result)
        changed['image_ids'].reverse()
        c.atomic_json(self.result_path, changed)
        c.atomic_json(self.review_path, dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes())))
        with self.assertRaises(ValueError): self.convert()
        c.atomic_json(self.result_path, self.result)
        c.atomic_json(self.review_path, dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes())))
        self.manifest['images'][0]['training_status'] = 'hold'
        c.atomic_json(self.manifest_path, self.manifest)
        with self.assertRaisesRegex(ValueError, 'not approved'): self.convert()

    def test_current_subset_replays_full_snapshot_without_exposing_it(self):
        third = copy.deepcopy(self.manifest['images'][-1])
        third.update(id='phenocam-third', source_id='third.jpg', path='third.jpg',
                     capture=c.capture('2024-09-15', '2024-09-15', 'fixture-date-source'))
        path = self.manifest_path.parent / 'third.jpg'
        Image.new('RGB', (16, 16), 'blue').save(path)
        third.update(c.inspect_image(path.read_bytes(), self.limits));third.pop('extension')
        self.manifest['images'].append(third)
        self.manifest['sequences'][0]['image_ids'].append(third['id'])
        c.atomic_json(self.manifest_path, self.manifest)
        example = self.example('on', 'temporal-v4')
        self.assertEqual(example['provenance']['temporal_profiles']['full_sequence']['observation_count'], 3)
        self.assertEqual(example['provenance']['temporal_profiles']['selected_window']['observation_count'], 2)
        self.assertNotIn('2024-09-15', json.dumps(example['messages']))
        self.assertEqual(len(example['images']), 2)

    def test_manifest_snapshot_hash_under_concurrent_replace(self):
        original = self.manifest_path.read_bytes()
        validate = c.validate_record
        changed = False
        def concurrent(row, **kwargs):
            nonlocal changed
            if not changed:
                changed = True
                c.atomic_json(self.manifest_path, dict(self.manifest, updated_at='concurrent replacement'))
            return validate(row, **kwargs)
        with patch.object(c, 'validate_record', side_effect=concurrent):
            self.example('on', 'temporal-v4')
        self.assertTrue(changed)
        self.assertEqual(self.result['manifest']['sha256'], c.digest(original))

    def test_historical_migration_resolution_and_prompt_parity(self):
        from scripts.migrate_collection import migrate
        self.manifest.pop('storage_version', None)
        c.atomic_json(self.manifest_path, self.manifest)
        original_example = self.example('on')
        original_result = self.result_path.read_bytes()
        migrate(self.root, apply=True, retire=True)
        self.assertEqual(self.result_path.read_bytes(), original_result)
        converted = self.convert()
        self.assertEqual(converted['messages'][0], original_example['messages'][0])
        for old, new in zip(original_example['messages'][1]['content'], converted['messages'][1]['content']):
            if old['type'] == 'text': self.assertEqual(old, new)
            else: self.assertTrue(new['path'].startswith('collected/images/'))
        self.assertEqual(converted['messages'][-1], original_example['messages'][-1])
        moved = self.root / 'relocated'
        moved.mkdir()
        for name in ('collected', 'inference'):
            shutil.move(self.root / name, moved / name)
        result_path = moved / 'inference' / self.result_path.name
        after_move = sft.convert(result_path, self.review_path, self.split_path, moved)
        self.assertEqual(after_move['messages'], converted['messages'])
        manifest_path = moved / 'collected/manifest.json'
        registry = json.loads(manifest_path.read_text())
        registry['images'][0]['training_status'] = 'hold'
        c.atomic_json(manifest_path, registry)
        with self.assertRaisesRegex(ValueError, 'not approved'):
            sft.convert(result_path, self.review_path, self.split_path, moved)

    def test_exact_prompt_parity_both_modes_and_accepted_alias_response(self):
        for mode in ('on', 'off'):
            # Each synthetic inference run starts from unapproved collection records.
            for row in self.manifest['images']:
                row['training_status'] = 'hold'
                row.pop('training_review', None)
            c.atomic_json(self.manifest_path, self.manifest)
            example = self.example(mode)
            restored = copy.deepcopy(example['messages'][:-1])
            for message in restored:
                for block in message['content']:
                    if block['type'] == 'image':
                        path = self.root / block['path']
                        with Image.open(path) as image:
                            block.clear()
                            block.update(type='image', size=list(image.size))
            self.assertEqual(restored, self.result['model_visible_messages'])
            self.assertEqual(example['messages'][0]['content'][0]['text'], h.SYSTEM)
            self.assertEqual(example['messages'][-1]['content'][0]['text'], self.review['accepted_response'])
            self.assertNotEqual(example['messages'][-1]['content'][0]['text'], self.result['raw_response'])
            self.assertEqual(example['metadata_mode'], mode)
            self.assertEqual([x['alias'] for x in example['images']], ['I01', 'I02'])
            self.assertEqual(example['alias_map'], self.result['alias_map'])
            self.assertTrue(h.parse_response(example['messages'][-1]['content'][0]['text'], example['alias_map'])['valid'])
            text = example['messages'][1]['content'][0]['text']
            self.assertEqual('Application-supplied context:' in text, mode == 'on')
            self.assertEqual([b['text'] for b in example['messages'][1]['content'] if b['type']=='text' and b['text'] in ('I01','I02')], ['I01', 'I02'])

    def test_approval_and_invalid_response_rejections(self):
        self.example()
        for change in (dict(status='pending'), dict(reviewer=''), dict(source_result_sha256='wrong'),
                       dict(accepted_response='{}'), dict(accepted_response=json.dumps(self.result['output']))):
            with self.subTest(change=change):
                c.atomic_json(self.review_path, dict(self.review, **change))
                with self.assertRaises(ValueError): self.convert()
        c.atomic_json(self.review_path, self.review)
        self.manifest['images'][0]['training_status'] = 'hold'
        c.atomic_json(self.manifest_path, self.manifest)
        with self.assertRaises(ValueError): self.convert()
        self.manifest['images'][0]['training_status'] = 'approved'
        self.manifest['images'][0]['training_review']['evidence'] = ''
        c.atomic_json(self.manifest_path, self.manifest)
        with self.assertRaises(ValueError): self.convert()

    def test_tampered_messages_references_and_result(self):
        self.example()
        original = copy.deepcopy(self.result)
        for mutate in (lambda r: r['model_visible_messages'][0]['content'][0].update(text='Simplified task'),
                       lambda r: r['image_ids'].reverse(), lambda r: r.update(status='invalid'),
                       lambda r: r['alias_map'].update(I01='missing'),
                       lambda r: r['model_visible_messages'][1]['content'].reverse(),
                       lambda r: r['harness'].update(sha256='wrong')):
            changed = copy.deepcopy(original)
            mutate(changed)
            c.atomic_json(self.result_path, changed)
            review = dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes()))
            c.atomic_json(self.review_path, review)
            with self.assertRaises(ValueError): self.convert()

    def test_integrity_paths_and_location_separation(self):
        self.example()
        for split in ('validation', 'test'):
            changed = copy.deepcopy(self.split)
            changed['locations']['other:harvard-view']['split'] = split
            c.atomic_json(self.split_path, changed)
            with self.assertRaises(ValueError): self.convert()
        c.atomic_json(self.split_path, dict(schema_version=1, locations={}))
        with self.assertRaises(ValueError): self.convert()
        c.atomic_json(self.split_path, self.split)
        image = self.manifest_path.parent / self.manifest['images'][0]['path']
        original = image.read_bytes()
        image.write_bytes(b'broken')
        with self.assertRaises(ValueError): self.convert()
        image.write_bytes(original)
        self.manifest['images'][0]['path'] = '../../escape.jpg'
        c.atomic_json(self.manifest_path, self.manifest)
        with self.assertRaises(ValueError): self.convert()

    def test_portable_jsonl_and_no_overwrite(self):
        example = self.example()
        output = self.root / 'sft/example.jsonl'
        before = {p: p.read_bytes() for p in self.root.rglob('*.jpg')}
        sft.write_example(output, example)
        self.assertEqual(len(output.read_text().splitlines()), 1)
        self.assertEqual(json.loads(output.read_text()), example)
        with self.assertRaises(ValueError): sft.write_example(output, example)
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        with tempfile.TemporaryDirectory() as moved:
            root = Path(moved) / 'data'
            shutil.copytree(self.root, root)
            converted = sft.convert(root / self.result_path.relative_to(self.root), root / 'review.json', root / 'splits.json', root)
            self.assertEqual(converted, example)
            for image in converted['images']:
                self.assertEqual(c.digest((root / image['path']).read_bytes()), image['sha256'])

    def test_explicit_three_partition_exports_and_wrong_partition(self):
        self.example()
        for partition in ('train', 'validation', 'test'):
            plan = copy.deepcopy(self.split)
            for entry in plan['locations'].values(): entry['split'] = partition
            c.atomic_json(self.split_path, plan)
            example = sft.convert(self.result_path, self.review_path, self.split_path, self.root, split=partition)
            self.assertEqual(example['split'], partition)
            if partition != 'train':
                with self.assertRaisesRegex(ValueError, 'requested split'): self.convert()
        plan['locations']['phenocam:harvard']['physical_location_id'] = 'invented-location'
        c.atomic_json(self.split_path, plan)
        with self.assertRaisesRegex(ValueError, 'registry'):
            sft.convert(self.result_path, self.review_path, self.split_path, self.root, split='test')

    def test_invalid_teacher_independent_corrected_target_and_provenance(self):
        self.example()
        for raw in ('{broken', '{"transitions": []}'):
            parsed = h.parse_response(raw, self.result['alias_map'])
            result = dict(self.result, raw_response=raw, status='invalid',
                          validation=dict(valid=False, errors=parsed['errors']),
                          parsed_output=parsed['parsed_output'], output=None)
            c.atomic_json(self.result_path, result)
            c.atomic_json(self.review_path, dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes())))
            example = self.convert()
            self.assertEqual(example['provenance']['raw_response'], raw)
            self.assertEqual(example['messages'][-1]['content'][0]['text'], self.review['accepted_response'])
            c.atomic_json(self.review_path, dict(self.review, status='pending', source_result_sha256=c.digest(self.result_path.read_bytes())))
            with self.assertRaisesRegex(ValueError, 'approval'): self.convert()

    def test_historical_prompts_and_application_fallback_not_supervision(self):
        self.example()
        for change in (dict(harness=dict(version='temporal-v3', sha256='historical')),
                       dict(response_origin='application_input_check')):
            c.atomic_json(self.result_path, dict(self.result, **change))
            c.atomic_json(self.review_path, dict(self.review, source_result_sha256=c.digest(self.result_path.read_bytes())))
            with self.assertRaises(ValueError): self.convert()

    def test_duplicate_identity_cannot_cross_partitions(self):
        self.example()
        row = copy.deepcopy(self.manifest['images'][0])
        row.update(id='duplicate-at-other-site', location_id='other-site')
        self.manifest['images'].append(row)
        c.atomic_json(self.manifest_path,self.manifest)
        self.split['locations']['phenocam:other-site'] = dict(physical_location_id='other-site',split='test')
        c.atomic_json(self.split_path,self.split)
        with self.assertRaisesRegex(ValueError,'Image identity crosses'): self.convert()


if __name__ == '__main__':
    unittest.main()
