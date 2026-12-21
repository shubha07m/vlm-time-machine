# Development Progress

## Episode 001 - Repository Initialization

Date: 2026-12-21
Status: Completed

### Verified

- Local Git repository initialized.
- Private GitHub repository created.
- main and dev branches synchronized.
- Active development branch: dev.
- Initial verified commit: e301354.
- Working tree verified clean after initialization.

### Environment

- Development platform: macOS.
- Conda available.
- Hardware and compute capabilities not yet inspected.
- Project-specific environment not yet created.

### Pending

- Hardware inspection.
- MVP scope finalization.
- VLM selection.
- Versioned environment setup.
- First zero-shot inference.

### Next Step

Inspect hardware, Python and available compute backends.

### Resume on Another Machine

git clone -b dev https://github.com/shubha07m/vlm-time-machine.git
cd vlm-time-machine

GitHub authentication is required.

## Episode 002 - Documentation and Hardware Inspection

Date: 2026-12-21
Status: Completed

### Verified

- Project rules and initial documentation committed.
- Verified documentation commit: ee2676a.
- dev synchronized with origin/dev.
- main remains at e301354.
- Working tree verified clean.

### Hardware

- Platform: macOS 26.6.2, Darwin arm64.
- Processor: Apple M4 Max.
- Unified memory: 64 GiB.
- Available disk: 29 GiB.
- Base Python: 3.12.9.
- Conda: 25.1.1.

### Constraints

- Disk utilization is 97%.
- MPS runtime capability not yet tested.
- No project-specific environment or model installed.

### Decisions

- Continue development on dev.
- Retain Conda for environment management.
- Survey VLM candidates before installing dependencies.
- Avoid premature repository expansion.

### Next Step

Inspect disk usage and existing model caches.
Finalize MVP scope and select a usable zero-shot VLM.

## Episode 003 - Cache Inspection and Portability

Date: 2026-12-21
Status: Completed

### Verified

- Previous progress commit: 63c1cff.
- dev synchronized with origin/dev.
- Working tree clean before this episode.
- Hugging Face cache: 57 GB.
- Ollama model storage: 164 GB.
- Conda package cache: 23 GB.
- PyTorch cache: 392 MB.
- Ollama available on current machine.

### Decisions

- Existing installations are optional optimizations,
  not project prerequisites.
- Fresh installation must work without existing models
  or project-specific environments.
- Target portability includes Apple Silicon, CPU
  and Linux/CUDA systems.
- Model selection must prioritize quality, usability,
  trainability and portability over cache availability.
- No model downloads or dependency installations yet.

### Next Step

- Finalize the initial product workflow.
- Survey current zero-shot VLM candidates.
- Select model and inference framework.
- Establish a versioned project environment.

## Episode 004 - Model Selection and Rationale

Date: 2026-12-21
Status: Decision finalized; implementation pending.

### Model Choice

- Primary: Qwen/Qwen3-VL-4B-Instruct.
- Lightweight fallback: Qwen3-VL-2B-Instruct.
- Future quality comparison: Qwen3-VL-8B-Instruct.
- Inference: Hugging Face Transformers + PyTorch.
- Initial post-training: Multimodal SFT with PEFT LoRA.

### Why Qwen3-VL-4B

- Balances visual reasoning quality, compute requirements
  and practical post-training support.
- Native multi-image and video understanding supports
  temporal comparison and future video inputs.
- The 2B/4B/8B family allows substantial code reuse
  across different hardware configurations.
- Established training ecosystem reduces implementation
  effort and supports future preference optimization.

### Why VLM Instead of Video Generation

- Task alignment: Understand and explain real visual
  changes rather than synthesize new frames.
- Grounding: Identify what remains, what changed and
  what is uncertain using observed visual evidence.
- Training alignment: Human-corrected textual responses
  naturally support multimodal SFT and DPO datasets.
- Frugality: Avoid unnecessary generation infrastructure
  and computational overhead during initial development.
- Future extension: Video generation may serve as an
  optional visualization layer, not the reasoning engine.
  Generated transitions must be labeled as synthetic,
  never presented as observed historical evidence.

### Trade-offs and Verification

- Defer multi-model benchmarking and video generation
  until the initial reasoning product is functional.
- Model selection is based on capability and ecosystem
  suitability, not an independently measured winner.
- Local latency, memory, MPS compatibility and temporal
  reasoning accuracy remain unverified.

### Documentation Policy

