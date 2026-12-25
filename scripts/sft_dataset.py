"""Read approved exports, replay converter validation, and audit student supervision."""
import copy
import json
from pathlib import Path
import tempfile

from PIL import Image
from scripts.collect_data import digest, require, within
from scripts.convert_sft import convert
from scripts.vlm_adapter import prepare_inputs

SPLITS = ('train', 'validation', 'test')


def portable_path(root, value):
    path = Path(value)
    require(not path.is_absolute() and '..' not in path.parts, 'Expected portable data-root-relative path')
    return within(Path(root).resolve(), (Path(root) / path).resolve())


def validate_example(example, root):
    """Reuse the authoritative converter, including pixel/prompt/approval/split checks.

    Embedded approvals are portable; original whitespace of their source JSON files
    is not retained by JSONL. Compare every replayed field except those two byte hashes.
    The exported file bytes and canonical embedded approvals are separately frozen.
    """
    require(example.get('schema_version') == 1 and example.get('generated_output_schema_version') == 3,
            'Only approved Schema 3 exports are supported')
    for image in example['images']:
        path = portable_path(root, image['path'])
        require(digest(path.read_bytes()) == image['sha256'], 'Image checksum mismatch')
    provenance = example['provenance']
    require(isinstance(provenance.get('response_review'), dict), 'Explicit response approval required; pending candidates cannot train')
    source = portable_path(root, provenance['source_result']['path'])
    with tempfile.TemporaryDirectory(prefix='sft-replay-') as folder:
        review, split = Path(folder)/'review.json', Path(folder)/'split.json'
        review.write_text(json.dumps(provenance['response_review'], ensure_ascii=False))
        split.write_text(json.dumps(provenance['split_plan'], ensure_ascii=False))
        replay = convert(source, review, split, root, split=example['split'])
    for key in ('review_sha256', 'split_plan_sha256'):
        replay['provenance'][key] = provenance[key]
    require(replay == example, 'Export differs from approved converter replay')
    require(len(example['images']) == 2, 'Local SFT currently requires two ordered photographs')
    return example


def load_partitions(root, paths, snapshot_dir=None):
    """Resolve current symlink once; freeze exact JSONL bytes and reject leakage."""
    resolved = {s: portable_path(root, paths[s]) for s in SPLITS}
    # A GUI publication can switch current atomically; never mix versions.
    require(len({p.parent for p in resolved.values()}) == 1, 'Partitions must belong to one snapshot directory')
    dataset, provenance, locations, hashes, pairs = {}, {}, {}, {}, set()
    for split in SPLITS:
        raw = resolved[split].read_bytes()
        rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        require(bool(rows), f'Empty {split} partition')
        for row in rows:
            require(row['split'] == split, 'Export partition mismatch')
            validate_example(row, root)
            pair = tuple(image['sha256'] for image in row['images'])
            require(pair not in pairs, 'Equivalent image pair occurs more than once in approved exports')
            pairs.add(pair)
            group = row['physical_location_id']
            require(group not in locations or locations[group] == split, 'Physical location crosses partitions')
            locations[group] = split
            for image in row['images']:
                key = image['sha256']
                require(key not in hashes or hashes[key] == split, 'Image identity crosses partitions')
                hashes[key] = split
        dataset[split] = rows
        provenance[split] = dict(path=str(resolved[split].relative_to(Path(root).resolve())),
                                 sha256=digest(raw), count=len(rows),
                                 physical_locations=sorted({r['physical_location_id'] for r in rows}))
        if snapshot_dir is not None:
            destination = Path(snapshot_dir); destination.mkdir(parents=True, exist_ok=True)
            with (destination/(split+'.jsonl')).open('xb') as stream: stream.write(raw)
    return dataset, provenance


def input_messages(example, root):
    """Generation receives exactly system/user messages, never the accepted answer."""
    require([m['role'] for m in example['messages']] == ['system', 'user', 'assistant'], 'Unexpected dialogue roles')
    messages = copy.deepcopy(example['messages'][:-1])
    image_index = 0
    for message in messages:
        for block in message['content']:
            if block['type'] == 'image':
                row = example['images'][image_index]; image_index += 1
                require(block['path'] == row['path'], 'Image order differs from export')
                path = portable_path(root, block['path'])
                require(digest(path.read_bytes()) == row['sha256'], 'Image changed since snapshot')
                with Image.open(path) as source:
                    rgb = source.convert('RGB')
                    image = Image.frombytes('RGB', rgb.size, rgb.tobytes())
                block.clear(); block.update(type='image', image=image)
    require(image_index == len(example['images']), 'Missing image blocks')
    return messages


