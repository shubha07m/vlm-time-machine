"""Offline benchmark reports and figures from immutable predictions; no model use."""
import csv
import json
from pathlib import Path
import statistics
import tempfile
import os
from scripts import benchmark_registry as registry,benchmark_metrics as metrics,benchmark_ui as view

CSS='''body{font:15px/1.55 system-ui,sans-serif;color:#193042;background:#f5f7f8;margin:0}main{max-width:1180px;margin:auto;padding:38px}h1{font-size:34px;margin-bottom:5px}h2{margin-top:38px;color:#086e66}h3{color:#193042}table{width:100%;border-collapse:collapse;background:white;font-size:13px}th,td{padding:9px 11px;border-bottom:1px solid #dce4e8;text-align:left;vertical-align:top}th{background:#193042;color:white}tr:nth-child(even){background:#edf3f5}.scroll{overflow:auto}.small,caption{color:#526573;font-size:13px}.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}.prediction,article{background:white;border:1px solid #dce4e8;border-radius:12px;padding:18px;margin:12px 0}.prediction h4{margin:14px 0 2px}.prediction pre,pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 ui-monospace,monospace;background:#f1f4f6;padding:12px}.status{font-weight:650}.error{color:#9a3732}.missing{color:#596d77}.hero{background:#e4f2ef;padding:20px;border-left:4px solid #008779}figure{margin:22px 0;background:white;border-radius:12px;padding:16px}svg text{font-family:system-ui,sans-serif}figure svg,figure img{width:100%;height:auto}.pair img{width:100%;max-height:360px;object-fit:contain}details{margin:12px 0}summary{cursor:pointer;font-weight:650}.pill{padding:3px 9px;background:#e4f2ef;border-radius:20px}a{color:#086e66}nav a{margin-right:15px}@media(max-width:760px){main{padding:14px}.two{grid-template-columns:1fr}h1{font-size:26px}}'''

def fmt(value,percent=False):
 if value is None:return 'N/A'
 if isinstance(value,int):return str(value)
 return f'{value*100:.1f}%' if percent else f'{value:.3f}'