- Update documentation after meaningful decisions or
  completed development phases, not every minor change.
- Record concise reasons, trade-offs and verification
  status for important engineering decisions.

### Next Step

Verify official model requirements, establish the
portable environment and execute zero-shot inference.

## Episode 005 - Data Source Discovery and Validation

Date: 2026-12-21
Status: Investigation complete; recommendations ready for review.

### Verified

- Investigated Mapillary, KartaView, Wikimedia Commons, public webcam
  archives, temporal/street datasets and Google Street View using official
  sources. Independently identified PhenoCam and USGS/NPS repeat photography
  as practical options. Details: [source validation report](docs/data_source_validation.md).
- Retained 18 readable images, six each from PhenoCam, Commons and USGS/NPS,
  under Git-ignored data/inference_test/. Images total 7,254,887 bytes
  (6.92 MiB), plus an essential provenance/pair-review manifest.
- PhenoCam anonymous API/downloads worked; Harvard Forest samples span
  2008-2026, including 2026-12-20. Current policy licenses imagery CC BY 4.0.
- Visually verified five strong temporal pairs: two seasonal forest pairs
  and three published glacier repeat pairs. Also recorded two limited
  landmark pairs, one coarse forest pair and one camera-shift assessment.
- Commons returned six licensed photos; individual file-description
  revisions were checked. Search failed with an application-level busy
  error, while category discovery succeeded.
- KartaView returned 11 dated Times Square records. Six processed-image
  storage requests timed out; two CDN alternatives returned HTTP 500.
  No KartaView temporal image pair was verified.
- Mapillary rejected an anonymous request with invalid-token error 190.
  Full terms/developer documentation were login-gated in this environment.
- Google terms prohibit the intended stored-imagery/AI-training workflow.
  Oxford RobotCar's official site reports withdrawal as of 2026-10-22.
- All retained files were decoded/displayed; checksums, sizes, metadata,
  relative paths and pair references passed local consistency checks.
  Temporary research files were removed. Existing .idea/ files were untouched.

### Decisions and Limits

- Recommend PhenoCam for initial recurring collection and USGS/NPS for
  curated fallback comparisons; Commons supplements landmark coverage.
  Explicit reuse terms and demonstrated overlap outweigh broader but
  unverified street coverage. Source selection remains open for review.
- No general recurring urban source is validated. Quotas not found in
  official documentation remain unknown; no sustained collection tested.
- Preserve capture-time provenance and uncertainty. PhenoCam filename
  seconds disagree with overlays; Commons upload times are not capture
  times. Camera movement can mimic structural changes.
- Do not infer training permission from public access or a single API
  license label: one Commons probe conflated public-domain artwork with
  a CC BY-SA photograph. No training eligibility or model performance
  has been verified.
- Added the report and ignored local continuity/sample artifacts;
  documented their responsibilities in ARCHITECTURE.md. No dependencies,
  collector framework, model installation, training/evaluation directories,
  commits or pushes were introduced.

### Next Step

Review source recommendations and sample pairs. Then implement a small,
configurable single-source collector with provenance and viewpoint checks;
establish the portable model environment before zero-shot inference.

## Product Decision - Temporal Visualization

Date: 2026-12-21
Status: Design agreed; implementation pending.

- Retain Qwen3-VL as the temporal and contextual
  change-understanding engine.
- Prioritize time-aligned visual observations with
  reliable timestamps, locations and comparable viewpoints.
- Extend the UI beyond textual comparison through
  deterministic slideshows and lightweight transitions.
- Use VLM-generated explanations to contextualize
  the visual timeline.

### Rationale

- Creates a more engaging time-machine experience
  without expensive video-generation infrastructure.
- Preserves the original multimodal post-training
  objective and keeps visualization independently
  implementable and portable.
- Separates observed evidence from synthetic transitions.

### Priority

Data source validation, automated collection and
zero-shot VLM inference remain the immediate priorities.
Visualization follows once usable temporal data exists.

## Episode 006 - Final Source Validation and Collection Design

Date: 2026-12-21
Status: Investigation/design complete; implementation and campaign not executed.

### Verified

