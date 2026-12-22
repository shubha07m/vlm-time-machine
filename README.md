# VLM Time Machine

Down the Live Memory Lane

A visual reasoning application for understanding changes
between observations of a place over time.

The project combines a user-accessible VLM application
with a continuous post-training and evaluation workflow.

## Status

The private Gradio UI is accepted as the first functional P0 prototype after the
user launched and inspected Harvard Forest and Victoria Memorial. Unified diversified
collection, configurable offline inference and approval-gated SFT conversion are
implemented; training and formal evaluation remain planned.

Verified collection: **49 images, 11 locations, 18 temporal sequences**, approximately
**20 MB**. Sources: Wikimedia Commons 20, PhenoCam 12, NPS 12 and Library of Congress 5.
The 300-new-image request added 23 observations to the existing 26: **277 shortfall**,
not a completed 300-image campaign. Provider rate limits, busy search, bounded
discovery and date/rights/subject filters constrain yields; see the collection plan.
Many pairs still lack saved analysis and need additional offline inference for
complete AI-guided playback. No real training dataset has been created.

## Product Vision

Explore how real places have changed over time through
an interactive visual timeline and an AI visual guide.

The application combines temporal visual reasoning
with lightweight media visualization using real,
chronologically ordered observations.

Qwen3-VL-4B-Instruct is the initial inference checkpoint. Offline VLM inference
precomputes image-linked temporal JSON: what remains, what changes, evidence,
uncertainty and captions. Contextual dates/location are enabled by default and can
be disabled. The application preserves complete trusted metadata separately.
The timeline reads these saved results without live model calls during playback.
Initial visualization scope: before/after slider, scrubbable timeline, contextual
captions and deterministic slideshow. Narration is a future extension;
video-generation training is outside the current scope.

The initial prototype is private. Future post-training will primarily use
teacher-generated multimodal supervision and smaller-model SFT, with reviewed
corrections as an additional option; real-user feedback is not required. Exact
teacher/student checkpoints await practical testing. Training is not implemented yet; the first local visualization prototype is available.

## Open the Time Machine

Use the dedicated CPU-only UI environment, separate from inference:

```sh
conda env create -f environment-ui.yml
conda activate vlm-time-machine-ui
python scripts/app.py
```

Open **http://127.0.0.1:7860**. Pins: Python 3.12.12, Pillow 12.0.0 and Gradio
6.34.0. The environment contains neither PyTorch nor Transformers and needs no
checkpoint, GPU or live VLM calls. Installation needs network access; ordinary
local playback does not. The UI binds to loopback with public sharing disabled.

Search for a place/sequence, then use **Explore** to choose two dates and compare
photographs. **Playback** follows the chronological timeline with play/pause and
scrubbing. Default timing holds each photograph for 3.5 seconds, with a one-second
crossfade when the saved comparison is good. Both timings are adjustable under
Playback timing, or at launch:

```sh
python scripts/app.py --data-root /path/to/data --port 7860 --seconds 3.5 --crossfade 1
python -m unittest discover -s tests -v
```

`--data-root` overrides `VLM_DATA_DIR`, otherwise `data` is used. **Refresh collection**
reads newly saved sequences/results and retains your selected sequence when present;
it stops/reinitializes playback. You can keep a collector running in another terminal.
The UI only reads the data directory. Display copies are encoded in memory; runtime
caches stay in a temporary directory outside the repository/data and are removed on
normal shutdown. Stop the UI with Ctrl+C.

Comparable pairs use a draggable reveal and real browser crossfade. Limited,
unsuitable or unknown pairs use separate photographs and comparison limitations.
Images fit their display areas without stretching; no geometric registration is
performed. Crossfades are labeled display effects, not captured motion or evidence
of what happened between exposures. Reduced-motion preferences disable blending.
The timeline has one stop per observation, labeled with the recorded capture date;
spacing is ordinal, not proportional to elapsed time. Year/month precision stays intact.

**Context ON / OFF** selects existing saved analysis for that metadata mode; it
never reruns inference. Captions/reasoning match exact canonical transition endpoints.
Missing transitions show **Analysis not yet available**, while photographs remain
browsable. Invalid, inconsistent or unresolved result files are hidden with a notice.
The latest valid saved result per pair/mode is used. AI captions, evidence and
suitability remain visibly **not human-verified**; structural validity is not factual
approval. Source dates, credits and license links come from the registry. Historical
results resolve through the same compatibility mechanism used by SFT conversion.

