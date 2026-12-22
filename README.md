# VLM Time Machine

Down the Live Memory Lane

A visual reasoning application for understanding changes
between observations of a place over time.

The project combines a user-accessible VLM application
with a continuous post-training and evaluation workflow.

## Status

Initial development. Collector implemented; the 24-image pilot is complete.
Offline VLM inference and an explicit temporal harness are implemented. Visualization
and post-training remain pending. Metadata ON/OFF controls are implemented; all
six representative pair smoke runs passed structural validation, with factual
limitations recorded in PROGRESS. See the inference commands below.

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
teacher/student checkpoints await practical testing. Training and visualization
are not implemented yet.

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

## Collect or resume

Launch or resume the fixed pilot:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

Run the same command again to reuse validated files and retry missing items.
The approved config targets **24 images at six locations** from PhenoCam, USGS/NPS,
Library of Congress and Wikimedia Commons, approximately 8–15 MiB of images.
Counts, dates, locations and byte limits are configuration values, not code limits.
The current pilot uses explicit targets. Increasing a cap alone does not discover
more images. Preserve this fixed pilot for reproducibility. Extend the existing
collector with automatic discovery controlled by image counts, locations, date
ranges and storage limits after the first actual VLM-generated temporal JSON is
validated, before the larger training-data campaign. Elastic collection is not
available yet.
See [source evidence](docs/data_source_validation.md) and the
[collection plan](docs/data_collection_plan.md).

Default output: `data/collected/manifest.json` and source/location image folders.
Override the root with `--data-root PATH` or `VLM_DATA_DIR`; CLI takes precedence.
Compatible files in the optional `data/inference_test/` manifest are referenced
without copying or modifying them. A fresh clone works without those samples.
**Transfer the complete data root**, including referenced `inference_test/` files,
to preserve every relative image reference. Data remains outside Git.

The terminal summary distinguishes downloaded, reused validation samples, skipped
existing records and failed targets. Exit 0 means all targets completed; exit 1
reports a shortfall/configuration failure, retaining completed work. Run one
collector at a time. Permission errors, changed rights/revisions and conflicting
destination files need review; repeated runs do not bypass them. No scheduler.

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

Eleven offline tests cover four focused groups, including a 25-image synthetic
configuration at another location/dates and different storage limits. A live
three-image Harvard demonstration passed; rerunning downloaded nothing. The user-run
pilot completed with 24 images, eight sequences, seven new downloads, 17 reused
samples and zero failures/warnings. All 24 stored images passed decoding/checksum
and sequence/location loading checks. A full-pilot rerun skipped all 24 with zero
requests or transferred bytes. Fresh collector downloads from NPS, LOC and Commons
remain unverified. Source availability, changed metadata,
viewpoint differences and date uncertainty can cause explicit shortfalls; there
is no finalized recurring urban source and no automatic training-rights approval.


## Install and run offline VLM inference

Use the separate, versioned inference environment from the repository root:

```sh
conda env create -f environment-inference.yml
conda activate vlm-time-machine-inference
python scripts/infer.py --config configs/inference.json --metadata on
```

The default command processes the first adjacent pair from Harvard 2024, Grinnell
and Eiffel, loading the model once. It uses the existing `load_observations()` and
`data/collected/manifest.json`; keep both collected/ and inference_test/ intact.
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
