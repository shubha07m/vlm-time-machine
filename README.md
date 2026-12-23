# VLM Time Machine

**Down the Live Memory Lane** — a private, context-aware temporal visual reasoning
system for exploring real photographs of places over time.

Offline VLM inference produces image-linked explanations and captions. A shared
calendar profiler describes the observations' timing; the model separately predicts
what kind of transformation the photographs support. The interactive UI reads saved
results and real images without loading a model during playback.

| Intended application | Example input and question |
| --- | --- |
| Seasonal garden monitoring | Four photographs across a year: what foliage changes are visible, and what remains uncertain? |
| Infrastructure construction monitoring | Twenty photographs across a month: which construction stages are actually observed? |
| Historical transformation | A few photographs decades apart: what built or cultural changes are supported despite gaps and different viewpoints? |

These are illustrative applications, **not verified domain-general capability**.
Cached Qwen3-VL-4B checks include forest, weather, glacier, construction-era and
festival-street photographs. Some outputs fail JSON validation; valid responses can
still contain unsupported claims. Training, teacher selection and formal evaluation
remain future work.

## Local environment

Use one local environment for collection, inference, visualization, approved conversion
and upcoming training/reporting work:

```sh
conda env create -f environment-local.yml
conda activate vlm-time-machine
```

The verified ML pins remain unchanged. Gradio 6.16.0 / client 2.5.0 share
huggingface-hub 0.36.0 with Transformers 4.57.3; the previous Gradio 6.34.0 requires
an incompatible Hub version. PEFT 0.18.0, Accelerate 1.12.0 and Matplotlib 3.10.8
are installed and import-tested. Training/backward execution remains unverified.
The UI still runs on CPU and loads no VLM even though ML packages are available.

Verified on Apple M4 Max/macOS: all103 regression tests, collection loading, cached
MPS inference and actual Chrome playback/selection/refresh pass.

The three original environments and their YAML files remain available for rollback
until user acceptance. Do not update or remove them as part of routine setup.
A future RunPod environment will use compatible CUDA wheels with the same core
application pins and shared code; the local YAML is not a CUDA lockfile.

## Open the Time Machine

```sh
conda activate vlm-time-machine
python scripts/app.py
```

Open **http://127.0.0.1:7860**. The application binds to loopback with sharing disabled.
Pins: Python 3.12.12, Pillow 12.0.0 and Gradio 6.16.0.

1. The strongest available demo opens automatically. Select another **place** to
   see all its active photographs, including photographs outside internal sequences.
   Each selector entry shows unique photo count, analyzed adjacent transitions and
   complete/partial/pending status for the selected analysis condition.
2. Click **Play** for a chronological single-photograph journey. Dates, photo counter,
   timeline and saved transition captions stay synchronized. Click a thumbnail or
   scrub the timeline to pause at a photograph; Play resumes from there.
3. Choose **Compare** for the optional before/after slider. Suitable pairs crossfade
   in playback; limited, unsuitable, ambiguous or unknown pairs switch conservatively.
4. Expand **Advanced** only to select an original internal group or another saved
   context/profile condition. Default playback includes the entire physical place.
5. **Refresh collection** rereads the data and results without writing to them.

The current local demo report identifies **Sperry Glacier** as the complete primary
example. **Alley Pond** and **Acadia** provide longer daily timelines with available
analysis and explicit gaps/limitations. **Eiffel Tower** has partial analysis, with explicit fallback for its remaining gap. Selection depends on the results in your data root; no
location is hardcoded as the startup choice. See the local
`data/inference/demo_report.json` for the original visual-review notes, and
`data/inference/campaigns/episode014/report.md` for the latest collection-wide coverage.
New structurally complete timelines include amoladeras7, Jackson Glacier and Piegan
Glacier; these are not yet fully reviewed for factual accuracy.