Verified in local desktop Chrome and a 390px mobile viewport on macOS. Safari/Firefox,
other operating systems and large collections are untested. Selection/refresh decodes
a sequence on CPU; playback then runs locally in the browser. Long sequences and many
saved results may increase initial loading time. No uploads, editing, exports or
online deployment are provided.

## Install and activate the collector

Install Conda first if unavailable. From the repository root:

```sh
conda env create -f environment-collection.yml
conda activate vlm-time-machine-data
```

The dedicated CPU-only environment pins Python 3.12.12 and Pillow 12.0.0.
No existing model, VLM environment or GPU installation is required. The environment
file uses conda-forge; transitive packages resolve for the platform. Verified on
macOS Apple Silicon; Linux-compatible code/environment, Linux execution untested.
Internet access and free space for Conda plus the small dataset are required.
If activation is unavailable in the shell, run `conda init`, then reopen it.

## Collect or preview

Use one growing dataset and one central [configuration](configs/collection.json):

```sh
python scripts/collect_data.py --count 300
python scripts/collect_data.py --query "Kolkata India" --count 50
python scripts/collect_data.py --query "Park Street Kolkata Christmas" --count 20
python scripts/collect_data.py --query "India festivals" --count 100 --preview
```

`--count` is the maximum **new observations** for a request, not a promised yield or
replacement dataset size. Preview makes metadata requests only and writes nothing.
It reports searched/skipped sources with reasons, candidate places/dates/sequences,
geographical coverage, counts, discovery requests, estimated image requests, byte
ceilings, shortfalls and limitations. Candidate pairs are metadata-grouped, not
visually verified. No additional image campaign was run during this migration.

Run the same command to resume its embedded frozen request. Completed observations
are verified and skipped without rediscovery. Once complete, the same command is a
no-op; use `--new-batch` deliberately to seek further observations, excluding stored
IDs. A changed query/count creates a separate request inside the same manifest.
Partial successes survive failures; a failed image is retried on resumption.
Run one collector at a time. No scheduler or concurrent-writer support.

Defaults: at least two new observations in each proposed temporal sequence, at most
12 stored photographs per known physical location, and best-effort balancing by
source then country among eligible candidate groups. Historical locations already
over the cap are preserved but receive no further additions. A request too small
for a complete pair returns a shortfall. Storage, transfer, timeouts, retries and
separate discovery budgets remain bounded; discovery leaves capacity for image
retrieval. Summaries distinguish discovery and download requests. HTTP 429 stops
that provider and reports Retry-After; do not bypass it.

Advanced controls live in configs/collection.json: date range/interval, subjects and
tags, source coverage, request/byte limits, maximum locations and images per location.
Optional overrides include `--source commons,loc` (or `all`), `--start-date`,
`--end-date`, `--interval-days`, `--images-per-location`, `--max-locations`,
`--max-requests`, `--max-data-bytes`, `--max-download-bytes`, geographic preferences
and `--data-root`. Root precedence: CLI, `VLM_DATA_DIR`, configured default `data`.
The fixed pilot configuration and command remain reproducible:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

This command preserves its original 24-observation membership and adds/reuses those
observations in the same registry; it never discards other collected observations.
The [original collection plan](docs/data_collection_plan.md) retains pilot details.

## Sources and diversity

Geographical, cultural and visual diversity is primary, with India / Kolkata /
West Bengal prioritized alongside global historical, urban, architectural,
infrastructure, cultural/event and natural/seasonal scenes. PhenoCam is one source.

Queries match **configured physical scenes and coverage tags**, not unrestricted
semantic search. "Kolkata India" selects named Kolkata scenes; "India festivals"
selects configured festival-related places; a city/event never becomes one image
bucket. Add scenes/tags/categories to the central config without listing photo IDs
or dates. Unmatched queries return explicit shortfalls. Geographical labels are
configured coverage, not verified per-photo geocoding; unknown remains unknown.

