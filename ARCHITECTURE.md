# Architecture

## Project Rules

- Build a usable zero-shot product first.
- Prioritize teacher-generated multimodal supervision and smaller-model SFT;
  reviewed user corrections are an additional future input.
- Develop product and training capabilities in parallel.
- Prioritize portability across CPU, MPS and CUDA where supported.
- Never hardcode machine-specific paths.
- Maintain versioned, platform-aware dependencies.
- Create files and abstractions only when required.
- Keep code readable, modular and consistently documented.
- Maintain independent evaluation data.
- Update documentation after major development episodes.
- Use dev for development and main for verified milestones.
- Use authorized computing resources and data.

## Current File Tree

```text
vlm-time-machine/
  README.md
  ARCHITECTURE.md
  PROGRESS.md
  .gitignore
  environment-collection.yml # Dedicated CPU-only Conda environment
  docs/
    data_source_validation.md
    data_collection_plan.md
  configs/
    collection_pilot.json    # Public seed metadata and configurable limits
  scripts/
    collect_data.py          # Collector and direct observation loader
  tests/
    test_collect_data.py     # Four focused offline test groups
  PROJECT.md                 # Local, Git-ignored continuity
  data/                      # Local, Git-ignored observations
    inference_test/
      manifest.json
      contact_sheet.png
      contact_sheet.html     # Attribution links and full-size image references
      ...                    # Validated sample images
    collected/
      manifest.json          # Active pilot: 24 observations, 8 sequences
      phenocam/harvard/       # 7 newly downloaded images
```

## File Responsibilities

- README.md: User-facing product and usage documentation.
- ARCHITECTURE.md: Engineering rules, file responsibilities,
  major methods, interfaces and design decisions.
- PROGRESS.md: Verified progress and machine-independent
  development continuity.
- .gitignore: Excludes local and generated files.
- docs/data_source_validation.md: Source access, licensing, practical
  validation, recommendations and reproducible checks.
- docs/data_collection_plan.md: Bounded campaign, storage contracts, collector
  behavior, commands and completed milestone checks.
- configs/collection_pilot.json: Reconstructable public targets for 24 images
  across six locations; contains no samples, credentials or machine paths.
- environment-collection.yml: Python 3.12.12 and Pillow 12.0.0 pins in the dedicated
  vlm-time-machine-data Conda environment; no VLM/GPU dependencies.
- scripts/collect_data.py: Source-specific discovery, reuse/download, validation,
  safe manifest storage, sequence grouping and direct image loading.
- tests/test_collect_data.py: Source/config parsing, failure handling,
  reuse/storage and sequence/loading tests. Fixtures require no network or samples.
- PROJECT.md: Concise local task continuity; never committed.
- data/inference_test/: Small source-validation samples and essential
  provenance. Not a training or evaluation dataset.
- data/collected/: Active collection registry and newly downloaded observations;
  references compatible validation images without duplication.

## Major Methods

| Method | Input → output / assumptions |
| --- | --- |
| `read_config(path)` | JSON file → validated source targets and limits; rejects unsupported source/rendition, unsafe IDs and inconsistent counts. |
| `HttpClient` | Approved provider URLs → bounded bytes/JSON; paced requests, transient retries, metadata cache and provider stop on 429. |
| `discover_phenocam/nps/loc/commons` | Source config + target + HTTP client → capture/provenance record. Each checks its source-specific identity/date/rights evidence. |
| `reuse_sample` / `validate_local` | Optional v1 record or collected record → verified file reference; decoding, dimensions, byte count and SHA-256 checked without modifying samples. |
| `collect(config, data_root)` | Validated config → stored manifest and downloaded/reused/skipped/failed summary. One foreground writer; partial successes survive failure. |
| `build_sequences` / `atomic_json` | Validated observations → ordered sequences and atomically replaced manifest; unchanged human reviews survive reruns. |
| `load_observations` | Manifest path + sequence ID or location ID → RGB Pillow images, source metadata, location and review flags; no manual conversion. |

## Technology Decisions

- Model selection and hardware findings are recorded in PROGRESS.md.
- The approved Episode 006 pilot uses PhenoCam for development, USGS/NPS for strong long-term
  product comparisons, and selected Library of Congress / Commons photographs
  for historical / contemporary landmarks. Actual downloads and visible overlap
  support selection; per-item rights and training eligibility remain separate.
- Digitraffic supplies readable recurring urban frames, but its history exposes
  update times rather than verified capture times. It is provisional and excluded
  from the pilot. General recurring urban collection remains unresolved.
- Collection is one manually launched CPU-only Python CLI, four small source
  functions and one JSON manifest. One command handles discovery through temporal
  grouping; rerunning it reuses valid files and retries missing observations.
  No scheduler, service, database or generic collector framework. Implementation
  and three-image demonstration are complete; the user-run pilot also succeeded.
  The 24-image size belongs to the pilot config, not the collector. An offline
  test exercises 25 targets at another site/date range with different byte limits.
  This proves configurable fixed targets, not automatic discovery at scale.

