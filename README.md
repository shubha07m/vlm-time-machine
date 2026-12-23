# VLM Time Machine

**Down the Live Memory Lane** — a private temporal visual reasoning system that
compares real photographs using their recorded dates and context. Offline VLM
inference produces evidence-linked explanations; the UI plays stored photographs
and captions without loading a model.

| Intended application | Example |
| --- | --- |
| Seasonal garden monitoring | Compare foliage across dated photographs. |
| Infrastructure monitoring | Describe visible construction changes across irregular observations. |
| Historical transformation | Compare distant observations while acknowledging viewpoint and date limitations. |

These are intended applications, not demonstrated domain-general capability. Valid
JSON can still contain incorrect observations. No student fine-tuning has run yet.

## Setup

```sh
conda env create -f environment-local.yml
conda activate vlm-time-machine
```

One local environment supports collection, inference, UI, approved SFT conversion
and upcoming training/reporting. Pins include Python 3.12.12, PyTorch 2.9.1,
Transformers 4.57.3, Pillow 12.0.0, Gradio 6.16.0, PEFT 0.18.0 and Accelerate
1.12.0. Apple MPS inference and local Chrome playback have been exercised; numeric
LoRA training and CUDA execution remain unverified. Keep the three original Conda
environments until their retirement is personally accepted. Future CUDA execution
uses shared code with a separately verified CUDA environment.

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

Historical Schema 1/2 analyses remain visible. Valid Schema 3 analysis takes precedence
for the same endpoints and input condition. Coverage distinguishes overall usable
analysis from Schema 3 analysis; it measures structure, not factual accuracy. The accepted
prototype currently preserves **143/209 overall** analyzed transitions, including
**3/209 under Schema 3**, with metadata and temporal profile ON.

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

[configs/collection.json](configs/collection.json) controls sources, configured scenes,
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

See the [collection plan](docs/data_collection_plan.md) for source limits and advanced
controls. The earlier 300-image request was not achieved; actual history and shortfalls
remain in PROGRESS.md.

## Offline inference

```sh
# Inspect exact model-visible text and image ordering; no model load.
python scripts/infer.py --sequence phenocam-harvard-2026 --start-index 0 \
  --image-count 2 --metadata on --temporal-profile on --inspect-inputs

# One cached-model attempt; saves the original response, including failures.
python scripts/infer.py --sequence phenocam-harvard-2026 --start-index 0 \
  --image-count 2 --metadata on --temporal-profile on --local-files-only
```

[configs/inference.json](configs/inference.json) selects checkpoint/revision, device,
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

Three matched two-image checks with the same Qwen3-VL-4B checkpoint, local MPS hardware
and photographs measured mean generation latency of **40.66 → 15.28 seconds (62.4%
lower)** and approximately **590 → 256 generated tokens**. Exact token means are
589.67 → 256.33, a **56.5% reduction** (about 56.6% using rounded counts). All three
new responses were structurally valid. Consolidated transition objects reduce repeated
output, simplify field semantics and leave bookkeeping to the application. This is a
measured inference-efficiency improvement on **three samples**, not established
reasoning-quality improvement.

Historical campaigns cannot resume under the new contract. Future collection-wide
inference requires a **new explicit name**; these commands are provided for later use:

```sh
python scripts/infer_campaign.py --campaign schema3-collection --plan-only
# Future execution only; not part of the schema-migration episode:
python scripts/infer_campaign.py --campaign schema3-collection
```

The same command resumes that campaign without repeating completed valid/invalid
attempts. Interrupted calls without a saved response are not automatically retried.
Historical coverage does not count as completed Schema 3 coverage.

## Review and prepare SFT

```sh
open data/training/t0_review/schema3/review.html
```

The new T0 review contains Harvard/train, Acadia/validation and admixpasture/test pairs,
original new-contract responses and proposed corrected targets. Everything remains
pending. The earlier Schema 2 review remains unchanged in the parent directory.

After explicit response and image-rights approval, the converter supports all partitions:

```sh
python scripts/convert_sft.py --result data/inference/episode015b-train.json \
  --review /path/to/approved-review.json --split-plan /path/to/split-plan.json \
  --split train --output data/training/t0/train.jsonl
```

Use `--split validation` or `--split test` with the corresponding reviewed record.
Exports preserve exact temporal-v4 text, image placement, aliases, portable paths,
accepted assistant JSON and provenance. Invalid teacher responses require independently
corrected, validated and human-approved targets; malformed raw text is never a label.
Historical prompts cannot be relabeled as Schema 3 supervision. No real approved
training dataset or trainer is supplied by this milestone.

The [training contract amendment](docs/training_contract.md) retains frozen V3.1's
LoRA methodology while updating the target and evaluation semantics. The next milestone
is the complete local one-train/one-validation/one-test, five-update mechanics check.

## Data and verification

```text
data/
  collected/manifest.json
  collected/images/          # Flat original files; stable canonical registry
  inference/                 # Immutable valid, invalid and historical results
  training/                  # Pending reviews and, only after approval, exports
```

Transfer the entire data root; paths also support `VLM_DATA_DIR`. Everything under
`data/` is Git-ignored. Images are referenced, not duplicated by SFT conversion.

```sh
python -m unittest discover -s tests -q
```

Milestone verification: **113 tests passed**, **488 protected artifacts unchanged**.
The current UI and frozen Schema 3 contract have been personally tested and accepted
by the user; supervision and image-rights approvals remain separate and pending.

See [ARCHITECTURE.md](ARCHITECTURE.md) for interfaces and the complete output example,
and [PROGRESS.md](PROGRESS.md) for measured outcomes and limitations.
