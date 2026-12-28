# User guide

[Project overview](../README.md) · [System design](../ARCHITECTURE.md) · [Training mechanics](training.md)

## Environment and collection prerequisites

```sh
conda env create -f environment-local.yml
conda activate vlm-time-machine
```

One local environment supports collection, inference, UI, approved SFT conversion
and local training/evaluation. Pins include Python 3.12.12, PyTorch 2.9.1,
Transformers 4.57.3, Pillow 12.0.0, Gradio 6.16.0, PEFT 0.18.0 and Accelerate
1.12.0. Apple MPS FP32/BF16 LoRA, checkpointing, full training, adapter reload and generation
are verified; CUDA execution remains unverified. The older environment specifications
are retained for historical rollback only.

A fresh clone contains code/configuration/docs, **not** the Git-ignored photographs,
analyses, approvals or model cache. Clone the repository into `vlm-time-machine`,
then run the setup commands from the repository root. With an authorized existing
collection, transfer the entire `data/` tree and run the UI; no model checkpoint is
needed for playback. Without a collection, the app shows an empty state. Collection
commands below perform network work and are optional, not part of UI startup.

```sh
# Existing collection elsewhere; photographs and metadata travel together.
export VLM_DATA_DIR=/absolute/path/to/data
python scripts/app.py
```

## Explore photographs

```sh
python scripts/app.py
```

Open **http://127.0.0.1:7860**. Select a physical place, then Play. Each place includes
all available active photographs, deduplicated by verified identity. Thumbnails and
the timeline select individual photographs; **Compare** opens the optional slider.
Advanced controls select original photograph groups or saved context/profile modes.
Refresh rereads the collection and results without writing data or running inference.

Good comparisons can crossfade. Limited, unsuitable or unknown comparisons use
conservative presentation. Crossfades are display effects, not reconstructed events.
Same-day or overlapping date precision is labeled as uncertain display order.
Missing or invalid analysis never prevents available photographs from displaying.
All AI claims remain visibly unverified; evidence and attribution are expandable.

Only valid **Schema 3** analyses enter normal playback. Historical Schema 1/2 files
remain immutable for research and never fill a missing or invalid current response.
With metadata/timing ON, the current collection has **190/209 valid**, **11 invalid**
and **8 chronology-unresolved** transitions. Other conditions select only saved
Schema 3 ablations. The default stays metadata ON / temporal profile ON.

Missing analysis, invalid current analysis and unresolved capture order have explicit
unavailable states. All available photographs remain visible. Coverage measures
structural validity, not factual correctness. Refresh only rereads existing data.

```sh
python scripts/app.py --coverage
python scripts/app.py --data-root /path/to/data --port 7860 --seconds 3.5 --crossfade 1
```

## Collect or preview

```sh
python scripts/collect_data.py --count 300
python scripts/collect_data.py --query "Kolkata India" --count 50
python scripts/collect_data.py --query "Park Street Kolkata Christmas" --count 20
python scripts/collect_data.py --query "India festivals" --count 100 --preview
```

Run one collector at a time. Counts cap **new observations**; they do not guarantee
yield. Preview makes metadata requests only. Repeat the identical command to resume
its frozen request; completed requests are no-ops. `--new-batch` deliberately begins
another matching request. HTTP 429 stops the affected provider; respect Retry-After.

[configs/collection.json](../configs/collection.json) controls sources, configured scenes,
queries, dates, sampling and request/storage limits. General discovery balances sources
and geographical coverage; arbitrary free-text search is not supported by every provider.
Commons uses bounded category/search APIs, Library of Congress uses supported catalogue
records, NPS/USGS uses Glacier repeat-photo blocks, and PhenoCam uses camera/midday
indexes. Provider availability, rights, date and comparability filters constrain yields.
Source/city names alone never justify a temporal pair. Site coordinates do not establish
photograph location or overlap. New images remain on training hold.

Preserve the reproducible fixed pilot:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

See the [collection plan](data_collection_plan.md) for source limits and advanced
controls. The earlier 300-image request was not achieved; the collection plan records source
limits and the completed collection.

## Offline inference

```sh
# Inspect exact model-visible text and image ordering; no model load.
python scripts/infer.py --sequence phenocam-harvard-2026 --start-index 0 \
  --image-count 2 --metadata on --temporal-profile on --inspect-inputs

# One cached-model attempt; saves the original response, including failures.
python scripts/infer.py --sequence phenocam-harvard-2026 --start-index 0 \
  --image-count 2 --metadata on --temporal-profile on --local-files-only
```

