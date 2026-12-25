"""Evaluation contract fixtures; no pretrained models or real-data writes."""
import copy,json,tempfile,unittest,subprocess,sys
from pathlib import Path
from scripts import benchmark_metrics as m
from tests.test_schema3 import answer


def example():
 return dict(alias_map={'I01':'a','I02':'b'},messages=[{'role':'assistant','content':[{'type':'text','text':json.dumps(answer())}]}])

class MetricTests(unittest.TestCase):
 def test_fences_are_only_normalization(self):
  raw=json.dumps(answer());ex=example()
  self.assertFalse(m.score_modes('```json\n'+raw+'\n```',ex)['strict']['schema_valid'])
  self.assertTrue(m.score_modes('```json\n'+raw+'\n```',ex)['normalized']['schema_valid'])
  for s in ('Here it is:\n```json\n'+raw+'\n```','```python\n'+raw+'\n```','{bad','```json\n{}\n```'):
   self.assertFalse(m.score_modes(s,ex)['normalized']['schema_valid'])
  bad=answer();bad['transitions'][0]['caption']='x'*161
  self.assertFalse(m.score_modes(json.dumps(bad),ex)['normalized']['schema_valid'])
 def test_taxonomy_and_invalid_denominator(self):
  out=m.single_label(['yes','no','indeterminate','yes'],['yes','yes','no',None],m.PRESENCE)
  self.assertEqual(out['accuracy'],.25)
  self.assertEqual(out['confusion_matrix'],[[1,0,0,1],[1,0,0,0],[0,1,0,0]])
  self.assertEqual(out['per_class']['yes']['precision'],.5)
  self.assertEqual(out['per_class']['yes']['recall'],.5)
  self.assertEqual(out['per_class']['yes']['f1'],.5)
  self.assertAlmostEqual(out['macro_f1'],1/6)
  empty=m.single_label([],[],m.PRESENCE);self.assertIsNone(empty['accuracy']);self.assertIsNone(empty['macro_f1'])
 def test_multilabel_micro_class_macro_and_empty(self):
  out=m.multi_label([{'vegetation','water_ice'},{'vegetation'},set()],[{'vegetation'},{'vegetation','other'},set()])
  self.assertEqual(out['exact_match_accuracy'],1/3)
  self.assertAlmostEqual(out['micro']['precision'],2/3);self.assertAlmostEqual(out['micro']['recall'],2/3)
  self.assertAlmostEqual(out['class_macro_f1'],1/3)
  self.assertIsNone(out['per_class']['built_environment']['f1'])
  self.assertEqual(out['per_class']['vegetation']['support'],2)
  self.assertEqual(m.multi_label([set()],[set()])['exact_match_accuracy'],1)
  self.assertEqual(m.multi_label([set()],[None])['exact_match_accuracy'],0)
  self.assertIsNone(m.multi_label([set()],[None])['micro']['f1'])
 def test_invalid_and_runtime_failures_stay_in_all_attempts(self):
  ex=example();good=m.score_modes(json.dumps(answer()),ex);bad=m.score_modes(None,ex,{'runtime_error':'failed'})
  a=m.aggregate([good,bad],expected_count=3)
  self.assertEqual(a['attempts'],2);self.assertEqual(a['pending'],1);self.assertEqual(a['runtime_error_rate'],.5)
  self.assertEqual(a['strict']['schema_valid_rate'],.5)
  self.assertEqual(a['strict']['classification']['all_attempts']['suitability']['accuracy'],.5)
  self.assertEqual(a['strict']['classification']['valid_only']['suitability']['accuracy'],1)
  self.assertEqual(a['strict']['classification']['valid_only']['samples'],1)
  self.assertIsNone(a['human']['visual_evidence_correctness']['mean'])
 def test_historical_metric_keeps_empty_set_convention(self):
  ex=example();a=answer();a['transitions'][0].update(change_present='no',change_types=[])
  ex['messages'][-1]['content'][0]['text']=json.dumps(a)
  r=m.aggregate([m.score_modes(json.dumps(a),ex)],1)
  self.assertEqual(r['strict']['historical_valid_per_example_multilabel_f1'],1)
  self.assertIsNone(r['strict']['classification']['all_attempts']['change_types']['micro']['f1'])


