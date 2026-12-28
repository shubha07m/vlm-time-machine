"""CPU-only consumers of evaluation artifacts; no inference/model imports."""
import html
import json
import os
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4
from PIL import Image

HUMAN_FIELDS=('visual_evidence_correctness','change_description_correctness','temporal_appropriateness','unsupported_claims','appropriate_uncertainty')

def read(path):return json.loads(Path(path).read_text())
def esc(value):return html.escape(str(value),quote=True)

def presentation(row):
 from scripts.app import profile_summary
 ex=row['example'];p=ex.get('provenance',{});observations={x['id']:x for x in p.get('observations',[])}
 images=[dict(im,capture=observations.get(im['image_id'],{}).get('capture',{})) for im in ex['images']]
 profile=p.get('temporal_profiles',{}).get('selected_window')
 return dict(id=row['id'],location=p.get('location',{}).get('name',ex.get('physical_location_id','Unknown place')),
             images=images,dates=[im['capture'].get('value','Unknown date') for im in images],
             days=(profile or {}).get('duration_days'),duration_label=profile_summary(profile).split(' · ',1)[-1])

def image_data(root,image):
 from scripts.app import image_uri
 from scripts.collect_data import within,digest
 path=within(Path(root).resolve(),(Path(root)/image['path']).resolve())
 if digest(path.read_bytes())!=image['sha256']:raise ValueError('Image checksum mismatch')
 with Image.open(path) as im:return image_uri(im)

def load_reviews(run,manifest):
 latest={}
 for path in sorted((Path(run)/'human_reviews').glob('*.json')):
  row=read(path);key=(row['model_key'],row['example_id'])
  if row['model_key'] not in manifest['models']:raise ValueError('Review model not in benchmark')
  if set(row['scores'])!=set(HUMAN_FIELDS):raise ValueError('Unexpected semantic rubric')
  if any(v is not None and (type(v) is not int or v not in (0,1,2)) for v in row['scores'].values()):raise ValueError('Invalid human score')
  if key not in latest or row['created_at']>latest[key]['created_at']:latest[key]=row
 return latest

def save_review(run,model,example_id,scores,rationale,reviewer='local reviewer'):
 run=Path(run).resolve();manifest=read(run/'manifest.json')
 if model not in manifest['models'] or example_id not in {r['id'] for r in manifest['examples']}:raise ValueError('Unknown benchmark selection')
 prediction=read(run/'models'/model/'predictions'/(example_id+'.json'))
 if set(scores)!=set(HUMAN_FIELDS) or any(v is not None and (type(v) is not int or v not in (0,1,2)) for v in scores.values()):raise ValueError('Scores must be null, 0, 1 or 2')
 if not isinstance(rationale,str) or len(rationale)>2000:raise ValueError('Rationale must be at most 2,000 characters')
 record=dict(schema_version=1,model_key=model,example_id=example_id,request_id=prediction['request_id'],scores=scores,
             rationale=rationale,reviewer=reviewer,created_at=datetime.now(timezone.utc).isoformat(),rubric='0 incorrect; 1 partially correct; 2 correct. Unsupported-claims score 2 means no unsupported claims.')
 directory=run/'human_reviews'
 if not directory.resolve().is_relative_to(run):raise ValueError('Review directory escapes benchmark')
 directory.mkdir(exist_ok=True)
 path=directory/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')+'-'+uuid4().hex+'.json')
 with path.open('x') as f:json.dump(record,f,indent=2,ensure_ascii=False);f.write('\n');f.flush();os.fsync(f.fileno())
 return record