[configs/inference.json](../configs/inference.json) selects checkpoint/revision, device,
dtype, cache, image bounds, generation settings, input window and output directory.
The current checkpoint is Qwen/Qwen3-VL-4B-Instruct. Use `--device`, `--dtype`,
`--model-id`, `--revision` and `--data-root` to override compatible settings.
CPU/MPS/CUDA selection exists; only MPS has actual model verification here.

| Input condition | Flags | Model-visible context |
| --- | --- | --- |
| Default | `--metadata on --temporal-profile on` | Pixels, opaque aliases, order, dates/precision/qualifiers, location, adjacent elapsed days, selected-window profile. |
| Context only | `--metadata on --temporal-profile off` | Same raw context and instructions, without the profile block. |
| Images only | `--metadata off --temporal-profile off` | Pixels, aliases, asserted order and task contract. |

Profile ON with metadata OFF is rejected. Neither mode supplies prior judgments,
reference answers, source captions, coordinates, licensing, attribution or paths.
Visible timestamps/signage remain in pixels. Dates are application metadata, never
invented exact dates. Full-sequence profiles remain outside the model prompt.

**temporal-v4 / generated Schema 3 / result envelope 4** is the sole active contract.
The model returns only `transitions`: adjacent image evidence, suitability/limitations,
persistent elements, change presence/types, temporal interpretation, uncertainty and
caption. The application supplies versions, canonical references, profiles and runtime
provenance. Validation enforces structure and consistency, not visual truth. A confirmed
uniform blank frame is recorded as unusable without generation; dark informative frames
are not rejected by brightness. Decode/integrity failures stop input loading.

The completed `schema3-collection` campaign attempted 198 new transitions, with
187 valid and 11 invalid responses; three earlier valid Schema 3 results were reused.
The eight unresolved chronology pairs were skipped. See the
[inference benchmark](inference_benchmark.md) for measured efficiency and failures.

```sh
# Plan/freeze only; no model load or generation.
python scripts/infer_campaign.py --campaign schema3-collection --plan-only
# Execution/resumption is explicit and expensive; do not run to browse photographs.
python scripts/infer_campaign.py --campaign YOUR_NEW_CAMPAIGN_NAME
```

A new `--plan-only` campaign writes its frozen manifest and journal; it is not a
no-write preview. Use a new explicit name for an authorized new campaign. Saved campaigns bind their
configuration, contract, manifest and implementation; a changed implementation may
prevent resumption. Never edit an old journal to bypass that check. A compatible
resume does not repeat completed valid/invalid attempts; uncertain interrupted calls
are not automatically retried. Historical coverage is not current Schema 3 coverage.

## Review and prepare SFT

```sh
python scripts/review_sft.py
```

Open **http://127.0.0.1:7861**. The active pool has 180 candidates; 61 approvals export
40 train / 10 validation / 11 test examples. The three T0 approvals remain intact.
Review one image pair and its proposed answer at a time. Use partition/location/status
filters, Previous/Next, and the expandable target/evidence/provenance details. Set your
reviewer name and intended use once. **Approve & authorize use** validates the exact
target, images, prompt and physical partition, records your data-use authorization and
exports through the existing SFT converter. No manifest rights or teacher response is
rewritten. This records your authorization, not an independent legal determination.

Approve advances through pending examples; Reject excludes an example; Skip leaves it
pending. Edit Target opens the complete JSON editor; Save invalidates any prior approval.
Keyboard shortcuts outside text fields: **A** approve, **R** reject, **S** skip, **E** edit,
**←/→** navigate. For bulk approval, explicitly mark unchanged targets reviewed, select
them under Bulk approval, then approve the selection. Unreviewed selections are blocked.

Progress persists across restarts. Refresh revalidates approvals and removes blocked
examples from exports. The three files below always belong to one published snapshot:

```text
data/training/review/current/
  state.json             # Decisions, target checksums and audit history
  split-plan.json        # Physical-location-disjoint assignments
  reviews/               # Converter-eligible approval records
  train.jsonl
  validation.jsonl
  test.jsonl
```

