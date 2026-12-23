"""Versioned evidence-first output and exact three-condition input contracts."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import vlm_harness as legacy, vlm_harness_v3 as h
from tests.test_inference import valid_output
from tests.test_inference import source_bundle
from scripts import infer, vlm_adapter


def temporal_answer():
    result = valid_output()
    result['schema_version'] = 2
    result['temporal_interpretation'] = dict(image_ids=result['image_ids'].copy(),
        evidence=copy.deepcopy(result['changes'][0]['evidence']),
        observed_pattern='Bare branches become leafy; intervening stages are not observed.',
        transformation_type='seasonal')
    return result


class TemporalContractTests(unittest.TestCase):
    def test_bounded_variable_length_windows(self):
        for count in (2, 4, 20, 21):
            answer = temporal_answer()
            aliases = h.image_aliases(count)
            answer['image_ids'] = aliases
            answer['temporal_interpretation']['image_ids'] = aliases.copy()
            for field in ('pair_suitability', 'transition_captions'):
                template = answer[field][0]
                answer[field] = [dict(template, from_image_id=a, to_image_id=b) for a, b in zip(aliases, aliases[1:])]
            h.validate(answer, aliases)

    def test_v2_bytes_and_identity_are_frozen(self):
        expected = '8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975'
        self.assertEqual(hashlib.sha256(Path(legacy.__file__).read_bytes()).hexdigest(), expected)
        self.assertEqual(legacy.identity(), dict(version='temporal-v2', sha256=expected))
        legacy.validate(valid_output(), ['I01', 'I02'])

    def test_evidence_first_requested_but_object_order_not_required(self):
        result = temporal_answer()
        h.validate(result, result['image_ids'])
        result['temporal_interpretation'] = dict(reversed(list(result['temporal_interpretation'].items())))
        h.validate(result, result['image_ids'])
        contract = h.CONTRACT.split('"temporal_interpretation":', 1)[1]
        self.assertLess(contract.index('"evidence"'), contract.index('"observed_pattern"'))
        self.assertLess(contract.index('"observed_pattern"'), contract.index('"transformation_type"'))
        self.assertIn('Duration should influence reasoning, not dictate conclusions.', h.SYSTEM)

    def test_invalid_interpretation_and_existing_contract_fail(self):
        mutations = [lambda x: x.pop('temporal_interpretation'),
            lambda x: x.update(temporal_interpretation=[]),
            lambda x: x['temporal_interpretation'].update(transformation_type='historical'),
            lambda x: x['temporal_interpretation'].update(evidence=[]),
            lambda x: x['temporal_interpretation']['evidence'][0].update(image_id='I03'),
            lambda x: x['temporal_interpretation']['image_ids'].reverse(),
            lambda x: x['temporal_interpretation'].update(confidence=0.8),
            lambda x: x['temporal_interpretation'].update(observed_pattern=''),
            lambda x: x['pair_suitability'].clear(),
            lambda x: x['changes'][0]['evidence'].pop(),
            lambda x: x.update(schema_version=True)]
        for mutation in mutations:
            value = temporal_answer(); mutation(value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                h.validate(value, ['I01', 'I02'])

    def test_indeterminate_requires_explanation_and_alias_resolution(self):
        answer = temporal_answer()
        answer['temporal_interpretation'].update(transformation_type='indeterminate', evidence=[])
        with self.assertRaises(ValueError): h.validate(answer, ['I01', 'I02'])
        answer['uncertainties'] = [dict(image_ids=['I01', 'I02'], description='Insufficient overlap to interpret a pattern.')]
        raw = json.dumps(answer)
        parsed = h.parse_response(raw, {'I01': 'canonical-1', 'I02': 'canonical-2'})
        self.assertTrue(parsed['valid'])
        self.assertEqual(parsed['output']['temporal_interpretation']['image_ids'], ['canonical-1', 'canonical-2'])
        for bad in ('{', raw[:-1] + ',"schema_version":2}', '{"bad":NaN}'):
            self.assertFalse(h.parse_response(bad, {'I01': 'a', 'I02': 'b'})['valid'])


class TemporalRoutingTests(unittest.TestCase):
    def test_default_overrides_and_legacy_configuration(self):
        self.assertEqual(infer.read_config([])[0]['harness'], h.VERSION)
        self.assertEqual(infer.profile_mode(infer.read_config([])[0]), 'on')
        self.assertEqual(infer.profile_mode(infer.read_config(['--metadata', 'off'])[0]), 'off')
        self.assertEqual(infer.profile_mode(infer.read_config(['--temporal-profile', 'off'])[0]), 'off')
        with self.assertRaises(ValueError):
            infer.read_config(['--metadata', 'off', '--temporal-profile', 'on'])
        with tempfile.TemporaryDirectory() as tmp:
            config = json.loads(infer.CONFIG.read_text())
            config['harness'] = legacy.VERSION
            config.pop('temporal_profile', None)
            path = Path(tmp)/'old.json'; path.write_text(json.dumps(config))
            old, _ = infer.read_config(['--config', str(path)])
            self.assertEqual(infer.profile_mode(old), 'off')

    def test_three_conditions_at_actual_processor_boundary(self):
        class Inputs(dict):
            def to(self, device): return self
        class Processor:
            def apply_chat_template(self, messages, **kwargs):
                self.messages = messages
                return 'template'
            def __call__(self, **kwargs):
                self.images = kwargs['images']
                return Inputs(pixel_values=[], image_grid_thw=[[] for _ in self.images])
        observed = {}
        bundle = source_bundle()
        for name, flags in [('A', []), ('B', ['--temporal-profile', 'off']), ('C', ['--metadata', 'off'])]:
            config, _ = infer.read_config(flags)
            _, _, messages = infer.prepare_request(bundle, config)
            processor = Processor()
            vlm_adapter.prepare_inputs(processor, messages, 'cpu')
            observed[name] = h.message_record(processor.messages)
            rendered = json.dumps(observed[name])
            for forbidden in ('Prior tree-loss', 'Prior north-facing', 'Previously rejected', 'Private source caption',
                              'PRIVATE_RAW_CAPTURE', '42.5378', '-72.1715', 'CC BY', '.jpg', 'phenocam-harvard_'):
                self.assertNotIn(forbidden, rendered)
            for image in processor.images:
                self.assertEqual(image.info, {})
                self.assertFalse(hasattr(image, 'filename'))
            if name == 'C':
                for forbidden in ('2024-03-15', 'Harvard Forest', 'Camera clock not calibrated.', 'elapsed_days', 'duration_days'):
                    self.assertNotIn(forbidden, rendered)
        a, b = copy.deepcopy(observed['A']), observed['B']
        profile_block = a[1]['content'].pop(1)
        self.assertEqual(a, b)
        self.assertNotIn('duration_days', json.dumps(b))
        self.assertIn('elapsed_days', json.dumps(b))
        profile = json.loads(profile_block['text'].split('\n', 1)[1])
        self.assertEqual(profile['image_ids'], ['I01', 'I02'])
        self.assertEqual(profile['observation_count'], 2)
        self.assertNotIn('temporal_scale', profile)

    def test_full_window_provenance_and_tampering(self):
        bundle = source_bundle()
        for i, day in enumerate(('2024-09-15', '2024-12-15'), 3):
            row = copy.deepcopy(bundle['observations'][0])
            row['metadata']['id'] = f'canonical-{i}'
            row['metadata']['capture']['value'] = day
            bundle['observations'].append(row)
        bundle['sequences'][0]['image_ids'] = [o['metadata']['id'] for o in bundle['observations']]
        selected, mapping, messages = infer.prepare_request(bundle, infer.read_config([])[0])
        temporal = infer.temporal_metadata(bundle, selected)
        self.assertEqual(temporal['temporal_profiles']['full_sequence']['observation_count'], 4)
        self.assertEqual(temporal['temporal_profiles']['selected_window']['observation_count'], 2)
        self.assertNotIn('canonical-3', json.dumps(h.message_record(messages)))
        record = dict(temporal, result_schema_version=3, generated_output_schema_version=2,
            harness=h.identity(), metadata_mode='on', temporal_profile_mode='on',
            effective_config=infer.read_config([])[0], sequence=bundle['sequences'][0],
            observations=[o['metadata'] for o in selected], image_ids=list(mapping.values()))
        infer.validate_temporal_result(record)
        record['temporal_provenance']['inputs'][0]['capture']['value'] = '1900-01-01'
        with self.assertRaises(ValueError): infer.validate_temporal_result(record)


if __name__ == '__main__':
    unittest.main()