def target_text(example):
    return example['messages'][-1]['content'][0]['text']


def assistant_labels(input_ids, attention_mask, prefix_length, response_ids, image_token_ids):
    """Keep token IDs unshifted; CE pairs logits[t-1] with labels[t] exactly once."""
    import torch
    end = prefix_length + len(response_ids)
    require(input_ids.shape == attention_mask.shape and input_ids.shape[0] == 1, 'Expected one complete sequence')
    expected = torch.tensor(response_ids, device=input_ids.device)
    require(prefix_length > 0 and len(response_ids) > 1 and end <= input_ids.shape[1], 'Invalid response boundary')
    require(torch.equal(input_ids[0, prefix_length:end], expected), 'Response tokens differ at mask boundary')
    require(bool(attention_mask[0, :end].all()) and not bool(attention_mask[0, end:].any()), 'Truncation or unaccounted tokens')
    labels = torch.full_like(input_ids, -100)
    labels[0, prefix_length:end] = input_ids[0, prefix_length:end]
    for token in image_token_ids:
        require(not bool(((input_ids == token) & (labels != -100)).any()), 'Image tokens must be masked')
    require(bool((labels[attention_mask == 0] == -100).all()), 'Padding is supervised')
    return labels


def prepare_example(processor, example, root, device='cpu'):
    """Compare actual inference prefix, full chat template and decoded supervised span."""
    import torch
    messages = input_messages(example, root)
    prefix = prepare_inputs(processor, messages, 'cpu')
    prefix_text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    full_text = processor.apply_chat_template(messages + [example['messages'][-1]], tokenize=False, add_generation_prompt=False)
    target = target_text(example)
    terminator = '<|im_end|>'
    require(full_text == prefix_text + target + terminator + '\n', 'Unexpected student chat-template response boundary')
    # The template newline after im_end is formatting, not part of the response.
    images = [b['image'] for m in messages for b in m['content'] if b['type'] == 'image']
    inputs = processor(text=[full_text[:-1]], images=images, return_tensors='pt', truncation=False)
    inputs.pop('token_type_ids', None)
    length = prefix['input_ids'].shape[1]
    require(torch.equal(inputs['input_ids'][:, :length], prefix['input_ids']), 'Inference-prefix token mismatch')
    require(torch.equal(inputs['attention_mask'][:, :length], prefix['attention_mask']), 'Inference attention mismatch')
    for key in ('pixel_values', 'image_grid_thw'):
        require(torch.equal(inputs[key], prefix[key]), 'Inference visual-tensor mismatch')
    tokenizer = processor.tokenizer
    response = tokenizer.encode(target + terminator, add_special_tokens=False)
    visual_ids = tokenizer.convert_tokens_to_ids(['<|image_pad|>', '<|vision_start|>', '<|vision_end|>'])
    labels = assistant_labels(inputs['input_ids'], inputs['attention_mask'], length, response, visual_ids)
    decoded = tokenizer.decode(labels[labels != -100], skip_special_tokens=False, clean_up_tokenization_spaces=False)
    require(decoded == target + terminator and response[-1] == tokenizer.convert_tokens_to_ids(terminator), 'Supervised decode/terminator mismatch')
    inputs['labels'] = labels
    audit = dict(shapes={k:list(v.shape) for k,v in inputs.items()}, total_tokens=inputs['input_ids'].numel(),
                 supervised_tokens=len(response), masked_tokens=int((labels == -100).sum()),
                 prefix_tokens=length, image_grid_thw=inputs['image_grid_thw'].tolist(),
                 image_token_positions=int(sum((inputs['input_ids'] == t).sum() for t in visual_ids)),
                 supervised_decode=decoded, inference_prefix_parity=True, padding_masked=True,
                 truncation=False, terminator=terminator,
                 causal_alignment='logits at t-1 predict unshifted label at t; shift once in causal_loss')
    return {k:v.to(device) for k,v in inputs.items()}, audit