Coverage means validated saved analysis for exact **adjacent canonical endpoints**,
not factual approval. Shorter groups may be fully analyzed while their larger place
journey is incomplete. Detailed evidence, attribution and settings stay collapsed;
material limitations and unverified-AI labels remain visible. Window interpretations
remain scoped to their exact analyzed photographs. Invalid output is never used as
an explanation; missing analysis never prevents image viewing.

Verified identical image bytes appear once within a place. Original records and
sequence memberships remain unchanged. Same-day/overlapping dates are labeled as
uncertain display order; unknown dates appear last without an invented capture order.
Thumbnail/timeline spacing is ordinal, not proportional to elapsed time. Crossfades
are display effects between real photographs, not reconstructed events. Reduced-motion
preferences disable blending.

```sh
python scripts/app.py --data-root /path/to/data --port 7860 --seconds 3.5 --crossfade 1
python scripts/app.py --coverage
```

The coverage command prints every physical location and inference condition without
launching a server or model. Default playback holds each photo for3.5 seconds and
crossfades suitable pairs for1 second. Root precedence: CLI, `VLM_DATA_DIR`, then
`data`. Stop with Ctrl+C. Runtime caches are temporary and outside the data root.
Large collections increase identity-verification, decoding and in-memory image costs.
This is a local prototype, without uploads, exports, live inference or deployment.

## Collect or preview

Collection remains CPU-only within the unified environment:

```sh
conda activate vlm-time-machine
python scripts/collect_data.py --count 300
python scripts/collect_data.py --query "Kolkata India" --count 50
python scripts/collect_data.py --query "Park Street Kolkata Christmas" --count 20
python scripts/collect_data.py --query "India festivals" --count 100 --preview
```

**Run one collector at a time.** Preview makes metadata requests only, writes
nothing and reports sources searched/skipped, proposed places/sequences, geography,
budgets and shortfalls. Counts are maximum **new observations**, not promised yields.
The earlier 300-image request added 23 observations, with a 277-image shortfall;
provider availability and filters still constrain collection.

Repeat the identical command to resume its frozen request. Verified existing images
are reused; completed requests are no-ops. Use `--new-batch` deliberately for another
matching request. Successes survive partial failures. HTTP 429 stops that provider
and reports Retry-After; do not bypass restrictions.

[configs/collection.json](configs/collection.json) controls sources, physical scenes,
queries/tags, dates, sampling and budgets. Defaults require two observations per
proposed sequence and cap known physical locations at 12 stored photographs.
A future 20-photo monitoring request needs the existing location/selection limits
adjusted deliberately. Optional CLI flags include `--source`, `--start-date`,
`--end-date`, `--interval-days`, `--images-per-location`, `--max-locations`,
`--max-requests`, `--max-data-bytes`, `--max-download-bytes` and `--data-root`.

Queries match configured physical subjects and provider coverage, not arbitrary
semantic search. India/Kolkata/West Bengal remains a priority alongside global
coverage. City/event labels never justify grouping unrelated images as one scene.

| Source | Supported discovery | Main limits |
| --- | --- | --- |
| Wikimedia Commons | Category/search API for configured subjects | Own-work CC/date/subject checks; busy search and nonrecursive categories. |
| Library of Congress | Harris & Ewing catalogue/item API | Exact source years, bounded collection coverage. |
| NPS/USGS | Published Glacier repeat-photo blocks | Specific supported page layout and credited comparison blocks. |
| PhenoCam | Camera catalogue and midday indexes | Natural/seasonal coverage, camera/year grouping and rate limits. |

Dates retain source precision; upload dates never replace capture dates. Candidate
sequences are metadata-grouped, not visually verified. Site coordinates do not prove
photograph location or visual overlap. Source narratives and their provenance are
stored separately and excluded from inference. New images remain on training hold.
The reproducible fixed pilot remains:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

See the [collection plan](docs/data_collection_plan.md) for source and pilot details.

## Portable data

