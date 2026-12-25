"""Local Schema 3 review, explicit authorization and converter-backed dataset publication."""
import argparse
import copy
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import getpass
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from uuid import uuid4

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import convert_sft as sft, vlm_harness as harness
from scripts.collect_data import digest, require, result_registry, validate_local, within, physical_location

SPLITS = ('train', 'validation', 'test')
USE = 'Local multimodal model training and held-out validation/test evaluation'


def now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def token(row):
    """Optimistic revision of everything shown to a reviewer, including target/status."""
    return digest(encoded(row))


def archive_historical(root):
    """Move old packet bytes intact; leave one locator for previously shared links."""
    packet = Path(root)/'training/t0_review'
    archive = packet/'historical_schema2'
    if not (packet/'candidates.pending.jsonl').exists():
        return
    records = [json.loads(x) for x in (packet/'candidates.pending.jsonl').read_text().splitlines()]
    require(all(r.get('generated_output_schema_version') == 2 for r in records), 'Unexpected historical packet schema')
    files = [p for p in packet.iterdir() if p.is_file()]
    archive.mkdir(exist_ok=True)
    for p in files:
        destination = archive/p.name
        require(not destination.exists(), 'Archive conflict: '+str(destination))
    original = {p.name: digest(p.read_bytes()) for p in files}
    for p in files:
        p.rename(archive/p.name)
    require(all(digest((archive/n).read_bytes()) == h for n,h in original.items()), 'Archive integrity failure')
    (packet/'review.html').write_text('<!doctype html><title>Supervision review</title>'
        '<h1>Supervision review</h1><p>Launch <code>python scripts/review_sft.py</code> for active Schema 3 review.</p>'
        '<p><a href="schema3/review.html">Schema 3 reference packet</a> · '
        '<a href="historical_schema2/review.html">Historical Schema 2 archive</a></p>')


