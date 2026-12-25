"""Memory controls use temporary files and tiny CPU models, never real run data."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import torch
from scripts import train_sft as train
from scripts import sft_runtime as rt


class RuntimeTests(unittest.TestCase):
    def test_defaults_and_reference_configs(self):
        for file in ('sft_debug.json','sft_local.json','sft_local_40.json'):
            config=train.read_config('configs/'+file)
            for key in ('isolate_training_process','clear_device_cache','persistent_memory_logging','resource_guard'):
                self.assertFalse(config[key])
            self.assertEqual(config['mixed_precision'],'off')
        config=train.read_config('configs/sft_memory_experiment.json')
        self.assertEqual(config['epochs'],5)
        self.assertEqual(list(train.training_schedule(40,config))[0]['indices'],[9,3,10,36])

    def test_precision_matrix_rejects_conflicting_or_unsupported_modes(self):
        for device,dtype,amp in [('cpu','float16','off'),('cpu','float32','fp16'),('mps','float16','bf16'),('cuda','bfloat16','fp16'),('cuda','float16','bf16')]:
            with self.subTest(device=device,dtype=dtype,amp=amp),self.assertRaises(ValueError):
                rt.validate_options(dict(device=device,dtype=dtype,mixed_precision=amp))
        for device in ('cpu','mps','cuda:0'):
            for dtype,amp in [('float32','off'),('bfloat16','off'),('float32','bf16'),('bfloat16','bf16')]:
                rt.validate_options(dict(device=device,dtype=dtype,mixed_precision=amp))

    def test_watermarks_only_lower_limits(self):
        with patch.dict(os.environ,{'PYTORCH_MPS_HIGH_WATERMARK_RATIO':'0.7','PYTORCH_MPS_LOW_WATERMARK_RATIO':'0.6'},clear=True):
            effective=rt.configure_environment(dict(device='mps',mps_high_watermark_ratio=.8,mps_low_watermark_ratio=.7))
            self.assertEqual(effective['high'],.7)
            self.assertEqual(effective['low'],.6)
        for ratio in (0,1.1):
            with self.assertRaises(ValueError):rt.validate_options(dict(device='mps',dtype='float32',mps_high_watermark_ratio=ratio))

    def test_telemetry_flush_and_minima_and_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            config=rt.resolve_options(dict(device='cpu',dtype='float32',persistent_memory_logging=True,resource_guard=True))
            config.update(min_start_disk_gib=40,min_free_disk_gib=15,min_available_ram_gib=8)
            sample=dict(rss_bytes=100,process_peak_rss_bytes=200,system_available_bytes=12*2**30,swap_used_bytes=10,free_disk_bytes=50*2**30)
            with patch.object(rt,'memory_sample',return_value=sample):
                monitor=rt.ResourceMonitor(torch,'cpu',config,folder,Path(folder)/'training')
                monitor.open()
                monitor.event('train','before_forward',epoch=1,update=1,microbatch=1,sequence_length=20,image_grid_thw=[[1,4,4]],supervised_tokens=8)
                rows=[json.loads(x) for x in (Path(folder)/'training_telemetry.jsonl').read_text().splitlines()]
                self.assertEqual(rows[-1]['event'],'before_forward')
                sample.update(system_available_bytes=7*2**30,swap_used_bytes=30)
                with self.assertRaises(rt.ResourceGuardError):monitor.event('train','after_backward')
                monitor.close()
            report=json.loads((Path(folder)/'training_memory.json').read_text())
            self.assertEqual(report['sampled_minima']['system_available_bytes'],7*2**30)
            self.assertEqual(report['swap_growth_bytes'],20)
            self.assertEqual(report['sampled_maxima']['rss_bytes'],100)
            self.assertTrue(report['guard_violation'])

    def test_fp32_ce_for_low_precision_logits(self):
        logits=torch.randn(1,5,12,dtype=torch.bfloat16,requires_grad=True)
        loss,count=train.causal_loss(logits,torch.tensor([[-100,-100,1,2,3]]))
        self.assertEqual(loss.dtype,torch.float32);self.assertEqual(count,3)
        loss.backward();self.assertTrue(torch.isfinite(logits.grad).all())


class TrainingControlsTests(unittest.TestCase):
    def test_tiny_lora_checkpoint_rng_and_precision_updates(self):
        from tests import sft_runtime_fixture as f
        from contextlib import redirect_stdout
        import io
        with tempfile.TemporaryDirectory() as folder:
            reference={}
            for dtype,amp,checkpoint in [('float32','off',False),('float32','off',True),('bfloat16','off',False),('bfloat16','off',True),('float32','bf16',False),('float32','bf16',True)]:
                with self.subTest(dtype=dtype,amp=amp,checkpoint=checkpoint):
                    c=f.config(folder);c.update(dtype=dtype,mixed_precision=amp,gradient_checkpointing=checkpoint)
                    a=f.Adapter(c);a.model.requires_grad_(False);before=train.frozen_hashes(a.model)
                    audit=train.initialize_lora(a,c);a.precision=rt.Precision(torch,c)
                    self.assertEqual(audit['trainable_dtypes'],['torch.float32'])
                    self.assertFalse(a.model.config.use_cache)
                    file=Path(folder)/(dtype+amp+str(checkpoint)+'.jsonl')
                    with patch.object(train,'prepare_example',side_effect=f.prepare),patch.object(rt,'memory_sample',side_effect=f.sample),redirect_stdout(io.StringIO()):
                        records,delta=train.train_updates(a,[dict(index=i) for i in range(3)],folder,c,file)
                    self.assertEqual(before,train.frozen_hashes(a.model));self.assertGreater(delta,0)
                    self.assertEqual([r['microbatches'] for r in records],[2,1])
                    self.assertTrue(all(r['gradient_norm_before_clip']>0 for r in records))
                    params={n:p.detach().clone() for n,p in a.model.named_parameters() if p.requires_grad}
                    key=(dtype,amp)
                    if not checkpoint:reference[key]=params
                    else:
                        for name,p in params.items():torch.testing.assert_close(p,reference[key][name],rtol=1e-5,atol=1e-7)

    def test_cache_controls_and_fp16_scaler_order(self):
        from unittest.mock import Mock
        fake=Mock();fake.amp.GradScaler.return_value=Mock()
        c=dict(device='cuda',dtype='float32',mixed_precision='fp16')
        precision=rt.Precision(fake,c,check_hardware=False);optimizer=object();loss=object()
        precision.backward(loss);precision.unscale(optimizer);precision.step(optimizer)
        scaler=fake.amp.GradScaler.return_value
        self.assertEqual([x[0] for x in scaler.method_calls],['scale','unscale_','step','update'])
        rt.clear_cache(fake,'mps',False);fake.mps.synchronize.assert_not_called()
        with patch.object(rt.gc,'collect') as gc:
            rt.clear_cache(fake,'mps',True)
            fake.mps.synchronize.assert_called_once();fake.mps.empty_cache.assert_called_once();gc.assert_called_once()

    def test_diagnostic_schedule_preserves_first_group_and_bounds(self):
        c=train.read_config('configs/sft_memory_experiment.json');c.update(diagnostic_updates=2,diagnostic_max_grid=True)
        audits={'train':[dict(shapes={'pixel_values':[10,3]},total_tokens=5) for _ in range(40)]}
        audits['train'][38]['shapes']['pixel_values']=[100,3]
        schedule=train.selected_schedule(40,c,audits)
        self.assertEqual(schedule[0]['indices'],[9,3,10,36]);self.assertEqual(len(schedule),2)
        self.assertIn(38,schedule[1]['indices']);self.assertEqual(len(schedule[1]['indices']),4)
        c['diagnostic_updates']=1
        with self.assertRaisesRegex(ValueError,'at least two'):train.validate_config(c)

    def test_overrides_are_typed_and_independent(self):
        c=train.read_config('configs/sft_memory_experiment.json')
        for name in ('isolate_training_process','clear_device_cache','gradient_checkpointing','persistent_memory_logging','resource_guard'):
            changed=train.apply_overrides(c,[name+'=false'])
            self.assertFalse(changed[name]);self.assertEqual({k:v for k,v in c.items() if k!=name},{k:v for k,v in changed.items() if k!=name})
        changed=train.apply_overrides(c,['dtype=bfloat16','mixed_precision=off'])
        self.assertEqual(changed['dtype'],'bfloat16')
        with self.assertRaises(ValueError):train.apply_overrides(c,['typo=true'])
        with self.assertRaises(ValueError):train.apply_overrides(c,['clear_device_cache="false"'])

    def test_start_guard_keeps_failure_evidence_without_model(self):
        from tests import sft_runtime_fixture as f
        from contextlib import redirect_stdout
        import io
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);f.create_sources(root);c=f.config(root);c['resource_guard']=True
            sample=dict(free_disk_bytes=20*2**30,system_available_bytes=20*2**30)
            with patch.object(train,'load_partitions',side_effect=f.load),patch.object(rt,'memory_sample',return_value=sample),patch.object(train,'model_worker') as worker,redirect_stdout(io.StringIO()):
                with self.assertRaises(rt.ResourceGuardError):train.run_experiment(c,root/'run')
            worker.assert_not_called()
            self.assertEqual(json.loads((root/'run/status.json').read_text())['status'],'guard_stopped')
            self.assertTrue((root/'run/config.json').exists())

    def test_guard_aborts_training_boundary_and_telemetry_survives(self):
        from tests import sft_runtime_fixture as f
        with tempfile.TemporaryDirectory() as folder:
            c=f.config(folder);c['resource_guard']=True
            a=f.Adapter(c);a.model.requires_grad_(False);train.initialize_lora(a,c)
            a.precision=rt.Precision(torch,c)
            sample=dict(rss_bytes=1,process_peak_rss_bytes=1,system_available_bytes=20*2**30,swap_used_bytes=0,free_disk_bytes=50*2**30)
            with patch.object(rt,'memory_sample',return_value=sample),patch.object(train,'prepare_example',side_effect=f.prepare):
                with rt.ResourceMonitor(torch,'cpu',c,folder,Path(folder)/'training') as monitor:
                    a.monitor=monitor
                    original=train.forward_loss
                    def pressure(*args):
                        result=original(*args);sample['system_available_bytes']=4*2**30;return result
                    with patch.object(train,'forward_loss',side_effect=pressure):
                        with self.assertRaises(rt.ResourceGuardError):train.train_updates(a,[dict(index=0)],folder,c,Path(folder)/'updates.jsonl')
            self.assertEqual((Path(folder)/'updates.jsonl').read_text(),'')
            rows=[json.loads(x) for x in (Path(folder)/'training_telemetry.jsonl').read_text().splitlines()]
            self.assertTrue(any(x['event']=='after_forward' and x['guard_violation'] for x in rows))

    def test_real_subprocess_isolation_and_adapter_reload_with_tiny_model(self):
        from tests import sft_runtime_fixture as f
        from contextlib import redirect_stdout
        import io,subprocess,sys
        real_run=subprocess.run;phases=[]
        def child(command,**kwargs):
            if '--worker-phase' not in command:return real_run(command,**kwargs)
            phase=command[command.index('--worker-phase')+1];run=command[command.index('--run-dir')+1]
            phases.append(phase)
            code='from tests.sft_runtime_fixture import install; install(); from scripts.train_sft import model_worker; import sys; model_worker(sys.argv[1],sys.argv[2])'
            return real_run([sys.executable,'-c',code,run,phase],**kwargs)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);f.create_sources(root);c=f.config(root)
            with patch.object(train,'load_partitions',side_effect=f.load),patch.object(rt,'memory_sample',side_effect=f.sample),patch.object(train.subprocess,'run',side_effect=child),patch.object(train,'Qwen3VLAdapter',side_effect=AssertionError('Coordinator must not load a model')),redirect_stdout(io.StringIO()):
                try:result=train.run_experiment(c,root/'run')
                except Exception:
                    for log in (root/'run').glob('*.log'):print(log.name,log.read_text(),file=sys.stderr)
                    raise
            self.assertEqual(phases,['baseline','training','reload']);self.assertEqual(result['status'],'complete')
            identities=[json.loads((root/'run'/f'{s}_identity.json').read_text()) for s in phases]
            self.assertEqual(len({x['process_id'] for x in identities}),3)
            self.assertEqual(len({json.dumps({k:v for k,v in x.items() if k!='process_id'},sort_keys=True) for x in identities}),1)
            self.assertTrue(json.loads((root/'run/reload.json').read_text())['adapter_tensors_verified'])
            self.assertTrue((root/'run/training_loss.png').exists())
            self.assertEqual(json.loads((root/'run/integrity.json').read_text())['optimizer_updates'],3)

class DiagnosticTests(unittest.TestCase):
    def test_abrupt_exit_preserves_flushed_telemetry(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as folder:
            code='''import os,sys
from scripts import sft_runtime as rt
rt.memory_sample=lambda *a:dict(rss_bytes=1,system_available_bytes=32*2**30,swap_used_bytes=0,free_disk_bytes=100*2**30)
m=rt.ResourceMonitor(None,'cpu',dict(device='cpu',dtype='float32',persistent_memory_logging=True),sys.argv[1],sys.argv[1]+'/abrupt')
m.open();m.event('train','before_backward',epoch=1,update=1,microbatch=2);os._exit(23)
'''
            result=subprocess.run([sys.executable,'-c',code,folder],cwd=train.REPO)
            self.assertEqual(result.returncode,23)
            row=json.loads((Path(folder)/'abrupt_telemetry.jsonl').read_text())
            self.assertEqual(row['event'],'before_backward');self.assertEqual(row['microbatch'],2)

    def test_disabled_logging_and_guard_are_independent(self):
        sample=dict(rss_bytes=100,system_available_bytes=1,free_disk_bytes=1,swap_used_bytes=0)
        with tempfile.TemporaryDirectory() as folder,patch.object(rt,'memory_sample',return_value=sample):
            c=dict(device='cpu',dtype='float32',resource_guard=False,persistent_memory_logging=False)
            with rt.ResourceMonitor(None,'cpu',c,folder,Path(folder)/'off') as m:m.event('train','before_forward')
            self.assertFalse((Path(folder)/'off_telemetry.jsonl').exists())
            self.assertEqual(json.loads((Path(folder)/'off_memory.json').read_text())['sampled_minima']['free_disk_bytes'],1)

    def test_nonisolated_diagnostic_prelude_and_skip_paths(self):
        from tests import sft_runtime_fixture as f
        from contextlib import redirect_stdout
        import io
        for prelude in (False,True):
            with self.subTest(prelude=prelude),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);f.create_sources(root);c=f.config(root)
                c.update(isolate_training_process=False,diagnostic_updates=2,diagnostic_max_grid=True,diagnostic_prelude=prelude,clear_device_cache=False)
                data,prov=f.load(root,c['datasets']);run=root/'diagnostic';run.mkdir();(run/'dataset').mkdir()
                train.write_json(run/'config.json',c);train.write_json(run/'dataset_provenance.json',prov)
                for split in train.SPLITS:(run/'dataset'/f'{split}.jsonl').write_bytes((root/c['datasets'][split]).read_bytes())
                with patch.object(train,'Qwen3VLAdapter',f.Adapter),patch.object(train,'prepare_example',side_effect=f.prepare), \
                     patch.object(train,'load_partitions',side_effect=f.load),patch.object(train,'model_provenance',side_effect=f.provenance), \
                     patch.object(rt,'memory_sample',side_effect=f.sample),patch.object(train.evaluate,'input_messages',return_value=[]),redirect_stdout(io.StringIO()):
                    train.model_worker(run,'combined')
                rows=[json.loads(x) for x in (run/'training_metrics.jsonl').read_text().splitlines()]
                self.assertEqual(len(rows),2);self.assertEqual(rows[0]['training_indices'],[3,1])
                self.assertEqual((run/'base_predictions.jsonl').exists(),prelude)
                self.assertEqual((run/'initial_losses.json').exists(),prelude)
                self.assertFalse((run/'epoch_metrics.jsonl').exists())
                self.assertTrue(json.loads((run/'integrity.json').read_text())['frozen_parameters_unchanged'])
                self.assertTrue(json.loads((run/'schedule.json').read_text())['maximum_grid_included'])
                self.assertTrue((run/'adapter/adapter_model.safetensors').exists())

    def test_epoch_probe_and_overrides_validate_together(self):
        config=train.apply_overrides(train.read_config('configs/sft_memory_experiment.json'),
                                     ['diagnostic_max_grid=true'],validate=False)
        config['diagnostic_updates']=2;train.validate_config(config)
        for n in (0,4,True):
            with self.assertRaises(ValueError):train.validate_config(dict(config,diagnostic_updates=n))

    def test_byte_hash_supports_bfloat16_adapter_tensors(self):
        values={'x':torch.ones(2,3,dtype=torch.bfloat16)}
        self.assertEqual(train.tensor_checks(values),train.tensor_checks({'x':values['x'].clone()}))
        self.assertNotEqual(train.tensor_checks(values),train.tensor_checks({'x':values['x'].float()}))

class CommandTests(unittest.TestCase):
    def test_manual_commands_only_change_intended_axes_and_route_diagnostics(self):
        from contextlib import redirect_stdout
        import io
        with tempfile.TemporaryDirectory() as folder:
            c=json.loads(Path('configs/sft_memory_experiment.json').read_text());c['data_root']=folder
            path=Path(folder)/'config.json';path.write_text(json.dumps(c))
            baseline=None
            for dtype,checkpoint in [('float32',False),('float32',True),('bfloat16',False),('bfloat16',True)]:
                with patch.object(train,'run_experiment') as run,redirect_stdout(io.StringIO()):
                    train.main(['--config',str(path),'--diagnostic-updates','1','--set','dtype='+dtype,
                                '--set','gradient_checkpointing='+str(checkpoint).lower()])
                config,destination=run.call_args.args
                self.assertEqual(config['dtype'],dtype);self.assertEqual(config['gradient_checkpointing'],checkpoint)
                self.assertEqual(destination.parts[-3:-1],('training','diagnostics'))
                common={k:v for k,v in config.items() if k not in ('dtype','gradient_checkpointing')}
                if baseline is None:baseline=common
                else:self.assertEqual(common,baseline)
            with patch.object(train,'run_experiment') as run:train.main(['--config',str(path)])
            self.assertEqual(run.call_args.args[1].parts[-3:-1],('training','runs'))
            self.assertEqual(run.call_args.args[0]['epochs'],5)

if __name__=='__main__':unittest.main()
