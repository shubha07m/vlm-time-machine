"""Benchmark policy protects denominators and provenance without loading any model."""
import copy
import json
import unittest
from scripts import inference_benchmark as b
from tests.test_schema3 import answer


class BenchmarkTests(unittest.TestCase):
    def test_selection_prefers_original_attempt_not_success_or_later_duplicate(self):
        ledger=dict(jobs=[dict(image_ids=['a','b'],output='late.json',started_at='2',state='valid'),
                          dict(image_ids=['a','b'],output='first.json',started_at='1',state='invalid')],
                    reused=[dict(image_ids=['a','b'],result='reused-valid.json')])
        selected,excluded=b.select(ledger)
        self.assertEqual(selected[('a','b')]['path'],'first.json')
        self.assertEqual(len(excluded),2)
        self.assertEqual(b.select(dict(jobs=list(reversed(ledger['jobs'])),reused=ledger['reused'])),(selected,excluded))

    def test_json_and_structural_validity_are_distinct_and_failures_stay_in_denominator(self):
        def record(raw,valid):
            return dict(raw_response=raw,alias_map={'I01':'a','I02':'b'},generated_output_schema_version=3,
                        validation=dict(valid=valid),status='valid' if valid else 'invalid',
                        input_tokens=100,generated_tokens=20,inference_seconds=2)
        valid=b.measure(record(json.dumps(answer()),True))
        structural=b.measure(record('{}',False))
        syntax=b.measure(record('{',False))
        self.assertTrue(structural['strict_json']);self.assertFalse(syntax['strict_json'])
        summary=b.paired([dict(old=syntax,new=valid),dict(old=valid,new=structural)])
        self.assertEqual(summary['n'],2)
        self.assertEqual(summary['old']['failures'],1)
        self.assertEqual(summary['new']['failures'],1)
        self.assertEqual(summary['transitions'],dict(invalid_to_valid=1,valid_to_invalid=1))
        self.assertEqual(summary['new']['output_tokens']['total'],40)
        with self.assertRaises(ValueError): b.measure(record('{}',True))

    def test_strict_matching_requires_revision_settings_runtime_and_adapter_identity(self):
        r=dict(effective_config={k:0 for k in b.SETTINGS},model={'resolved_revision':'pinned'},
               image_ids=['a','b'],observations=[],adapter={'id':'qwen3_vl','version':'1'},
               runtime=dict(device='mps',dtype='float16',platform='macOS',machine='arm64',dependencies={}),
               image_grid_thw=[[1,26,36]]*2,pixel_values_shape=[1872,1536],temporal_profiles={},
               temporal_provenance={},location={},metadata_mode='on',temporal_profile_mode='on')
        original=b.signature(r)
        for container,key,value in [('model','resolved_revision','other'),('runtime','dtype','float32'),
                                    ('effective_config','max_pixels',999),('adapter','version','2')]:
            changed=copy.deepcopy(r);changed[container][key]=value
            self.assertNotEqual(original,b.signature(changed))
        changed=copy.deepcopy(r);changed['runtime']['lora_adapter']={'sha256':'different'}
        self.assertNotEqual(original,b.signature(changed))
        for mutate in (lambda r:r['model'].pop('resolved_revision'),lambda r:r['effective_config'].pop('seed'),
                       lambda r:r['runtime'].pop('machine')):
            changed=copy.deepcopy(r);mutate(changed)
            with self.assertRaises((KeyError,ValueError)): b.signature(changed)

    def test_paired_median_is_median_of_differences(self):
        def m(t): return dict(valid=True,strict_json=True,input_tokens=10,output_tokens=10,seconds=t)
        rows=[dict(old=m(a),new=m(c)) for a,c in [(1,9),(10,2),(11,8)]]
        self.assertEqual(b.paired(rows)['paired_new_minus_old']['seconds']['median'],-3)


if __name__=='__main__': unittest.main()