| Source | Implemented discovery | Limitations |
| --- | --- | --- |
| Commons | Official category/search API for matching named subjects; strict own-work CC photo/date/revision checks | Kolkata category discovery verified; search can return busy errors. No recursive categories or automatic place disambiguation. |
| LOC | Harris & Ewing search/item API for configured subjects | Exact catalogue years only; not arbitrary LOC collections or a general international search. |
| NPS/USGS | Published Glacier National Park comparison blocks | Only compatible page layout and agency-credited captions; no arbitrary free-text archive search. Views of one glacier share a location cap. |
| PhenoCam | Bounded camera catalogue and midday indexes | Natural/seasonal queries or general collection; no arbitrary urban/festival search. Rate limiting remains possible. |

Archive sampling uses non-overlapping source date intervals and minimum day gaps;
PhenoCam retains a nearest-date grid and camera/year groups. Upload dates never
replace capture dates, and year/month precision is never fabricated into days.
Source descriptions are kept in `contextual_text`, with provenance, text-rights
evidence and uncertainty. They remain separate from reference answers and excluded
from both inference metadata modes. Wikidata/Wikipedia and Indian archives remain
researched leads; no unsupported connector or background injection was added.
Park Street before/during Christmas and Durga Puja transformations remain discovery
goals, not verified before/after examples. Every new image remains on training hold.

## Unified data and historical compatibility

```text
data/
  collected/
    manifest.json
    images/             # Flat SHA-256 filenames; original image bytes
  inference/            # Unique saved model results
  training/             # Created only when approved conversion needs it
```

The growing schema-2 manifest (`storage_version: 1`) contains observations,
locations, sequences, rights, source context, embedded collection requests and
migration provenance. Equal verified bytes share a file; distinct observation IDs
are retained. Transfer this data root as one portable unit. No source, city or
campaign directories are needed.

Migration consolidated **33 photographs**: 26 collected observations and seven
validation-only records whose original date/status semantics remain preserved.
The latter include three Digitraffic frames with unknown capture times; migration
did not make them eligible temporal/training examples. Thirteen sequences and 17
legacy-ID aliases are available. The old contact-sheet PNG is preserved as a flat
artifact; original HTML/manifests/plans and other legacy documents are archived
exactly inside the manifest. Existing inference JSON files were not rewritten.

For another copy of an old-format dataset, migration is offline:

```sh
python scripts/migrate_collection.py --data-root data             # Inventory only
python scripts/migrate_collection.py --data-root data --apply      # Copy, verify, publish
python scripts/migrate_collection.py --data-root data --apply --retire
```

Retirement removes only inventoried originals after replacement/archive verification.
Conflicts stop migration; originals remain until verified. Interrupted copying can
resume. New collection refuses an unmigrated registry rather than silently mixing
layouts. Historical consumers use `collect_data.resolve_image(data_root, image_id)`;
`result_registry(result, data_root)` additionally validates historical observation
metadata and recorded relocations. The SFT converter uses this same mechanism.
Old literal file paths may no longer exist: resolve canonical IDs, not old folders.

## Load observations and test

From Python in the repository root, after collection:

```python
from scripts.collect_data import load_observations

bundle = load_observations(
    "data/collected/manifest.json", sequence_id="phenocam-harvard-2024"
)
# Or: load_observations(..., location_id="harvard")
images = [item["image"] for item in bundle["observations"]]  # RGB Pillow images
metadata = [item["metadata"] for item in bundle["observations"]]
```

The bundle includes location and sequence/review metadata. The loader verifies
paths, decoding and checksums. IDs and partial capture dates remain stable;
viewpoint alignment is provisional, not measured ground truth. All collected
images remain on training hold. Images alone are not supervised training examples.

```sh
python -m unittest discover -s tests -v
```

All 65 automated tests pass, including unified storage, migration/relocation,
query routing, balanced group limits, request reservation, interrupted resumption,
unchanged metadata routing and historical SFT prompt parity. Actual migration and
input-inspection results are recorded in PROGRESS. Source availability, uncertain
dates and differing viewpoints still produce explicit shortfalls; there is no
automatic training-rights approval or formal evaluation framework.

## Install and run offline VLM inference

Use the separate, versioned inference environment from the repository root:

```sh
conda env create -f environment-inference.yml
conda activate vlm-time-machine-inference
python scripts/infer.py --config configs/inference.json --metadata on
```

List and inspect any source through the same inference runner:

