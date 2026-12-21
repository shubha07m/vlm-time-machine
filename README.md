# VLM Time Machine

Down the Live Memory Lane

A visual reasoning application for understanding changes
between observations of a place over time.

The project combines a user-accessible VLM application
with a continuous post-training and evaluation workflow.

## Status

Initial development. Collector implemented; the 24-image pilot is complete.
No functional VLM or visualization release yet.

## Product Vision

Explore how real places have changed over time through
an interactive visual timeline and an AI visual guide.

The application combines temporal visual reasoning
with lightweight media visualization using real,
chronologically ordered observations.

Qwen3-VL-4B-Instruct is the initial inference candidate. Offline VLM inference
will precompute image-linked temporal JSON: what remains, what changes, evidence,
uncertainty and captions. The application attaches capture dates, locations and
attribution from trusted metadata.
The timeline reads these saved results without live model calls during playback.
Initial visualization scope: before/after slider, scrubbable timeline, contextual
captions and deterministic slideshow. Narration is a future extension;
video-generation training is outside the current scope.

The initial prototype is private. Future post-training will primarily use
teacher-generated multimodal supervision and smaller-model SFT, with reviewed
corrections as an additional option; real-user feedback is not required. Exact
teacher/student checkpoints await practical testing. Inference, training and visualization are
not implemented yet.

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