## Local Observation Storage

- Default local root: data/. Collector precedence: --data-root, VLM_DATA_DIR,
  then the configured default. No storage adapter is needed.
- inference_test/manifest.json stores image paths relative to its own
  directory, stable source IDs, download/source URLs, creator and license
  evidence, capture-time source/precision, location, dimensions, checksums
  and pair-review limitations. Capture, upload and retrieval times remain
  distinct. Unknown metadata stays unknown.
- Retain original bytes or explicitly identified provider renditions.
  HTTP success alone does not establish readable imagery or useful pairs.
- Keep source eligibility, pair quality and training eligibility separate.
  Public access alone grants no training rights. Preserve attribution and
  investigate ambiguous license metadata before reuse.
- Generated collected/manifest.json uses schema v2 with locations, images and
  chronological sequences. Images retain stable IDs, relative paths, hashes,
  capture precision and provenance/rights; sequences retain alignment and review
  status. A pair is a two-image sequence, without a separate pair registry.
- Manifest image_limits records configured decoding limits for the loader.
  Per-image target_key and selection_signature bind reusable records to configured
  targets/evidence; they are independent of canonical source/rendition image IDs.
  Transfer limits apply per invocation; retained image count/bytes are checked
  against config on rerun. No campaign size/location/date limits are coded in.
- Existing samples remain unchanged. When present, their manifest is a read-only
  reuse index; compatible validated files are referenced automatically, not copied.
  Fresh roots work without them. All paths resolve inside the configured data root.
  Future inference, training and visualization reference the same collected IDs.
- Transfer the complete data root, including referenced inference_test files,
  to preserve relative paths. collected/ now exists after the user-run pilot:
  24 registered observations (7 new files, 17 references to inference_test/) and
  eight sequences. No image files are duplicated for downstream use.

## Collection Architecture

The implemented collection/resumption command is:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

It performs source discovery,
date/rights filtering, bounded download, decode/checksum validation, reuse and
manifest/sequence updates. One invocation at a time; no concurrent-writer support.

Use configured timeouts, bounded transient retries, conservative rates and atomic
manifest replacement. Resume by rerunning the same command and skipping validated
files. Omit transaction receipts, locks, persistent transfer accounting and a
crash-injection suite: they are disproportionate to this 24-image manual pilot.
The December 24 night deadline favors reaching inference, training, evaluation
and checkpoint integration over collection infrastructure.

Missing observations become explicit shortfalls. Capture dates retain precision
and uncertainty; upload/update times never replace them. Sequences order disjoint
capture dates and carry viewpoint/review flags. Future inference can load a location
or sequence directly, open the referenced images and pass trusted metadata to
Qwen3-VL without manual organization or a format-conversion step. Development
inference may inspect pending sequences but must preserve their review status.

Eleven tests in four offline groups pass. The three-image Harvard demonstration
from an empty temporary root passed; the second run transferred zero bytes.
Read-only compatibility checks also passed for existing samples of all four
sources. The user-run fixed pilot completed with zero failures/warnings. All 24
stored images passed integrity and direct loading checks; all eight sequences
passed chronology checks. A full-pilot rerun skipped all 24 with zero requests
or transferred bytes. NPS, LOC and
Commons used existing samples, so fresh live collector downloads for those sources
remain unverified. Changed rights,
unexpected metadata or conflicting existing destination bytes fail with a summary
rather than overwrite evidence. Scheduled collection remains deferred.

### Fixed vs. Elastic Collection (Decision)

- Current mode: explicit dates/item IDs, configurable caps; only --config and
  --data-root are CLI arguments. read_config rejects repeated source entries and
  requires each source target count to match its cap. Increasing a cap alone
  cannot discover additional observations.
- Preserve the reproducible pilot. After validating the first actual VLM-generated
  timed JSON, before the larger training-data campaign, extend the existing
  collector with automatic discovery controlled by image counts, locations, date
  ranges and storage limits, plus deterministic temporal
  sampling, starting with PhenoCam multiple-camera discovery. Expand other sources
  only as their date, viewpoint and rights evidence permits.
- Keep complete usable sequences, bounded requests/storage, stable IDs and the
  same manifest interface; report shortfalls. Target roughly 100–300 images for
  the next campaign if useful and feasible. Elastic mode is not implemented.
- Use a separate campaign/data root where required: the current collector rejects
  a different campaign ID or removal of existing targets in an existing manifest.
  Avoid collector redesign and bulk downloads before inference validation.

## Fresh Installation and Portability

- Never depend on pre-existing project environments,
  model caches or inference runtimes.
- Document installation of all required dependencies.
- Check prerequisites and provide installation steps
  when they are missing.
- Reuse compatible cached models when available.
- Download missing model artifacts from pinned sources.
- Keep model and data locations configurable.
- Support CPU, MPS and CUDA where technically feasible.
- Separate inference and training dependencies as needed.
- Document platform-specific installation requirements.
- Verify fresh installation before milestone release.
- Do not commit model weights, private user data or secrets.