def table(headers,rows):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+view.esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+view.esc(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'

def session_metrics(run,key):
 folder=Path(run)/'models'/key;sessions=[]
 reuse=registry.read(folder/'reuse.json') if (folder/'reuse.json').exists() else {}
 if reuse.get('reused'):sessions.append(dict(memory=reuse['memory'],memory_scope=reuse['memory_scope'],model_loading_seconds=None,source='historical'))
 for identity in sorted(folder.glob('sessions/*/identity.json')):
  row=registry.read(identity);memory=identity.with_name('inference_memory.json')
  row['memory']=registry.read(memory) if memory.exists() else None;sessions.append(row)
 samples=[s['memory'] for s in sessions if s.get('memory')]
 return dict(sessions=sessions,model_loading_seconds=[s['model_loading_seconds'] for s in sessions if s.get('model_loading_seconds') is not None],
  live_peak_bytes=max((s['sampled_maxima']['device_allocated_bytes'] for s in samples if 'device_allocated_bytes' in s['sampled_maxima']),default=None),
  driver_peak_bytes=max((s['sampled_maxima']['device_driver_bytes'] for s in samples if 'device_driver_bytes' in s['sampled_maxima']),default=None),
  minimum_available_ram_bytes=min((s['sampled_minima']['system_available_bytes'] for s in samples),default=None),
  scope='Maxima/minima across sequential workers, not summed. Historical baseline/reload workers include loss evaluation; new workers cover loading/generation. Peaks are sampled, not exact.')

def failure_analysis(manifest,all_rows):
 """Describe observed label/format failures without assigning semantic judgments."""
 result={'models':{},'checkpoint_pairs':[]}
 for key,rows in all_rows.items():
  counts=dict(runtime_error=0,format_only=0,malformed_json=0,schema_violation=0,false_positive_change=0,false_negative_change=0,indeterminate_mismatch=0,incorrect_change_types=0)
  cases=[]
  for row in rows:
   findings=[]
   if row.get('runtime_error'):findings.append('runtime_error')
   elif not row['strict']['schema_valid'] and row['normalized']['schema_valid']:findings.append('format_only')
   if not row['normalized']['schema_valid']:
    if not row.get('runtime_error'):findings.append('schema_violation' if row['normalized']['json_valid'] else 'malformed_json')
   else:
    a=row['reference']['transitions'][0];b=row['normalized']['parsed_output']['transitions'][0]
    if a['change_present']=='no' and b['change_present']=='yes':findings.append('false_positive_change')
    if a['change_present']=='yes' and b['change_present']=='no':findings.append('false_negative_change')
    if a['change_present']!=b['change_present'] and 'indeterminate' in (a['change_present'],b['change_present']):findings.append('indeterminate_mismatch')
    if set(a['change_types'])!=set(b['change_types']):findings.append('incorrect_change_types')
   for item in findings:counts[item]+=1
   cases.append(dict(example_id=row['example_id'],findings=findings,strict_errors=row['strict']['errors'],normalized_errors=row['normalized']['errors']))
  result['models'][key]=dict(counts=counts,cases=cases,attempts=len(rows))
 for first,a in manifest['models'].items():
  if a['entry']['checkpoint_role']!='validation_selected':continue
  for second,b in manifest['models'].items():
   if b['entry']['checkpoint_role']!='final_epoch' or a['entry']['training_precision']!=b['entry']['training_precision']:continue
   # Same training-run directory, rather than merely matching display names.
   if str(Path(a['entry']['adapter_path']).parents[1])!=str(Path(b['entry']['adapter_path']).parent):continue
   other={row['example_id']:row for row in all_rows[second]};pairs=[]
   for row in all_rows[first]:
    if row['example_id'] not in other:continue
    right=other[row['example_id']];va=row['normalized']['schema_valid'];vb=right['normalized']['schema_valid'];changed=None
    if va and vb:
     ta=row['normalized']['parsed_output']['transitions'][0];tb=right['normalized']['parsed_output']['transitions'][0]
     changed=[k for k in ('suitability','change_present','change_types') if (set(ta[k])!=set(tb[k]) if k=='change_types' else ta[k]!=tb[k])]
    pairs.append(dict(example_id=row['example_id'],selected_valid=va,final_valid=vb,changed_labels=changed))
   result['checkpoint_pairs'].append(dict(selected=first,final=second,pairs=pairs))
 return result

def generate_report(run,root):
 from scripts.benchmark import prediction_rows,atomic_json
 run=Path(run).resolve();manifest=registry.read(run/'manifest.json');all_rows={};aggregates={};review_map=view.load_reviews(run,manifest)
 for key in manifest['models']:
  cached=prediction_rows(run,manifest,key);examples={r['id']:r for r in manifest['examples']};scored=[]
  for row in cached:
   stats={k:row[k] for k in ('input_tokens','generated_tokens','inference_seconds','runtime_error','image_grid_thw','pixel_values_shape','reached_token_limit') if k in row}
   scored.append(dict(row,**metrics.score_modes(row['raw_prediction'],examples[row['example_id']]['example'],stats)))
  selected=[]
  for row in scored:
   review=review_map.get((key,row['example_id']))
   if review:
    if review['request_id']!=row['request_id']:raise ValueError('Stale semantic review')
    selected.append(review)
  all_rows[key]=scored;aggregates[key]=metrics.aggregate(scored,len(manifest['examples']),selected)
  aggregates[key]['resources']=session_metrics(run,key)
 payload=dict(schema_version=1,benchmark_id=manifest['benchmark_id'],dataset=manifest['dataset'],models=aggregates,
              metric_policy=metrics.POLICY,model_order=list(manifest['models']))
 signature=registry.digest(dict(predictions=all_rows,reviews=list(review_map.values()),metrics=payload,
             report_code=registry.file_hash(Path(__file__)),metric_code=registry.file_hash(Path(metrics.__file__)),view_code=registry.file_hash(Path(view.__file__))))
 destination=run/'reports'/signature[:16]
 if (destination/'report.html').exists():
  atomic_json(run/'latest_report.json',dict(path=str((destination/'report.html').relative_to(run)),signature=signature),replace=True)
  return destination/'report.html'
 final_destination=destination
 destination.parent.mkdir(parents=True,exist_ok=True)
 destination=Path(tempfile.mkdtemp(prefix='.building-',dir=destination.parent))
 atomic_json(destination/'metrics.json',payload);atomic_json(destination/'per_example.json',all_rows)
 failures=failure_analysis(manifest,all_rows);atomic_json(destination/'failure_analysis.json',failures)
 columns=['model','training_precision','inference_precision','attempts','pending','runtime_error_rate','mode','schema_valid_rate','json_valid_rate',
  'suitability_accuracy','suitability_macro_f1','change_presence_accuracy','change_yes_precision','change_yes_recall','change_yes_f1',
  'change_types_exact_accuracy','change_types_micro_f1','change_types_class_macro_f1','historical_valid_per_example_f1',
  'mean_latency_seconds','median_latency_seconds','generated_tokens_mean','generated_tokens_per_second']
 comparison=[]
 for key,model in manifest['models'].items():
  a=aggregates[key]
  for mode in ('strict','normalized'):
   v=a[mode];c=v['classification']['all_attempts'];yes=c['change_presence']['per_class']['yes'];eff=a['efficiency']
   comparison.append(dict(zip(columns,[key,model['entry']['training_precision'],manifest['inference']['dtype'],a['attempts'],a['pending'],a['runtime_error_rate'],mode,v['schema_valid_rate'],v['json_valid_rate'],c['suitability']['accuracy'],c['suitability']['macro_f1'],c['change_presence']['accuracy'],yes['precision'],yes['recall'],yes['f1'],c['change_types']['exact_match_accuracy'],c['change_types']['micro']['f1'],c['change_types']['class_macro_f1'],v['historical_valid_per_example_multilabel_f1'],eff['latency_mean'],eff['latency_median'],eff['generated_tokens_mean'],eff['generated_tokens_per_second']])))
 with (destination/'comparison.csv').open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader();writer.writerows([{k:'N/A' if v is None else v for k,v in r.items()} for r in comparison])
 class_rows=[]
 for key,a in aggregates.items():
  for mode in ('strict','normalized'):
   for scope,c in a[mode]['classification'].items():
    for task in ('suitability','change_presence','change_types'):
     for label,values in c[task]['per_class'].items():class_rows.append(dict(model=key,mode=mode,scope=scope,task=task,label=label,**values))
 with (destination/'per_class.csv').open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(class_rows[0]));writer.writeheader();writer.writerows([{k:'N/A' if v is None else v for k,v in r.items()} for r in class_rows])
 plots=make_plots(destination,manifest,aggregates)
 body=['<main><p class="small">VLM TIME MACHINE / REPRODUCIBLE EVALUATION</p><h1>Model comparison benchmark</h1>',
  '<nav><a href="#scope">Scope</a><a href="#quality">Quality</a><a href="#efficiency">Efficiency</a><a href="#examples">Examples</a><a href="#human">Human review</a></nav>',
  '<section class="hero" id="scope"><strong>'+view.esc(manifest['dataset']['label'])+'</strong><p>'+view.esc(manifest['dataset']['scope'])+'</p><p>'+view.esc(manifest.get('protocol',''))+'</p></section>',
  '<p>Saved-prediction report. Opening this file performs no model inference and needs no network connection.</p><h2>Models and provenance</h2>']
 body.append(table(['Model','Checkpoint role','Training dtype','Inference dtype','Revision','Attempts / pending'],[[m['entry']['label'],m['entry']['checkpoint_role'],m['entry']['training_precision'] or 'Pretrained',manifest['inference']['dtype'],m['entry']['revision'],f"{aggregates[k]['attempts']} / {aggregates[k]['pending']}"] for k,m in manifest['models'].items()]))
 body.append('<h2 id="quality">Strict versus normalized evaluation</h2><p>'+view.esc(metrics.POLICY)+'</p><p>Normalization removes only an unambiguous enclosing Markdown JSON fence and surrounding whitespace. It does not repair fields or content. Production acceptance remains strict.</p>')
 body.append(table(['Model / mode','JSON','Schema 3','Suitability acc.','Change acc.','Types exact','Types micro F1','Types class-macro F1'],[[manifest['models'][r['model']]['entry']['label']+' / '+r['mode']]+[fmt(r[k],True) for k in ('json_valid_rate','schema_valid_rate','suitability_accuracy','change_presence_accuracy','change_types_exact_accuracy','change_types_micro_f1','change_types_class_macro_f1')] for r in comparison]))
 def figure(name,caption):return '<figure>'+ (destination/(name+'.svg')).read_text()+'<figcaption class="small">'+view.esc(caption)+'</figcaption></figure>'
 body.append(table(['Model / mode','Image references valid','Evidence structure valid','Runtime errors'],[[manifest['models'][k]['entry']['label']+' / '+mode,fmt(a[mode]['image_references_valid_rate'],True),fmt(a[mode]['evidence_structure_valid_rate'],True),f"{a['runtime_errors']}/{a['attempts']}"] for k,a in aggregates.items() for mode in ('strict','normalized')]))
 body.append(figure('structural','All attempted responses. Missing metrics are N/A; pending examples are not attempts.'))
 body.append(figure('classification','All-attempt accuracy and class-macro F1. Invalid predictions remain abstentions with explicit false negatives.'))
 for key,model in manifest['models'].items():
  a=aggregates[key];converted=sum(not r['strict']['schema_valid'] and r['normalized']['schema_valid'] for r in all_rows[key])
  body.append('<p><strong>'+view.esc(model['entry']['label'])+f"</strong>: strict-valid {a['strict']['valid']}/{a['attempts']}; normalized-valid {a['normalized']['valid']}/{a['attempts']}; normalization makes {converted} previously invalid responses valid; {a['runtime_errors']} runtime failures; {a['pending']} pending.</p>")
  body.append('<details><summary>'+view.esc(model['entry']['label'])+' — per-class metrics, confusion matrices and valid-only results</summary>')
  for mode in ('strict','normalized'):
   for scope,c in a[mode]['classification'].items():
    body.append('<h3>'+view.esc(mode+' / '+scope)+f" · n={c['samples']}</h3>")
    for task in ('suitability','change_presence','change_types'):
     body.append('<h4>'+view.esc(task)+'</h4>'+table(['Class','Support','Predicted','Precision','Recall','F1'],[[label,v['support'],v['predicted_support'],fmt(v['precision']),fmt(v['recall']),fmt(v['f1'])] for label,v in c[task]['per_class'].items()]))
     if 'confusion_matrix' in c[task]:body.append(table(['Truth / predicted']+c[task]['prediction_labels'],[[label]+row for label,row in zip(c[task]['reference_labels'],c[task]['confusion_matrix'])]))
    body.append('<p>Historical conditional per-example multi-label F1: '+fmt(a[mode]['historical_valid_per_example_multilabel_f1'])+'</p>')
  body.append(figure('confusion_'+key,'Normalized, all-attempt confusion counts; invalid predictions have a separate column.'))
  body.append('</details>')
 body.append(figure('change_types','Normalized per-class F1 and reference support among attempted examples. N/A = no reference or predicted positives.'))
 body.append('<h2 id="efficiency">Inference efficiency and resources</h2><p>'+view.esc(next(iter(aggregates.values()))['efficiency']['timing_scope'])+'</p>')
 erows=[]
 for k,a in aggregates.items():
  e=a['efficiency'];res=a['resources'];loads=res['model_loading_seconds']
  erows.append([manifest['models'][k]['entry']['label'],e['measured_latency_attempts'],fmt(e['latency_mean']),fmt(e['latency_median']),fmt(e['input_tokens_mean']),fmt(e['generated_tokens_mean']),fmt(e['generated_tokens_per_second']),', '.join(fmt(x) for x in loads) or 'N/A',fmt(res['live_peak_bytes']/2**30 if res['live_peak_bytes'] is not None else None),fmt(res['driver_peak_bytes']/2**30 if res['driver_peak_bytes'] is not None else None),fmt(res['minimum_available_ram_bytes']/2**30 if res['minimum_available_ram_bytes'] is not None else None)])
 body.append(table(['Model','Timed n','Mean s','Median s','Input tokens','Output tokens','Output tok/s','Loads s','Live GiB','Driver / reserved GiB','Min RAM GiB'],erows))
 body.append('<p class="small">Memory values are sampled across sequential workers, not additive. Historical reused worker memory includes loss evaluation; newly generated worker memory covers loading and generation. Loading times are unavailable for reused historical predictions. Same timing scope/settings do not control thermal state, cache warm-up or background applications.</p>')
 body.append(figure('latency','Every measured attempt; dots are individual pairs, lines show model medians.'))
 body.append(figure('tradeoff','Normalized change-type exact-match accuracy versus mean end-to-end inference latency; no composite ranking.'))
 body.append('<h2 id="examples">Per-example predictions and failure analysis</h2>')
 body.append(table(['Model','Fence-only rescue','Malformed JSON','Other schema failure','False + change','False − change','Incorrect types'],[[manifest['models'][k]['entry']['label']]+[v['counts'][field] for field in ('format_only','malformed_json','schema_violation','false_positive_change','false_negative_change','incorrect_change_types')] for k,v in failures['models'].items()]))
 body.append('<p class="small">Failure counts are not mutually exclusive. Classification error counts above condition on normalized-valid responses; all-attempt metrics retain invalid abstentions. These are disagreements with reference labels, not human semantic judgments.</p>')
 for pair in failures['checkpoint_pairs']:
  changed=sum(bool(row['changed_labels']) for row in pair['pairs']);both=sum(row['selected_valid'] and row['final_valid'] for row in pair['pairs'])
  body.append('<p>'+view.esc(manifest['models'][pair['selected']]['entry']['label']+' versus '+manifest['models'][pair['final']]['entry']['label'])+f": {len(pair['pairs'])} shared attempts, {both} normalized-valid in both, {changed} of those differ in at least one classification field. Epoch 5 remains the primary endpoint.</p>")
 for ex in manifest['examples']:
  meta=view.presentation(ex);body.append('<article><h3>'+view.esc(meta['location']+' · '+' → '.join(meta['dates']))+'</h3><p>'+view.esc(str(meta['days'])+' calendar days · '+ex['id'])+'</p><div class="two pair">')
  for im in meta['images']:body.append('<img alt="'+view.esc(im['capture'].get('value','Photograph'))+'" src="'+view.image_data(root,im)+'">')
  body.append('</div><details><summary>Human-approved reference annotation</summary><pre>'+view.esc(ex['example']['messages'][-1]['content'][0]['text'])+'</pre></details>')
  for key in manifest['models']:
   pred=next((r for r in all_rows[key] if r['example_id']==ex['id']),None)
   body.append('<details><summary>'+view.esc(manifest['models'][key]['entry']['label'])+'</summary>')
   if pred and pred['normalized']['schema_valid']:
    truth=pred['reference']['transitions'][0];p=pred['normalized']['parsed_output']['transitions'][0]
    facts=[]
    if truth['change_present']=='no' and p['change_present']=='yes':facts.append('False positive change')
    if truth['change_present']=='yes' and p['change_present']=='no':facts.append('False negative change')
    if truth['change_present']!=p['change_present'] and 'indeterminate' in (truth['change_present'],p['change_present']):facts.append('Indeterminate/definite mismatch')
    if set(truth['change_types'])!=set(p['change_types']):facts.append('Incorrect change categories: predicted '+str(p['change_types'])+'; reference '+str(truth['change_types']))
    body.append('<p>'+view.esc('; '.join(facts) or 'Automated labels agree; semantic correctness is unreviewed.')+'</p>')
   body.append(view.panel(pred,manifest['models'][key]['entry']['label'],review_map.get((key,ex['id'])))+'</details>')
  body.append('</article>')
 body.append('<h2 id="human">Human semantic review</h2><p>0 incorrect · 1 partially correct · 2 correct. Unreviewed is null, never zero. For unsupported claims, 2 means no unsupported claims. Latest review per model/example is active; prior review records remain preserved.</p>')
 body.append(table(['Model','Dimension','Reviewed n','Mean / 2'],[[manifest['models'][key]['entry']['label'],field,v['reviewed'],fmt(v['mean'])] for key,a in aggregates.items() for field,v in a['human'].items()]))
 body.append('<h2>Limitations and reproduction</h2><p>Small, partly inspected local benchmark; one seed and no repeated timing trials. Training labels are human-approved, not infallible. Validation-selected adapters are retrospective candidates; epoch 5 remains the original primary endpoint. Teacher predictions are not ground truth. Automated structural/classification metrics do not establish visual grounding or temporal reasoning; human semantics remain separate.</p>')
 body.append('<pre>'+view.esc('python scripts/benchmark.py report --run '+str(run.relative_to(registry.ROOT) if run.is_relative_to(registry.ROOT) else run))+'</pre><p class="small">Dataset SHA-256: '+view.esc(manifest['dataset']['sha256'])+'</p>')
 body.append('<details><summary>Resolved provenance and reproducibility</summary><pre>'+view.esc(json.dumps(manifest,indent=2,ensure_ascii=False))+'</pre></details>')
 body.append('<script id="benchmark-metrics" type="application/json">'+json.dumps(payload,ensure_ascii=True).replace('<','\\u003c')+'</script></main>')
 document='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>VLM Time Machine — model benchmark</title><style>'+CSS+'</style>'+''.join(body)+'</html>'
 (destination/'report.html').write_text(document)
 os.rename(destination,final_destination)
 destination=final_destination
 atomic_json(run/'latest_report.json',dict(path=str((destination/'report.html').relative_to(run)),signature=signature),replace=True)
 return destination/'report.html'