def panel(pred,label,review=None,demo=False,notes=()):
 if pred is None:return f'<section class="prediction"><h3>{esc(label)}</h3><p class="missing">Prediction unavailable — no saved attempt.</p></section>'
 statuses=' · '.join(f'{mode.title()}: '+('valid' if pred[mode]['schema_valid'] else 'invalid') for mode in ('strict','normalized'))
 if demo:
  completion=('Inference failed' if pred.get('runtime_error') else 'Generation reached token limit' if pred.get('reached_token_limit')
              else 'Inference completed' if pred.get('raw_prediction') else 'No generated response')
  statuses=completion+' · '+statuses
 p=pred['normalized'].get('parsed_output');transition=p.get('transitions',[{}])[0] if isinstance(p,dict) and isinstance(p.get('transitions'),list) and p['transitions'] else {}
 if not isinstance(transition,dict):transition={}
 body=f'<section class="prediction"><h3>{esc(label)}</h3><p class="status">{esc(statuses)}</p>'
 latency=pred.get('inference_seconds');latency=f'{latency:.2f}' if isinstance(latency,(int,float)) else 'N/A'
 body+=f'<p class="small">Latency: {esc(latency)} s · Input/generated tokens: {esc(pred.get("input_tokens","N/A"))}/{esc(pred.get("generated_tokens","N/A"))}</p>'
 if pred.get('runtime_error'):body+='<p class="error">'+esc(pred['runtime_error'])+'</p>'
 if pred['normalized']['errors']:body+='<p class="error">'+esc('; '.join(pred['normalized']['errors']))+'</p>'
 if demo:
  for note in notes:body+='<p class="small"><strong>Demo review note:</strong> '+esc(note)+'</p>'
 for name in ('caption','change_present','change_types','evidence','persistent_elements','temporal_interpretation','uncertainty','suitability','limitation_tags'):
  value=transition.get(name)
  body+=f'<h4>{esc(name.replace("_"," ").title())}</h4><div>{esc(json.dumps(value,ensure_ascii=False) if isinstance(value,(dict,list)) else value if value is not None else "N/A")}</div>'
 body+='<details><summary>Raw model response</summary><pre>'+esc(pred.get('raw_prediction'))+'</pre></details>'
 body+='<details><summary>Normalized representation</summary><pre>'+esc(pred.get('normalized_prediction'))+'</pre></details>'
 if review:body+='<h4>Human review</h4><pre>'+esc(json.dumps(review['scores'],indent=2))+'</pre><p>'+esc(review['rationale'])+'</p>'
 else:body+='<p class="small">AI-generated. Human semantic review: unscored.</p>'
 return body+'</section>'


def catalog(root):
 """Only standardized benchmark directories; never training/reviewer directories."""
 base=Path(root).resolve()/'evaluation'/'benchmarks';result=[]
 for path in sorted(base.glob('*/manifest.json'),reverse=True):
  if not path.resolve().is_relative_to(base):continue
  manifest=read(path)
  if manifest.get('schema_version')==1:
   result.append((manifest['dataset']['label']+' · '+manifest['benchmark_id'],path.parent.name))
 return result


def selected_run(root,key):
 base=Path(root).resolve()/'evaluation'/'benchmarks'
 if key not in {key for _,key in catalog(root)}:raise ValueError('Unknown saved benchmark')
 path=(base/key).resolve()
 if not path.is_relative_to(base):raise ValueError('Benchmark path escapes evaluation directory')
 return path


def selections(root,key,blind=False):
 if not key:return [],[]
 manifest=read(selected_run(root,key)/'manifest.json')
 pairs=[(f"{i+1}. {presentation(ex)['location']} · {' → '.join(presentation(ex)['dates'])}",ex['id']) for i,ex in enumerate(manifest['examples'])]
 models=[(manifest['blind_labels'][k] if blind else m['entry']['label'],k) for k,m in manifest['models'].items()]
 return pairs,models


