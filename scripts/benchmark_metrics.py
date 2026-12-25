"""Schema 3 evaluation views; reuse the production parser and historical scorer."""
import re
import statistics
from scripts import evaluate
from scripts import vlm_harness as harness
from scripts.sft_dataset import target_text

VERSION='benchmark-metrics-v1'
SUITABILITY=('good','limited','unsuitable')
PRESENCE=('yes','no','indeterminate')
HUMAN_FIELDS=('visual_evidence_correctness','change_description_correctness','temporal_appropriateness',
              'unsupported_claims','appropriate_uncertainty')
POLICY=('All-attempt classification includes schema-invalid/runtime-failed responses as abstentions: '
        'an <invalid> confusion column, false-negative reference labels, never a correct empty set. '
        'Valid-only metrics explicitly condition on schema validity. Undefined precision/recall/F1 is null. '
        'Class-macro F1 averages classes with nonzero reference or predicted support; all taxonomy classes remain listed. '
        'Micro aggregates TP/FP/FN. Historical per-example F1 conditions on valid outputs and scores empty/empty as 1. '
        'Pending predictions are reported separately and are not attempted observations.')


def ratio(a,b):return a/b if b else None

def mean(values):
 values=[x for x in values if x is not None]
 return statistics.mean(values) if values else None

def normalize(raw):
 if not isinstance(raw,str):return raw
 text=raw.strip()
 match=re.fullmatch(r'```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```',text,re.IGNORECASE)
 if match and not re.search(r'^\s*```',match.group(1),re.MULTILINE):return match.group(1).strip()
 return text


def score_modes(raw,example,stats=None):
 stats=stats or {};normal=normalize(raw)
 reference=harness.decode_json(target_text(example))
 result=dict(raw_prediction=raw,normalized_prediction=normal,normalization_changed=raw!=normal,
             reference=reference,**stats)
 for mode,text in (('strict',raw),('normalized',normal)):
  scored=evaluate.score_prediction(text,example,stats)
  scored['parsed_output']=harness.parse_response(text,example['alias_map'])['parsed_output']
  result[mode]=scored
 return result


def counts(tp,fp,fn,support):
 return dict(tp=tp,fp=fp,fn=fn,support=support,predicted_support=tp+fp,
             precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),f1=ratio(2*tp,2*tp+fp+fn))


def single_label(reference,predicted,labels):
 labels=list(labels);matrix=[[0]*(len(labels)+1) for _ in labels]
 for a,b in zip(reference,predicted):matrix[labels.index(a)][labels.index(b) if b in labels else -1]+=1
 per={}
 for i,label in enumerate(labels):
  tp=matrix[i][i];support=sum(matrix[i]);fp=sum(row[i] for row in matrix)-tp
  per[label]=counts(tp,fp,support-tp,support)
 return dict(samples=len(reference),accuracy=ratio(sum(a==b for a,b in zip(reference,predicted)),len(reference)),
             macro_f1=mean([v['f1'] for v in per.values()]),macro_classes=sum(v['f1'] is not None for v in per.values()),
             per_class=per,reference_labels=labels,prediction_labels=labels+['<invalid>'],confusion_matrix=matrix)


def multi_label(reference,predicted):
 per={}
 for label in harness.CHANGE_TYPES:
  tp=sum(label in a and b is not None and label in b for a,b in zip(reference,predicted))
  fp=sum(label not in a and b is not None and label in b for a,b in zip(reference,predicted))
  fn=sum(label in a and (b is None or label not in b) for a,b in zip(reference,predicted))
  per[label]=counts(tp,fp,fn,tp+fn)
 totals={k:sum(v[k] for v in per.values()) for k in ('tp','fp','fn','support')}
 return dict(samples=len(reference),exact_match_accuracy=ratio(sum(b is not None and a==b for a,b in zip(reference,predicted)),len(reference)),
             micro=counts(**totals),class_macro_f1=mean([v['f1'] for v in per.values()]),
             macro_classes=sum(v['f1'] is not None for v in per.values()),per_class=per,
             invalid_predictions=sum(b is None for b in predicted))


def classification(rows,mode,valid_only=False):
 refs=[];preds=[]
 for row in rows:
  score=row[mode]
  if valid_only and not score['schema_valid']:continue
  for i,t in enumerate(row['reference']['transitions']):
   refs.append(t);preds.append(score['parsed_output']['transitions'][i] if score['schema_valid'] else None)
 def labels(key):return [r[key] for r in refs],[p[key] if p is not None else None for p in preds]
 suit=single_label(*labels('suitability'),SUITABILITY);presence=single_label(*labels('change_present'),PRESENCE)
 presence['yes_precision_recall_f1']=presence['per_class']['yes']
 return dict(samples=len(refs),suitability=suit,change_presence=presence,
  change_types=multi_label([set(r['change_types']) for r in refs],[set(p['change_types']) if p is not None else None for p in preds]))


def aggregate(rows,expected_count=None,reviews=()):
 n=len(rows);result=dict(metric_version=VERSION,policy=POLICY,expected_examples=expected_count if expected_count is not None else n,
                        attempts=n,pending=(expected_count if expected_count is not None else n)-n,
                        runtime_errors=sum(bool(r.get('runtime_error')) for r in rows),runtime_error_rate=ratio(sum(bool(r.get('runtime_error')) for r in rows),n))
 for mode in ('strict','normalized'):
  valid=[r for r in rows if r[mode]['schema_valid']]
  result[mode]=dict(valid=len(valid),invalid=n-len(valid),
   **{key+'_rate':ratio(sum(r[mode][key] for r in rows),n) for key in ('json_valid','schema_valid','image_references_valid','evidence_structure_valid')},
   classification={scope:classification(rows,mode,valid_only) for scope,valid_only in [('all_attempts',False),('valid_only',True)]},
   historical_valid_per_example_multilabel_f1=mean([r[mode]['change_types']['f1'] for r in valid]))
 latencies=[r['inference_seconds'] for r in rows if isinstance(r.get('inference_seconds'),(float,int))]
 input_tokens=[r['input_tokens'] for r in rows if isinstance(r.get('input_tokens'),int)]
 generated=[r['generated_tokens'] for r in rows if isinstance(r.get('generated_tokens'),int)]
 timed=[r for r in rows if isinstance(r.get('inference_seconds'),(float,int)) and r['inference_seconds']>0 and isinstance(r.get('generated_tokens'),int)]
 result['efficiency']=dict(measured_latency_attempts=len(latencies),latency_mean=mean(latencies),latency_median=statistics.median(latencies) if latencies else None,
  latency_seconds=latencies,input_tokens_total=sum(input_tokens) if input_tokens else None,input_tokens_mean=mean(input_tokens),
  generated_tokens_total=sum(generated) if generated else None,generated_tokens_mean=mean(generated),
  generated_tokens_per_second=ratio(sum(r['generated_tokens'] for r in timed),sum(r['inference_seconds'] for r in timed)),
  per_example_tokens_per_second=[r['generated_tokens']/r['inference_seconds'] for r in timed],
  timing_scope='Synchronized adapter.generate wall time: preprocessing, transfer, generation and text decoding. Excludes model loading and external image-file decoding. Not TTFT or decode-only throughput.')
 result['human']={key:dict(reviewed=sum(r.get('scores',{}).get(key) is not None for r in reviews),mean=mean([r.get('scores',{}).get(key) for r in reviews])) for key in HUMAN_FIELDS}
 return result
