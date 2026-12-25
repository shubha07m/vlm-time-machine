"""Regenerate public evidence figures from immutable local artifacts; no model execution."""
from pathlib import Path
import argparse, json, sys, textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.benchmark_metrics import aggregate, score_modes
BID = '20261225T201052.870986Z-97c8a670'
DIAGNOSTICS = ['20261225T153805.411726Z-bcfa2234', '20261225T162248.679315Z-4944cb30', '20261225T165351.602101Z-8ce809ec', '20261225T172247.894996Z-ca507dc2']
BF = '20261225T173717.824170Z-cfb4ed85'
COLORS = ['#3869A5', '#3869A5', '#008779', '#008779']
INK = '#182B3A'
def read(p): return json.loads(p.read_text())
def lines(p): return [json.loads(s) for s in p.read_text().splitlines() if s.strip()]
def save(fig, out, name):
    fig.savefig(out / (name+'.svg'), metadata={'Date':None})
    svg=out / (name+'.svg')
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines())+'\n')
    fig.savefig(out / (name+'.png'), dpi=120)
    plt.close(fig)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root',type=Path,default=ROOT/'data')
    parser.add_argument('--output',type=Path,default=ROOT/'docs/assets')
    args=parser.parse_args(); data=args.data_root; out=args.output;out.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans','Arial','sans-serif'],'font.size':12,'text.color':INK,'axes.labelcolor':INK,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#D5DFE5','grid.color':'#D5DFE5','svg.fonttype':'none'})
    run=data/'evaluation/benchmarks'/BID
    manifest=read(run/'manifest.json');saved=read(run/'reports/ee639b8f52a5b311/metrics.json')['models'];scores={}
    for key in manifest['models']:
        rows=[]
        for ex in manifest['examples']:
            p=read(run/'models'/key/'predictions'/(ex['id']+'.json'))
            modes=score_modes(p['raw_prediction'],ex['example'],{k:p.get(k) for k in ('input_tokens','generated_tokens','inference_seconds','image_grid_thw','pixel_values_shape','reached_token_limit')})
            for mode in ('strict','normalized'):assert modes[mode]==p[mode], (key,ex['id'],mode)
            rows.append(p)
        actual=aggregate(rows,expected_count=10)
        for mode in ('strict','normalized','efficiency'):assert actual[mode]==saved[key][mode],(key,mode)
        assert actual['attempts']==10 and actual['pending']==actual['runtime_errors']==0
        scores[key]=actual
    live=[]
    for name in DIAGNOSTICS:
        p=data/'training/diagnostics'/name
        value=max(r['memory'].get('device_allocated_bytes',0) for r in lines(p/'training_telemetry.jsonl'))
        assert value==read(p/'training_memory.json')['sampled_maxima']['device_allocated_bytes']
        live.append(value/2**30)
    fig,ax=plt.subplots(figsize=(9,3.5));fig.subplots_adjust(left=.29,right=.96,top=.78,bottom=.19)
    ax.barh(range(4),live,color=COLORS,height=.57);ax.invert_yaxis()
    ax.set(yticks=range(4),yticklabels=['FP32','FP32 + checkpointing','BF16','BF16 + checkpointing'],xlim=(0,43),xlabel='Peak sampled live tensor memory (GiB)')
    for i,v in enumerate(live):ax.text(v+.6,i,f'{v:.2f}',va='center',fontweight='bold')
    ax.grid(axis='x',alpha=.5);ax.set_axisbelow(True)
    fig.text(.04,.92,f'{100*(1-live[-1]/live[0]):.1f}% less live memory with BF16 + checkpointing',weight='bold',fontsize=15)
    fig.text(.04,.84,'Controlled single-update diagnostic · same four examples · M4 Max · AMP off',fontsize=11)
    save(fig,out,'training-memory')
    p=data/'training/runs'/BF;initial=read(p/'initial_losses.json');epochs=lines(p/'epoch_metrics.jsonl')
    fig,ax=plt.subplots(figsize=(9,3.6));fig.subplots_adjust(left=.10,right=.97,top=.79,bottom=.20)
    for split,color in [('train','#008779'),('validation','#BE7434')]:
        vals=[initial[split]['loss']]+[e['losses'][split]['loss'] for e in epochs]
        ax.plot(range(6),vals,'o-',color=color,lw=2,label=split.title())
        if split=='validation':
            assert min(range(6),key=lambda i:vals[i])==4
            ax.scatter(4,vals[4],marker='*',s=220,color=color,zorder=5)
            ax.annotate(f'E4: {vals[4]:.3f}',(4,vals[4]),xytext=(3,.66),arrowprops={'arrowstyle':'-','color':color},color=color)
            ax.annotate(f'E5: {vals[5]:.3f}',(5,vals[5]),xytext=(4.35,.38),arrowprops={'arrowstyle':'-','color':color},color=color)
    ax.set(xticks=range(6),xlabel='Epoch (0 = original base model)',ylabel='Assistant-token cross-entropy',ylim=(0,.85));ax.grid(alpha=.45);ax.legend(frameon=False,loc='upper right')
    fig.text(.04,.92,'Validation selects epoch 4; epoch 5 remains the primary endpoint',weight='bold',fontsize=14)
    fig.text(.04,.84,'BF16 + checkpointing · 40 training / 10 validation examples · losses in evaluation mode',fontsize=11)
    save(fig,out,'training-convergence')
    keys=['base_2b','bf16_e4','teacher_4b'];names=['Base 2B','BF16 SFT · E4','Teacher 4B'];colors=['#5D6D7E','#008779','#8C5A9E']
    def prediction_bars(mobile=False):
        fig,ax=plt.subplots(figsize=(4.3,4.6) if mobile else (9,3.9))
        fig.subplots_adjust(left=.16 if mobile else .09,right=.98,top=.72 if mobile else .77,bottom=.22)
        labels=['Strict schema\nvalidity','Change-presence\naccuracy','Exact change-type\nagreement']
        for i,(key,name,color) in enumerate(zip(keys,['Base 2B','BF16 E4','Teacher 4B'],colors)):
            q=scores[key];cl=q['normalized']['classification']['all_attempts']
            vals=[q['strict']['schema_valid_rate']*100,cl['change_presence']['accuracy']*100,cl['change_types']['exact_match_accuracy']*100]
            xs=[j+(i-1)*.25 for j in range(3)]
            ax.bar(xs,vals,width=.23,color=color,label=name,zorder=3)
            for x,y in zip(xs,vals):ax.text(x,y+2,f'{y:.0f}',ha='center',fontsize=9 if mobile else 11,color=color)
        ax.set(xticks=range(3),xticklabels=labels,ylim=(0,104),yticks=[0,25,50,75,100],ylabel='Attempts (%)')
        ax.tick_params(axis='x',labelsize=9 if mobile else 12,length=0)
        ax.grid(axis='y',alpha=.4);ax.set_axisbelow(True)
        fig.legend(*ax.get_legend_handles_labels(),frameon=False,ncol=3,fontsize=8.5 if mobile else 11,loc='lower center',bbox_to_anchor=(.5,.015),columnspacing=1 if mobile else 2)
        fig.text(.04,.95 if mobile else .94,'Prediction performance',weight='bold',fontsize=15)
        fig.text(.04,.89 if mobile else .86,'10 examples per model · common BF16 inference'+('\n' if mobile else ' · ')+ 'Classification: normalized, all attempts',fontsize=9 if mobile else 11,va='top')
        save(fig,out,'prediction-performance'+('-mobile' if mobile else ''))
    prediction_bars()
    ex=manifest['examples'][2];fig=plt.figure(figsize=(10,7.1),facecolor='#F6F4EE')
    fig.text(.035,.95,'One glacier pair. Three saved model responses.',fontsize=18,weight='bold')
    fig.text(.035,.91,'Piegan Glacier · 14 Sep 2015 → 13 Sep 2025 · 3,652 calendar days',fontsize=12)
    for i,im in enumerate(ex['example']['images']):
        ax=fig.add_axes([.035+i*.49,.53,.455,.32]);ax.imshow(Image.open(data/im['path']));ax.axis('off')
    for i,(key,name,color) in enumerate(zip(keys,names,colors)):
        pred=read(run/'models'/key/'predictions'/(ex['id']+'.json'));t=json.loads(pred['normalized_prediction'])['transitions'][0];x=.035+i*.325
        fig.text(x,.47,name,color=color,fontsize=14,weight='bold')
        fig.text(x,.43,'Strict / normalized: '+('valid / valid' if pred['strict']['schema_valid'] else 'invalid / invalid'),fontsize=10)
        fig.text(x,.38,'Caption excerpt (verbatim):',fontsize=10,color='#526573')
        fig.text(x,.345,'\n'.join(textwrap.wrap('“'+t['caption']+'”',35)),fontsize=11,va='top',linespacing=1.4)
        fig.text(x,.19,'Types: '+', '.join(t['change_types']),fontsize=8.8)
    fig.text(.035,.12,'Selected illustration, not aggregate evidence. AI claims are unverified.',fontsize=11,weight='bold')
    fig.text(.035,.085,'The base claims advance; student/teacher vegetation labels are questionable. No retreat measurement is established.',fontsize=9)
    fig.text(.035,.045,'Photographs: USGS McKeon (2015) / NPS Lombardi (2025) · U.S. public domain · Source: NPS Glacier Repeat Photos',fontsize=8.5)
    fig.savefig(out/'glacier-model-comparison.png',dpi=130);plt.close(fig)
    # Alternate layouts keep the same evidence legible on narrow GitHub viewports.
    fig,ax=plt.subplots(figsize=(4.3,4.4));fig.subplots_adjust(left=.42,right=.96,top=.73,bottom=.20)
    ax.barh(range(4),live,color=COLORS,height=.55);ax.invert_yaxis()
    ax.set(yticks=range(4),yticklabels=['FP32','FP32 +\ncheckpointing','BF16','BF16 +\ncheckpointing'],xlim=(0,46),xlabel='Sampled live memory\n(GiB)')
    for i,v in enumerate(live):ax.text(v+.5,i,f'{v:.2f}',va='center',fontsize=11,weight='bold')
    ax.grid(axis='x',alpha=.4);ax.set_axisbelow(True)
    fig.text(.04,.94,f'{100*(1-live[-1]/live[0]):.1f}% less live memory',weight='bold',fontsize=15)
    fig.text(.04,.87,'BF16 + checkpointing vs FP32\nSame four examples · one update\nM4 Max · AMP off',fontsize=10,va='top')
    save(fig,out,'training-memory-mobile')
    fig,ax=plt.subplots(figsize=(4.3,4.4));fig.subplots_adjust(left=.19,right=.96,top=.74,bottom=.19)
    for split,color in [('train','#008779'),('validation','#BE7434')]:
        vals=[initial[split]['loss']]+[e['losses'][split]['loss'] for e in epochs]
        ax.plot(range(6),vals,'o-',color=color,label=split.title())
        if split=='validation':
            ax.scatter(4,vals[4],marker='*',s=180,color=color,zorder=5)
            ax.annotate(f'E4: {vals[4]:.3f}',(4,vals[4]),xytext=(2.0,.64),arrowprops={'arrowstyle':'-','color':color},fontsize=10,color=color)
            ax.text(4.0,.555,f'E5: {vals[5]:.3f}',fontsize=9,color=color)
    ax.set(xticks=range(6),xlabel='Epoch (0 = original base)',ylabel='Assistant-token CE',ylim=(0,.85));ax.grid(alpha=.4);ax.legend(frameon=False,fontsize=9,loc='lower left')
    fig.text(.04,.94,'Validation selects epoch 4',weight='bold',fontsize=14)
    fig.text(.04,.87,'BF16 + checkpointing · 40 / 10 split\nEpoch 5 remains the primary endpoint\nAll losses measured in evaluation mode',fontsize=10,va='top')
    save(fig,out,'training-convergence-mobile')
    prediction_bars(mobile=True)
    fig=plt.figure(figsize=(4.3,9.5),facecolor='#F6F4EE')
    fig.text(.045,.96,'One pair. Three saved responses.',weight='bold',fontsize=13)
    fig.text(.045,.925,'Piegan Glacier · 3,652 calendar days\n2015-09-14 → 2025-09-13',fontsize=11,va='top')
    for i,im in enumerate(ex['example']['images']):
        ax=fig.add_axes([.04+i*.48,.755,.44,.14]);ax.imshow(Image.open(data/im['path']));ax.axis('off')
    for i,(key,name,color) in enumerate(zip(keys,names,colors)):
        pred=read(run/'models'/key/'predictions'/(ex['id']+'.json'));t=json.loads(pred['normalized_prediction'])['transitions'][0];y=.715-i*.18
        fig.text(.045,y,name,color=color,fontsize=13,weight='bold')
        fig.text(.045,y-.027,'Strict / normalized: '+('valid / valid' if pred['strict']['schema_valid'] else 'invalid / invalid'),fontsize=10)
        fig.text(.045,y-.055,'\n'.join(textwrap.wrap('Caption excerpt: “'+t['caption']+'”',47)),fontsize=10.5,va='top',linespacing=1.35)
        fig.text(.045,y-.139,'Types: '+', '.join(t['change_types']),fontsize=9)
    fig.text(.045,.16,'One selected case, not aggregate evidence.\nAI claims are unverified; vegetation labels\nare questionable. No retreat measurement.',fontsize=10,linespacing=1.4)
    fig.text(.045,.065,'USGS McKeon / NPS Lombardi\nU.S. public domain · NPS Glacier Repeat Photos',fontsize=8.5)
    fig.savefig(out/'glacier-model-comparison-mobile.png',dpi=130);plt.close(fig)
    # Publish only aggregate figures from the canonical completed report.
    for name in ('structural','classification','change_types','latency','tradeoff'):
        src=run/'reports/ee639b8f52a5b311'/(name+'.svg')
        target=out/('benchmark-'+name.replace('_','-')+'.svg')
        target.write_text('\n'.join(line.rstrip() for line in src.read_text().splitlines())+'\n')
    print('Verified all 60 attempts and regenerated three plots plus the caption comparison.')
if __name__=='__main__':main()