## Temporal Reasoning and Visualization

The product will contain two complementary pipelines:

1. Intelligence pipeline:
   - Time-aligned images and contextual queries.
   - VLM-based temporal change understanding.
   - Offline generation and validation of image-linked temporal JSON.
   - Reviewed teacher-generated supervision for smaller-model SFT.
   - Optional human corrections as an additional signal.
   - Continuous multimodal post-training.

2. Visualization pipeline:
   - Chronological ordering of real observations.
   - Image alignment where feasible.
   - Deterministic slideshows and smooth transitions.
   - Read cached timed JSON for contextual descriptions; no live VLM calls
     during ordinary playback.
   - P0: before/after slider, scrubbable timeline, contextual captions and
     deterministic slideshow. Narration/voiceover is a later extension.

The visualization pipeline is downstream post-processing,
not a video-generation training task. Store validated model responses as JSON
files, associated with sequence/image IDs and trusted capture intervals from the
manifest. One response may cover a pair or multiple transitions; the renderer
selects the relevant transition by its endpoints. Record model/checkpoint, prompt
and contract version for reproducibility. No database is needed initially.

Observed imagery remains the factual evidence.
Synthetic transitions must be clearly identified.

## Structured VLM Output Contract

Proposed `schema_version:1`, shared by zero-shot, teacher and post-trained
student models; Qwen/Qwen3-VL-4B-Instruct is the initial inference candidate.
Exact teacher/student checkpoints await practical testing. The contract is not
implemented or model-tested. The caller supplies
2+ validated image IDs/pixels in metadata-verified order with the sequence's
viewpoint and human-review status. An application-owned
envelope contains sequence ID, capture labels/precision, location, relative paths,
source URLs and attribution; the VLM cannot write those fields.

Model output is strict JSON with these fields (arrays may be empty). The example
below illustrates the format, **not an executed inference result**:

```json
{
  "schema_version": 1,
  "image_ids": ["phenocam-2024-06-15", "phenocam-2024-12-15"],
  "persistent_elements": [
    {
      "description": "The ridge and foreground instrument remain visible.",
      "evidence": [
        {"image_id": "phenocam-2024-06-15", "description": "Ridge behind the canopy; instrument at lower right."},
        {"image_id": "phenocam-2024-12-15", "description": "Corresponding ridge and instrument in the later frame."}
      ]
    }
  ],
  "changes": [
    {
      "description": "Dense green foliage gives way to visible bare branches.",
      "from_image_id": "phenocam-2024-06-15",
      "to_image_id": "phenocam-2024-12-15",
      "evidence": [
        {"image_id": "phenocam-2024-06-15", "description": "Green crowns cover much of the slope."},
        {"image_id": "phenocam-2024-12-15", "description": "Branch patterns are exposed across the slope."}
      ]
    }
  ],
  "uncertainties": [
    {
      "image_ids": ["phenocam-2024-06-15", "phenocam-2024-12-15"],
      "description": "Seasonal foliage and illumination differ; this does not establish tree loss."
    }
  ],
  "pair_suitability": [
    {
      "from_image_id": "phenocam-2024-06-15",
      "to_image_id": "phenocam-2024-12-15",
      "status": "good",
      "reason": "Shared ridge and foreground instrument support comparison."
    }
  ],
  "transition_captions": [
    {
      "from_image_id": "phenocam-2024-06-15",
      "to_image_id": "phenocam-2024-12-15",
      "text": "The canopy opens from green foliage to bare branches."
    }
  ]
}
```

Validation rules: reject unknown keys or image IDs, duplicate input IDs, invalid
types and out-of-order/self-referencing transitions. `image_ids` must equal the
supplied ordered IDs. Persistent claims need evidence from at least two images;
changes need evidence from both endpoints. Every adjacent transition has one
suitability (`good|limited|unsuitable`) and one caption of at most 160 characters;
an unsuitable caption explains the limitation rather than asserts change.
Limit other text fields to 500 characters and each observation array to 20 items.
Evidence is an image-linked visual description; bounding boxes are optional future
work. Structural validation cannot prove visual truth: unsupported interpretation
or invented dates/location claims require review/correction. Metadata is never
parsed from generated prose or used to reorder frames.

The renderer combines accepted model output with trusted metadata. Human pair
review remains authoritative even if model suitability disagrees. Use labeled
crossfades or cuts for approximate/unsuitable alignment; no invented intermediate
observations. This is deterministic downstream software, not video-model training.

Future supervision records primarily come from a teacher model in the private
prototype; real-user feedback is not required. Retain interaction/response ID,
contextual query, teacher/model/checkpoint/prompt/contract version, sequence/image
IDs, original/reviewed JSON and review provenance. Preference examples may add
chosen/rejected responses. A later small converter resolves image references plus
query and accepted response into multimodal training examples without copying
images. Collected images alone are not supervised examples. Training requires
rights review and independent evaluation separation by physical location across
sources. No converter, training directory or inference pipeline is created now.