Counts reflect approved exports: currently 40 train, 10 validation and 11 test examples. Approval never launches training. The `current` symlink
switches atomically; `versions/` retains current and previous snapshots for recovery.
Use the complete data root when relocating; image references remain data-root relative.

Import eligible two-image candidates without manual approval-file editing:

```sh
python scripts/review_sft.py --import-result data/inference/RESULT.json \
  --partition train --prepare-only
# Optional: --target /path/to/corrected-alias-target.json
python scripts/review_sft.py --import-jsonl /path/to/pending-schema3.jsonl --prepare-only
```

Imports are pending and idempotent. Invalid teacher responses may be corrected in the
editor, but their original text remains unchanged. Only exact temporal-v4/Schema 3
records are active. The earlier review materials are archived byte-for-byte under
`data/training/t0_review/historical_schema2/`; the static Schema 3 packet remains a
reference/import seed under `data/training/t0_review/schema3/`.

`--data-root` (or `VLM_DATA_DIR`) and `--port` are configurable. This is a trusted local
Mac/Linux application, not a shared authenticated service. Export validation establishes
structure, provenance and approval, not factual truth. Local training follows the
[training contract amendment](training_contract.md).

## Train and evaluate

The completed five-epoch experiments use the frozen 40/10/10 snapshot and original
pinned Qwen3-VL-2B checkpoint. Existing model cache, images and approved provenance
are prerequisites; a fresh clone cannot reconstruct private targets. All real study
runs use AMP off. Close unrelated accelerator jobs and retain the configured guards.

```sh
# Model-free validation of the frozen dataset and 50-update schedule.
python scripts/train_sft.py --config configs/sft_memory_experiment.json --check-data
# Reproduce the completed BF16 + gradient-checkpointing configuration.
python scripts/train_sft.py --config configs/sft_memory_experiment.json --set dtype=bfloat16
```

Training automatically freezes a new snapshot, measures baseline losses/predictions,
executes five epochs, saves adapters and validation losses per epoch, verifies frozen
weights and reloads the final adapter in a fresh process for evaluation. Artifacts go
under `data/training/runs/<timestamp>-<id>/`; previous runs are never overwritten.
Epoch 5 is primary. BF16 E4 and FP32 E3 were separately selected by validation loss.
The [training guide](training.md) contains A–D diagnostic commands, FP32 comparison,
masking/tensor details and measured memory/runtime. CUDA and real-model AMP are unverified.

The original `configs/sft_local.json` consumes all approved active exports dynamically;
`configs/sft_debug.json` is the historical T0 reference and `sft_local_40.json` is the
original FP32 experiment baseline. The original unoptimized 40/10/10 run was killed;
its configuration and artifacts remain preserved, not the recommended usage command.


## Data and verification

```text
data/
  collected/manifest.json
  collected/images/          # Flat original files; stable canonical registry
  inference/                 # Immutable valid, invalid and historical results
  training/                  # Human reviews, approved exports and independent SFT runs
```

Transfer the entire data root; paths also support `VLM_DATA_DIR`. Everything under
`data/` is Git-ignored. Images are referenced, not duplicated by SFT conversion.

```sh
python -m unittest discover -s tests -q
```

Run the complete offline regression suite after implementation changes. Dataset manifests and frozen snapshots preserve provenance and integrity checks.
The visualization UI and frozen Schema 3 contract have been personally tested and accepted
by the user; the 61 current approvals include all three original T0 targets.

See [ARCHITECTURE.md](../ARCHITECTURE.md) for interfaces and the output contract,
[training](training.md) and [evaluation](evaluation.md) for measured outcomes and limitations.

## Saved-result evaluation and retrospective analysis

These commands read existing artifacts; neither loads a VLM:

```sh
python scripts/evaluate.py --predictions data/training/runs/RUN/base_predictions.jsonl \
  --output /tmp/base-evaluation.json
python scripts/inference_benchmark.py
```

