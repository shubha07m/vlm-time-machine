"""Versioned evidence-first output and exact three-condition input contracts."""
import copy
import json
import unittest

from scripts import vlm_harness as h
from tests.test_inference import source_bundle
from scripts import infer, vlm_adapter


class TemporalRoutingTests(unittest.TestCase):
    def test_default_overrides_and_retired_generation_rejected(self):
        self.assertEqual(infer.read_config([])[0]['harness'], h.VERSION)
        self.assertEqual(infer.profile_mode(infer.read_config([])[0]), 'on')
        self.assertEqual(infer.profile_mode(infer.read_config(['--metadata', 'off'])[0]), 'off')
        self.assertEqual(infer.profile_mode(infer.read_config(['--temporal-profile', 'off'])[0]), 'off')
        with self.assertRaises(ValueError):
            infer.read_config(['--metadata', 'off', '--temporal-profile', 'on'])
        for old in ('temporal-v2','temporal-v3'):
            with self.assertRaisesRegex(ValueError,'Only temporal-v4'):
                infer.read_config(['--harness',old])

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
        record = dict(temporal, result_schema_version=4, generated_output_schema_version=3,
            harness=h.identity(), metadata_mode='on', temporal_profile_mode='on',
            effective_config=infer.read_config([])[0], sequence=bundle['sequences'][0],
            observations=[o['metadata'] for o in selected], image_ids=list(mapping.values()))
        infer.validate_temporal_result(record)
        record['temporal_provenance']['inputs'][0]['capture']['value'] = '1900-01-01'
        with self.assertRaises(ValueError): infer.validate_temporal_result(record)


if __name__ == '__main__':
    unittest.main()