```sh
python scripts/infer.py --list-sequences
python scripts/infer.py --sequence phenocam-harvard-2024 --metadata on --inspect-inputs
python scripts/infer.py --sequence commons-victoria-memorial-kolkata --metadata off --inspect-inputs
python scripts/infer.py --sequence commons-victoria-memorial-kolkata --metadata on --local-files-only
```

`--sequence all` selects all registry sequences; use input inspection before a larger
inference batch. Repeated `--sequence` selects an explicit subset. Listing/inspection
loads no model. The default command processes the first adjacent pair from Harvard 2024, Grinnell
and Eiffel, loading the model once. It uses the existing `load_observations()` and
`data/collected/manifest.json`; copy the unified data root when relocating.
Results are unique JSON files under Git-ignored `data/inference/`; the command
prints their paths. Exit 0 means all outputs passed structural validation; exit 1
means configuration, runtime or output failure. No automatic prompt retry or repair.
Raw responses and invalid parsed results are retained; only valid results have
canonical-ID `output`. Read `status` and `validation` before consuming a result.
Model initialization errors print to stderr before a result exists.

Pins: Python 3.12.12, Pillow 12.0.0, PyTorch 2.9.1, torchvision 0.24.1,
Transformers 4.57.3, huggingface-hub 0.36.0, tokenizers 0.22.1,
safetensors 0.7.0 and NumPy 2.3.5. Other transitive packages resolve at installation;
this is a versioned environment, not a full cross-platform lockfile.
[Qwen's official checkpoint](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)
and [versioned Transformers implementation](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/qwen3_vl)
were checked before installation. The config pins revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`. Weights require about 8.9 GB disk;
allow additional room for environment, downloads and runtime memory. Inspect free
space and compatible caches before installing on another machine. A fresh install
works without pre-existing weights; only the selected checkpoint is downloaded.

`cache_dir: null` uses the normal Hugging Face cache/environment settings, reusing
compatible files. Set `--cache-dir /path/to/hub` (or `HF_HOME`) for another disk;
use the same cache to avoid duplicate downloads. After the first download:

```sh
python scripts/infer.py --metadata on --local-files-only
python scripts/infer.py --metadata off --local-files-only
python scripts/infer.py --metadata on --inspect-inputs
python scripts/infer.py --metadata off --inspect-inputs
python scripts/infer.py --sequence phenocam-harvard-2024 --start-index 0 --image-count 2
python scripts/infer.py --sequence commons-eiffel-tower --start-index 1 --image-count 2
python scripts/infer.py --sequence phenocam-harvard-2024 --image-count 4 --max-new-tokens 2400
python -m unittest discover -s tests -v
```

Longer contiguous windows are supported (2–21 images), but actual model validation
in this episode uses pairs only. `--start-index` is zero-based; windows that exceed
a sequence fail before model loading. Repeat `--sequence` to select several.
`--inspect-inputs` loads and validates the images and prints the exact permitted
text/order with image dimensions, without importing PyTorch or loading a model.

## Configuration and backends

[configs/inference.json](configs/inference.json) is the complete readable config.
CLI overrides include model ID/revision, adapter, device/dtype, cache, pixel limits,
generation settings, metadata mode, manifest, sequence/window, root/output and harness version.
Run `python scripts/infer.py --help` for flags, including `--no-use-cache` and
`--do-sample`. Root precedence: `--data-root`, `VLM_DATA_DIR`, config. Relative
manifest/output paths resolve under that root; the output directory must be below
it. Config and explicit data-root/cache paths resolve from the working directory.
External data roots must also be kept outside Git. Observation paths in saved
results remain relative to the original manifest directory, not the result file.

Switch compatible **dense Qwen3-VL** checkpoints with `--model-id` and `--revision`
or equivalent config edits. Use a checkpoint-specific revision: the 4B commit hash
cannot identify another repository. The adapter checks `model_type=qwen3_vl`;
MoE and other model families require a separate adapter. Only this 4B checkpoint
has been tested. No local unversioned model-directory support or quantization.
Model downloads use safetensors and do not enable remote Python code.

Automatic device selection is CUDA, then MPS, then CPU. Explicit `--device cpu`,
`--device mps`, `--device cuda` or `--device cuda:1` fails if unavailable; there is
no silent device fallback. Automatic dtype is float32 on CPU, float16 on MPS,
and bfloat16 on capable CUDA GPUs (float16 otherwise). Override with `--dtype`.
Default SDPA attention also offers `--attention eager`; no FlashAttention package
is required. Pixel limits (65,536–262,144 per image by default), image count,
`max_new_tokens` and `use_cache` control memory demand. Disabling KV caching saves
cache memory but can be much slower. One device must fit the whole model plus
activations; no sharding, CPU offload or automatic OOM recovery. Float32 weights
need roughly twice the memory of 16-bit weights.

Fresh installation and actual generation are verified on macOS 26.6.2 arm64,
Apple M4 Max / 64 GiB, MPS float16 SDPA, without MPS CPU fallback. CPU and NVIDIA
CUDA execution, other dtypes and other checkpoints remain **untested**. Backend
operators and reduced precision may affect compatibility and results; a fixed
seed/greedy decoding does not guarantee identical output across platforms.

For a fresh Linux CPU-only environment, select the official CPU wheel index:

```sh
PIP_EXTRA_INDEX_URL=https://download.pytorch.org/whl/cpu conda env create -f environment-inference.yml
conda activate vlm-time-machine-inference
python scripts/infer.py --device cpu --dtype float32
```

For NVIDIA Linux, the default PyPI torch 2.9.1 installation selects CUDA 12.8
runtime dependencies; a compatible NVIDIA driver is still required. Consult the
[official PyTorch 2.9.1 wheel choices](https://pytorch.org/get-started/previous-versions/#v291)
for other CUDA builds; set the corresponding wheel extra index when creating the
environment. These Linux installation paths are documented, not tested here.

## Harness and stored results

[scripts/vlm_harness.py](scripts/vlm_harness.py) exposes the task instructions,
JSON contract, canonical messages and strict parser/validator. Current harness:
`temporal-v2`, with an independent source-content SHA-256 in every result.
The generated JSON contract remains schema 1; the result envelope is now schema 2.
Use the central `metadata` setting or `--metadata on|off`; default **on**.

| Mode | Model-visible inputs |
| --- | --- |
| ON | Ordered RGB pixels, opaque I01/I02/... aliases, application-asserted chronological order, capture dates and recorded precision, date uncertainty qualifiers, location name, adjacent elapsed calendar days where both dates have day precision, fixed task/JSON contract. |
| OFF | Ordered RGB pixels, opaque aliases, application-asserted chronological order and fixed task/JSON contract only. |

ON is the product default because temporal exploration and future teacher
supervision can use relevant known context. This is a design decision, **not an
experimentally established accuracy advantage**. Both modes require visual evidence
for changes, independent comparison suitability and explicit uncertainty. Calendar
dates/location alone cannot establish transformation, seasonal change or cause.
Landmark recognition supported by image pixels is allowed in both modes.
OFF remains available for controlled metadata comparisons in the separate future
evaluation phase.

Missing dates/location names are `unknown`; missing precision/qualifiers also
remain `unknown`. Source year/month strings remain partial; no fabricated day is
shown. Elapsed days are deterministic signed calendar-date differences for adjacent
inputs, not calibrated exposure durations; otherwise they are `unavailable`.
Source date uncertainty remains applicable even when a day difference is calculated.
Explicit sequence loading permits missing dates/location records and preserves
manifest order; it does not infer chronology. Collector date requirements and
location-based date sorting remain unchanged. Invalid dates at declared day/month/year
precision still fail; unknown precision never enables elapsed-day calculation.

Neither mode passes prior alignment/review judgments, previous assessments/reference answers,
image-level suitability, source captions, coordinates, attribution, licensing or
storage metadata. Pixel copies strip EXIF, Pillow metadata and filenames. OFF
cannot remove timestamps, signage or other information already visible in pixels.
Complete original selected observation records, sequence and location metadata
remain in the result envelope in both modes; the model never owns those records.

[scripts/vlm_adapter.py](scripts/vlm_adapter.py) owns the Qwen processor, chat
formatting and tensors. Model-family changes should not change the temporal task
or its version. [scripts/infer.py](scripts/infer.py) owns selection, runtime/config,
trusted metadata attachment and storage. There is one generation call per request.

Each result includes separate result/generated-output schema versions, metadata_mode,
model/resolved commit, harness hash, adapter version, effective config,
dependency/backend versions, alias mapping, trusted observations/location,
exact model-bound canonical message text/order (image sizes in the audit), raw
response, parsed JSON, validation errors, canonical output, image tensor dimensions,
token counts and synchronized inference duration. Model load time is separate and
includes downloads on a cold run. No image copies are stored with results. Future
playback joins canonical references to trusted capture labels/precision and paths;
ordinary playback needs no live VLM. Structural validity does not establish factual
accuracy or override pending human review. Actual run outcomes and known errors
are recorded in [PROGRESS.md](PROGRESS.md#episode-009---configurable-context-and-architectural-decision).


Core inference and future training retain Hugging Face Transformers/PyTorch.
Advanced serving/optimization with vLLM is deferred; no serving stack is installed.
Teacher selection is open: Qwen3-VL-4B is the verified inference checkpoint;
Chitrarth-1 is only an optional, unverified Indian-context teacher candidate.
See the documentation-only feasibility findings in PROGRESS. Context-aware SFT is
the primary future candidate; visual-only, two-stage and mixed-input SFT remain
alternatives. No training or teacher-data generation is implemented here.


## Convert an approved record to SFT JSONL

[scripts/convert_sft.py](scripts/convert_sft.py) converts **one approved record** to
one JSONL line, using the collection environment and existing images. It does not
run a teacher, approve records or train a model. Current real records remain on
hold and cannot be converted. The input review and location split formats are
specified in [ARCHITECTURE.md](ARCHITECTURE.md#approved-record-conversion).

For a future genuinely reviewed record (paths below are placeholders):

```sh
python scripts/convert_sft.py --data-root data --result data/inference/RESULT.json --review data/training/reviews/RESULT.json --split-plan data/training/location-splits.json --output data/training/EXAMPLE.jsonl
```

Approval must identify the exact result checksum, reviewer/time and accepted
alias-based JSON response. Every referenced current manifest image must have
`training_status: approved` plus an attributable `training_review` with rights
evidence. A response approval does not override an image's hold/rejection.
No approval tool or real approval records are added in this episode.

The converter copies every saved system/user text block, preserving contextual
formatting, mode, aliases, image placement and ordering. It replaces image-size
audit blocks with data-root-relative image paths and appends the exact accepted
assistant text; it never uses the canonical-ID visualization response as the
training answer. Bytes, dimensions, checksums, IDs and source metadata are checked.
Teacher/harness/adapter, source-result, rights-review and location-split provenance
are retained. No images are copied. Transfer the entire data root for portability.

A shared split plan groups source/location IDs by reviewed physical location;
a physical location cannot cross train/validation/test, and evaluation locations
are rejected by this training converter. Correct physical grouping remains a
human responsibility. It accepts envelope 2, output schema 1 and the exact current
`temporal-v2` harness hash; incompatible historical contracts fail explicitly.
Only rights-review fields and explicitly verified migration paths may differ after
inference; all other saved observation metadata must still match. Historical result
files, accepted answers and saved prompts remain unchanged.

This is canonical multimodal data, not pretokenized training tensors or a Trainer
integration. The selected student's processor applies its own chat template,
loads image pixels and prepares tensors. Exact prompt parity does **not** imply
identical tokenization across model families. JSONL outputs must be new paths under
the configured root; existing files are never overwritten. Tests use synthetic
approved fixtures only; no real training dataset has been produced.

## Upcoming evaluation and training milestones

A dedicated evaluation framework is a fundamental next milestone: a configurable
benchmark runner, structured per-example results, aggregate reports, teacher/student
and pre/post-training comparisons, metadata ablations and investigation of applicable
public benchmarks. UI smoke checks do not replace this framework.

Prioritize teacher selection, reviewed supervision generation, multimodal LoRA SFT
architecture and local training verification before GPU execution. These are future
tasks. Investigate reliable geographical proximity metadata while distinguishing
site coordinates from actual photograph locations; proximity cannot establish visual
overlap. Retain imperfect comparisons for uncertainty-aware reasoning and potential
training, subject to existing review/rights gates. Online deployment, GitHub Actions
and vLLM remain deferred; Transformers/PyTorch remains the inference/training stack.