- Finalized four scoped sources: PhenoCam, USGS/NPS, Wikimedia Commons and
  selected Library of Congress Harris & Ewing photographs. Details and official
  references: [validation report](docs/data_source_validation.md#episode-006--final-validation).
- LOC item JSON and two readable 1024px Lincoln Memorial photographs succeeded;
  catalog years 1915/1917 support approximate landmark comparison. Collection
  statement documents expired copyrights. A 1922 dedication image showed a crowd,
  not comparable architecture, and was rejected. Broad LOC search returned 500.
- Added a March 2024 Harvard image, forming a three-date seasonal sequence.
  All 12 planned Harvard quarterly dates exist in midday metadata; they have not
  all been downloaded. Filename/overlay seconds still disagree; retain day precision.
- Digitraffic delivered three aligned Helsinki road frames under CC BY 4.0.
  API requires gzip; uncompressed request returned 406. History exposes only
  lastModified and images lack exposure timestamps: capture chronology unverified.
  The first download also differs from API-reported size; actual hash/size retained.
- Finna search returned 403 challenge. Mapillary again rejected missing token
  (error 190); KartaView metadata worked but storage timed out and CDN returned
  500. SkyFinder documentation inspected; no dataset images/pairs validated.
- Preserved all 18 original images and their image/pair records. Local total:
  24 decoded images / 8,459,681 bytes (8.07 MiB), ten pair assessments, five
  sequence reviews. PNG/HTML contact sheet provides chronology and attribution,
  distinguishing seasonal change, approximate views, long-term glacier comparison
  and provisional urban update times. Entire sample directory is about 10.23 MiB.
- Checks passed: image decode/hash/size/provenance, original-record preservation,
  pair/sequence references, contact-sheet hashes, config totals, local doc links,
  illustrative VLM JSON, Git ignore rules and git diff --check. These validate
  artifacts/design consistency, not an implemented collector or model.

### Decisions and Limits

- PhenoCam is primary for development; NPS supplies the strongest long-term
  product examples; LOC and Commons add historical/contemporary landmarks.
  Four source choices are grounded in actual images, with rights assessed per item.
  No automatic training approval; copyright, attribution/share-alike and other
  applicable rights remain part of a separate training review.
- Digitraffic stays provisional and outside the campaign: usable urban pictures
  do not establish reliable capture dates. No finalized recurring urban source;
  this does not justify postponing implementation for another general survey.
- [Collection plan](docs/data_collection_plan.md) and public
  [seed config](configs/collection_pilot.json) specify 24 images at six locations,
  estimated 8–15 MiB images, conservative limits and explicit shortfalls. Fresh
  clones can rediscover targets without ignored local samples; source availability
  and identical future provider bytes cannot be guaranteed.
- Proposed architecture: small source-specific functions, one atomic JSON
  registry, stable image IDs, typed capture precision, resumption and reviewed
  sequences. Training/inference/visualization reference existing images without
  copying. Model output links observations/evidence/captions to input IDs;
  dates, locations, paths and attribution remain application-owned metadata.
- Updated README/ARCHITECTURE while preserving prior product-vision edits.
  Added .idea/ ignore rule without altering the seven IDE files. PROJECT.md and
  all samples remain ignored. Temporary research/downloads/scripts and the
  disposable Pillow environment were removed. No runtime dependency, collector,
  inference/training pipeline, bulk collection, commit, push or merge introduced.

### Exact Next Step

The initial implementation sequence is superseded by the simplification below.
Source discovery is closed for this pilot; unresolved urban coverage is not a
prerequisite for implementation.

## Episode 006 - Collection Plan Simplification

Date: 2026-12-21
Status: Four sources and 24-image scope approved; revised implementation plan
awaits approval. Documentation/configuration only; no downloads or implementation.

- Retained all four source configurations, six locations and 24 target images.
  Revised the existing plan around one manual collection command; existing
  compatible files are reused automatically, missing images downloaded, and
  sequences/manifest prepared for direct VLM consumption. Fresh roots do not
  depend on validation samples. The same command handles resumption.
- Simplified storage to locations, images and sequences in one manifest; a pair
  is a two-image sequence. Preserve capture precision, provenance/rights,
  viewpoint suitability and human-review status. Future reviewed interactions
  include query, response and stable image references for SFT/preferences;
  images alone are not training examples. Rights and evaluation separation remain
  prerequisites for training.
- Removed scheduled collection settings, transaction receipts, locking, persistent
  transfer accounting, extra review/import commands and crash-injection testing.
  Retained timeouts, bounded retries/rates, decode/hash checks, path/size/rights
  checks and atomic manifest replacement. Concurrent invocations are unsupported.
- One collector, pinned minimal dependencies and four focused offline test groups
  are sufficient for the pilot. This protects time before December 24 night for
  inference, multimodal post-training, evaluation and checkpoint integration.
- Verified this revision: config JSON and unchanged source targets (24 images,
  six locations), documentation links/whitespace and Git ignore rules passed.
  Source report, validation images/manifest/contact sheets and existing IDE files
  match their pre-revision hashes. No runtime files or data directories added.

### Next Step After Approval

Implement the collector and focused tests, then demonstrate at most three Harvard
2024 images using a narrowed temporary config and empty temporary root. Check
direct sequence loading and reuse on a second run; preserve existing samples.
Document actual portability/test results and the full command:
`python scripts/collect_data.py --config configs/collection_pilot.json`.
The user personally launches the complete campaign; do not execute it during
implementation testing. No commit, push or merge in this planning episode.

## Episode 007 - Minimal Collector Implementation

Date: 2026-12-21
Status: Implemented and tested on dev; full pilot reserved for user launch.

### Implemented

- Added scripts/collect_data.py: four source-specific discovery functions,
  automatic compatible-file reuse, bounded downloads/retries, decode/checksum
  checks, relative paths and stable IDs, atomic manifest writes and chronological
  sequences. One manual command also resumes collection. No services or scheduler.
- Added load_observations for direct RGB image and trusted metadata loading by
  sequence or location ID. Transferring the entire data root preserves references,
  including optional validation samples. No copies into downstream dataset trees.
- Added environment-collection.yml and tests/test_collect_data.py. Configuration
  remains the sole definition of campaign size, locations, dates and storage caps;
  the approved pilot targets/limits are unchanged. Added explicit NPS location
  names and marked the full campaign as awaiting user launch.

### Verified

- Dedicated Conda environment: vlm-time-machine-data, Python 3.12.12, Pillow 12.0.0,
  conda-forge, CPU-only. Fresh environment created with Conda 25.1.1 on macOS
  Apple Silicon (osx-arm64); no existing VLM environment/model dependency.
- Eleven offline tests passed in four groups: source/config/date/rights parsing;
  bounded failures and safety limits; reuse/atomic storage; sequences/direct loading.
  The configurable-campaign test uses 25 generated images at another site/date
  range with different byte/pixel limits, without collection-code changes.
  Whole-data-root relocation and repeated execution also passed.
- Live demonstration downloaded exactly three Harvard observations in an empty
  temporary root: 2024-03-15, 2024-06-15, 2024-12-15. All decoded at 1296×960;
  777,414 image bytes, 1,431,251 total response bytes including metadata, no failures.
  Hashes matched the existing validated observations; day precision retained.
- Generated phenocam-harvard-2024 in correct order; direct sequence and location
  loading passed. Second invocation: zero image requests, zero transferred bytes,
  three skipped validated records, stable IDs and one sequence.
- Parsed six live NPS caption associations, one LOC item and one Commons item
  through metadata-only checks. Read-only sample-reuse compatibility passed for
  each of the four sources. No additional images from those sources were fetched.
- Existing sample/report/IDE hashes unchanged; config totals, local documentation
  links, portable paths and git diff --check passed. Temporary demo images/config,
  response probes/scripts and bytecode caches removed. No project data/collected/
  directory or full campaign run; no commit, push or merge.

### Decisions and Limits

- Conda replaces the earlier proposed venv/requirements setup as requested; pin
  Python/Pillow for the tested runtime without coupling collection to GPU packages.
  Linux-compatible implementation/environment, but Linux execution is unverified.
- Source-based alignment is explicitly provisional; new sequences remain pending
  review and all images remain on training hold. Known file integrity/configuration
  conflicts and changed Commons revisions fail with an actionable summary rather
  than overwrite evidence. One collector invocation at a time is supported.
- The private prototype prioritizes teacher-generated multimodal supervision and
  smaller-model SFT; real-user feedback is optional. Images alone are not supervised
  examples. Training-rights review and independent evaluation separation remain
  necessary. No inference, supervision conversion, training or visualization added.

### Exact Next Step

The user installs/activates and personally launches the full pilot:

```sh
conda env create -f environment-collection.yml
conda activate vlm-time-machine-data
python scripts/collect_data.py --config configs/collection_pilot.json
```

The named environment already exists on this machine; installation is for a fresh
machine. Repeat the collection command to resume. Inspect resulting sequences and
any shortfalls, then move to Qwen3-VL zero-shot inference and structured-output
evaluation. Next priorities are teacher supervision, smaller-model SFT, independent
evaluation and checkpoint integration before the December 24 night deadline.

## Episode 007 - Pilot Execution and Follow-up Decisions

Date: 2026-12-21
Status: Fixed pilot completed; inference and elastic collection pending.

### Verified from User Run

- Executed the documented collection command in vlm-time-machine-data.
  24 observations, six locations, eight sequences, zero failures/warnings.
  Seven new PhenoCam downloads, 17 reused validation samples, seven image
  requests and 2,814,329 transferred bytes (including metadata).
- Manifest contains PhenoCam 12, USGS/NPS 6, LOC 2 and Commons 4 observations;
  eight sequences provide up to 16 adjacent transitions. Alignment remains
  provisional, review pending and training eligibility on hold.
- data/collected/ is approximately 2.2M on disk; this excludes the reused images
  in inference_test/. Keep both folders and transfer the complete data root.
  The active inference entry point is data/collected/manifest.json.
- Fresh live collector downloads from NPS, LOC and Commons remain unverified;
  their pilot observations were reused. Linux untested.
  Collection code and documentation changes remain uncommitted on dev.

### Final Verification

- Reran all eleven offline tests in the dedicated Python 3.12.12 / Pillow 12.0.0
  environment; all passed, including configuration changes beyond the pilot size.
- Verified all 24 image references, decoding, dimensions, byte counts and SHA-256
  checksums; 7,950,712 referenced image bytes. All six locations and eight sequences
  loaded directly, with strictly chronological capture intervals and 16 adjacent
  transitions. Capture precision remains 22 day-level and two year-level dates.
- Repeated the pilot command: 24 skipped, zero downloads/image requests/transferred
  bytes, zero failures/warnings. Image IDs, metadata and sequences unchanged;
  only the collected manifest update timestamp changed. Validation evidence and
  image bytes were preserved. Keep both data folders for relative references.
- Synchronized the plan and campaign status without changing targets or limits.
  Data, PROJECT.md and IDE files remain Git-ignored; no collection code changes,
  expanded campaign, inference, training or visualization in this verification.

### Decision - Precomputed Timed JSON

- The private prototype is not a live chatbot. Run offline VLM inference over
  temporal pairs/sequences, validate structured reasoning, and save timed JSON.
  The application attaches capture intervals from trusted metadata; the model
  supplies persistent elements, changes, evidence, uncertainty and captions.
- The renderer reads saved results without live model calls during playback.
  P0 remains before/after slider, scrubbable timeline, contextual captions and
  deterministic slideshow. Picture narratives and voiceover are future extensions.
  JSON files suffice initially; no database or video-generation training.
- Rationale: separate expensive inference from responsive visualization and
  reuse the same reasoning contract for teacher supervision and student SFT.
  Initial 4B inference candidate retained; final teacher/student choices depend
  on measured quality and hardware. No real-user feedback dependency.

### Decision - Elastic Collection

- Code review confirms the pilot is configurable but uses explicit targets:
  a larger cap does not create more dates/locations. CLI has no size/discovery
  argument, and repeated source entries are currently rejected.
- Preserve the fixed pilot for reproducibility. After the first useful timed JSON
  is validated and before the larger training-data campaign, extend the existing
  collector with automatic discovery controlled by image counts, locations, date
  ranges and storage limits, starting with multiple PhenoCam cameras and temporal
  sampling. Extend other sources according to their evidence
  and availability. Requested size is a ceiling, not a guaranteed yield.
- Aim for roughly 100–300 images in the next campaign if feasible, with location
  diversity and usable sequences prioritized over raw counts. No bulk collection,
  new source survey or collector redesign before the inference check.
- Rationale: verify that the images and contract serve the product and training
  objective before spending collection/inference effort at scale. Keep collection
  and model development parallel once that interface is established.

### Exact Next Step

Establish a portable, versioned VLM environment and run the first actual timed
zero-shot pair/sequence inference against the collected manifest. Validate and
save image-linked temporal JSON with measured runtime and model/prompt provenance;
attach capture dates, locations and attribution from trusted metadata. Validate
that result before implementing elastic discovery. Review Git changes separately;
do not commit, push or merge until approved.

December 24 night milestone remains: usable private zero-shot prototype, valid
teacher-generated training examples, actual multimodal LoRA parameter updates,
saved/reloaded adapter and a small independent baseline comparison. This is a
pipeline smoke test, not a claim of measurable model improvement.