class ReviewStore:
    """Single local writer; one atomic pointer publishes decisions and all three exports."""
    def __init__(self, data_root):
        self.root = Path(data_root).expanduser().resolve()
        self.directory = self.root/'training/review'
        self.versions = self.directory/'versions'
        self.current = self.directory/'current'
        self.versions.mkdir(parents=True, exist_ok=True)
        with self.lock():
            if not self.current.exists():
                self.publish(dict(schema_version=1, candidates=[], split_plan=dict(schema_version=1, locations={})))

    @contextmanager
    def lock(self):
        with (self.directory/'review.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def state(self):
        path = within(self.versions, self.current.resolve())
        return json.loads((path/'state.json').read_text())

    def get(self, key):
        return next(r for r in self.state()['candidates'] if r['id'] == key)

    def source(self, row):
        path = within(self.root, self.root/row['source_result']['path'])
        raw = path.read_bytes()
        require(digest(raw) == row['source_result']['sha256'], 'Source result checksum changed')
        result = json.loads(raw)
        harness.result_harness(result)
        return path, result

    def import_result(self, path, split, target=None):
        """Prepare one pending two-image candidate from exact active inference inputs."""
        require(split in SPLITS, 'Unknown partition')
        path = within(self.root, Path(path).expanduser().resolve())
        raw = path.read_bytes(); result = json.loads(raw)
        harness.result_harness(result)
        require(len(result['image_ids']) == 2, 'Review currently accepts two-image inference windows')
        require(result.get('response_origin') == 'vlm', 'Application fallback is not teacher supervision')
        _, _, manifest = result_registry(result, self.root)
        ids = result['image_ids']; rows = [next(r for r in manifest['images'] if r['id']==i) for i in ids]
        key = digest(raw)
        with self.lock():
            state = self.state()
            old = next((r for r in state['candidates'] if r['id']==key), None)
            if old:
                require(old['split']==split, 'Candidate already belongs to another partition')
                return key
            for row in rows:
                location = row['source']+':'+row['location_id']
                entry = dict(physical_location_id=manifest.get('physical_locations', {}).get(row['id']) or physical_location(row), split=split)
                require(location not in state['split_plan']['locations'] or state['split_plan']['locations'][location]==entry,
                        'Location already assigned to another partition')
                state['split_plan']['locations'][location]=entry
            physical = sft.partition_location(rows, state['split_plan'], split, manifest)
            state['candidates'].append(dict(id=key, source_result=dict(path=path.relative_to(self.root).as_posix(),sha256=key),
                split=split, physical_location_id=physical, location=result['location'].get('name') or physical,
                target=target if target is not None else result.get('raw_response') or '{}', status='pending',
                approval=None, marked_reviewed=None, blocker='', history=[]))
            self.publish(state)
        return key

    def import_jsonl(self, path):
        """Import proposals only; never adopt approvals or exported data-use authorizations."""
        records = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
        require(all(r.get('generated_output_schema_version')==3 for r in records), 'Only Schema 3 candidates are active')
        for r in records:
            source = r['provenance']['source_result']; path = within(self.root, self.root/source['path'])
            require(digest(path.read_bytes()) == source['sha256'], 'Candidate source checksum changed')
            assistant = r['messages'][-1]
            require(assistant['role']=='assistant' and len(assistant['content'])==1 and assistant['content'][0]['type']=='text',
                    'One exact assistant target is required')
            self.import_result(path, r['split'], assistant['content'][0]['text'])

    def import_results(self, proposals):
        """Atomic, converter-inspected bulk import; duplicates never replace decisions."""
        with self.lock():
            state = self.state()
            original = copy.deepcopy(state)
            seen = {}
            for row in state['candidates']:
                _, result = self.source(row)
                pair = tuple(r['sha256'] for r in result['observations'])
                seen[pair] = row['split']
            for path, split in proposals:
                require(split in SPLITS, 'Unknown partition')
                path = within(self.root, Path(path).resolve())
                raw = path.read_bytes(); result = json.loads(raw)
                harness.result_harness(result)
                require(len(result['image_ids']) == 2, 'Two-image candidates required')
                _, _, manifest = result_registry(result, self.root)
                rows = [next(r for r in manifest['images'] if r['id']==i) for i in result['image_ids']]
                for image in rows:
                    name = image['source']+':'+image['location_id']
                    entry = dict(physical_location_id=manifest.get('physical_locations', {}).get(image['id']) or physical_location(image), split=split)
                    require(name not in state['split_plan']['locations'] or state['split_plan']['locations'][name]==entry,
                            'Location already assigned to another partition')
                    state['split_plan']['locations'][name] = entry
                inspected = sft.inspect_candidate(path, state['split_plan'], self.root, split=split)
                pair = tuple(i['sha256'] for i in inspected['images'])
                if pair in seen:
                    require(seen[pair] == split, 'Equivalent image pair crosses partitions')
                    continue
                seen[pair] = split
                state['candidates'].append(dict(id=digest(raw),source_result=dict(path=path.relative_to(self.root).as_posix(),sha256=digest(raw)),
                    split=split,physical_location_id=inspected['physical_location_id'],location=result['location'].get('name') or inspected['physical_location_id'],
                    target=result['raw_response'],status='pending',approval=None,marked_reviewed=None,blocker='',history=[]))
            state['bulk_review'] = True
            if state == original: return
            # Retain the pre-bulk T0 snapshots intact, including their exact JSONLs.
            state.setdefault('preserved_snapshots', sorted(p.name for p in self.versions.glob('snapshot-*')))
            self.publish(state, strict={r['id'] for r in state['candidates'] if r['status']=='approved'})

    def approve(self, row, state, reviewer, purpose):
        """Build explicit scoped authorization only in response to a human approval action."""
        require(reviewer.strip() and purpose.strip(), 'Reviewer name and intended use are required')
        _, result = self.source(row)
        parsed = harness.parse_response(row['target'], result['alias_map'])
        require(parsed['valid'], 'Target contract: '+'; '.join(parsed['errors']))
        _, _, manifest = result_registry(result,self.root)
        rows = [next(r for r in manifest['images'] if r['id']==i) for i in result['image_ids']]
        sft.partition_location(rows,state['split_plan'],row['split'],manifest)
        timestamp = now()
        row['approval'] = dict(schema_version=1,status='approved',reviewer=reviewer.strip(),reviewed_at=timestamp,
            source_result_sha256=row['source_result']['sha256'],accepted_response=row['target'],target_sha256=digest(row['target'].encode()),
            data_use_authorization=dict(status='approved',reviewer=reviewer.strip(),reviewed_at=timestamp,
                intended_use=purpose.strip(),split=row['split'],images=[sft.rights_context(r) for r in rows]))
        row.update(status='approved',blocker='')

    def decide(self, key, action, expected, reviewer, purpose, *, target=None):
        require(action in ('approve','reject','skip','edit','mark_reviewed'), 'Unknown decision')
        with self.lock():
            state=self.state();row=next(r for r in state['candidates'] if r['id']==key)
            require(token(row)==expected,'Example changed in another tab; reload before deciding')
            previous_approval=copy.deepcopy(row['approval'])
            if action=='skip':require(row['status']=='pending','Skip is only for pending examples')
            if action=='approve':
                self.approve(row,state,reviewer,purpose)
            elif action=='reject':
                row.update(status='rejected',approval=None,marked_reviewed=None,blocker='')
            elif action=='edit':
                require(isinstance(target,str),'Target must be JSON text')
                row.update(target=target,status='pending',approval=None,marked_reviewed=None,blocker='')
            elif action=='mark_reviewed':
                require(reviewer.strip(),'Reviewer name required')
                self.source(row)
                row['marked_reviewed']=dict(reviewer=reviewer.strip(),target_sha256=digest(row['target'].encode()))
            row['history'].append(dict(action=action,reviewer=reviewer.strip(),at=now(),target_sha256=digest(row['target'].encode()),previous_approval=previous_approval))
            self.publish(state, strict={key} if action=='approve' else set())
        return self.get(key)

    def bulk_approve(self, keys, reviewer, purpose):
        require(bool(keys),'Select explicitly reviewed examples')
        with self.lock():
            state=self.state(); selected=[r for r in state['candidates'] if r['id'] in keys]
            require(len(selected)==len(set(keys)),'Unknown selection')
            for row in selected:
                require(row['marked_reviewed']==dict(reviewer=reviewer.strip(),target_sha256=digest(row['target'].encode())),
                        'Bulk approval requires this reviewer to mark each unchanged target reviewed')
                self.approve(row,state,reviewer,purpose)
                row['history'].append(dict(action='bulk_approve',reviewer=reviewer.strip(),at=now(),target_sha256=digest(row['target'].encode())))
            self.publish(state,strict=set(keys))

    def refresh(self):
        with self.lock():
            self.publish(self.state())

    def publish(self, state, strict=frozenset()):
        """Convert all approvals; atomically switch one directory pointer, retaining rollback."""
        folder=Path(tempfile.mkdtemp(prefix='snapshot-',dir=self.versions))
        previous=self.current.resolve() if self.current.exists() else None
        link=self.directory/('.current-'+uuid4().hex)
        try:
            split_path=folder/'split-plan.json';split_path.write_bytes(encoded(state['split_plan']))
            (folder/'reviews').mkdir();exports={s:[] for s in SPLITS}
            previous_lines = {}
            if previous:
                for split in SPLITS:
                    for line in (previous/(split+'.jsonl')).read_text().splitlines(keepends=True):
                        example = json.loads(line)
                        previous_lines[example['provenance']['source_result']['sha256']] = (example, line)
            for row in state['candidates']:
                if row['status']!='approved':continue
                try:
                    source,_=self.source(row)
                    require(row['approval']['accepted_response']==row['target'] and
                            row['approval']['target_sha256']==digest(row['target'].encode()),'Approved target checksum changed')
                    review_path=folder/'reviews'/f"{row['id']}.json";review_path.write_bytes(encoded(row['approval']))
                    example=sft.convert(source,review_path,split_path,self.root,split=row['split'])
                    # Expanding the global split plan must not rewrite an unchanged
                    # approved example's original embedded plan or JSONL bytes.
                    old, old_line = previous_lines.get(row['id'], (None, None))
                    comparable = copy.deepcopy(example)
                    if old:
                        for key in ('split_plan','split_plan_sha256'):
                            comparable['provenance'][key] = old['provenance'][key]
                    line = old_line if old == comparable else json.dumps(example,ensure_ascii=False,allow_nan=False)+'\n'
                    exports[row['split']].append(line)
                except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
                    if row['id'] in strict:raise ValueError(str(error)) from error
                    row['history'].append(dict(action='approval_invalidated',at=now(),reason=str(error)))
                    row.update(status='pending',approval=None,marked_reviewed=None,blocker=str(error))
                    (folder/'reviews'/f"{row['id']}.json").unlink(missing_ok=True)
            state['exports']={s:len(exports[s]) for s in SPLITS};state['verified_at']=now()
            for s,examples in exports.items():
                (folder/(s+'.jsonl')).write_text(''.join(examples))
            (folder/'state.json').write_bytes(encoded(state))
            for p in folder.rglob('*'):
                if p.is_file():
                    with p.open('rb') as f:os.fsync(f.fileno())
            link.symlink_to(folder.relative_to(self.directory),target_is_directory=True)
            os.replace(link,self.current)
        except BaseException:
            link.unlink(missing_ok=True);shutil.rmtree(folder);raise
        # Keep current and the previous complete snapshot, not hundreds of dataset copies.
        for old in self.versions.glob('snapshot-*'):
            if old not in (folder,previous) and old.name not in state.get('preserved_snapshots', []):
                try:shutil.rmtree(old)
                except OSError:pass  # Publication succeeded; an old snapshot can be removed next time.

    def summary(self):
        state=self.state();counts={s:sum(r['status']==s for r in state['candidates']) for s in ('pending','approved','rejected')}
        exports=state['exports'];ready=all(exports[s]>=1 for s in SPLITS)
        if state.get('bulk_review'):
            lines = ['| Partition | Pending | Approved | Rejected | Exported | Total |',
                     '| --- | ---: | ---: | ---: | ---: | ---: |']
            for split in SPLITS:
                rows = [r for r in state['candidates'] if r['split']==split]
                nums = [sum(r['status']==s for r in rows) for s in ('pending','approved','rejected')]
                lines.append(f'| {split} | {nums[0]} | {nums[1]} | {nums[2]} | {exports[split]} | {len(rows)} |')
            return '\n'.join(lines)+'\n\nAll approved examples export automatically. Pending and rejected examples never export. Each physical location stays in its assigned partition.'
        return f"Pending **{counts['pending']}** · Approved **{counts['approved']}** · Rejected **{counts['rejected']}** | Exported train **{exports['train']}** / validation **{exports['validation']}** / test **{exports['test']}** · T0 {'ready' if ready else 'needs 1/1/1'}"


def candidate_html(store, row):
    """Display verified original pixels and concise proposed fields, escaping all text."""
    from PIL import Image
    from scripts.app import image_uri
    e=lambda x: html.escape(str(x))
    _,result=store.source(row)
    mp,_,manifest=result_registry(result,store.root)
    figures=[];rights=[]
    for alias,image_id in result['alias_map'].items():
        image_row=next(r for r in manifest['images'] if r['id']==image_id)
        filename,_=validate_local(image_row,mp.parent,store.root,manifest['image_limits'])
        with Image.open(filename) as image:uri=image_uri(image)
        capture=image_row.get('capture') or {}
        figures.append(f'<figure><figcaption>{e(alias)} · {e(capture.get("value") or "unknown")} · {e(capture.get("precision") or "unknown")} precision</figcaption><img src="{uri}" alt="{e(alias)} original photograph"></figure>')
        rights.append(sft.rights_context(image_row))
    parsed=harness.parse_response(row['target'],result['alias_map'])
    if parsed['valid']:
        t=parsed['parsed_output']['transitions'][0]
        summary=f'<h2>{e(t["caption"])}</h2><p><b>{e(t["suitability"])}</b> · Change: {e(t["change_present"])} · {e(", ".join(t["change_types"]) or "none")}</p><p>{e(t["temporal_interpretation"])}</p><p class="muted">Uncertainty: {e(t["uncertainty"] or "None recorded")}</p>'
    else:summary='<p class="warning">Target needs correction: '+e('; '.join(parsed['errors']))+'</p>'
    duration=result['temporal_profiles']['selected_window']['duration_days']
    status='Approved — SFT ready' if row['status']=='approved' else row['status'].capitalize()
    card=f'<article class="review-card"><p class="eyebrow">{e(row["split"])} · {e(status)}</p><h1>{e(row["location"])}</h1><p>{e(duration if duration is not None else "Unavailable")} nominal calendar days · Two actual photographs</p><div class="pair">'+''.join(figures)+'</div>'+summary+'</article>'
    detail=dict(evidence=parsed['parsed_output'] if parsed['valid'] else None,original_response=result['raw_response'],
                source_result=row['source_result'],model=result['model'],harness=result['harness'],
                temporal_profiles=result['temporal_profiles'],model_visible_messages=result['model_visible_messages'],
                license_and_attribution=rights,approval=row['approval'],decision_history=row['history'])
    return card,json.dumps(detail,ensure_ascii=False,indent=2)


def no_change_target(text, result):
    """Prepare a human-requested draft; never synthesize endpoint observations.

    The lexical check only flags obvious retained change claims for manual editing.
    It is deliberately conservative and is not a semantic consistency validator.
    """
    parsed = harness.parse_response(text, result['alias_map'])
    require(parsed['valid'], 'Target contract: '+'; '.join(parsed['errors']))
    require(len(parsed['parsed_output']['transitions']) == 1, 'No change requires one two-image comparison')
    value = parsed['parsed_output']; transition = value['transitions'][0]
    require(transition['suitability'] in ('good','limited'), 'No change requires a comparable pair; unsuitable is not no change')
    require('unreadable_frame' not in transition['limitation_tags'], 'No change requires readable photographs')
    require(all(frame.get('status') != 'confirmed_blank' for frame in result['frame_quality']), 'No change requires readable photographs')
    harness.validate_temporal_result(result)
    days = result['temporal_profiles']['selected_window']['duration_days']
    require(days is None or type(days) is int and days >= 0, 'Unresolved elapsed interval')
    if days is None:
        caption = 'No discernible change between photographs; the elapsed interval is unavailable.'
    elif days == 0:
        caption = 'No discernible change between photographs with the same recorded calendar date.'
    else:
        caption = f'No discernible change between photographs recorded {days} calendar day'+('' if days == 1 else 's')+' apart.'
    transition.update(change_present='no', change_types=[], caption=caption,
                      temporal_interpretation=caption+' Unobserved changes between photographs cannot be ruled out.')
    retained = [(f'evidence[{i}].description',e['description']) for i,e in enumerate(transition['evidence'])]
    retained += [(f'persistent_elements[{i}].description',e['description']) for i,e in enumerate(transition['persistent_elements'])]
    retained.append(('uncertainty',transition['uncertainty']))
    change_words = r'\b(grow\w*|grew|increas\w*|decreas\w*|disappear\w*|remov\w*|emerg\w*|expand\w*|shrink\w*|became|become\w*|changed|changing|denser|greener|fewer|more|new|brighter|darker)\b'
    fields = [name for name,content in retained if re.search(change_words,content,re.IGNORECASE)]
    draft = json.dumps(value,ensure_ascii=False,indent=2)
    checked = harness.parse_response(draft,result['alias_map'])
    require(checked['valid'], 'Corrected target contract: '+'; '.join(checked['errors']))
    return draft, fields


def build_app(store):
    """One pair at a time; decisions require the exact displayed revision and target."""
    import gradio as gr
    css='''body,.gradio-container{background:#f5f3ed!important;color:#203a32} .gradio-container{max-width:1180px!important}
    .review-card{background:white;padding:18px 24px;border:1px solid #ddd;border-radius:14px}
    #review-target textarea{font-family:ui-monospace,Menlo,monospace} #review-approve{background:#205b47;color:white}
    .review-card h1{font:27px Georgia,serif;margin:5px 0}.review-card h2{font:21px Georgia,serif;margin:14px 0 8px}
    .review-card p{margin:6px 0}.eyebrow{font-size:12px;letter-spacing:2px}.muted{color:#59685d}.warning{color:#9b361f}
    .pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:12px}.pair figure{margin:0}.pair figcaption{font-size:13px;margin-bottom:5px}
    .pair img{width:100%;height:290px;object-fit:contain;background:#152f26}@media(max-width:650px){.pair img{height:170px}}
    '''
    keyboard='''() => {if(window.vlmReviewKeys)return;window.vlmReviewKeys=true;document.addEventListener('keydown',e=>{
      if(e.ctrlKey||e.metaKey||e.altKey||e.target.closest('input,textarea,[contenteditable="true"],.cm-editor'))return;
      const ids={a:'approve',r:'reject',s:'skip',e:'edit',n:'no-change',N:'no-change',ArrowLeft:'previous',ArrowRight:'next'};const id=ids[e.key];
      if(id){const b=document.querySelector('#review-'+id);if(b&&!b.disabled){e.preventDefault();b.click();}}});}'''
    with gr.Blocks(title='Supervision review',analytics_enabled=False) as demo:
        gr.Markdown('## Supervision review\nReview the photographs and corrected target. Nothing trains automatically.')
        counts=gr.Markdown(store.summary(),elem_id='review-counts')
        with gr.Row():
            partition=gr.Dropdown(['All',*SPLITS],value='All',label='Partition',scale=1)
            location=gr.Dropdown(['All']+sorted({r['location'] for r in store.state()['candidates']}),value='All',label='Location',scale=3)
            status=gr.Dropdown(['All','pending','approved','rejected'],value='pending',label='Status',scale=1)
            refresh=gr.Button('Refresh',scale=1,elem_id='review-refresh')
        selection=gr.Dropdown([],label='Example',elem_id='review-select')
        shown=gr.State(None)
        notice=gr.Markdown('',elem_id='review-notice')
        card=gr.HTML('',elem_id='review-pair')
        with gr.Row():
            previous=gr.Button('← Previous',elem_id='review-previous')
            approve=gr.Button('Approve & authorize use [A]',variant='primary',elem_id='review-approve')
            reject=gr.Button('Reject [R]',elem_id='review-reject')
            skip=gr.Button('Skip [S]',elem_id='review-skip')
            edit=gr.Button('Edit target [E]',elem_id='review-edit')
            no_change=gr.Button('No change [N]',elem_id='review-no-change')
            next_button=gr.Button('Next →',elem_id='review-next')
        gr.Markdown('**Approve** records your review of this exact target **and your authorization to use both photographs for the intended training/evaluation purpose below**, retaining their license and attribution. It validates and exports through the SFT converter. It does not establish legal rights or launch training.')
        with gr.Accordion('Reviewer and intended use',open=False):
            reviewer=gr.Textbox(value=getpass.getuser(),label='Reviewer name',elem_id='reviewer-name')
            purpose=gr.Textbox(value=USE,label='Intended data use',elem_id='review-use')
        with gr.Accordion('Complete target · edit and save before navigation',open=False) as editor_panel:
            editor=gr.Textbox(interactive=True,label='Exact Schema 3 target',lines=18,max_lines=30,elem_id='review-target')
            save=gr.Button('Save target — approval becomes pending',elem_id='review-save')
        with gr.Accordion('Evidence, original response, rights and provenance',open=False):
            details=gr.Code(language='json',interactive=False,lines=16,label='Original records',elem_id='review-details')
        with gr.Accordion('Bulk approval · explicitly reviewed selections only',open=False):
            mark=gr.Button('Mark this unchanged target reviewed',elem_id='review-mark')
            bulk=gr.CheckboxGroup([],label='Reviewed examples',elem_id='review-bulk-selection')
            bulk_button=gr.Button('Approve & authorize selected reviewed examples',elem_id='review-bulk')
        outputs=[shown,selection,card,editor,details,counts,notice,bulk,editor_panel]

        def view(part,place,filter_status,current=None,message='',direction=0):
            rows=store.state()['candidates']
            choices=[r for r in rows if (part=='All' or r['split']==part) and
                     (place=='All' or r['location']==place) and (filter_status=='All' or r['status']==filter_status)]
            ids=[r['id'] for r in choices]
            selected=current if current in ids else ids[0] if ids else None
            if selected and direction:selected=ids[(ids.index(selected)+direction)%len(ids)]
            labels=[(f'{r["location"]} · {r["split"]} · {r["status"]} · {r["id"][:8]}',r['id']) for r in choices]
            marked=[(r['location']+' · '+r['split']+' · '+r['id'][:8],r['id']) for r in rows if r['marked_reviewed'] and r['status']!='approved']
            if not selected:
                return None,gr.update(choices=labels,value=None),'<p>No examples match these filters.</p>','{}','{}',store.summary(),message,gr.update(choices=marked,value=[]),gr.update(open=False)
            row=next(r for r in choices if r['id']==selected)
            try:body,detail=candidate_html(store,row)
            except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
                body='<p class="warning">Input unavailable: '+html.escape(str(error))+'</p>';detail='{}';message='Blocked: '+str(error)
            if row['blocker']:message='Blocked: '+row['blocker']
            return dict(id=selected,token=token(row)),gr.update(choices=labels,value=selected),body,row['target'],detail,store.summary(),message,gr.update(choices=marked,value=[]),gr.update(open=False)

        def change(action,shown,part,place,filter_status,name,use,text):
            if not shown:return view(part,place,filter_status,message='Select an example first.')
            key=shown['id']
            try:
                row=store.get(key)
                if action in ('approve','mark_reviewed'):
                    require(not shown.get('no_change_manual_required'), 'Retained change claims need manual review. Edit and Save target before approval.')
                if action=='edit' and shown.get('no_change_manual_required'):
                    require(text!=shown['prepared_target'], 'Edit the retained change claims before saving this draft')
                if action=='approve' and shown.get('prepared_target')==text:
                    # Only the explicit approval action persists this shortcut draft,
                    # through the same edit/reapproval mechanism as the JSON editor.
                    row=store.decide(key,'edit',shown['token'],name,use,target=text)
                    shown=dict(id=key,token=token(row))
                if action in ('approve','mark_reviewed'):
                    require(text==row['target'],'Unsaved edits: save target before approval or marking reviewed')
                before=[r['id'] for r in store.state()['candidates'] if (part=='All' or r['split']==part) and (place=='All' or r['location']==place) and (filter_status=='All' or r['status']==filter_status)]
                store.decide(key,action,shown['token'],name,use,target=text if action=='edit' else None)
                advance=action in ('approve','reject','skip')
                target=before[(before.index(key)+1)%len(before)] if advance and key in before else key
                message={'approve':'Approved — SFT ready.','reject':'Rejected — excluded from datasets.','skip':'Skipped — still pending.','edit':'Target saved — reapproval required.','mark_reviewed':'Marked reviewed; select it explicitly for bulk approval.'}[action]
                return view(part,place,filter_status,target,message)
            except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
                output=list(view(part,place,filter_status,key,'Blocked: '+str(error)))
                if text != store.get(key)['target']:
                    output[0]=shown;output[3]=text;output[8]=gr.update(open=True)
                return tuple(output)

        def prepare_no_change(shown,part,place,filter_status,text):
            if not shown:return view(part,place,filter_status,message='Select an example first.')
            key=shown['id']
            try:
                row=store.get(key)
                require(token(row)==shown['token'],'Example changed in another tab; reload before correcting')
                require(text==row['target'],'Unsaved edits: save or reload before No change')
                _,result=store.source(row)
                draft,fields=no_change_target(text,result)
                message='No change draft — not saved or approved. Check retained evidence, persistent elements and uncertainty against both photographs.'
                if fields: message+=' Possible change claims in '+', '.join(fields)+': correct these manually and Save target before approval.'
                else: message+=' Approve [A] confirms this draft; use Save target for manual corrections.'
                output=list(view(part,place,filter_status,key,message))
                output[0]=dict(id=key,token=token(row),prepared_target=draft,no_change_manual_required=bool(fields))
                output[2],output[4]=candidate_html(store,dict(row,target=draft,status='pending',approval=None))
                output[3]=draft;output[8]=gr.update(open=True)
                return tuple(output)
            except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
                output=list(view(part,place,filter_status,key,'Blocked: '+str(error)))
                if text != store.get(key)['target']:
                    output[0]=shown;output[3]=text;output[8]=gr.update(open=True)
                return tuple(output)

        filters=[partition,location,status]
        for control in filters:control.change(lambda p,l,s:view(p,l,s),filters,outputs)
        selection.input(lambda key,p,l,s:view(p,l,s,key),[selection,*filters],outputs)
        no_change.click(prepare_no_change,[shown,*filters,editor],outputs)
        for button,action in [(approve,'approve'),(reject,'reject'),(skip,'skip'),(save,'edit'),(mark,'mark_reviewed')]:
            button.click(lambda shown,p,l,s,n,u,t,action=action:change(action,shown,p,l,s,n,u,t),[shown,*filters,reviewer,purpose,editor],outputs)
        for button,direction in [(previous,-1),(next_button,1)]:
            button.click(lambda shown,p,l,s,direction=direction:view(p,l,s,shown['id'] if shown else None,direction=direction),[shown,*filters],outputs)
        edit.click(lambda:gr.update(open=True),outputs=editor_panel)
        def reload(p,l,s):
            store.refresh();return view(p,l,s,message='Progress and exports revalidated.')
        refresh.click(reload,filters,outputs)
        def batch(keys,name,use,p,l,s):
            try:store.bulk_approve(keys,name,use);message=f'Approved {len(keys)} reviewed examples — SFT ready.'
            except (OSError,ValueError,KeyError,TypeError) as error:message='Blocked: '+str(error)
            return view(p,l,s,message=message)
        bulk_button.click(batch,[bulk,reviewer,purpose,*filters],outputs)
        demo.load(lambda:view('All','All','pending'),outputs=outputs,js=keyboard)
    return demo,css


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root',default=os.environ.get('VLM_DATA_DIR','data'))
    parser.add_argument('--port',type=int,default=7861)
    parser.add_argument('--import-result',type=Path)
    parser.add_argument('--partition',choices=SPLITS)
    parser.add_argument('--target',type=Path,help='Optional corrected alias JSON; invalid teacher output may be edited in the UI')
    parser.add_argument('--import-jsonl',type=Path)
    parser.add_argument('--prepare-only',action='store_true',help='Import pending candidates and stop without launching UI')
    args=parser.parse_args(argv)
    if args.import_result and not args.partition:parser.error('--import-result requires --partition')
    if args.target and not args.import_result:parser.error('--target requires --import-result')
    archive_historical(Path(args.data_root).expanduser())
    store=ReviewStore(args.data_root)
    seed=store.root/'training/t0_review/schema3/candidates.pending.jsonl'
    if seed.exists():store.import_jsonl(seed)
    if args.import_jsonl:store.import_jsonl(args.import_jsonl)
    if args.import_result:store.import_result(args.import_result,args.partition,args.target.read_text() if args.target else None)
    store.refresh()
    print(store.summary().replace('**',''))
    print('Datasets:',store.current)
    if args.prepare_only:return
    with tempfile.TemporaryDirectory(prefix='vlm-review-ui-') as cache:
        os.environ['GRADIO_TEMP_DIR']=cache
        demo,css=build_app(store)
        demo.launch(server_name='127.0.0.1',server_port=args.port,share=False,css=css,
                    allowed_paths=[],blocked_paths=[str(store.root)],inbrowser=False)


if __name__=='__main__':
    main()
