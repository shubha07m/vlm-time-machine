"""Training mechanics: approved provenance, causal alignment and honest evaluation."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import redirect_stdout
import io

import torch

from scripts import sft_dataset as ds, train_sft as train, evaluate
from tests import test_sft
from tests.test_schema3 import answer


class DatasetTests(unittest.TestCase):
    setUp = test_sft.ConversionTests.setUp
    example = test_sft.ConversionTests.example
    def test_replay_rejects_modified_export(self):
        example = self.example()
        ds.validate_example(example, self.root)
        for mutate in (
            lambda e: e['messages'][0]['content'][0].update(text='changed'),
            lambda e: e['images'][0].update(path='../outside.jpg'),
            lambda e: e['provenance']['response_review'].update(status='pending'),
            lambda e: e.update(physical_location_id='invented'),
        ):
            bad = copy.deepcopy(example); mutate(bad)
            with self.assertRaises(ValueError): ds.validate_example(bad, self.root)

    def test_reference_never_enters_generation(self):
        example = self.example()
        messages = ds.input_messages(example, self.root)
        self.assertEqual([m['role'] for m in messages], ['system', 'user'])
        self.assertEqual(sum(b['type'] == 'image' for m in messages for b in m['content']), 2)

    def test_repeated_pair_in_approved_partition_is_rejected(self):
        example=self.example(); folder=self.root/'exports'; folder.mkdir()
        for split in ds.SPLITS:
            (folder/(split+'.jsonl')).write_text((json.dumps(example)+'\n')*2)
        with self.assertRaisesRegex(ValueError,'Equivalent image pair'):
            ds.load_partitions(self.root,{s:'exports/'+s+'.jsonl' for s in ds.SPLITS})


class MechanicsTests(unittest.TestCase):
    def test_frozen_experiment_checks_counts_and_exact_bytes(self):
        expected={s:dict(count=n,sha256=str(i)*64) for i,(s,n) in enumerate(zip(ds.SPLITS,[40,10,10]))}
        config=dict(expected_datasets=expected)
        train.validate_dataset_provenance(config,copy.deepcopy(expected))
        for split in ds.SPLITS:
            bad=copy.deepcopy(expected);bad[split]['count']+=1
            with self.assertRaisesRegex(ValueError,'count'):train.validate_dataset_provenance(config,bad)
            bad=copy.deepcopy(expected);bad[split]['sha256']='f'*64
            with self.assertRaisesRegex(ValueError,'checksum'):train.validate_dataset_provenance(config,bad)
        train.validate_dataset_provenance({},expected)  # Dynamic full-dataset config is unchanged.

    def test_local40_config_reuses_settings_and_schedules_exactly_50_updates(self):
        config=train.read_config('configs/sft_local_40.json')
        full=train.read_config('configs/sft_local.json')
        self.assertEqual({k:v for k,v in config.items() if k not in ('datasets','expected_datasets')},
                         {k:v for k,v in full.items() if k!='datasets'})
        self.assertEqual({s:v['count'] for s,v in config['expected_datasets'].items()},dict(train=40,validation=10,test=10))
        schedule=list(train.training_schedule(40,config))
        self.assertEqual(len(schedule),50)
        self.assertEqual(sum(len(r['indices']) for r in schedule),200)
        self.assertEqual([i+1 for i,r in enumerate(schedule) if r['epoch_end']],[10,20,30,40,50])

    def test_frozen_count_mismatch_stops_before_model_or_run_creation(self):
        config=train.read_config('configs/sft_local_40.json')
        provenance=copy.deepcopy(config['expected_datasets']);provenance['train']['count']=41
        with tempfile.TemporaryDirectory() as folder, patch.object(train,'load_partitions',return_value=({},provenance)), \
                patch.object(train,'Qwen3VLAdapter') as model:
            run=Path(folder)/'run'
            with self.assertRaisesRegex(ValueError,'Frozen train count mismatch'):train.run_experiment(config,run)
            model.assert_not_called();self.assertFalse(run.exists())

    def test_larger_schedule_and_config(self):
        config = train.read_config('configs/sft_local.json')
        schedule = list(train.training_schedule(100, config))
        self.assertEqual(len(schedule),125)
        for epoch in range(1,6):
            rows = [r for r in schedule if r['epoch']==epoch]
            self.assertEqual(sorted(i for r in rows for i in r['indices']),list(range(100)))
            self.assertEqual(sum(r['epoch_end'] for r in rows),1)
        self.assertEqual(schedule,list(train.training_schedule(100,config)))
        self.assertNotEqual(schedule[0]['indices'],schedule[25]['indices'])
        full=list(train.training_schedule(126,config))
        self.assertEqual(len(full),160)
        self.assertEqual(sum(len(r['indices']) for r in full),630)
        self.assertEqual([len(r['indices']) for r in full if r['epoch_end']],[2]*5)
        config['epochs']=2
        rows = list(train.training_schedule(5,config))
        self.assertEqual([len(r['indices']) for r in rows],[4,1,4,1])
        self.assertEqual([r['epoch_end'] for r in rows],[False,True,False,True])

    def test_dataset_integrity_fails_before_loading_model_or_creating_run(self):
        config = train.read_config('configs/sft_local.json')
        with tempfile.TemporaryDirectory() as folder, patch.object(train,'load_partitions',side_effect=ValueError('Invalid approved dataset')), \
                patch.object(train,'Qwen3VLAdapter') as model, patch.object(train,'disk_guard'):
            run = Path(folder)/'run'
            with self.assertRaisesRegex(ValueError,'Invalid approved dataset'): train.run_experiment(config,run)
            model.assert_not_called(); self.assertFalse(run.exists())

    def test_epoch_checkpoints_and_validation_keep_final_epoch_primary(self):
        config=train.read_config('configs/sft_local.json')
        adapter=SimpleNamespace(model=object(),torch=torch,device='cpu')
        with tempfile.TemporaryDirectory() as folder, patch.object(train,'measure_loss',return_value={'loss':1.,'supervised_tokens':3,'examples':1}) as loss, \
                patch.object(train,'frozen_hashes',return_value={'weight':'unchanged'}), patch.object(train,'disk_guard'), \
                patch.object(train,'save_adapter',return_value=42) as save, patch.object(train,'memory_sample',return_value={}):
            run=Path(folder); data=dict(train=['train'],validation=['validation'],test=['never evaluate here'])
            for epoch in range(1,6):
                train.complete_epoch(adapter,config,run,data,folder,{'weight':'unchanged'},epoch,epoch*2)
            self.assertEqual([call.args[2].relative_to(run).as_posix() for call in save.call_args_list],
                             ['checkpoints/epoch-001','checkpoints/epoch-002','checkpoints/epoch-003','checkpoints/epoch-004','adapter'])
            self.assertEqual([call.args[1] for call in loss.call_args_list],[['train'],['validation']]*5)
            self.assertEqual(len((run/'epoch_metrics.jsonl').read_text().splitlines()),5)

    def test_epoch_and_update_modes_cannot_be_combined(self):
        config=train.read_config('configs/sft_local.json'); config['updates']=125
        with self.assertRaisesRegex(ValueError,'either epochs or updates'):train.validate_config(config)

    def test_mask_boundary_padding_and_terminator(self):
        ids = torch.tensor([[1, 2, 99, 3, 7, 8, 9, 0]])
        attention = torch.tensor([[1, 1, 1, 1, 1, 1, 1, 0]])
        labels = ds.assistant_labels(ids, attention, 4, [7, 8, 9], [99])
        self.assertEqual(labels.tolist(), [[-100]*4 + [7, 8, 9, -100]])
        with self.assertRaises(ValueError): ds.assistant_labels(ids, attention, 3, [7, 8, 9], [99])
        with self.assertRaises(ValueError): ds.assistant_labels(ids, attention, 4, [7, 8], [99])
        with self.assertRaises(ValueError): ds.assistant_labels(ids, attention, 2, [99, 3, 7, 8, 9], [99])

    def test_causal_ce_and_token_normalized_accumulation(self):
        torch.manual_seed(8)
        x = torch.randn(1, 6, 11, requires_grad=True)
        labels = torch.tensor([[-100, -100, 2, 3, 4, 5]])
        loss, n = train.causal_loss(x, labels)
        expected = torch.nn.functional.cross_entropy(x[:, :-1].reshape(-1, 11), labels[:, 1:].reshape(-1))
        self.assertEqual(n, 4)
        torch.testing.assert_close(loss, expected)
        # Unequal lengths: gradients equal the concatenated token objective.
        a = torch.nn.Parameter(torch.tensor(0.4))
        pieces = [(a-1).square(), (a+2).square()]
        for value, count in zip(pieces, [2, 5]): (value*count/7).backward()
        got = a.grad.clone(); a.grad = None
        ((2*(a-1).square()+5*(a+2).square())/7).backward()
        torch.testing.assert_close(got, a.grad)

    def test_grouping_incomplete_epoch_and_repeat(self):
        groups = list(train.update_groups(3, 2, 4, 42))
        self.assertEqual([len(g) for g in groups], [2, 1, 2, 1])
        self.assertEqual(sorted(groups[0]+groups[1]), [0, 1, 2])
        self.assertEqual(list(train.update_groups(1,1,5,42)), [[0]]*5)

    def test_actual_update_accumulation_matches_concatenated_token_objective(self):
        class TinyModel(torch.nn.Module):
            def __init__(self):
                super().__init__(); self.weight = torch.nn.Parameter(torch.tensor([[0.2,-0.3]]))
            def forward(self, features, logits_to_keep, use_cache):
                self.assert_cache = use_cache
                return SimpleNamespace(logits=(features @ self.weight)[:, -logits_to_keep:])
        model = TinyModel(); expected = copy.deepcopy(model)
        batches = [dict(features=torch.tensor([[[1.],[2.],[3.],[4.]]]),labels=torch.tensor([[-100,-100,0,1]])),
                   dict(features=torch.tensor([[[2.],[1.],[4.],[3.],[2.]]]),labels=torch.tensor([[-100,-100,1,0,1]]))]
        config = train.read_config('configs/sft_debug.json')
        config.update(updates=1, gradient_accumulation=2, max_grad_norm=100.0)
        optimizer = torch.optim.AdamW(expected.parameters(),lr=config['learning_rate'],weight_decay=0)
        losses = [train.forward_loss(expected,b) for b in batches]
        objective = sum(loss*n for loss,n in losses)/5
        objective.backward(); norm = expected.weight.grad.norm().item(); optimizer.step()
        adapter = SimpleNamespace(model=model,torch=torch,device='cpu',processor=None,synchronize=lambda:None)
        with tempfile.TemporaryDirectory() as folder, patch.object(train,'prepare_example',side_effect=lambda p,e,r:(batches[e],{})), \
                patch.object(train,'memory_sample',return_value={}), patch.object(train,'disk_guard'), redirect_stdout(io.StringIO()):
            metrics, delta = train.train_updates(adapter,[0,1],folder,config,Path(folder)/'metrics.jsonl')
        torch.testing.assert_close(model.weight,expected.weight)
        self.assertAlmostEqual(metrics[0]['loss'],objective.item(),places=6)
        self.assertAlmostEqual(metrics[0]['gradient_norm_before_clip'],norm,places=6)
        self.assertEqual(metrics[0]['supervised_tokens'],5)
        self.assertGreater(delta,0)
        self.assertFalse(model.assert_cache)

    def test_validation_eval_no_grad_and_no_parameter_update(self):
        model = torch.nn.Linear(1,1); model.train()
        before = model.weight.detach().clone()
        def forward(m,b):
            self.assertFalse(m.training); self.assertFalse(torch.is_grad_enabled())
            return m(torch.ones(1,1)).square().mean(),3
        adapter = SimpleNamespace(model=model,processor=None,torch=torch,device='cpu',synchronize=lambda:None)
        with patch.object(train,'prepare_example',return_value=({},{})), patch.object(train,'forward_loss',side_effect=forward):
            measured = train.measure_loss(adapter,[{},{}],'.')
        self.assertEqual(measured['supervised_tokens'],6)
        torch.testing.assert_close(before,model.weight)
        self.assertIsNone(model.weight.grad)

    def test_multiple_epochs_partial_groups_match_reference_optimizer(self):
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__(); self.weight=torch.nn.Parameter(torch.tensor([[0.2,-0.3]]))
            def forward(self, features, logits_to_keep, use_cache):
                return SimpleNamespace(logits=(features@self.weight)[:,-logits_to_keep:])
        model=Tiny(); expected=copy.deepcopy(model)
        batches=[dict(features=torch.arange(1.,5.+i%3).reshape(1,-1,1),
                      labels=torch.tensor([[-100,-100]+[i%2]*(2+i%3)])) for i in range(5)]
        config=train.read_config('configs/sft_local.json'); config.update(epochs=2,max_grad_norm=100.)
        optimizer=torch.optim.AdamW(expected.parameters(),lr=config['learning_rate'],weight_decay=config['weight_decay'])
        objectives=[]
        for group in train.training_schedule(5,config):
            optimizer.zero_grad(set_to_none=True)
            losses=[train.forward_loss(expected,batches[i]) for i in group['indices']]
            objective=sum(loss*n for loss,n in losses)/sum(n for _,n in losses)
            objectives.append(objective.item()); objective.backward(); optimizer.step()
        adapter=SimpleNamespace(model=model,torch=torch,device='cpu',processor=None,synchronize=lambda:None)
        callbacks=[]
        def epoch_end(epoch,step):
            before=model.weight.detach().clone()
            result=train.measure_loss(adapter,list(range(5)),'.')
            torch.testing.assert_close(before,model.weight)
            callbacks.append((epoch,step,result['examples']))
        with tempfile.TemporaryDirectory() as folder, patch.object(train,'prepare_example',side_effect=lambda p,e,r,*a:(batches[e],{})), \
                patch.object(train,'memory_sample',return_value={}), patch.object(train,'disk_guard'), redirect_stdout(io.StringIO()):
            metrics,_=train.train_updates(adapter,list(range(5)),folder,config,Path(folder)/'metrics.jsonl',epoch_end)
        torch.testing.assert_close(model.weight,expected.weight)
        self.assertEqual(callbacks,[(1,2,5),(2,4,5)])
        self.assertEqual([r['microbatches'] for r in metrics],[4,1,4,1])
        for row,objective in zip(metrics,objectives):
            self.assertAlmostEqual(row['loss'],objective,places=6)
            self.assertGreater(row['examples_per_second'],0)

    def test_disk_budget_includes_artifacts(self):
        config = train.read_config('configs/sft_debug.json')
        with patch.object(train.shutil,'disk_usage',return_value=SimpleNamespace(free=int(10.5*2**30))):
            with self.assertRaises(ValueError): train.disk_guard(config,'.')

    def test_config_does_not_allow_official_adapter_initialization(self):
        config = train.read_config('configs/sft_debug.json')
        self.assertEqual(config['updates'], 5)
        config['adapter_path'] = '/tmp/temporary-adapter'
        with self.assertRaises(ValueError): train.validate_config(config)

    def test_inference_adapter_identity_and_cli(self):
        from scripts import infer, vlm_adapter, vlm_harness
        config, _ = infer.read_config(['--adapter-path','/tmp/adapter'])
        self.assertEqual(config['adapter_path'],'/tmp/adapter')
        saved = dict(model_id=config['model_id'],revision=config['revision'],harness=vlm_harness.identity(),
                     min_pixels=config['min_pixels'],max_pixels=config['max_pixels'])
        vlm_adapter.validate_adapter_identity(saved,config,config['revision'])
        for key, value in [('revision','wrong'),('harness',{}),('max_pixels',1),('model_id','other')]:
            with self.assertRaises(ValueError):
                vlm_adapter.validate_adapter_identity(dict(saved,**{key:value}),config,config['revision'])


class EvaluationTests(unittest.TestCase):
    def example(self):
        return dict(alias_map={'I01':'a','I02':'b'}, messages=[dict(role='assistant', content=[dict(type='text',text=json.dumps(answer()))])])

    def test_valid_and_invalid_all_attempt_denominator(self):
        e = self.example()
        good = evaluate.score_prediction(json.dumps(answer()), e, {})
        bad = evaluate.score_prediction('not JSON', e, {})
        self.assertTrue(good['schema_valid'])
        self.assertEqual(good['change_types']['f1'], 1)
        self.assertIsNone(bad['change_types']['f1'])
        self.assertTrue(all(v is None for v in good['human_review'].values()))
        summary = evaluate.summarize([good, bad])
        self.assertEqual(summary['schema_valid_rate'], 0.5)
        self.assertEqual(summary['suitability_all_attempt_accuracy'], 0.5)
        self.assertEqual(summary['change_types_valid_macro_precision'],1.)
        self.assertEqual(summary['change_types_valid_macro_recall'],1.)
        self.assertEqual(summary['change_types_scored_attempts'],1)

    def test_independent_reference_and_evidence_checks(self):
        v = answer(); v['transitions'][0]['evidence'][1]['image_id'] = 'I03'
        row = evaluate.score_prediction(json.dumps(v), self.example(), {})
        self.assertTrue(row['json_valid']); self.assertFalse(row['schema_valid'])
        self.assertFalse(row['image_references_valid']); self.assertFalse(row['evidence_structure_valid'])
        v = answer(); del v['transitions'][0]['persistent_elements']
        row = evaluate.score_prediction(json.dumps(v), self.example(), {})
        self.assertFalse(row['schema_valid']); self.assertFalse(row['image_references_valid'])
        self.assertTrue(row['evidence_structure_valid'])
        v = answer(); del v['transitions'][0]['evidence'][0]['description']
        row = evaluate.score_prediction(json.dumps(v), self.example(), {})
        self.assertTrue(row['image_references_valid']); self.assertFalse(row['evidence_structure_valid'])

    def test_empty_label_sets_and_duplicate_json(self):
        v = answer(); v['transitions'][0].update(change_present='no', change_types=[])
        e = self.example(); e['messages'][-1]['content'][0]['text'] = json.dumps(v)
        row = evaluate.score_prediction(json.dumps(v), e, {})
        self.assertEqual(row['change_types']['f1'], 1)
        self.assertFalse(evaluate.score_prediction('{"transitions":[],"transitions":[]}', e, {})['json_valid'])

    def test_generation_persists_invalid_raw_and_never_passes_reference(self):
        e = self.example(); e.update(image_ids=['a','b'],physical_location_id='fixture')
        messages = [dict(role='system'),dict(role='user')]
        def generate(seen):
            self.assertEqual(seen,messages)
            return 'invalid raw',dict(input_tokens=8,generated_tokens=2,inference_seconds=0.1)
        adapter = SimpleNamespace(model=SimpleNamespace(eval=lambda:None),generate=generate)
        with tempfile.TemporaryDirectory() as folder, patch.object(evaluate,'input_messages',return_value=messages):
            file=Path(folder)/'predictions.jsonl'; summary=evaluate.generate_predictions(adapter,[e],'.',file)
            self.assertEqual(json.loads(file.read_text())['raw_prediction'],'invalid raw')
            self.assertEqual(summary['invalid'],1)