def compare(root,key,example_id,left,right,blind=False,reference=False):
 if not key:return ('<p>No saved benchmarks. Run scripts/benchmark.py first.</p>','','')
 run=selected_run(root,key);manifest=read(run/'manifest.json');examples={ex['id']:ex for ex in manifest['examples']}
 if example_id not in examples or left not in manifest['models'] or right not in manifest['models']:raise ValueError('Unknown benchmark selection')
 ex=examples[example_id];meta=presentation(ex)
 pair='<section class="benchmark-pair"><h3>'+esc(meta['location'])+'</h3><p>'+esc(' → '.join(meta['dates']))+' · '+esc(meta['duration_label'])+'</p><div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">'
 for i,im in enumerate(meta['images']):
  pair+='<figure style="margin:0"><img style="width:100%;height:300px;object-fit:contain" alt="'+('Earlier' if i==0 else 'Later')+' photograph" src="'+image_data(root,im)+'"><figcaption>'+esc(meta['dates'][i])+'</figcaption></figure>'
 pair+='</div><p class="small">Pair '+esc(example_id[:12])+'. Recorded dates; AI predictions require human review.</p>'
 if reference:
  messages=ex['example'].get('messages',[])
  if messages and messages[-1].get('role')=='assistant':
   pair+='<details open><summary>Human-approved reference</summary><pre>'+esc(messages[-1]['content'][0]['text'])+'</pre></details>'
  else:pair+='<p>No human reference annotation is distributed with this demonstration.</p>'
 pair+='</section>';reviews=load_reviews(run,manifest)
 def prediction(k):
  path=run/'models'/k/'predictions'/(example_id+'.json');pred=read(path) if path.exists() else None
  if pred and (pred.get('model_key')!=k or pred.get('example_id')!=example_id):raise ValueError('Prediction alignment error')
  return panel(pred,manifest['blind_labels'][k] if blind else manifest['models'][k]['entry']['label'],reviews.get((k,example_id)),
               demo=manifest.get('curated_demo') is True,notes=manifest.get('demo_review_notes',{}).get(example_id,{}).get(k,[]))
 return pair,prediction(left),prediction(right)


def report_frame(root,key):
 if not key:return '<p>No saved report.</p>'
 run=selected_run(root,key);pointer=run/'latest_report.json'
 if not pointer.exists():return '<p>Report unavailable. Run the report command without inference.</p>'
 report=(run/read(pointer)['path']).resolve()
 if not report.is_relative_to(run/'reports') or not report.exists():raise ValueError('Invalid report path')
 return '<p>Saved offline report; no inference. Human review updates appear after report regeneration.</p><iframe title="Aggregate benchmark report" sandbox="" style="width:100%;height:780px;border:1px solid #dce4e8" srcdoc="'+esc(report.read_text())+'"></iframe>'