def make_plots(destination,manifest,aggregates):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 import numpy as np
 plt.rcParams.update({'font.family':'sans-serif','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','axes.grid':False})
 keys=list(manifest['models']);labels=[manifest['models'][k]['entry']['label'].replace(' — ','\n')+f"\nn={aggregates[k]['attempts']}" for k in keys];colors=[manifest['models'][k]['entry']['color'] for k in keys]
 def save(fig,name):
  fig.tight_layout();fig.savefig(destination/(name+'.png'),dpi=160);fig.savefig(destination/(name+'.svg'));plt.close(fig)
 def grouped(ax,values,title):
  x=np.arange(len(keys));w=.36
  for j,mode in enumerate(('strict','normalized')):
   for i,k in enumerate(keys):
    value=values(k,mode);xx=i+(j-.5)*w
    if value is None:ax.text(xx,1,'N/A',ha='center',rotation=90,fontsize=7,color='#637482')
    else:ax.bar(xx,value*100,w,color=colors[i],alpha=.45 if j==0 else 1,hatch='//' if j==0 else None)
  ax.set(xticks=x,xticklabels=labels,ylim=(0,115),ylabel='Percent',title=title);ax.set_xlim(-.6,len(keys)-.4);ax.tick_params(axis='x',labelsize=8);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
  from matplotlib.patches import Patch
  ax.legend(handles=[Patch(facecolor='#64748b',alpha=.45,hatch='//',label='Strict'),Patch(facecolor='#64748b',label='Normalized')],fontsize=7,loc='upper right')
 fig,axes=plt.subplots(1,2,figsize=(12,4))
 grouped(axes[0],lambda k,m:aggregates[k][m]['json_valid_rate'],'JSON syntax validity');grouped(axes[1],lambda k,m:aggregates[k][m]['schema_valid_rate'],'Schema 3 validity');save(fig,'structural')
 fig,axes=plt.subplots(1,3,figsize=(13,4))
 for ax,task,field,title in zip(axes,('suitability','change_presence','change_types'),('accuracy','accuracy','class_macro_f1'),('Suitability accuracy','Change-presence accuracy','Change-type class-macro F1')):
  grouped(ax,lambda k,m,t=task,f=field:aggregates[k][m]['classification']['all_attempts'][t][f],title)
 save(fig,'classification')
 for k in keys:
  fig,axes=plt.subplots(1,2,figsize=(9,3.8))
  for ax,task in zip(axes,('suitability','change_presence')):
   c=aggregates[k]['normalized']['classification']['all_attempts'][task]
   if not c['samples']:ax.text(.5,.5,'N/A — no attempts',ha='center');ax.axis('off');continue
   z=np.array(c['confusion_matrix']);ax.imshow(z,cmap='Blues',vmin=0,vmax=max(1,z.max()))
   for i in range(z.shape[0]):
    for j in range(z.shape[1]):ax.text(j,i,str(z[i,j]),ha='center',va='center',color='white' if z[i,j]>z.max()/2 else '#193042')
   ax.set(xticks=range(4),xticklabels=c['prediction_labels'],yticks=range(3),yticklabels=c['reference_labels'],xlabel='Predicted',ylabel='Reference',title=task.replace('_',' ')+f" · n={c['samples']}")
   ax.tick_params(axis='x',labelsize=8)
   plt.setp(ax.get_xticklabels(),rotation=25,ha='right',rotation_mode='anchor')
  fig.suptitle(manifest['models'][k]['entry']['label']+' · normalized');save(fig,'confusion_'+k)
 fig,ax=plt.subplots(figsize=(9,max(3.5,len(keys)*.8)))
 z=np.array([[aggregates[k]['normalized']['classification']['all_attempts']['change_types']['per_class'][label]['f1'] for label in metrics.harness.CHANGE_TYPES] for k in keys],dtype=float)
 im=ax.imshow(np.ma.masked_invalid(z),cmap='YlGnBu',vmin=0,vmax=1,aspect='auto');fig.colorbar(im,ax=ax,label='F1')
 for i,k in enumerate(keys):
  for j,label in enumerate(metrics.harness.CHANGE_TYPES):
   v=aggregates[k]['normalized']['classification']['all_attempts']['change_types']['per_class'][label];ax.text(j,i,('N/A' if v['f1'] is None else f"{v['f1']:.2f}")+f" · n={v['support']}",ha='center',va='center',fontsize=8,color='white' if v['f1'] is not None and v['f1']>.6 else '#193042')
 ax.set(xticks=range(5),xticklabels=metrics.harness.CHANGE_TYPES,yticks=range(len(keys)),yticklabels=labels,title='Change types · normalized per-class F1');save(fig,'change_types')
 fig,ax=plt.subplots(figsize=(10,4))
 for i,k in enumerate(keys):
  values=aggregates[k]['efficiency']['latency_seconds']
  if values:
   ax.scatter([i+(j-(len(values)-1)/2)*.025 for j in range(len(values))],values,color=colors[i],s=24);ax.hlines(statistics.median(values),i-.3,i+.3,color=colors[i],lw=2)
  else:ax.text(i,.04,'N/A',ha='center',transform=ax.get_xaxis_transform())
 ax.set_xlim(-.6,len(keys)-.4);ax.set_ylim(bottom=0)
 ax.set(xticks=range(len(keys)),xticklabels=labels,ylabel='End-to-end inference seconds',title='Per-example latency · all measured attempts');ax.grid(axis='y',alpha=.2);save(fig,'latency')
 fig,ax=plt.subplots(figsize=(10,4.5))
 for i,k in enumerate(keys):
  x=aggregates[k]['efficiency']['latency_mean'];y=aggregates[k]['normalized']['classification']['all_attempts']['change_types']['exact_match_accuracy']
  if x is not None and y is not None:
   ax.scatter(x,y*100,color=colors[i],s=65,label=f"{i+1}. {manifest['models'][k]['entry']['label']} (n={aggregates[k]['attempts']})");ax.annotate(str(i+1),(x,y*100),xytext=(4,5),textcoords='offset points',fontsize=8)
 ax.set(xlabel='Mean inference latency (seconds)',ylabel='Normalized change-type exact match (%)',ylim=(-5,105),title='Classification versus latency · no composite score');ax.grid(alpha=.2)
 handles,_=ax.get_legend_handles_labels()
 if handles:ax.legend(fontsize=8,bbox_to_anchor=(1.02,1),loc='upper left')
 else:ax.text(.5,.5,'N/A — no timed attempts',transform=ax.transAxes,ha='center')
 save(fig,'tradeoff')
 return ['structural','classification','change_types','latency','tradeoff']
