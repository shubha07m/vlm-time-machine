"""Bulk proposals stay pending; approved exports and location isolation survive."""
import copy
import json
from pathlib import Path
import unittest

from scripts import convert_sft, review_sft, prepare_sft, sft_dataset
from tests import test_review_sft as fixtures


class BulkTests(unittest.TestCase):
    setUp = fixtures.ReviewTests.setUp
    decide = fixtures.ReviewTests.decide
    exported = fixtures.ReviewTests.exported

    def test_pending_inspection_checks_real_inputs_without_approval(self):
        plan = self.store.state()['split_plan']
        record = convert_sft.inspect_candidate(self.result_path, plan, self.root)
        self.assertIsNone(record['provenance']['response_review'])
        self.assertEqual(record['status'], 'pending')
        with self.assertRaisesRegex(ValueError,'approval required'):
            sft_dataset.validate_example(record,self.root)
        bad = json.loads(self.original_result)
        bad['model_visible_messages'][0]['content'][0]['text'] = 'changed prompt'
        self.result_path.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, 'messages'):
            convert_sft.inspect_candidate(self.result_path, plan, self.root)

    def test_derived_window_is_excluded_without_relaxing_sequence_gate(self):
        result = json.loads(self.original_result)
        result['sequence']['id'] = 'physical-window-not-in-registry'
        self.result_path.write_text(json.dumps(result))
        with self.assertRaisesRegex(ValueError, 'sequence|provenance'):
            convert_sft.inspect_candidate(self.result_path, self.store.state()['split_plan'], self.root)

    def test_bulk_preserves_approval_and_exact_export_bytes(self):
        self.decide('approve')
        before = (self.store.current/'train.jsonl').read_bytes()
        approved = copy.deepcopy(self.store.get(self.key))
        result = json.loads(self.original_result); result['created_at'] = 'duplicate attempt'
        path = self.root/'inference/duplicate.json'; path.write_text(json.dumps(result))
        self.store.import_results([(path, 'train')])
        self.assertEqual(self.store.get(self.key), approved)
        self.assertEqual((self.store.current/'train.jsonl').read_bytes(), before)
        self.assertEqual(len(self.store.state()['candidates']), 1)
        self.assertIn('All approved', self.store.summary())

    def test_bulk_conflict_rolls_back_all_candidates(self):
        before = self.store.current.resolve()
        with self.assertRaisesRegex(ValueError, 'partition|split'):
            self.store.import_results([(self.result_path, 'test')])
        self.assertEqual(self.store.current.resolve(), before)

    def test_bulk_new_proposal_requires_human_approval_and_exports_automatically(self):
        state=self.store.state(); state['candidates']=[]
        self.store.publish(state)
        self.store.import_results([(self.result_path,'train')])
        row=self.store.state()['candidates'][0]
        self.assertEqual(row['status'],'pending'); self.assertIsNone(row['approval'])
        self.assertEqual(self.exported(),[])
        self.decide('approve')
        self.assertEqual(len(self.exported()),1)
        self.decide('reject')
        self.assertEqual(self.exported(),[])

    def test_bulk_import_is_idempotent_without_republishing(self):
        self.store.import_results([(self.result_path,'train')])
        before=self.store.current.resolve()
        self.store.import_results([(self.result_path,'train')])
        self.assertEqual(self.store.current.resolve(),before)

    def test_diversity_order_spreads_locations_and_retains_every_pair(self):
        rows = [dict(id=str(i),physical_location_id=loc,image_hashes=[str(i),str(i+1)],
                     duration_days=1,change_types=['vegetation'],change_present='yes',suitability='good')
                for i,loc in enumerate(['a','a','a','b','b','c'])]
        order = prepare_sft.diverse_order(rows)
        self.assertEqual(len({r['physical_location_id'] for r in order[:3]}),3)
        self.assertEqual({r['id'] for r in order},{r['id'] for r in rows})


if __name__ == '__main__': unittest.main()