def build_tab(root):
 """Attach artifact-only comparison to the existing Gradio app."""
 import gradio as gr
 choices=catalog(root);key=choices[0][1] if choices else None;pairs,models=selections(root,key)
 pair=pairs[0][1] if pairs else None;left=models[0][1] if models else None
 right=models[2][1] if len(models)>2 else models[-1][1] if models else None
 gr.Markdown('### Compare saved model predictions\nSelections read local benchmark artifacts. They never load a model or run inference. Human scores are separate from training approvals.')
 with gr.Row():
  benchmark=gr.Dropdown(choices,value=key,label='Benchmark dataset / run',elem_id='benchmark-select',scale=6)
  refresh=gr.Button('Refresh saved benchmarks',elem_id='benchmark-refresh',scale=1)
 pair_select=gr.Dropdown(pairs,value=pair,label='Image pair',elem_id='benchmark-pair-select')
 with gr.Row():
  model_left=gr.Dropdown(models,value=left,label='Left model / checkpoint',elem_id='benchmark-left-model')
  model_right=gr.Dropdown(models,value=right,label='Right model / checkpoint',elem_id='benchmark-right-model')
 with gr.Row():
  blind=gr.Checkbox(False,label='Blind model labels (presentation only)',elem_id='benchmark-blind')
  reference=gr.Checkbox(False,label='Show human reference annotation',elem_id='benchmark-reference')
 initial=compare(root,key,pair,left,right)
 images=gr.HTML(initial[0],elem_id='benchmark-images')
 with gr.Row():
  left_panel=gr.HTML(initial[1],elem_id='benchmark-left-panel')
  right_panel=gr.HTML(initial[2],elem_id='benchmark-right-panel')
 with gr.Accordion('Optional human semantic review',open=False):
  gr.Markdown('0 incorrect · 1 partially correct · 2 correct. Leave unreviewed fields blank. For unsupported claims, 2 means no unsupported claims. Blinding hides labels here, but is not secure anonymization of exported artifacts.')
  side=gr.Radio(['Left','Right'],value='Left',label='Prediction to review',elem_id='benchmark-review-side')
  score_fields=[gr.Dropdown([('Unreviewed','null'),('0 — incorrect','0'),('1 — partially correct','1'),('2 — correct','2')],value='null',label=name.replace('_',' ').title(),elem_id='benchmark-score-'+str(i)) for i,name in enumerate(HUMAN_FIELDS)]
  rationale=gr.Textbox(label='Short rationale',max_lines=4,elem_id='benchmark-rationale')
  save=gr.Button('Save semantic review',elem_id='benchmark-save-review');feedback=gr.Markdown(elem_id='benchmark-review-feedback')
 with gr.Accordion('Aggregate benchmark report',open=False):
  report=gr.HTML(report_frame(root,key),elem_id='benchmark-report')
 def display(k,p,a,b,h,r):return compare(root,k,p,a,b,h,r)
 inputs=[benchmark,pair_select,model_left,model_right,blind,reference];outputs=[images,left_panel,right_panel]
 event=dict(concurrency_id='benchmark-view',concurrency_limit=1,trigger_mode='always_last',preprocess=False)
 for control in (pair_select,model_left,model_right,reference):control.input(display,inputs,outputs,**event)
 def change_benchmark(k,h,r):
  ps,ms=selections(root,k,h);p=ps[0][1] if ps else None;a=ms[0][1] if ms else None;b=ms[-1][1] if ms else None
  return gr.Dropdown(choices=ps,value=p),gr.Dropdown(choices=ms,value=a),gr.Dropdown(choices=ms,value=b),*compare(root,k,p,a,b,h,r),report_frame(root,k)
 benchmark.input(change_benchmark,[benchmark,blind,reference],[pair_select,model_left,model_right,*outputs,report],**event)
 def change_blind(k,p,a,b,h,r):
  _,ms=selections(root,k,h)
  return gr.Dropdown(choices=ms,value=a),gr.Dropdown(choices=ms,value=b),*compare(root,k,p,a,b,h,r)
 blind.input(change_blind,inputs,[model_left,model_right,*outputs],**event)
 def reload(k,h,r):
  cs=catalog(root);k=k if k in {v for _,v in cs} else cs[0][1] if cs else None
  return gr.Dropdown(choices=cs,value=k),*change_benchmark(k,h,r)
 refresh.click(reload,[benchmark,blind,reference],[benchmark,pair_select,model_left,model_right,*outputs,report],**event)
 def save_scores(k,p,a,b,h,r,side,*values):
  key=a if side=='Left' else b;scores={name:None if value in (None,'null') else int(value) for name,value in zip(HUMAN_FIELDS,values[:-1])}
  save_review(selected_run(root,k),key,p,scores,values[-1] or '')
  return 'Saved separate semantic review. Training approvals are unchanged.',*compare(root,k,p,a,b,h,r)
 save.click(save_scores,[*inputs,side,*score_fields,rationale],[feedback,*outputs],concurrency_id='benchmark-view',concurrency_limit=1)
 # Clear the input form whenever the prediction being reviewed changes: avoid accidental score carry-over.
 def reset_review():return *['null']*len(HUMAN_FIELDS),'',''
 for control in (benchmark,pair_select,model_left,model_right,side):control.change(reset_review,[],[*score_fields,rationale,feedback],concurrency_id='benchmark-view',concurrency_limit=1)