class CacheTests(unittest.TestCase):
 def test_resume_rejects_implicit_mps_fallback_before_loading(self):
  import os
  from unittest.mock import patch
  from scripts import benchmark as b
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));manifest['inference']['device']='mps'
   b.atomic_json(run/'manifest.json',manifest,replace=True)
   with patch.dict(os.environ,{'PYTORCH_ENABLE_MPS_FALLBACK':'1'}):
    with self.assertRaisesRegex(ValueError,'implicit MPS fallback'):b.worker(run,'one',Path(folder),1)
   self.assertFalse((run/'models').exists())
 def test_cli_signals_recorded_runtime_failure(self):
  from unittest.mock import patch
  from scripts import benchmark as b
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder))
   with patch.object(b,'execute',return_value={'worker_failures':[], 'runtime_errors':{'one':1}}):
    with self.assertRaises(SystemExit) as caught:b.main(['resume','--run',str(run)])
    self.assertEqual(caught.exception.code,1)
 def test_portable_identity_and_stale_cache_rejection(self):
  from scripts import benchmark as b,benchmark_registry as r
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));row=manifest['examples'][0]
   record=b.make_record(manifest,'one',row,json.dumps(answer()),{}, {'kind':'fixture'})
   b.atomic_json(b.prediction_path(run,'one',row['id']),record)
   self.assertEqual(len(b.prediction_rows(run,manifest,'one')),1)
   with self.assertRaises(FileExistsError):b.atomic_json(b.prediction_path(run,'one',row['id']),record)
   other=copy.deepcopy(manifest);other['registry']['data_root']='/different/machine'
   self.assertEqual(b.prediction_rows(run,other,'one'),[record])
   for key,value in [('dtype','bfloat16'),('max_new_tokens',999),('seed',99)]:
    changed=copy.deepcopy(manifest);changed['inference'][key]=value
    with self.assertRaisesRegex(ValueError,'Stale'):b.prediction_rows(run,changed,'one')
   changed=copy.deepcopy(manifest);changed['examples'][0]['input_identity']['number']=9
   with self.assertRaises(ValueError):b.prediction_rows(run,changed,'one')
   for field,value in [('base',{'revision':'b'*40}),('adapter',{'files':{'weights':'changed'}})]:
    changed=copy.deepcopy(manifest);changed['models']['one']['provenance'][field]=value
    with self.assertRaisesRegex(ValueError,'Stale'):b.prediction_rows(run,changed,'one')
   changed=copy.deepcopy(manifest);changed['dataset']['sha256']='different'
   with self.assertRaisesRegex(ValueError,'Stale'):b.prediction_rows(run,changed,'one')
 def test_sequential_fresh_process_resume_does_not_repeat(self):
  from scripts import benchmark as b
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder))
   def launch(key,limit):
    code='from tests.benchmark_fixture import install;install();from scripts.benchmark import worker;import sys;worker(sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]))'
    result=subprocess.run([sys.executable,'-c',code,str(run),key,folder,str(limit)],capture_output=True,text=True)
    self.assertEqual(result.returncode,0,result.stderr)
   launch('one',1);first=b.prediction_rows(run,manifest,'one')[0];launch('one',1);launch('two',2)
   self.assertEqual(len(b.prediction_rows(run,manifest,'one')),2)
   self.assertEqual(b.prediction_rows(run,manifest,'one')[0],first)
   identities=[json.loads(p.read_text()) for p in run.glob('models/*/sessions/*/identity.json')]
   self.assertEqual(len({r['process_id'] for r in identities}),3)
   self.assertEqual(len(b.prediction_rows(run,manifest,'two')),2)
   before=len(identities);launch('one',1)
   self.assertEqual(len(list(run.glob('models/*/sessions/*/identity.json'))),before)
 def test_partial_json_cannot_be_used_as_cache(self):
  from scripts import benchmark as b
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));path=b.prediction_path(run,'one',manifest['examples'][0]['id']);path.parent.mkdir(parents=True);path.write_text('{')
   with self.assertRaises(json.JSONDecodeError):b.prediction_rows(run,manifest,'one')