Use the exact prediction filename from the selected run (see [training artifacts](training.md#sustained-five-epoch-results)).
The benchmark requires both original campaign ledgers and their nominated result/image
files. It writes `data/benchmarks/schema-optimization.json`; optional `--plots DIR`
regenerates figures. A fresh clone alone cannot reproduce private raw-data measurements.

## Portability and troubleshooting

- Run commands at the repository root in `vlm-time-machine`. Keep dependencies pinned
  by `environment-local.yml`; do not mix the retired environment specifications.
- `VLM_DATA_DIR` or `--data-root` points to the **whole data root**, containing
  `collected/`, `inference/` and `training/`. Do not move isolated JSONL files or edit
  canonical image IDs to repair paths. Preserve the review snapshot symlink structure.
- Empty UI: verify `collected/manifest.json` and image files, then Refresh. A failed
  refresh retains the last usable snapshot. Unavailable analysis is not a missing photo.
- Missing ablation: choose Context + timing. Context options never run inference or
  fall back to another schema. Unknown/overlapping dates are not an established order.
- Inference/training need their pinned Hugging Face cached checkpoint. `--local-files-only`
  fails visibly if missing. UI and saved-result evaluation do not need model weights.
- The verified student is 2B / MPS with FP32 or BF16 loading and checkpointing. The
  controlled config enforces 40 GiB starting disk, 15 GiB running disk and 8 GiB
  available RAM. A precision/backend change is explicit; there is no silent fallback.
- An expired approval, changed source/target bytes or physical split conflict blocks
  export/training. Resolve it in the existing reviewer; never edit approval hashes.
- `configs/sft_debug.json` uses five updates on current exports. Use `configs/sft_local.json`
  for five epochs on all approved examples; review pending candidates first.
- Port occupied: use `python scripts/app.py --port 7862`. These are trusted local
  applications bound to loopback, not deployed authenticated services.


## Saved model comparison and unified evaluation

Launch `python scripts/app.py` and open **Model comparison** to browse saved predictions,
original dates, strict/normalized status, optional reference annotations and the aggregate
report. Selection never launches inference. Human semantic scores are saved separately
from training approvals. The [evaluation guide](evaluation.md) documents registry selection,
sequential benchmark execution, safe resume, report-only regeneration and metric denominators.


The campaign CLI requires `--campaign NAME` even for help; use
`python scripts/infer_campaign.py --campaign HELP_ONLY --help` to inspect inherited
inference options without creating a campaign. Bare `--help` currently reports the
missing campaign argument. This is a CLI usability limitation, not an inference failure.

## Downloadable saved-result demonstration

After installing `environment-local.yml`, run `python scripts/demo.py` from the repository.
It downloads the checksum-pinned `demo/samples-v2.zip` and opens the existing app at
http://127.0.0.1:7860. The default `.demo-data/v2` directory is separate from private `data/`.
Existing unrelated directories and changed sample files are rejected, never overwritten.
Use `--port 7861`, `--data-root /chosen/new/sample-directory`, or `--no-launch` as needed.
For offline installation from a clone: `python scripts/demo.py --bundle demo/samples-v2.zip`.
No pretrained weights, authentication or accelerator is needed for saved playback/comparison.

Three selected demonstrations contain seven photographs: Piegan Glacier 2015–2025,
Lincoln Memorial 1915–1917 (year precision, approximate alignment), and Acadia March
19–21, 2007. All five selectable forward comparisons, including Acadia March 19–21,
have completed Base 2B, BF16 E4 and Teacher 4B responses. The curated demo fixes
Context + timing to ON/ON and identifies these as precomputed results; private
collections retain the advanced ablation controls.

Completion is separate from schema validity and semantic correctness. Fourteen of
15 responses pass normalized Schema 3 validation. The original Piegan Base response
is displayed verbatim with its 208-character interpretation / 200-character limit
failure and an unsupported glacier-advance caveat. Other questionable labels remain
visible. No approved training targets or aggregate benchmark are shipped.
[Credits and provenance](../demo/SOURCES.md) document attribution and limitations.
These selected demonstrations are not representative benchmark evidence.

The versioned default leaves an existing `.demo-data/v1` and private collections
untouched. For an explicitly published development release, `--ref dev` selects the
GitHub dev download while still enforcing the local bundle checksum; the default
uses main. An unpublished or mismatched remote bundle fails rather than using v1.

## Published validation-selected adapter

The [BF16 E4 LoRA adapter](https://huggingface.co/shubha07m/vlm-time-machine-qwen3-vl-2b-lora)
is separate from the saved-result demo. Its model card provides exact base revision,
loading commands, checksums, evaluation scope and Apache-2.0 licensing/third-party notices.
New inference requires the pinned base-model weights and compatible hardware; downloading
this adapter is not necessary for the demonstration. Original software remains MIT licensed.