```text
data/
  collected/
    manifest.json       # Growing schema-2 registry, storage version 1
    images/             # Flat, stable SHA-256 filenames; original bytes
  inference/            # Unique saved results, including failed attempts
  training/             # Created only for genuinely approved conversion
```

Transfer the entire data root. `collect_data.load_observations()` loads validated
RGB images and metadata, preserving explicit sequence order. `resolve_image()` and
`result_registry()` resolve canonical IDs and verified historical path relocations.
Historical result files need no rewriting. Do not add derived temporal fields to
original image records; profiles are computed downstream. Existing migration tooling
is documented in [ARCHITECTURE.md](ARCHITECTURE.md#migration-and-historical-references).

## Offline VLM inference

```sh
conda activate vlm-time-machine
python scripts/infer.py --list-sequences
python scripts/infer.py --sequence phenocam-harvard-2026 --image-count 4 --inspect-inputs
python scripts/infer.py --sequence phenocam-harvard-2026 --image-count 4 --local-files-only
```

`--local-files-only` requires an existing cached checkpoint and prevents downloads.
Without it, a fresh installation may download the configured checkpoint. The default
is `Qwen/Qwen3-VL-4B-Instruct`, revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`. Core pins: PyTorch 2.9.1,
torchvision 0.24.1, Transformers 4.57.3, huggingface-hub 0.36.0, tokenizers 0.22.1,
safetensors 0.7.0, NumPy 2.3.5, Python 3.12.12 and Pillow 12.0.0.

[configs/inference.json](configs/inference.json) controls checkpoint/revision,
device/dtype/cache, pixel limits, generation, data root, manifest, sequences,
window and output directory. Compatible dense Qwen3-VL checkpoints need configuration
changes; other families need a verified adapter. Only this 4B checkpoint is tested.

`--start-index` is zero-based; `--image-count` accepts 2–21 contiguous observations.
Repeat `--sequence` for multiple sequences; `--sequence all` selects one configured
window per sequence, not every adjacent pair. Two- and four-image generation is
exercised; larger windows have structural tests but unverified runtime feasibility.

### Resumable collection-wide analysis

Use a named campaign to freeze missing adjacent pairs across the same physical-place
journeys used by the UI. Planning loads no model; execution requires cached weights:

```sh
python scripts/infer_campaign.py --campaign my-analysis --plan-only
python scripts/infer_campaign.py --campaign my-analysis
```

Repeat the identical execution command to resume. The runner enforces temporal-v3,
context/timing ON and local files only, reuses valid saved analysis, and loads one
model for the pending pairs. It attempts each pair once, including failures; an
interrupted in-flight call without a saved response is recorded and not repeated.
Overlapping/unknown capture order is skipped. The campaign snapshot, progress and
coverage summary live in `data/inference/campaigns/my-analysis/`; results remain
individual files in `data/inference/`. Refresh the UI to discover new valid analysis.

Cross-group physical-place windows retain explicit derived scope and original
memberships without changing the manifest. These and invalid teacher responses are
preserved for future curation; the current SFT converter rejects them. All campaign
results are **unapproved candidate supervision**, regardless of JSON validity.
Campaign exit0 means the run finished, not that every response is valid.
Campaign locking is tested on macOS; Windows execution is not supported by its
POSIX file lock. Existing single-window inference remains available separately.

### Context and timing controls

| Condition | Flags | Model-visible information |
| --- | --- | --- |
| Context + timing (default) | `--metadata on --temporal-profile on` | Pixels, aliases, order, dates/precision/qualifiers, location, adjacent elapsed days, selected-window profile and task/contract. |
| Context only | `--metadata on --temporal-profile off` | The same raw context, elapsed days and instructions, without the additional profile block. |
| Images only | `--metadata off --temporal-profile off` | Pixels, aliases, asserted order and task/contract. |

The config's profile `auto` enables it only for metadata ON with temporal-v3, so
`--metadata off` alone still works. Explicit profile ON with metadata OFF is rejected.
Inspect any condition by appending `--inspect-inputs`; this loads images but no model.

Full-sequence and selected-window profiles remain distinct. Only the window profile
reaches the model. Exact nominal calendar duration needs complete day-precision dates;
partial dates produce bounds, missing dates leave complete duration unavailable.
Zero and negative adjacent gaps remain visible. Sampling regularity uses a documented
10% heuristic, not a scientific claim or a transformation label. No temporal-scale
category is supplied. A and B differ only by the added profile block, so their
comparison tests supplied computation, not removal of date information.

Both modes exclude prior judgments, reference answers, source descriptions, coordinates,
licensing, attribution, canonical IDs and filenames. Fresh RGB copies remove image
metadata; timestamps/signage already visible in pixels remain visible.

The default `temporal-v3` harness requests image-linked evidence and observed pattern
before one primary transformation category. This is a design hypothesis, not proven
better reasoning. Uncertainty remains in `uncertainties`, comparison limits in
`pair_suitability`. Duration should influence reasoning, not dictate conclusions.

New results use envelope 3/output schema 2 and preserve both profiles, exact capture
snapshot/hash, computation/harness identities, model revision, effective mode, exact
messages, raw response and canonical references. Invalid output is retained and never
silently repaired. Exit 0 means structural validity, not factual approval; exit 1
indicates configuration/runtime/output failure. Model initialization failures occur
before a result is saved. `--harness temporal-v2 --temporal-profile off` retains the
original envelope-2/output-1 task; its source and identity remain frozen.

Automatic device selection is CUDA → MPS → CPU. Explicit unavailable backends fail.
Automatic dtype is float32 on CPU, float16 on MPS, and supported bfloat16 or float16
on CUDA. Override with `--device` / `--dtype`; configure `--min-pixels`, `--max-pixels`,
`--max-new-tokens`, `--attention` and `--no-use-cache` for memory/runtime trade-offs.
The whole model must fit one device: no sharding, offload, quantization or OOM recovery.
Real inference is verified on Apple M4 Max / macOS / MPS float16 SDPA. CPU/CUDA
execution, other dtypes/checkpoints and local training remain unverified. Linux
installation may need an appropriate PyTorch CPU/CUDA wheel index; the environment
is versioned, not a complete cross-platform lockfile.

## Approved SFT conversion

The converter is implemented; training and real dataset generation are not.
Use the unified environment for a genuinely reviewed record (placeholder paths):

```sh
python scripts/convert_sft.py --data-root data --result data/inference/RESULT.json --review data/training/reviews/RESULT.json --split-plan data/training/location-splits.json --output data/training/EXAMPLE.jsonl
```

It requires a human response review bound to the exact result checksum, approved
per-image training rights and a physical-location train/validation/test split plan.
Current unapproved results cannot be converted. See the
[review and split contracts](ARCHITECTURE.md#approved-record-conversion).

Both v2 and v3 are supported with exact harness identities. Saved prompts, context,
aliases and image placement are verified and copied exactly. The assistant target
is the accepted **alias-based** JSON; curated v3 targets retain evidence-first field
order. Accepted text is never reordered automatically. Images are referenced by
portable relative paths, not duplicated. The JSONL message structure remains schema 1;
the selected student's processor owns tokenization and tensors. Prompt parity does
not promise identical tokenization across model families.

## Verify and continue

```sh
conda activate vlm-time-machine
python -m pip check
python -m unittest discover -s tests -v
```

Immediate next milestone: **local toy multimodal LoRA SFT**, with verified PEFT/MPS
compatibility, assistant-only loss, gradients, parameter updates and adapter
save/reload before GPU execution. No training capability is claimed yet.

Stronger teacher assessment, reviewed supervision and a dedicated independent
evaluation framework follow literature/public-benchmark investigation. See
[architecture](ARCHITECTURE.md) and [development history](PROGRESS.md) for decisions
and limitations. Transformers/PyTorch remains the core stack; production deployment,
GitHub Actions and vLLM are later work.