class ReportTests(unittest.TestCase):
 def test_missing_accelerator_memory_is_na(self):
  from scripts import benchmark as b,benchmark_report as report
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));session=run/'models/one/sessions/cpu'
   b.atomic_json(session/'identity.json',{'model_loading_seconds':.1})
   b.atomic_json(session/'inference_memory.json',{'sampled_maxima':{'rss_bytes':10},'sampled_minima':{'system_available_bytes':100}})
   metrics=report.session_metrics(run,'one')
   self.assertIsNone(metrics['live_peak_bytes']);self.assertIsNone(metrics['driver_peak_bytes'])
   self.assertEqual(metrics['minimum_available_ram_bytes'],100)
 def test_report_recomputes_raw_metrics_and_is_offline_reproducible(self):
  import csv,re
  from scripts import benchmark as b,benchmark_report as report
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));row=manifest['examples'][0]
   raw='```json\n'+json.dumps(answer())+'\n```'
   record=b.make_record(manifest,'one',row,raw,{'input_tokens':10,'generated_tokens':20,'inference_seconds':2},{'kind':'fixture'})
   b.atomic_json(b.prediction_path(run,'one',row['id']),record)
   path=report.generate_report(run,Path(folder));content=path.read_text()
   data=json.loads((path.parent/'metrics.json').read_text())
   embedded=json.loads(re.search(r'<script id="benchmark-metrics" type="application/json">(.*?)</script>',content,re.S).group(1))
   self.assertEqual(data,embedded)
   failures=json.loads((path.parent/'failure_analysis.json').read_text());self.assertEqual(failures['models']['one']['counts']['format_only'],1)
   a=data['models']['one'];self.assertEqual(a['strict']['schema_valid_rate'],0);self.assertEqual(a['normalized']['schema_valid_rate'],1)
   self.assertEqual(a['pending'],1);self.assertIsNone(data['models']['two']['strict']['schema_valid_rate'])
   rows=list(csv.DictReader((path.parent/'comparison.csv').read_text().splitlines()))
   self.assertEqual(float(rows[1]['change_types_micro_f1']),a['normalized']['classification']['all_attempts']['change_types']['micro']['f1'])
   self.assertEqual(rows[2]['schema_valid_rate'],'N/A')
   self.assertNotRegex(content,r'<(?:script|img|link)[^>]+(?:src|href)="https?://')
   before=path.read_bytes();self.assertEqual(report.generate_report(run,Path(folder)),path);self.assertEqual(before,path.read_bytes())
   for name in ('structural','classification','confusion_one','confusion_two','change_types','latency','tradeoff'):
    self.assertGreater((path.parent/(name+'.png')).stat().st_size,1000);self.assertTrue((path.parent/(name+'.svg')).exists())
 def test_review_is_append_only_separate_and_null_is_not_zero(self):
  from scripts import benchmark as b,benchmark_ui as ui,benchmark_metrics as m
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   run,manifest=make(Path(folder));ex=manifest['examples'][0]
   record=b.make_record(manifest,'one',ex,json.dumps(answer()),{}, {'kind':'fixture'})
   path=b.prediction_path(run,'one',ex['id']);b.atomic_json(path,record)
   before={p:p.read_bytes() for p in run.rglob('*') if p.is_file()}
   scores=dict.fromkeys(ui.HUMAN_FIELDS);scores['visual_evidence_correctness']=0
   ui.save_review(run,'one',ex['id'],scores,'Synthetic review only')
   review=ui.load_reviews(run,manifest)[('one',ex['id'])]
   out=m.aggregate([record],2,[review]);self.assertEqual(out['human']['visual_evidence_correctness']['mean'],0)
   self.assertIsNone(out['human']['temporal_appropriateness']['mean'])
   scores['visual_evidence_correctness']=2;ui.save_review(run,'one',ex['id'],scores,'Second fixture review')
   self.assertEqual(len(list((run/'human_reviews').glob('*.json'))),2)
   self.assertEqual(ui.load_reviews(run,manifest)[('one',ex['id'])]['scores']['visual_evidence_correctness'],2)
   for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
   with self.assertRaises(ValueError):ui.save_review(run,'../../training',ex['id'],scores,'invalid')



class UITests(unittest.TestCase):
 def test_saved_comparison_alignment_and_missing_predictions(self):
  from scripts import benchmark as b,benchmark_ui as ui
  from tests.benchmark_fixture import make
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);old,manifest=make(root);run=root/'evaluation'/'benchmarks'/'fixture';run.parent.mkdir(parents=True);old.rename(run)
   ex=manifest['examples'][0]
   pred=b.make_record(manifest,'one',ex,'{malformed',{}, {'kind':'fixture'});b.atomic_json(b.prediction_path(run,'one',ex['id']),pred)
   images,left,right=ui.compare(root,'fixture',ex['id'],'one','two')
   self.assertIn('Strict: invalid',left);self.assertIn('{malformed',left);self.assertIn('Prediction unavailable',right)
   _,left,right=ui.compare(root,'fixture',ex['id'],'two','one',True)
   self.assertIn('Prediction unavailable',left);self.assertIn('Model B',right)
   _,left,right=ui.compare(root,'fixture',manifest['examples'][1]['id'],'one','two')
   self.assertIn('Prediction unavailable',left)
   with self.assertRaises(ValueError):ui.selected_run(root,'../../training')
 def test_app_build_has_no_model_stack(self):
  code="import sys;from scripts.app import build_app;build_app(sys.argv[1]);assert 'torch' not in sys.modules;assert 'transformers' not in sys.modules;assert 'scripts.vlm_adapter' not in sys.modules"
  with tempfile.TemporaryDirectory() as folder:
   result=subprocess.run([sys.executable,'-c',code,folder],capture_output=True,text=True)
   self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()
