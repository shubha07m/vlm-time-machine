# Development Progress

## Milestone index

This log preserves completed engineering history, failed experiments, measured evidence
and historical decisions. Current operations are documented in the [user guide](docs/user_guide.md).
Planning-only sections were relocated to a private archive during documentation consolidation;
original unabridged records remain preserved locally. Historical “not yet verified” observations
describe evidence available at that time, not the current completed system.

- [Episode 022 — Documentation and verified public presentation](#episode-022--documentation-and-verified-public-presentation)
- [Episode 020B — Completed local training optimization study](#episode-020b--completed-local-training-optimization-study)
- [Episode 021 — Unified evaluation and model comparison](#episode-021--unified-evaluation-and-model-comparison)
- [Episode 007 - Pilot Execution and Follow-up Decisions](#episode-007---pilot-execution-and-follow-up-decisions)
- [Episode 008 - Portable VLM Inference and Explicit Harness](#episode-008---portable-vlm-inference-and-explicit-harness)
- [Episode 012 — Pre-SFT temporal intelligence integration](#episode-012--pre-sft-temporal-intelligence-integration)
- [Episode 013 — Unified location playback and bounded demo preparation](#episode-013--unified-location-playback-and-bounded-demo-preparation)
- [Episode014 — Collection-wide offline inference campaign](#episode014--collection-wide-offline-inference-campaign)
- [Unified local environment — 2026-12-22](#unified-local-environment--2026-12-22)
- [Episode 015B — Schema 3 consolidation — verified 2026-12-23](#episode-015b--schema-3-consolidation--verified-2026-12-23)
- [Episode 015C — Standalone supervision review](#episode-015c--standalone-supervision-review)
- [Episode 016 closure — Official five-update T0 completed](#episode-016-closure--official-five-update-t0-completed)
- [Episode 017 — Product presentation and evidence consolidation](#episode-017--product-presentation-and-evidence-consolidation)
- [Episode 018 — Bulk supervision preparation and scope correction](#episode-018--bulk-supervision-preparation-and-scope-correction)
- [Episode 019 — Frozen first local SFT experiment](#episode-019--frozen-first-local-sft-experiment)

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

## Episode 004 - Model Selection and Rationale

Date: 2026-12-21
Status: Decision finalized; implementation pending.

### Model Choice

- Primary: Qwen/Qwen3-VL-4B-Instruct.
- Lightweight fallback: Qwen3-VL-2B-Instruct.
- Inference: Hugging Face Transformers + PyTorch.
- Initial post-training: Multimodal SFT with PEFT LoRA.

### Why Qwen3-VL-4B

- Balances visual reasoning quality, compute requirements
  and practical post-training support.
- Native multi-image and video understanding supports
  temporal comparison and multi-image inputs.
- The 2B/4B/8B family allows substantial code reuse
  across different hardware configurations.
- Established training ecosystem reduces implementation
  effort within the established training ecosystem.

### Why VLM Instead of Video Generation

- Task alignment: Understand and explain real visual
  changes rather than synthesize new frames.
- Grounding: Identify what remains, what changed and
  what is uncertain using observed visual evidence.
- Training alignment: Human-corrected textual responses
  naturally support multimodal SFT and DPO datasets.
- Frugality: Avoid unnecessary generation infrastructure
  and computational overhead during initial development.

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
  and identical provider bytes cannot be guaranteed.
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
  viewpoint suitability and human-review status. Images alone are not training examples. Rights and evaluation separation remain
  prerequisites for training.
- Removed scheduled collection settings, transaction receipts, locking, persistent
  transfer accounting, extra review/import commands and crash-injection testing.
  Retained timeouts, bounded retries/rates, decode/hash checks, path/size/rights
  checks and atomic manifest replacement. Concurrent invocations are unsupported.
- One collector, pinned minimal dependencies and four focused offline test groups
  are sufficient for the pilot. No additional framework was introduced.
- Verified this revision: config JSON and unchanged source targets (24 images,
  six locations), documentation links/whitespace and Git ignore rules passed.
  Source report, validation images/manifest/contact sheets and existing IDE files
  match their pre-revision hashes. No runtime files or data directories added.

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
  deterministic slideshow. Picture narratives and voiceover were not implemented.
  JSON files suffice initially; no database or video-generation training.
- Rationale: separate expensive inference from responsive visualization and
  reuse the same reasoning contract for teacher supervision and student SFT.
  Initial 4B inference candidate retained; final teacher/student choices depend
  on measured quality and hardware. No real-user feedback dependency.

### Decision - Elastic Collection

Historical review found that the fixed pilot used explicit targets: raising a cap
did not create dates/locations. The size/discovery CLI was absent at that stage.
The fixed pilot was preserved for reproducibility.

## Episode 008 - Portable VLM Inference and Explicit Harness

Date: 2026-12-21
Status: Implemented on dev; actual MPS pair inference executed. Changes await review.

### Foundation and installation

- Initial checkout was clean on dev at `632e8f3`, matching cached origin/dev;
  no remote refresh, commit, push or merge. That commit contains the completed
  Episode 007 milestone; earlier uncommitted-status notes are historical.
- Re-read project/architecture/progress, collection plan/config and loader. Collector
  implementation, pilot configuration and both data folders remain unchanged.
- Verified Apple M4 Max, 64 GiB unified memory, macOS 26.6.2 arm64; about 28 GiB
  free before installation. Existing standard Hugging Face caches held other Qwen
  models, but no Qwen3-VL checkpoint. No alternate environment/weights were reused
  as project prerequisites. The new checkpoint is cached once, outside Git.
- Verified [official Qwen checkpoint](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct),
  its [config](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/blob/ebb281ec70b05090aa6165b016eac8ec08e71b17/config.json),
  [Transformers 4.57.3 support](https://huggingface.co/docs/transformers/v4.57.3/en/model_doc/qwen3_vl)
  and [PyTorch wheel pairing](https://pytorch.org/get-started/previous-versions/#v291).
  Pinned Qwen/Qwen3-VL-4B-Instruct revision
  `ebb281ec70b05090aa6165b016eac8ec08e71b17`; repository artifacts total approximately
  8.887 GB, with two safetensors weight shards. No second model downloaded.
- Fresh dedicated Conda `vlm-time-machine-inference`: Python 3.12.12, Pillow 12.0.0,
  torch 2.9.1, torchvision 0.24.1, transformers 4.57.3, huggingface-hub 0.36.0,
  tokenizers 0.22.1, safetensors 0.7.0, NumPy 2.3.5. `pip check` passed. Transitive
  packages resolve at installation; direct/runtime pins are in the environment file.
  Roughly 19 GiB free after environment and weights. No existing environment altered.

### Implementation and decisions

- Added configs/inference.json, environment-inference.yml, scripts/infer.py,
  scripts/vlm_adapter.py, scripts/vlm_harness.py and tests/test_inference.py.
  README/ARCHITECTURE/PROGRESS and ignored PROJECT.md updated.
- Configurable checkpoint/revision, cache/offline mode, adapter, device/dtype,
  attention, image limits, generation settings, manifest/window, output and harness.
  Compatible dense Qwen3-VL checkpoints need config changes; other families need
  another adapter. Only 4B tested; no finalized teacher/student selection.
- Explicit model-independent harness owns fixed instructions, canonical pixel/text
  messages, aliases and the original architecture schema-v1 contract. The adapter
  owns model templates, processor/tensors, model loading and generation. Changing
  model families must not silently change the task or its version.
- Only chronological pixels, opaque aliases, alignment and human-review enums reach
  the model. Strip Pillow metadata/EXIF/filenames. Do not pass location, capture
  dates, source captions, canonical IDs, file paths, attribution or prior assessment
  text. This reduces textual shortcuts; visible timestamps, credits and recognizable
  landmarks remain in the photographs. Metadata-conditioned work is deferred.
- Keep the full contract: persistent elements, endpoint-supported changes,
  uncertainties, adjacent suitability and captions. Validation rejects malformed
  JSON, unknown/duplicate keys, invalid references/types, missing evidence, reversed
  transitions and overlong text. No extraction/repair, retry agent or filled defaults.
- Results have unique timestamp/random filenames, raw/parsed output, explicit
  status/errors, canonical resolved output only if valid, trusted image/location
  metadata, alias mapping, model revision, independent harness hash/version, adapter
  version, effective config, runtime/dependencies, actual vision tensor grids/token
  counts and synchronized inference duration. No images duplicated into results.
- One generation per selected window; the model is reused across requested
  sequences. Contiguous 2–21-image windows are supported; only pairs model-tested.
  Outputs stay below configurable data root. Runtime generation failures remain
  saved and stop the batch; initialization failures report before a result exists.
- Auto backend order CUDA → MPS → CPU. MPS auto dtype float16; CPU float32; CUDA
  bfloat16 where supported, otherwise float16. Explicit overrides, SDPA/eager,
  image pixel limits and KV cache settings available. No sharding, offload,
  quantization, automatic OOM recovery or claim of CUDA/CPU model verification.

### Actual attempts and harness changes

All attempts used the same real adjacent pairs: Harvard March 15 → June 15, 2024;
Grinnell September 27, 2016 → September 6, 2025; Eiffel July 26, 2010 → May 26, 2017.
Those dates came only from the manifest. All sequences remain pending human review.
MPS float16 SDPA, greedy decoding, seed 0, 65,536–262,144 pixels/image and 1,800
maximum generated tokens. No MPS CPU fallback. The first model load took 393.56 s,
including approximately six minutes downloading weights and one retried Hub
metadata timeout. Generation timings exclude model load.

- `temporal-v1`, aliases image_1/image_2: Harvard 26.22 s, invalid field
  `to_image_2`; Grinnell 23.83 s valid; Eiffel 24.71 s valid. CLI exited 1 because
  Harvard failed validation, and saved all three outputs.
- `temporal-v1.1`: explicit reminder that field names are fixed and aliases are
  values. Harvard 22.09 s repeated the key error; Grinnell 24.66 s valid; Eiffel
  24.45 s malformed JSON (missing colon/value after `to_image_2`). This prompt
  clarification did not resolve the problem. All attempts remain saved.
- `temporal-v1.2`: use I01/I02/... aliases that do not resemble image-reference
  field names, retaining the fixed-key reminder and unchanged schema. Alias
  construction is shared by the harness and application mapping. This is a task
  version change, independent of the adapter/checkpoint. No contract simplification
  or post-hoc repair was made.

### Final v1.2 results for manual inspection

The final cached run exited 0: **three valid results**, model load 3.99 s. Harness
source hash: `1919c142619c2d27b72797844ae3dffabd607337b7cfc5cfb1b7b59655448325`.
These filenames identify actual executed, Git-ignored JSON envelopes, not
illustrative fixtures. The historical files are no longer present locally at
milestone closure; their recorded results are preserved below.

| Pair | Generation | Tokens | Actual result |
| --- | ---: | ---: | --- |
| Harvard 2024-03-15 → 2024-06-15 | 23.98 s | 485 | `data/inference/20261221T212839445770Z-22af449d42ce.json` |
| Grinnell 2016-09-27 → 2025-09-06 | 21.59 s | 503 | `data/inference/20261221T212901039025Z-b626b61391d1.json` |
| Eiffel 2010-07-26 → 2017-05-26 | 24.64 s | 551 | `data/inference/20261221T212925681296Z-52f874e52675.json` |

Actual generated captions, unchanged:

- Harvard: “The hillside transforms from bare and gray to lush and green, indicating a seasonal shift.”
- Grinnell: “The lake's surface becomes more textured with ice floes, and a small pool of water appears in the lower right.”
- Eiffel: “From a cloudy, monochrome scene to a bright, colorful daytime view.”

All nine attempts remain under data/inference/: six structurally valid and three
invalid across three harness revisions. None was repaired or overwritten. This is
functional troubleshooting on three pairs, not an accuracy benchmark or evidence
of general JSON reliability. The final run consumed two actual image grids per
pair: Harvard/Grinnell `[1,26,36]` each, Eiffel `[1,38,26]` each. Prompt tokens were
966/966/992; no final response reached the 1,800-token limit.

Final output caveats: Harvard correctly identifies foliage change but refers to
camera temperature/exposure visible in the photographic overlay and says the time
of year is unstated despite a visible timestamp. Grinnell still mislabels the rock
wall as a glacier terminus; “no visible ice floes” in the earlier lake is too strong
(a small bright floating feature is visible), and “has formed” overstates what a
newly visible pool proves. Eiffel now rates suitability limited and notices the
monochrome/color difference, but its reason asserts a season difference while
its uncertainty says season is indiscernible; viewpoint limitations remain weak.
It also continues naming the landmark. These outputs need human review before
supervision or factual product presentation; their trusted timing/provenance and
image references are usable without accepting every generated claim.

### Validation and limitations

- Nineteen offline tests pass: original eleven collector tests plus eight inference
  tests covering override/path validation, device decisions, metadata isolation,
  actual pixel preservation, strict output rejection/reference resolution, longer
  transition coverage, adapter processor boundary and valid/invalid/runtime-error
  result storage without overwrites. Tests do not download a model or need samples.
  An initial test assertion was corrected to resolve macOS /tmp → /private/tmp.
- Final integrity audit loaded all 24 observations across eight sequences without
  errors. Reparsed all nine saved responses, checked canonical outputs/status,
  confirmed the unchanged manifest hash and exact selected trusted metadata,
  matched current-harness messages/hash, and checked image grids and prohibited
  metadata absence. Original eleven tests also passed in the collection environment.
  CLI help, local documentation links, Git ignore rules and git diff --check passed.
  Final Git state: three tracked docs modified, six inference files untracked;
  PROJECT.md/results ignored. HEAD remains 632e8f3 on dev; no publication actions.
- Actual processor outputs contain vision tensors and one image grid per input;
  all output image references are validated and resolved to manifest IDs. Message
  audits retain exact allowed text/order and image dimensions; no prohibited
  metadata is passed in the prompt or pixel-object metadata.
- Structural validity is not visual truth. Inspecting the first attempts against
  the actual photographs found a Grinnell rock wall incorrectly called a glacier
  terminus, an unsupported claim of measurable change, and insufficient attention
  to lighting/season confounds. A new visible pool does not establish its formation
  date. Eiffel's first valid output rated comparison good despite substantially
  different viewpoint/framing and monochrome versus color rendition, and named
  the recognizable landmark despite the instruction to avoid place names.
  These are recorded failures, not corrected source data or accepted supervision.
- Only macOS MPS float16 SDPA and this checkpoint are verified. CPU/CUDA, other
  dtypes/checkpoints and real longer-sequence generation are unverified. Low pixel
  limits can hide details. Greedy/seeded execution is not a cross-backend identity
  guarantee. The environment is not a fully locked transitive dependency graph.
- No elastic collection, visualization, large-scale supervision, SFT, formal
  evaluation, extra model integration or agent orchestration was implemented.

### Historical reproduction

Fresh install and activation (already installed locally):

```sh
conda env create -f environment-inference.yml
conda activate vlm-time-machine-inference
python scripts/infer.py --config configs/inference.json
python scripts/infer.py --local-files-only
python scripts/infer.py --inspect-inputs
python -m unittest discover -s tests -v
```

README describes CPU/CUDA wheel choices, explicit device/dtype/model overrides,
cache/data relocation and longer windows. Preserve the entire data root and shared
model cache when moving machines; no machine-specific paths are required in code.


## Episode 009 - Configurable Context and Architectural Decision

Date: 2026-12-21 (local; saved runs use December 22 UTC)
Status: Implementation, paired ON/OFF checks and independent user verification complete
on dev; milestone closure recorded below. Earlier uncommitted-status notes are historical.

### Decision and continuity

- Started from the Episode 008 uncommitted dev work at HEAD 632e8f3. Reviewed actual
  runner, loader, adapter, harness, schema and all four continuity documents. Kept
  one pipeline: collect_data loads; infer configures/selects/routes/stores;
  vlm_harness owns the model-independent task/messages/validation; vlm_adapter owns
  model-specific preprocessing/tensors/generation. No duplicate implementation.
- Previous temporal-v1.2 supplied chronological pixels, I01/I02 aliases, alignment
  and human-review enums, while withholding dates/location and descriptive metadata.
  That was a controlled visual-reasoning baseline, not an enduring product rule.
  The implemented task used known context without replacing visual evidence.
- Add `metadata: "on"` to central config, with CLI `--metadata on|off`. **ON is the
  product default by design rationale,
  not demonstrated empirical superiority.** These six pair runs are smoke checks,
  not a benchmark, teacher ranking or metadata-ablation conclusion.
  OFF remained selectable for controlled comparisons.
- Keep Hugging Face Transformers/PyTorch for core inference. Neither
  vLLM nor Ollama was introduced; no dependency changes were needed.

### Exact input policy and missing-data contract

- Both modes: ordered RGB pixels, opaque I01/I02/... aliases, fixed task and JSON
  output contract. Explicitly tell the model that the application supplies
  chronological order; it need not independently infer the order.
- ON additionally receives capture.value, capture.precision, capture.uncertainty,
  location.name and deterministic adjacent elapsed days. The runner projects only
  those allowed source fields; the harness centrally formats them as location_name,
  captures[{image_id, capture_date, precision, uncertainty}] and
  elapsed_days[{from_image_id, to_image_id, days}].
- Missing capture date/location name is `unknown`. Missing precision/qualifier also
  becomes `unknown`; available source precision and uncertainty text are preserved.
  Year/month values remain year/month values without fabricated exact dates. Only
  two day-precision values permit a signed calendar-date difference; otherwise
  days=`unavailable`. Leap days, zero days and reversed dates are deterministic.
  Negative differences expose conflicting context without reordering the images.
  Day differences are nominal calendar differences, not exact exposure durations;
  the source uncertainty still applies. Malformed dates at declared day/month/year
  precision fail explicitly; unknown precision never enables elapsed-day calculation.
- OFF passes no contextual manifest fields. Neither mode passes prior alignment,
  human-review status, prior change/suitability assessments, reference answers, image viewpoint,
  source captions/title, coordinates, attribution/licensing or storage information.
  Canonical IDs and filenames stay outside messages. Fresh RGB images strip EXIF,
  Pillow info and filename attributes. OFF cannot remove dates, signs, landmarks
  or other information already visible in photograph pixels.
- Preserve all original selected observation records, sequence and location metadata
  in the result envelope, independent of mode. A missing location record remains
  null there. Explicit sequence loading accepts missing capture dates/location
  records while retaining source order and integrity checks; collector known-date
  requirements and location-based sorting remain unchanged.
- New task instructions require image-grounded observations, context as support,
  distinction between observations and explanations, independent comparison
  suitability, uncertainty and temporal-inconsistency reporting. Calendar/location
  alone cannot establish physical, seasonal or causal changes. ON captions use
  relevant context without forced repetition. OFF must not invent dates/durations/
  location metadata; visually supported landmark recognition and text reading are
  permitted. Existing uncertainties and pair_suitability cover these concerns.

### Files, methods and provenance

- configs/inference.json: metadata default ON; harness temporal-v2. Model, revision,
  device/dtype, image limits and generation settings otherwise unchanged.
- scripts/collect_data.py: validate_record gains require_capture (default true);
  load_observations permits missing dates/location records for explicit sequences.
  No collection discovery/storage/manifest changes.
- scripts/infer.py: read_config adds metadata CLI/validation; prepare_request
  projects allowed contextual fields only in ON mode; run records mode and schema
  provenance. Selection, adapter calls, raw response retention and unique storage
  remain the same. Metadata is never routed through adapter configuration logic.
- scripts/vlm_harness.py: new SYSTEM and MODE_INSTRUCTIONS, centralized
  format_context, revised build_messages and OUTPUT_SCHEMA_VERSION constant.
  Original generated output contract/validation remain schema 1; no redundant
  output fields. Prior alignment/review input arguments are removed.
- Result envelope schema **2** adds generated_output_schema_version=1 and explicit
  metadata_mode, also present as effective_config.metadata. Harness **temporal-v2**
  source hash covers task/contract, both mode instructions, formatting, construction
  and validator. Hash: 8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975.
  Both modes share that hash; saved mode and exact canonical model-visible text
  distinguish requests. The audit retains image order/dimensions, not duplicated
  pixels. Adapter remains qwen3_vl **1**, byte-for-byte unchanged. Model remains
  Qwen/Qwen3-VL-4B-Instruct at ebb281ec70b05090aa6165b016eac8ec08e71b17.
- Old result envelopes are never rewritten. No repair, forced missing-field defaults,
  automatic prompt retry, new adapter or additional model was introduced.
- tests/test_inference.py: new configuration, centralized context, actual adapter
  message-boundary and missing-context loader checks; existing storage tests also
  confirm original metadata/provenance preservation in both modes. README,
  ARCHITECTURE and ignored PROJECT.md updated to the actual implementation.

### Automated and input inspection checks

- Existing 19 tests passed before changes. Current suite has **23 passing tests**,
  including the original eleven collector tests. New/updated checks cover ON
  default and config/CLI override, invalid mode, day/month/year/unknown precision,
  missing dates/name/location record, leap-day/zero/negative differences, malformed
  dates, no fabricated exact dates, source qualifier preservation and opaque aliases.
- Exclusion tests inspect the actual messages handed to the adapter's processor and
  the image objects it receives, not only message_record output. Fixtures contain
  Harvard dates/name, 42.5378/-72.1715 coordinates, canonical source IDs, filenames,
  EXIF/Pillow metadata, captions, prior alignment/review/suitability and attribution.
  OFF excludes contextual values; both modes exclude judgments and forbidden fields.
  Changing prior judgments does not change either mode's model-bound text. Pixel
  bytes survive while EXIF/info/filename attributes do not.
- Actual --inspect-inputs completed for all three pairs in both modes. ON includes
  Harvard 2024-03-15→2024-06-15 (92 days), Grinnell 2016-09-27→2025-09-06 (3266 days),
  Eiffel 2010-07-26→2017-05-26 (2496 days), all at recorded day precision with source
  uncertainty qualifiers and location names. OFF includes order/aliases and no
  contextual block. No prior alignment or review fields appear in either mode.

### Actual ON/OFF inference and side-by-side inspection

The following records describe the episode runs. These six historical JSON files
are no longer present locally at closure; the later user-run files are linked below.

Ran the same first adjacent pairs from Episode 008 once per mode, using only the
cached Qwen checkpoint (`--local-files-only`). Both commands exited 0. All six
responses parsed and passed the unchanged generated schema/reference rules. No
response was repaired or rerun to select a better answer. MPS float16 SDPA, seed 0,
greedy decoding, max_new_tokens=1800 and image pixel limits 65,536–262,144 were held
constant. Temperature/top_p remain in config but are disabled for greedy generation.

| Pair | ON result / seconds | OFF result / seconds |
| --- | --- | --- |
| Harvard | `data/inference/20261222T042323221756Z-e088a02c3958.json`, 45.98 s | `data/inference/20261222T042532453956Z-7970ccaa0a46.json`, 26.98 s |
| Grinnell | `data/inference/20261222T042355996083Z-d0a3333430b1.json`, 32.77 s | `data/inference/20261222T042558306210Z-ccee5c9899ce.json`, 25.85 s |
| Eiffel | `data/inference/20261222T042433386910Z-e4563f183d49.json`, 37.39 s | `data/inference/20261222T042633713592Z-c0b039dbc8ca.json`, 35.41 s |

Model load was 8.32 s ON / 5.83 s OFF, separate from generation. Generated token
counts were ON 459/331/364 and OFF 297/290/383. No response hit its token limit;
vision tensors contained two grids per request. These are single-run observations,
not controlled performance measurements or evidence that metadata changes speed.

Representative actual ON input (Harvard): location_name=`EMS Tower, Harvard Forest,
Petersham, Massachusetts`; I01=`2024-03-15`, I02=`2024-06-15`, both precision=`day`;
elapsed_days=92. Both records retain the exact qualifier: “Overlay differs from
filename by 1 second (2008/2016) or 32–33 seconds (2024/2026). Do not treat as
calibrated sub-minute capture time.” OFF supplies the same pixels and aliases with
“The application supplies these observations in chronological order: I01, I02”
and no contextual block. Exact full text is retained in each result's
model_visible_messages; this audit does not substitute a separately invented prompt.

Actual generated captions, unchanged:

| Pair | ON | OFF |
| --- | --- | --- |
| Harvard | The forest transitions from bare in early spring to lush green in late spring. | The hillside changes from bare, misty trees to dense, green foliage under a brighter sky. |
| Grinnell | Snow patches appear diminished, suggesting glacial retreat over 3266 days. | The lake and surrounding terrain appear slightly altered in snow coverage and lighting, suggesting a change in time of day or season. |
| Eiffel | From a black-and-white view with overcast skies to a color view under clear blue sky. | A black and white view of the Eiffel Tower with trees and people, transitioning to a color view with a clear blue sky and different tree foliage. |

Functional review, against the actual photographs:

- Harvard ON describes increased foliage with endpoint evidence and suitability
  good. Its spring labels use contextual interpretation (season boundaries depend
  on convention), not an exact date assertion. The camera temperature/exposure
  remark is supported by visible image overlays; those fields were not injected
  as manifest text. OFF's caption describes the foliage change but changes=[] and
  uncertainties=[] omit supporting change records. Both are structurally valid.
- Grinnell ON marks suitability limited and says there is insufficient evidence
  to confirm/deny snow/lake change, yet its caption suggests glacial retreat.
  This is a substantive internal contradiction/unsupported interpretation. The
  number 3266 itself is the correct supplied calendar gap; a correct duration does
  not justify retreat attribution. It also calls the rocky cliff a glacier face.
- Grinnell OFF says lighting/composition are consistent despite obvious shadow/haze
  differences, marks suitability good, and leaves changes/uncertainties empty while
  its caption suggests time-of-day or seasonal change. That explanation is not
  established by the images. These failures are retained, not corrected claims.
- Eiffel ON marks limited and discusses rendition/foreground overlap, but attributes
  differences partly to seasonal variation without establishing it visually.
  OFF marks unsuitable and reports composition/lighting uncertainty. Its reason
  denies comparison of persistent elements despite listing the tower as persistent,
  and its caption describes the views instead of explaining the unsuitable-pair
  limitation requested by the prompt. Structural validation cannot enforce these
  semantic requirements. Naming Eiffel in OFF is legitimate visual recognition,
  not evidence of metadata leakage.
- OFF generated no explicit capture dates, elapsed day counts or unsupported place
  metadata in these three runs. ON did not invent additional exact dates/durations;
  its one numerical elapsed-time claim matched supplied context. No requirement to
  repeat every supplied field was applied. No formal accuracy comparison or claim
  that ON or OFF is better follows from these observations.

Final integrity/provenance checks: all six saved responses were reparsed; canonical
reference mapping, original observations/sequence/location, effective mode, schema
versions, current harness hash, adapter identity, model revision, manifest hash,
vision tensor count and exact recorded canonical messages matched the current
request preparation. All 24 observations/eight sequences still pass loader checks.
A before/after SHA-256 inventory verified all 52 pre-existing data/result and
adapter/environment/pilot-config files unchanged, including all nine prior inference
results. Only six new ignored result files were added. Temporary inspection files
were removed. Dependencies and the Qwen adapter were unchanged.

Limitations: these are six functional pair checks, not statistical evaluation;
strict schema validity does not prove grounding or instruction adherence. Unknown/
partial-date and missing-location behavior is tested with synthetic fixtures, not
extra model runs. CPU/CUDA, other dtypes/checkpoints and real longer sequences remain
unverified. There is no blocker to the implemented metadata controls or cached MPS
workflow; generated claims still need review. Teacher integration and formal model
comparisons remain separate work.

### Chitrarth-1: documentation-only feasibility

Chitrarth-1 remains an **optional, unverified Indian-context teacher candidate**.
The official checkpoint is named [krutrim-ai-labs/Chitrarth](https://huggingface.co/krutrim-ai-labs/Chitrarth),
with [repository](https://github.com/ola-krutrim/Chitrarth). No assumed quality
advantage, no installation, weight download, remote-code execution or adapter.

- Accessibility: public Hugging Face metadata reports private=false, gated=false;
  four safetensors shards total **15,601,584,144 bytes (~15.60 GB)**. Metadata revision
  checked: 5457ead4c1c0e3ae5bca67bb5d1d114c318762af; GitHub master was
  02424f90906af970bd9a77eadfad6b961ee79c54. Public listing was verified, not an actual
  weight transfer. It is an approximately 8B model advertised for ten Indic languages
  and English; that scope is a reason to investigate, not evidence for our task.
- License: the model card points to the [Krutrim Community License v1.0](https://huggingface.co/krutrim-ai-labs/Chitrarth/blob/5457ead4c1c0e3ae5bca67bb5d1d114c318762af/LICENSE).
  It has attribution, research/noncommercial, distribution, commercial-use and
  derivative-model conditions; it is not an unrestricted Apache/MIT grant. Its
  commercial-use definition references over one million monthly active users, and
  separate clauses impose additional restrictions. Teacher-output reuse and any
  intended deployment need rights review against the full terms, not approval
  inferred from public weight access. No licensing clearance is claimed here.
- Native multi-image: [official inference.py](https://github.com/ola-krutrim/Chitrarth/blob/02424f90906af970bd9a77eadfad6b961ee79c54/chitrarth/inference.py)
  takes one image_file and inserts one image token. The lower-level
  [multimodal implementation](https://github.com/ola-krutrim/Chitrarth/blob/02424f90906af970bd9a77eadfad6b961ee79c54/chitrarth/model/chitrarth_arch.py)
  handles image lists/5D tensors and multiple image-token positions, but a supported
  native multi-image inference path, correct alias association and temporal quality
  are **not established** by a documented example or runtime test.
- HF/PyTorch: custom ChitrarthForCausalLM and MPT code use Transformers/PyTorch;
  they are not compatible with our Qwen adapter. The [requirements](https://github.com/ola-krutrim/Chitrarth/blob/02424f90906af970bd9a77eadfad6b961ee79c54/requirements.txt)
  specify torch 2.5.1, transformers 4.37.0, flash_attn 2.5.8, accelerate 0.21.0,
  bitsandbytes 0.45.1, deepspeed 0.9.5, peft 0.4.0, sentencepiece 0.1.99,
  NumPy 1.26.0 and other packages. The README suggests Python 3.10. Current project
  environment compatibility is unverified and those pins differ substantially.
- Custom/remote code: the [official loader](https://github.com/ola-krutrim/Chitrarth/blob/02424f90906af970bd9a77eadfad6b961ee79c54/chitrarth/model/builder.py)
  directly imports repository custom classes; its main Chitrarth path does not set
  trust_remote_code. Hub config advertises custom auto_map entries, including
  modeling_mpt.py absent from the inspected checkpoint file listing. Native
  AutoModel loading or simply enabling trust_remote_code is therefore not verified.
  No compatible integration adapter was implemented.
- Storage/runtime: allow the 15.60 GB checkpoint plus the external
  google/siglip-so400m-patch14-384 vision checkpoint loaded by the
  [vision loader](https://github.com/ola-krutrim/Chitrarth/blob/02424f90906af970bd9a77eadfad6b961ee79c54/chitrarth/model/multimodal_encoder/siglip_encoder.py),
  environment and caches. Sixteen-bit parameter memory alone is roughly 16 GB,
  before vision weights, activations and KV cache. Actual peak RAM/VRAM and latency
  are unmeasured. Official inference hardcodes .cuda()/half(); config selects flash
  attention and a 4096-token context. CPU/MPS portability, our dependency versions
  and fit/performance on this Mac are unverified; do not assume native compatibility.

### Independent manual verification

Use the existing environment/cache; no new checkpoint is needed:

```sh
conda activate vlm-time-machine-inference
python -m unittest discover -s tests -v
python scripts/infer.py --metadata on --inspect-inputs
python scripts/infer.py --metadata off --inspect-inputs
python scripts/infer.py --metadata on --local-files-only
python scripts/infer.py --metadata off --local-files-only
```

The default sequence list selects the same first adjacent Harvard/Grinnell/Eiffel
pairs. Add --sequence phenocam-harvard-2024 for a single pair. Reruns create new
files; inspect status/validation, raw_response, parsed_output/output and recorded
mode/context/provenance. The user will push the reviewed milestone commit; no merge
is part of this closure.

### Independent user verification and milestone closure

The user personally inspected inputs and ran the Harvard Forest pair in both modes.
The saved [ON result](data/inference/20261222T043618296814Z-00dcc498125b.json) and
[OFF result](data/inference/20261222T043707046577Z-e1ae4c05a7d8.json) confirm these metrics:

| Metric | Metadata ON | Metadata OFF |
| --- | --- | --- |
| JSON validity | Valid | Valid |
| Inference time | 43.57 s | 26.33 s |
| Persistent elements | 1 | 1 |
| Changes | 1 | 0 |
| Uncertainties | 1 | 0 |
| Pair suitability | Good | Good |

ON returned a more complete structured response for this example. OFF described
foliage change in its caption but returned an empty changes array. These are
independent functional checks, not evidence of general accuracy improvement or
controlled speed comparisons. Existing factual and uncertainty limitations remain.

Closure reran all **23 automated tests** (11 collection, 12 inference): passed.
No additional inference was needed. Local documentation links and whitespace checks
passed after historical result links were converted to recorded filenames. Only the
two user-run JSON files remain locally; closure preserved all existing data and
results. Data/results, IDE files, Python caches and PROJECT.md remain ignored;
model weights/cache are outside the repository, and no credentials are tracked.
Documentation now includes the actual workflow
and preserves the existing decisions and history. Episodes 008–009 are closed with
a reviewed commit on dev; pushing remains the user's responsibility. No new
functionality, dependencies, collection, evaluation framework or training was added.


## Episode 010 - Elastic Collection and Training-Data Compatibility

Date: 2026-12-21 (local)
Status: Implemented and offline-tested on dev; no campaign, real dataset or commit.

### Decision and implementation

- Started clean on dev at 7a0a942, matching cached origin/dev. Reviewed continuity,
  architecture, collection plan, collector and actual inference envelope. Functional
  inference is now verified, so scaling temporal coverage can proceed without
  changing the image/manifest interface. Preserve the fixed pilot and both data
  folders; requested image counts remain ceilings rather than targets to fill with
  unrelated photographs.
- Added configs/collection_elastic.json and extended collect_data.py. One collector
  still owns source provenance, file reuse/downloads, integrity and atomic manifests.
  New collection_args/validate_config expose fixed/elastic selection and CLI limits;
  discover_elastic/sample_dates/site_distance implement bounded PhenoCam catalogue
  pagination, deterministic temporal sampling and approximate location diversity.
  phenocam_record now shares identity/date/provenance construction between modes.
- Elastic defaults: at most 100 images, 10 sites, 10 images/site; inclusive 2024
  range, start-anchored 30-day grid with three-day tolerance, nearest earlier tie,
  5 km separation, 20 catalogue pages and 100 candidate cameras. Retain at least
  two dates per camera/year; unknown coordinates and unusable groups yield issues
  or shortfalls. Existing schema-2 sequence IDs and canonical image IDs are retained.
- Preview uses metadata only and writes nothing. Collection, reserved for the user,
  freezes exact records in collection_plan.json before any image request. The same
  collect function consumes those records and resumes without catalogue rediscovery.
  Changed selection requires a new root; runtime/byte budgets may change. Frozen
  shortfalls do not automatically backfill cameras. Separate roots protect the pilot.
  All source pacing/timeouts/retry/429 behavior remains in HttpClient.
- Only PhenoCam has elastic support. Existing NPS, LOC and Commons parsers rely on
  curated identity/date/rights associations; automatic temporal grouping would add
  disproportionate scope here. No new provider, dependency, model or serving stack.
- Added scripts/convert_sft.py: one approved result → one portable multimodal JSONL
  example. Preserve exact saved system/user blocks and accepted alias-based assistant
  text. Only image-size audits become verified data-root-relative image paths. No
  independently rewritten prompts, image copies, teacher token IDs or tensors.
  Current harness equality is a check, not the source of emitted prompt text.
- Converter requires an explicit human response review bound to result SHA-256,
  per-image approved training status with review/evidence, and a shared physical
  location split registry. It rejects held/rejected rights, invalid original or
  accepted output, missing references, changed image metadata, bad image integrity,
  altered messages and evaluation locations. Teacher/harness/source/review and
  original/current manifest provenance remain attached. Only review fields may
  change after inference. Existing records were not approved or modified.
- validate_record now recognizes explicit approved/rejected states as well as hold,
  so reviewed records survive collection reuse and observation loading.
  New records still default to hold; recognition is not an approval decision.
  The converter enforces separate rights evidence and response approval.
- Exact prompt parity prevents accidental training on a simplified task or different
  metadata context. Student chat templates and tensors remain processor-owned;
  parity does not imply identical cross-family tokenization. HF/PyTorch remains
  the intended training stack; no training or trainer integration was implemented.

### Verification and limitations

- **35 automated tests passed** in vlm-time-machine-data (Python 3.12.12 / Pillow
  12.0.0): original 23, seven elastic checks and five converter checks. Synthetic
  collection uses in-memory generated JPEG fixtures only. Existing real data was
  never used to create an approved training example.
- Elastic tests cover 100/300 sizes without code changes, CLI/defaults, source/range/
  count controls, deduplicated catalogue/date entries, page/candidate bounds,
  location spacing, singleton avoidance, byte limits, failed-image recovery,
  frozen-plan reuse without metadata requests, budget increases, 429 stopping,
  pilot isolation and direct loading through the unchanged manifest interface.
- Converter tests assert complete ON/OFF message equality against the inference
  harness, exact accepted assistant text and alias contract, image placement/order,
  review/result binding, hold/rights rejection, tampered messages/IDs, image damage,
  path protection, physical-location split rejection, no overwrite, one-line JSONL
  and whole-root relocation. Collection reuse also preserves synthetic approval
  and rejection decisions without granting new approval.

| Proposed campaign | Offline fixture yield | Sampling | Default per-image storage ceiling |
| --- | --- | --- | --- |
| 100 images, 10 locations, 10/site | 100 / 10 sites | 2024, 30-day grid | 400 MiB total upper bound |
| 300 images, 30 locations, 10/site | 300 / 30 sites | 2024, 30-day grid | 1200 MiB total upper bound |

These are synthetic discovery fixtures, not live proposed camera inventories.
Live metadata-only verification of the official PhenoCam camera catalogue failed:
initial sandbox DNS failure, then an authorized request returned **HTTP 429**, with
no Retry-After value. Requests stopped; no alternate-host workaround or image
request followed. Live catalogue pagination, selection yield and actual elastic
image retrieval remain unverified. README supplies the exact preview/collection/
resumption commands for the user's later run. No real campaign was launched.

PhenoCam midday indexes do not supply verified file sizes; previews report null
estimated bytes and a conservative configured upper bound. Catalogue truncation,
site-order selection, missing dates and source errors can lower yields or bias
coverage. Coordinates and same-site grouping do not prove comparable viewpoints
or independent physical locations. Visual and rights review remain necessary.

The converter currently accepts envelope 2, generated schema 1 and the exact current
temporal-v2 hash. It does not migrate old harnesses, authenticate reviewers, infer
legal rights or identify cross-source physical duplicates. A correct shared split
registry is required. JSONL is a portable model-independent interface; actual
student processor/trainer integration and training remain unverified and separate.
Only synthetic approved fixtures were converted; no real training dataset exists.

Final read-only integrity checks loaded all 24 existing observations/eight sequences;
all actual training statuses remain hold. A SHA-256 inventory confirms all 37 existing
data/result files, fixed pilot config and inference runner/adapter/harness unchanged,
with no new data files. Both CLI help commands, 21 local documentation links and
git diff --check passed. The temporary integrity inventory was removed; generated
fixtures were confined to automatically cleaned temporary directories. Git remains
on dev with six tracked files modified and three new files, nothing staged.

### Historical continuity

README documents preview, launch/resume and converter commands. ARCHITECTURE records
actual methods, data flow, review/split formats and processor boundaries. The fixed
collection plan is retained with a pointer to the current extension; ignored
PROJECT.md tracks the handoff. No changes to pilot targets, inference configuration,
harness, adapter, dependencies or existing data/results. No inference/model runs,
teacher supervision, UI, training, evaluation framework, commit, push or merge.


### Episode 010 follow-up - Live pagination debugging

The user-run 12-image/three-location preview failed with “Only approved HTTPS
provider URLs are supported”. Reproduced against the real catalogue. The response
from `https://phenocam.nau.edu/api/cameras/?format=json` reported 1096 records and:

```text
http://phenocam.nau.edu/api/cameras/?format=json&limit=10&offset=10
```

That exact next link reached discover_elastic's next iteration and was rejected by
allowed_url because its scheme was HTTP. The catalogue itself was reached directly
over HTTPS, without a redirect in the instrumented probe. This was a provider
pagination link mismatch, not an unapproved provider host. The official
[PhenoCam access guide](https://phenocam.nau.edu/education/PhenoCam_Access_Guide.pdf)
(Appendix 3) and [network API repository](https://github.com/PhenoCamNetwork/phenocamapi)
identify phenocam.nau.edu/api/ as the API entry point.

Minimal fix: phenocam_catalog_url resolves next links and upgrades only the exact
HTTP authority phenocam.nau.edu and path /api/cameras/ to HTTPS, preserving the query.
It then applies the existing approved-HTTPS validation and exact catalogue path
check. No provider allowlist expansion, HTTP requests or relaxed redirect rules.
The regression fixture uses the actual returned URL; it verifies HTTPS pagination,
relative query resolution and rejection of unexpected hosts, paths, credentials,
nonstandard HTTP ports, fragments and downgrade redirects. All **36 tests pass**
(original 35 plus this regression), including fixed pilot and SFT conversion.

Successful live preview used an isolated temporary root, max_images=4,
max_locations=2, images_per_location=2, at most two catalogue pages/20 candidates,
2024 range, 30-day grid, seven-second request spacing, 16 MiB image storage and
64 MiB transfer caps. One attempt per request bounded this verification run.

| Actual site | Selected capture dates | Proposed images |
| --- | --- | ---: |
| aafcottawacfiaf14e | 2024-01-01, 2024-01-31 | 2 |
| aguamarga | 2024-01-01, 2024-01-31 | 2 |

Preview: exit 0, two chronological camera/year sequences, seven cameras inspected,
zero image requests, 1,106,841 metadata bytes, zero shortfall, no output directory.
The catalogue was intentionally truncated after two pages; acadia, admixpasture and
adrycpasture reported no two sampled dates in the range. The 16 MiB image upper
bound is a configured ceiling, not a measured size. Camera indexes came from
/api/middayimages/<site>/ on the same HTTPS host; selected image URLs are checked
against /data/archive/<site>/<year>/<month>/ and matching dated filenames.

The first actual collection launch hit HTTP 429 during rediscovery, with
Retry-After unspecified. It created no campaign directory/plan and made no image
requests. Requests were stopped for a five-minute cooldown before one bounded
retry; the final outcome is recorded below. The user's pilot, intended campaign
and existing inference outputs were not used as download destinations.


The single retry after the five-minute cooldown succeeded: **4 downloaded, 0 failed,
2 locations, 2 sequences**, 4 image requests and 4,230,901 total transferred bytes
(1,106,841 metadata + 3,124,060 image bytes). Every request used HTTPS. The identical
command then skipped all four records with **0 requests / 0 transferred bytes**.
Image records, sequences and frozen-plan bytes were unchanged on resumption.

| Site/date | Dimensions | Bytes | SHA-256 prefix |
| --- | --- | ---: | --- |
| aafcottawacfiaf14e / 2024-01-01 | 2592×1984 | 1,439,158 | 9e883c5b6ed07a14 |
| aafcottawacfiaf14e / 2024-01-31 | 2592×1984 | 876,436 | 6fac22a42ecd3b06 |
| aguamarga / 2024-01-01 | 2592×1944 | 418,783 | b650a1a545048284 |
| aguamarga / 2024-01-31 | 2592×1944 | 389,683 | 61209ee7dd11c29c |

All four JPEGs decoded; complete SHA-256, size/dimensions, day-level capture labels,
source IDs, credit/license evidence and relative paths passed validation. Both
strictly chronological sequences loaded through load_observations. Actual ON/OFF
requests prepared through infer.prepare_request preserved pixels/aliases and input
exclusions, without importing torch/transformers, loading a model or generating a
response. Visual inspection found shared field/horizon features with added snow in
the Ottawa pair and shared ridge/foreground structures in aguamarga, with weather,
illumination and framing caveats. Sequence review remains pending and training hold.
Aguamarga's source acknowledgement text is empty; the existing network/site creator
and CC BY 4.0 evidence are retained, without inventing a contributor credit.

No further image downloads are authorized in this episode. The four test images,
plan, manifest and diagnostic scripts are temporary verification artifacts and were
removed after checks. Existing user data, pilot and intended elastic campaign remain
unchanged. Large campaigns and sustained provider capacity are not verified by this
four-image check; HTTP 429 remains a possible operational blocker.

### Episode 010 extension - Diversified multimodal collection

The bounded PhenoCam fix/download/resumption check above was completed first. Its
four images remain the only image downloads authorized and performed in this
follow-up. No later PhenoCam requests were made during diversification; no larger
campaign, VLM run, supervision generation or real training conversion was launched.

Historical collection decision: diversify beyond PhenoCam into natural scenes,
urban streets, landmarks and cultural events. Configured queries included Kolkata
and West Bengal alongside global scenes; matching sequences were not assumed to exist.

Implementation extends collect_data.py and adds one central collection_diverse.json;
no new dependency, service, downloader or model integration. Fixed pilot, existing
PhenoCam configuration, loader and SFT converter remain compatible. Source-specific
archive discovery feeds the same frozen plan, collection, integrity, manifest and
resumption path. Source failures are reported independently; one provider's 429
cannot silently replace another source or trigger bypass requests. A shared exhausted
request/transfer budget can still stop further work. Source order is priority order,
not a claim of automatically balanced geographic coverage.

- Commons: official category/search generators with bounded continuation and page-ID
  deduplication. A declared physical subject must occur in title/description. Accept
  only JPEG renditions, unambiguous ISO source dates at their recorded precision,
  date agreement with the file revision, explicit own-work Information records and
  a matching single CC BY/CC BY-SA self-license. Reject artwork-template/ambiguous
  rights cases, missing or approximate dates and unrelated subject descriptions.
  These checks preserve source claims; they do not certify depicted-work rights,
  actual camera overlap, truth of contributor metadata or training eligibility.
- LOC: bounded official Harris & Ewing catalogue searches, then existing item parser.
  Keep exact catalogue years and collection-specific rights evidence. The normalized
  search date (e.g. January 1) is not an exposure day. Ambiguous ranges are skipped.
  Other collections require separately verified date/rights handling, not a generic
  assumption that all LOC images share one license.
- NPS: parse each published left/right ImageComparison block; bind assets to their
  own date/agency credit and matching viewpoint prefix. Six current Glacier National
  Park viewpoints discovered, including separate Grinnell upper/lower ridge pairs.
  View IDs derive from source page + normalized caption prefix, not dates/page order.
  These two views still belong to the same physical glacier for split isolation.
- Controls: configured source list or --source all/comma-separated subset; subject
  list/category or exact physical-subject --query; country/region/city preferences;
  date range, minimum archive interval, total images/location groups, per-location
  images, metadata pages/candidates, storage/transfer and --max-requests. All counts
  are upper limits. Geographic preferences use configured labels or available camera
  text, not verified geocoding. A broad city alone supplies no archive subject.
- Archive sampling preserves disjoint date intervals with a minimum day gap, enabling
  both short event windows and long historical ranges. PhenoCam retains its grid and
  camera/year grouping; binary search preserves its nearest-date/tie semantics while
  avoiding repeated full scans over century-scale ranges in a mixed configuration.
- Context: new contextual_text records keep source descriptions, source/revision URL,
  retrieval timestamp, text-rights evidence and uncertainty separately from capture
  metadata and generated targets. NPS/LOC descriptions are retrieved snapshots;
  Commons records pin a revision. Optional sample-image reuse retains this plan's
  source context. No background text, source caption, rights field or prior judgment
  is added to either metadata mode. The unchanged inference input projection and
  exact-message SFT converter preserve this boundary and all approval/split gates.

#### Actual live discovery (metadata only)

Official access methods checked: [MediaWiki imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo),
[categorymembers](https://www.mediawiki.org/wiki/API:Categorymembers),
[LOC JSON/YAML API](https://www.loc.gov/apis/json-and-yaml/) and the
[NPS published repeat-photo page](https://www.nps.gov/glac/learn/nature/glacier-repeat-photos.htm).
Commons text search returned `cirrussearch-too-busy-error`; it was not retried in a
loop. The separate supported category endpoint worked. No proxy, alternate identity,
HTTP downgrade or CAPTCHA bypass was used. Existing provider allowlist unchanged.

| Actual adapter preview | Proposed observations | Top-level metadata requests | Metadata bytes | Image requests |
| --- | --- | ---: | ---: | ---: |
| Commons, Kolkata, max4 / 2 subjects / 2 each | Victoria Memorial 2012-07-31, 2013-08-04; Park Street 2011-12-21, 2011-12-25 | 4 | 162,036 | 0 |
| NPS, max12 / 6 viewpoints / 2 each | Swiftcurrent 2015/2025; Grinnell lower 2016/2025 and upper 2021/2025; Jackson 2021/2025; Piegan 2015/2025; Sperry 2015/2025 (all exact caption dates retained) | 1 | 60,533 | 0 |
| LOC, max2 / 1 subject / 2 each | Lincoln Memorial 1914, 1915 (year precision) | 12 | 913,210 | 0 |

All three CLI previews exited 0, created no campaign directory/plan/manifest, and
respected their configured request/image/location bounds. The first Commons preview
bounded each subject at two pages/20 candidates; rejected items and truncation were
visible in the report. LOC likewise reported truncated discovery and ambiguous
catalogue years. URLs and rendition metadata were checked, but no new Commons/LOC/
NPS image bytes were fetched; actual fresh downloads remain unverified. Metadata
alone cannot establish that the Park Street photographs show before/during Christmas
or the same street segment. Both dates are Christmas-period candidates, pending
pixel inspection and comparison review.

Canonical candidates from the live previews:

- Commons Victoria: 72596439 and 28785111; Park Street: 18217709 and 40636649,
  all with `commons-<page_id>-thumbnail_width_1280` identities.
- LOC: 2016865064 and 2016865046, with the existing largest-JPEG rendition suffix.
- NPS: published asset UUID identities; the existing fixed pilot UUIDs are preserved.
  New viewpoint IDs do not rewrite existing pilot location IDs or records.

#### Context and additional-source feasibility

- [Wikidata data access](https://www.wikidata.org/wiki/Wikidata:Data_access) documents
  API/entity access and CC0 structured data. [Q3183236](https://www.wikidata.org/wiki/Q3183236)
  links Park Street/Mother Teresa Sarani, India and administrative references. Several
  claims have no references, so background confidence must stay explicit. Such facts
  are contextual background, never image capture evidence or a change-answer label.
- [Wikipedia reuse policy](https://en.wikipedia.org/wiki/Wikipedia:Reusing_Wikipedia_content)
  requires text attribution/share-alike as applicable; media licenses are independent.
  Revision-pinned article text and cited primary sources could supply later background.
  No Wikidata/Wikipedia API integration or automatic text ingestion was added here.
- [Durga Puja in Kolkata on Commons](https://commons.wikimedia.org/wiki/Category:Durga_Puja_in_Kolkata)
  confirms cultural-image discovery leads. A city/event category is not one physical
  location; use a named venue/street and verify dates/overlap before accepting a pair.
  The UNESCO Durga Puja page presented a human-verification challenge in this check;
  it was not bypassed or treated as a collected background record.
- LOC has Indian historical imagery, including
  [Calcutta Eden Garden](https://www.loc.gov/item/2017658186/) and
  [Hughlee boats](https://www.loc.gov/pictures/item/2017658184/). The latter records a
  circa 1890–1910 publication range, not a precise exposure. These are archive leads,
  not supported Harris & Ewing elastic records or verified historical/modern pairs.
- The [Indian Culture Portal announcement](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2235752&lang=2&reg=48)
  establishes cultural/archive scope, but a supported collection API and per-image
  reuse terms were not established. Do not equate a publicly accessible portal with
  public-domain imagery. The [National Cultural Audiovisual Archives policy](https://www.ncaa.gov.in/repository/common/copyright)
  requires permission from IGNCA and contributing institutions; no adapter was added.
  [Nehru Portal policy](https://nehruportal.nic.in/copyright-policy) allows attributed
  reproduction subject to conditions and third-party exceptions, but exact capture
  provenance, temporal pairing and supported machine access remain unverified.

#### Verification and limitations

**46 automated tests pass** in the existing Python 3.12.12 / Pillow 12.0.0 CPU
collection environment: the previous 36 plus 10 focused archive tests. New coverage
includes actual Commons response shape/continuation, duplicate IDs, subject/date/rights
rejection, year/month precision, event gaps, configured geography/query/source/request
limits, independent provider failure, NPS viewpoint/caption/credit binding, LOC date
normalization rejection, frozen-plan reuse, schema-2 loading, source-context retention
and exclusion from actual ON/OFF model-bound messages. Request-budget tests count
retries and exempt cached metadata. Synthetic sample reuse preserves source context
without image downloads. The fixed-pilot and all five SFT tests remain passing.

Limits: source priority can bias yields; bounds intentionally truncate catalogues;
Commons text search was busy; categories are not recursively traversed; automatic
place disambiguation/geocoding and visual overlap validation are absent. LOC support
is collection-specific, NPS parsing depends on the published comparison layout, and
source assertion is not proof of capture accuracy or training rights. Request limits
count top-level HTTP attempts including retries; urllib retains its bounded redirect
handling. Large campaigns, archive downloads and sustained provider throughput remain
unverified. No new dependency or teacher/background ingestion policy is implied.

Final read-only checks: all 24 existing observations/eight sequences loaded and
prepared in both metadata modes without importing PyTorch/Transformers. All actual
training statuses remain hold. All 42 inventoried original files matched SHA-256,
including 37 data/result files and the fixed pilot/inference/converter modules; no
new user-data files. The three new live-preview destination paths never existed.
All 18 local links in the four main continuity documents and git diff --check passed.
Temporary live images had already been removed; metadata probes, cached responses
and the integrity inventory were also removed. Data/results, PROJECT.md, IDE/env and
Python cache paths remain ignored; no generated artifacts are tracked or staged.
Final dev status: six modified tracked files and four new Episode010 files, index
empty, no commit/push/merge. The collection CLI help includes the new controls.

### Episode 010 finalization - Unified registry and simple collection commands

Decision: replace separate campaign/source directories and discovery configurations
with one growing manifest and a flat image directory. This removes routine storage
choices from the CLI, makes relocation a single-root operation, and gives inference,
visualization and training consumers the same canonical image registry.
Historical development decisions above remain as evidence; their directory/command
instructions are superseded by the current README and ARCHITECTURE.

The default central configuration is configs/collection.json. The two uncommitted
elastic/diverse config variants were consolidated; fixed collection_pilot.json is
unchanged. Supported simple commands are --count 300, --query "Kolkata India"
--count 50, --query "Park Street Kolkata Christmas" --count 20 and --query "India
festivals" --count 100 --preview. Count means maximum NEW observations. The same
selection resumes its embedded frozen request; completed requests do not silently
collect again. --new-batch explicitly asks for more; changed query/count gets another
request entry without replacing the dataset. Fixed-pilot additions use the same
collector/storage path and retain their original membership.

Query routing uses configurable physical scenes and coverage tags. Broad Kolkata or
festival queries select named matching scenes, rather than treating a whole city as
one temporal location. Providers without compatible coverage are skipped with reasons;
there is no claim that LOC/NPS/PhenoCam support arbitrary free-text search. General
sampling prefers underrepresented sources then configured countries among eligible
groups. It does not promise equal coverage, automatic place disambiguation or geocoding.
Configured Kumartuli/Durga Puja and Eiffel search leads are not newly verified pairs.

Defaults require complete groups of at least two new observations and no more than
12 photographs per known physical location across requests. Existing above-cap
locations are preserved; Harvard already has 14 stored photographs when validation-only
samples are included, so it receives no additions at the default cap. NPS views of
one named glacier share a cap. Unknown cross-source physical equivalence still needs
human review for sampling and independent evaluation splits. Partial image failures
remain saved/retryable without claiming a complete sequence. Existing sequence IDs
and membership are retained; expanded groups get deterministic membership suffixes.

The shared HttpClient counts discovery and image requests separately. Discovery has
its own ceiling, at most half the total request/transfer budget, and provider shares
when several sources are selected. This leaves retrieval capacity without bypassing
429 or retry guidance. Preview reports source choices/reasons, physical candidate
groups, dates, country coverage, counts, request estimates, image-byte ceilings and
shortfalls. Image estimates remain unknown when source metadata is insufficient.
No new collection network requests or image downloads were made in this finalization.

#### Inventory, migration and retirement

Initial inventory: **49 files / 13,615,016 bytes** including folder metadata. Inputs
were the 24-image fixed-pilot manifest, the 24-image schema-1 validation manifest,
and a user-run Kolkata campaign containing **two** completed Victoria Memorial
observations and its four-target frozen plan. The two existing Harvard inference
results referenced the original pilot manifest hash
`4e9ebe799ea90d29986045bad4ef9436fbbf73c5dab54ec4144c4712d0b333c3`.
The complete pre-migration collection inventory (45 files, excluding inference/root
folder metadata) is retained in the unified manifest's migration record.

scripts/migrate_collection.py first ran inventory-only, then copied/verified and
published, then retired verified originals. It introduces no download or model path.
All source photographs retained their original bytes. Content SHA-256 filenames
make collisions detectable and identical physical bytes reusable without merging
unrelated IDs. Canonical v2 records changed only path; original source dates,
precision, licensing, provenance and reviews remain intact. Conflicting identities,
metadata, sequence IDs or destination bytes stop migration instead of being overwritten.

| Consolidated content | Verified count |
| --- | ---: |
| Active collected observations | 26 |
| Retained validation-only observations | 7 |
| Unique photographs in flat images/ | 33 |
| Additional preserved contact-sheet PNG | 1 |
| Accessible sequences | 13 |
| Legacy validation-ID aliases to canonical IDs | 17 |
| Historical inference JSON files preserved unchanged | 2 |

The seven validation-only records include two extra Harvard dates, two extra Commons
photographs and three Digitraffic frames. Their original eligibility/date semantics
are unchanged. Digitraffic update times were not promoted to capture times. All nine
collected sequences retain their IDs/membership; four compatible validation sequences
(S1–S4) retain IDs with canonical member aliases. The unverified Digitraffic S5 and
original pair/review assessments remain in the archived validation document, outside
active chronological inference sequences and model inputs.

Original manifests, collection plan, contact-sheet HTML and other non-photo artifacts
are archived exactly, with checksums, inside legacy_documents. The contact-sheet PNG
is a flat legacy_assets entry. image_aliases, physical_locations, original collection
memberships, file inventory and verified legacy_references are also application-owned
registry metadata. No second live manifest or campaign image directory is required.
Training/ remains absent. Retirement checked every inventoried original against its
replacement/archive and removed only those verified files; unknown user files would
remain. Existing historical inference files were never rewritten.

#### Inference and SFT compatibility

collect_data.resolve_image resolves canonical or verified legacy IDs through the
unified manifest and checks file integrity. result_registry additionally requires
saved observation metadata to match, allowing only rights-review updates and path
changes backed by migration evidence. It handles historical manifest paths without
editing old result envelopes. The converter uses this same resolver, preserving
teacher/harness/raw-response/review provenance and exact saved system/user/assistant
text. No real response or image was approved and no training dataset was generated.

infer.py adds --list-sequences and --sequence all; explicit sequence selection and
the existing single inference pipeline remain. The harness file/hash, output schema,
Qwen adapter, model checkpoint and dependencies are unchanged. Source/context text
remains excluded from ON/OFF requests. All 13 sequences loaded through load_observations
both before and after copying the unified registry/images to a temporary relocated
root; both historical inference records resolved there. Temporary relocation copies
were removed. The unchanged fixed-pilot configuration skipped **all 24** observations
with **0 discovery requests / 0 image requests / 0 bytes**, retaining all 26 active
records and their original source metadata.

Actual CLI input inspection in both modes on Harvard and Kolkata passed:

| Pair | Actual images | ON context | OFF context |
| --- | --- | --- | --- |
| Harvard 2024 | Two RGB 1296×960 images | March 15 / June 15, recorded qualifiers, 92 calendar days | Opaque aliases, pixels, asserted order and fixed task only |
| Victoria Memorial | Two RGB 1280×853 images | July 31, 2012 / August 4, 2013, contributor qualifiers, 369 calendar days | Opaque aliases, pixels, asserted order and fixed task only |

No canonical IDs, paths, source descriptions or licensing leaked into those requests.
The shared temporal-v2 hash remains
`8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975`.

One actual cached-model generation completed on the migrated Kolkata pair with
metadata ON. Local-only/offline flags prevented checkpoint downloads. Initial sandbox
startup could not see MPS and stopped before generation; execution with MPS access
then succeeded using Qwen/Qwen3-VL-4B-Instruct revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`, MPS float16 / SDPA, Python 3.12.12,
PyTorch 2.9.1, Transformers 4.57.3 and Pillow 12.0.0.

Saved result:
[data/inference/20261222T074523161761Z-3e1018d9d664.json](data/inference/20261222T074523161761Z-3e1018d9d664.json).
Load time **7.43 s**, inference **21.03 s**, **212 generated tokens**, no token-limit
hit. Both image grids were [1,26,38], with pixel_values_shape [1976,1536]. JSON and
canonical reference mapping are valid. Generated output contains zero persistent
elements, zero changes, one uncertainty and suitability **unsuitable**. Its caption:
“Nighttime carriage scene transitions to twilight bridge view.”

Visual inspection of the existing photographs confirms very different framing:
one shows carriages at night; the other shows a lit waterside balustrade at twilight.
No shared structural comparison was established. The model's phrase “different
locations” is stronger than the source's shared Victoria Memorial association can
establish; that claim remains unverified. This is a successful functional run and a
useful example of why named-place metadata is insufficient for viewpoint suitability,
not an accuracy benchmark or approval of supervision. The output is preserved exactly.

#### Tests and remaining limits

**56 tests pass** in the collection environment: the previous 46 were retained and
adapted to the new storage/request semantics, plus nine unified-collection tests and
one historical SFT migration test. Coverage includes the four simple commands,
query-compatible source selection, best-effort source/country balance, physical caps,
complete candidate groups (including configurable per-year minima), reserved retrieval
capacity, resumption-time physical-cap checks, growing manifests, duplicate
bytes without ID loss, interrupted collection resumption, flat paths, migration
conflict refusal/recovery, exact archived documents, ID aliases and root relocation.
Historical SFT conversion retains exact prompts/answers and rejects held images after
migration; only synthetic approved fixtures are used. No dependency changes.

Limits remain explicit: the configurable scene/tag catalogue is not a universal
semantic search; category/search availability can fail; source-specific date/rights
filters and metadata bounds reduce yields. No formal visual registration, worldwide
geocoder, automatic rights approval or cross-source physical-identity resolver exists.
New request budgets reserve capacity but do not guarantee completion under retries.
Large campaigns and sustained provider throughput remain unverified. Only one
foreground writer is supported. UI, teacher dataset generation, training and formal
evaluation remain separate phases. No commit, push or merge.

Final audit checked all **49 pre-migration files**: four remain unchanged in place
(two inference results and two folder metadata files), 34 have byte-identical flat
image/artifact replacements, and 11 have exact checksum-verified document archives.
All three now-saved inference results resolve and validate; all 13 sequences load.
All 18 local documentation links and Git whitespace checks pass. The data root,
PROJECT.md, credentials and IDE/cache paths remain ignored and untracked. Temporary
inspection/inventory artifacts were removed after comparison with the durable
migration inventory. Nothing is staged; dev has seven modified tracked files and
five new implementation/configuration/test files. No commit, push or merge.


### Episode 011 - First functional Time Machine UI

Decision: add a local read-only visual explorer downstream of the existing registry
and saved inference JSON. Ordinary playback must not depend on the inference
stack, GPU or live model calls. Collection was running in another terminal; the
entire real data directory was treated as read-only. No collector, migration,
inference, approval or training conversion was launched in this episode.

Added scripts/app.py, scripts/ui_viewer.html, environment-ui.yml and tests/test_ui.py.
Gradio 6.34.0 HTML/js_on_load compatibility and built-in ImageSlider availability
were checked against official component documentation and the installed package.
A lightweight HTML range comparator shares browser state with the player, avoiding
round trips or mismatched date/caption updates. The separate template contains only
the viewer's HTML/CSS/JavaScript; no frontend build system or extra component package.
Fresh Conda installation succeeded with Python 3.12.12, Pillow 12.0.0 and Gradio
6.34.0. Both package inspection and application construction confirmed that PyTorch
and Transformers are absent and no inference runner/adapter modules are imported.
Transitive Gradio dependencies resolve at installation; this is not a full lockfile.

Implemented: searchable place/sequence selection; earlier/later capture-date controls;
keyboard/pointer before-after reveal; ordinal chronological scrubbing; play/pause and
replay; configurable hold/crossfade timing; synchronized saved captions; persistent
elements, changes/evidence and uncertainties; Context ON/OFF saved-result selection;
source/credit/license/date-qualifier details; refresh; responsive desktop/mobile layout.
Display copies fit without stretching; originals are not modified. The main images
remain prominent, with the concise explanation beside them or below on narrow screens.

Good saved suitability permits a reveal and smooth crossfade. Limited, unsuitable or
unknown pairs use separate photographs. Collection rejection prevents blending;
collection review/alignment remains visibly separate from model analysis. All shown
AI claims/suitability are labeled not human-verified, including structurally valid
results. There is no new approval mechanism or confidence score. Crossfades explicitly
say they are display effects, not captured motion or evidence of intervening changes.
Reduced-motion preferences disable blending. No geometric image registration.

app.read_catalog validates saved status/contract, reparses raw JSON, compares parsed
and canonical outputs, and uses result_registry for historical metadata/path/integrity
checks. Claims join by canonical from/to image IDs plus metadata mode, including pairs
inside expanded sequences. The latest valid result per pair/mode is selected by saved
creation time and filename. Invalid/unresolved records are omitted with a notice.
Missing transitions never receive invented captions; they show Analysis not yet
available. Missing images have placeholders while available neighbours still render.
Source dates/location/attribution are read from the registry, separately from AI text.
Unknown/partial dates retain their precision; timeline spacing represents observation
order rather than elapsed time. Historical result files require no rewriting.

Refresh reads an atomic manifest snapshot and retains the selected sequence when
possible. A temporarily unreadable manifest retains the previous session catalogue;
refresh resets playback. The collector's concurrent additions appeared without code
changes: browser verification began with 17 sequences / 41 photographs, then refresh
showed 18 sequences / 49 photographs while preserving the Victoria selection. These
are observed snapshots, not fixed dataset totals. Only the user's collector wrote data.

Browser playback predecodes frames and uses requestAnimationFrame opacity updates;
no Python request occurs between frames. Default hold is 3.5 seconds, fade one second.
Pause freezes progress, resume continues, hidden tabs pause, and the last frame stops.
Scrubbing retains the selected date when changing viewing mode. The sandboxed iframe
uses safely encoded JSON/textContent, HTTP(S)-only attribution links and a constrained,
source-checked resize message. Loopback-only Gradio sharing is disabled; original
data paths are blocked from generic file serving. In-memory JPEG display copies and
a temporary external Gradio cache keep the data directory read-only.

#### Verification

**65 automated tests pass**, including all previous 56 and nine UI tests, in both
the collection and UI environments. New fixtures cover canonical endpoint/mode joins,
missing transitions, invalid/inconsistent output rejection, suitability/review fields,
missing-neighbour image fallback, failed refresh/recovery/new sequence discovery,
historical migration and root relocation, byte-for-byte read-only rendering, safe
text encoding, partial dates and absence of model-stack imports. All fixture writes
are confined to temporary synthetic roots, not the running collection.

Actual headless Chrome verification used real Harvard and Kolkata images/results:
- Images decoded at their expected dimensions; dragging the reveal to 72% changed
  the visible boundary. Timeline scrubbing selected September 15 correctly.
- Playback produced intermediate blend frames: after pausing at opacity 0.4999,
  the paused value remained unchanged; resume produced 30 measured intermediate
  frames before reaching opacity1. The saved March-to-June caption appeared at that
  transition; advancing to September cleared it and showed missing analysis with
  separate photographs. This verifies actual blending, not abrupt replacement.
- Harvard OFF switched to its different saved caption. Kolkata ON showed its
  unsuitable comparison and explanation; Kolkata OFF kept the photographs and
  showed missing analysis. No claims were regenerated or repaired.
- Refresh retained selection during real concurrent collection. Desktop and 390px
  mobile layouts worked with no horizontal overflow; responsive iframe sizing was
  corrected so the explanation panel remains accessible below the photographs.
- Synthetic limited-suitability and reduced-motion good-pair cases stayed separate
  during playback. No uncaught browser JavaScript errors in the primary smoke run.

The first sandbox server launch could not bind the loopback port; execution with
local-server access succeeded. Browser readiness uses DOM/component readiness rather
than network-idle, since Gradio maintains connections. Temporary Playwright tooling
used the existing Chrome installation; it is not a project/runtime dependency.
Screenshots were inspected during verification; temporary browser artifacts and the
test server are removed/stopped at completion. No data/results were removed.

#### Implementation limits at that stage

Limits: Chrome/macOS verified only; other browsers/OSs and large collections are
untested. Selection/refresh validates saved images/results and encodes a whole chosen
sequence in memory; large datasets may load slowly. Duplicate/expanded source
sequences remain separately selectable. Most newly collected pairs have no saved
analysis. Model factual errors remain visible as unverified output, including the
previous Kolkata location claim. No uploads, edits, exports, voiceover, live inference,
training, benchmark framework or online deployment. No commit, push or merge.

Final browser rerun after layout fixes passed, with 37 intermediate fade samples
and a 366px-wide viewer in a 390px viewport. All 18 local documentation links and
Git whitespace checks pass. The verification server was stopped, and temporary
browser tooling, synthetic HTML fixtures and screenshots were removed outside the
repository. The user's collector/data were not altered. Final dev status includes
seven modified tracked files and nine untracked files (including prior Episode010
work); index empty, no commit/push/merge. Four new files belong to this UI episode.


### Episodes 010–011 closure - User verification and P0 acceptance

The user personally launched the UI, inspected Harvard Forest and Victoria Memorial,
and accepted the current version as the first functional P0 prototype. No further UI
development is included in this closure. Many temporal pairs lack saved VLM analysis;
additional offline inference is needed for complete AI-guided playback. Acceptance
is functional/product verification, not a claim of model accuracy or complete coverage.

Final user manifest inspection, corroborated by a read-only closure check: **49 images,
11 locations, 18 temporal sequences, approximately 20 MB collected storage**
(20,877,783 bytes). Source totals: Commons **20**, PhenoCam **12**, NPS **12**, LOC **5**.
The embedded 300-new-observation request selected **23** candidates; all 23 are present,
raising the previous 26 to 49. Recorded shortfall: **277 new observations**. The
requested 300-image campaign was not achieved. Earlier pilot/migration counts above
remain historical snapshots, not conflicting current totals.

The saved discovery report records PhenoCam HTTP429 (Retry-After unspecified), Commons
cirrussearch-too-busy errors and metadata/subject/own-work/rights/rendition rejections,
LOC ambiguous catalogue years, and catalogue/candidate truncation. NPS discovery is
restricted to supported published comparison blocks. Source/date/rights/physical caps
and bounded discovery were retained rather than padding counts with unrelated images.

README, ARCHITECTURE, the collection plan and local PROJECT are synchronized. The
architecture diagram distinguishes implemented collection/registry/inference/timed
JSON/UI/SFT conversion from planned supervision, LoRA SFT, evaluation and deployment.
This closure changes documentation only; the accepted implementation is retained.

Closure verification: **65/65 automated tests passed** with
`conda run --no-capture-output -n vlm-time-machine-data python -m unittest discover -s tests -v`.
Reviewed the complete Episodes010–011 collection/UI/configuration/test/documentation
diff. All 18 local documentation links and whitespace checks pass; data/results,
PROJECT.md, credentials, caches and IDE paths remain ignored/untracked. SHA-256
comparison confirms all **64 existing data files unchanged**, with no added files.
No collection, live inference, UI development or training ran during closure.
The user authorized the dev commit titled
`Complete unified diversified collection and first temporal visualization UI`;
push remains manual, with no merge into main.


## Episode 012 — Pre-SFT temporal intelligence integration

### Phase A1–A3: deterministic contract and compatibility

Started from dev2704e58 with only the survey untracked. Baseline65/65 tests passed.
The user authorized six cached-model attempts and new result files; collection is
concurrent. Initial read-only snapshot:234 active images/26 locations/33 sequences,
not a campaign completion claim. Existing image/result hashes were inventoried
outside the repository for final integrity comparison. No collector was launched.

Test-first profile and v3 contract tests initially failed for missing modules, then
passed after implementation. Full suite now81/81 passes. temporal_profile.py reuses
capture_interval, preserves signed/zero gaps and partial precision, omits bounds
for fully precise dates, and separates full/window scopes. Missing/partial/repeated/
reversed dates take precedence over insufficient sample count. Regularity uses
the specified10% engineering heuristic; no temporal_scale enters model input.

Frozen vlm_harness.py remains byte-for-byte temporal-v2 (8eface2d…10f975). A small
vlm_harness_v3.py reuses its strict base contract, adds one schema2 interpretation
and requests evidence/pattern before the closed-enum classification. Key order
does not affect inference validity. This is an evidence-first design hypothesis,
not established improvement. Duration informs reasoning but cannot dictate labels.

The existing runner defaults to v3/profile auto (ON with metadata ON). A/B retain
identical raw context, adjacent elapsed days, system/task text and contract: only
an added selected-window profile block differs. C excludes all contextual metadata.
Actual processor-bound synthetic message tests verify this and metadata stripping.
The Qwen adapter and all collection discovery/writer behavior remain unchanged.
Only the loader read boundary now returns the hash of the exact parsed manifest
bytes. Simulated concurrent replacement proves the saved hash is not a later read.

New v3 envelopes are version3, with both profiles, full-sequence capture snapshot,
computation hash and effective profile mode. Legacy envelope2/output1 conversion
still passes. Synthetic approved v3 fixtures pass all three input conditions with
exact saved prompts/image placement/accepted alias JSON. Curated targets must keep
evidence-first ordering; the converter rejects reordered targets rather than
rewriting accepted text. Rights, response review, integrity and split gates remain.
No real training examples were approved or generated in that implementation step.

### Phase A4 gate — six preserved zero-shot attempts

83/83 automated tests pass, including2/4/20/21-image structural contracts and
full-sequence versus subset SFT replay. Actual input inspection on the three requested
windows passed A/B/C routing; A/B messages differ only by the profile block. Full
selected memberships were checked against the initial snapshot. Nominal adjacent
gaps: Harvard92/92/91 (regular), Park Street4/1096/3288 (irregular), Grinnell3266
(insufficient). Profile regularity does not assert visual periodicity.

Used only cached Qwen/Qwen3-VL-4B-Instruct at
ebb281ec70b05090aa6165b016eac8ec08e71b17, MPSfloat16 SDPA, greedy seed0,
max_new_tokens1800,65,536–262,144 pixels/image; unchanged inference dependencies.
Sandbox MPS was unavailable; authorized execution outside the sandbox succeeded.
HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE and local-files-only disabled downloads. One
model instance was reused; identical model/generation settings and images within
each comparison. Actual model-bound text was compared after saving.

| Window | Profile | Validity | Input/output tokens | Seconds | Saved result under data/inference/ |
| --- | --- | --- | --- | --- | --- |
| phenocam-harvard-2026 | on | Invalid | 2860/1028 | 81.83 | 20261222T175702995150Z-b576c18d1b9a.json |
| phenocam-harvard-2026 | off | Invalid | 2410/1083 | 78.65 | 20261222T175821695960Z-292032caa20e.json |
| commons-park-street-kolkata | on | Valid | 2783/1067 | 81.03 | 20261222T175942777702Z-9220f3be0c93.json |
| commons-park-street-kolkata | off | Valid | 2381/1114 | 86.82 | 20261222T180109643263Z-cff61e74385a.json |
| nps-grinnell | on | Invalid | 1932/563 | 41.78 | 20261222T180151522896Z-7ffa343ddccd.json |
| nps-grinnell | off | Invalid | 1687/553 | 36.97 | 20261222T180228570164Z-255088b6ea62.json |

**Two valid, four invalid; no retries or repairs, no token-limit truncation.**
All six raw answers choose seasonal, including the two Grinnell responses that
cannot be parsed. That is observed output support, not demonstrated mastery of
the seven categories. Valid records preserve canonical image mapping; invalid
records keep raw responses and diagnostics with no canonical output. All original
image/result checksums match the baseline. No real training data was generated.

Bounded visual inspection of the ten actual inputs and all six raw responses:
- Harvard: bare/leafy/leafy/bare canopy and shared tower are visible. Both responses
  mix evidence objects with bare alias strings in persistent_elements; strict
  validation correctly rejects them. Several change descriptions span later images
  despite narrower endpoints. OFF says autumn approaches for the September–December
  transition and describes a cycle without an adequate recurrence caveat. ON uses
  over-specific season labels. Camera temperatures come from visible overlays, not
  supplied metadata; they are camera readings, not an inferred ambient climate.
- Park Street: lights, crowds and the2015 greeting sign are visible. Both valid
  answers choose seasonal; event_related is also plausible and taxonomy application
  remains unverified. Both overstate evolution/introduction of decorations from
  changing viewpoints. Shared night/festival subject matter does not justify all
  pairs being good comparisons. Source-date qualifications are acknowledged, but
  viewpoint/causal uncertainty is inadequate. The2015 greeting in a2014 photograph
  is visible text, not automatically an invented capture date or contradiction.
- Grinnell: reduced visible ice/snow and differing water exposure are apparent. Both
  answers include a stray quote before evidence objects, causing invalid JSON.
  Formation of new pools is stronger than the photographs establish. OFF claims
  gradual retreat and that seasonal variation is the only supported explanation;
  two September observations nine years apart do not justify those conclusions.
  ON uncertainty also fails to resolve its seasonal classification.

Investigation: malformed outputs are actual raw model text, not parser/alias or
truncation defects. Both modes exhibit the same source-specific structural failures;
removing the profile does not remove them. Earlier stored v2 examples were valid,
so v3 schema adherence is a genuine current model limitation; this is not a controlled
v2/v3 quality comparison or evidence of the cause. No setting-specific benefit or
harm can be established from these three windows. The predeclared profile-ON default
remains a candidate for learning through SFT, not a superiority claim. Unreviewed
outputs must never become approved supervision or verified UI claims automatically.

The temporary logging tee raised a closed-file flush exception at process shutdown
(exit120), after all six results and metrics were saved. The independent read-only
audit verified every result and completed comparison; no inference was rerun.
Phase A gate complete with these explicit model-quality limitations. Phase B must
show valid new/legacy results and hide invalid claims while preserving photographs.

### Phase B gate — product integration and final verification

The existing UI now selects a known physical location first, then a sequence.
`read_catalog()` uses the registry's physical identity and existing source/location
fallback; names and coordinates never merge scenes. Every original sequence remains
accessible. `make_payload()` joins canonical endpoints and metadata/profile modes,
validates both task versions and exposes an interpretation only when its exact
ordered window is present contiguously. Visible scope names the photograph count
and capture range, not an entire location. Dates/duration/gap labels come from the
shared deterministic profiler, not model prose.

Photographs and the current caption lead. Reasoning, evidence, timing details,
attribution and advanced controls are collapsed; AI verification labels and material
comparison limitations remain visible. Advanced selection supports context + timing,
context only and images only. Existing fixed playback timing, reveal slider,
scrubbing and smooth opacity crossfades remain; no adaptive timing or generated
frames were added. Missing/invalid results preserve image viewing without fabricated
captions. The UI imports no model stack, writes no dataset files and runs on CPU.

Test-first UI checks covered physical grouping without name/coordinate conflation,
new/legacy mode selection, exact interpretation scope, invalid temporal provenance
and stale dependent selections. **88/88 automated tests pass** in the existing
collection environment (65 baseline +23 added); the UI subset has14 tests. Existing
collector, migration, inference and SFT regression tests all remain green. Tests
exercise malformed snapshot recovery, missing files, partial dates, approval/rights
and independent-location gates; no real training dataset was produced.

Actual local Chrome verification through the existing browser/Node installation:
- Native mouse drag moved the comparison reveal to72%; photographs decoded correctly.
- Playback exposed25 distinct intermediate opacity values; pause froze opacity at
  0.2167, resume continued, and timeline scrubbing paused with the matching date/caption.
- Park Street displayed valid v3 interpretation scoped to its four photographs and
  4,388-day span. Switching profile OFF selected the corresponding saved response;
  images-only with no result showed Analysis not yet available and retained images.
- Harvard's historical four-image2024 v2 metadata-OFF response remained selectable.
  Victoria Memorial's unsuitable comparison showed separate photographs and its
  limitation; unknown/missing analysis remained conservative.
- Refresh preserved sequence selection; location/sequence changes retained access
  to alternatives. At390px viewport, neither root nor viewer overflowed horizontally.
- Final run: zero JavaScript exceptions and zero Gradio error toasts. Desktop/mobile
  screenshots were inspected. Other browsers and mobile devices remain unverified.

Screenshot review caught a real callback race missed by initial interaction asserts:
Gradio checked a queued previous sequence value against already-replaced location
choices, raising an error toast even though images subsequently appeared. Added a
focused stale-selection test and `select_sequence()` validation against the current
catalog/place; these callbacks bypass only the stale component-choice preprocessing,
not catalog membership validation. Browser verification was repeated with explicit
toast detection and passed. No data, model or collection behavior was implicated.

README now presents domain-general intended uses with explicit capability limits and
accurate commands. ARCHITECTURE documents actual functions, versions and a diagram
separating computed timing from learned interpretation and implemented from planned
work. The survey retains its original proposals under a historical heading with a
finalized-decision addendum. Local PROJECT carries compact implementation continuity.

Read-only integrity audit: all249 inventoried pre-existing files (242 photographs,
six historical result JSON files and one existing desktop metadata file) retain
their SHA-256. All234 original observation records and33 sequence records are
unchanged; the manifest bytes also match the initial snapshot. The six authorized
new inference results are the only added result files. These are observed snapshot
counts, not completion of the user's1,000-image campaign. Concurrent additions
would be allowed; none appeared between these audit snapshots. No collector ran,
no image/manifest migration occurred, and no historical response was rewritten.

Frozen v2 and the adapter remain byte-identical; no dependencies or model downloads
were added. Remaining limitations: four invalid v3 responses, unsupported progression
and seasonal interpretations, incomplete saved analysis, untested larger-window model
runtime, CPU/CUDA inference and training compatibility, and unverified non-Chrome UI
behavior. Phase A and B functional gates pass with those explicit empirical limits.

Final hygiene:27 local documentation links/anchors, documentation JSON examples,
saved v3 identities/revalidation, Git ignore rules and whitespace checks pass. The
browser was Chrome159.0.8154.113; temporary server/browser processes were stopped
and investigation artifacts removed outside the repository. Final dev worktree:
12 modified tracked files and5 intended untracked files, nothing staged; PROJECT
and data remain ignored. HEAD2704e58 unchanged, with no commit, push or merge.

## Episode 013 — Unified location playback and bounded demo preparation

User verification confirmed Episode012's88 tests and temporal arithmetic, but the
required internal sequence selection and incomplete analysis made the UI difficult
to demonstrate. Preserve the uncommitted Episode012 implementation. No collector,
profiler, harness, adapter, SFT contract, model revision or dependencies change here.

The default view now derives one read-only chronological journey per known physical
place from **all active image records**, not only records that belong to internal
sequences. Original memberships/provenance stay intact under Advanced. Deduplication
requires verified actual image bytes/size/dimensions; uncertain/conflicting capture
records remain explicit. Date intervals use stable display ordering, with overlapping
precision and same-day groups labeled as uncertain; unknown dates are not assigned
fabricated capture times. Similar names/nearby coordinates never merge places.

An important inspection correction: the initial internal-sequence summary counted
Park Street4 and Lincoln Memorial2. Their complete active journeys contain7 and8
photographs, respectively. The additional photographs are already in the manifest;
this episode downloaded nothing. Saved shorter-window captions do not establish
coverage for intervening observations. Coverage now counts exact adjacent canonical
endpoints separately for A/B/C; invalid-only attempts are distinct from missing
analysis. Structural completeness never means factual correctness.

Single-photograph playback is the default. A thumbnail strip, current-photo counter,
recorded dates and timeline follow actual transitions. Compare retains the optional
slider; unsuitable/unknown/ambiguous playback advances conservatively to an original
photo. Fixed timing and smooth suitable-pair crossfades remain display effects, not
reconstructed events. Advanced controls, evidence, attribution and timing are
collapsed; material limitations/unverified-AI labels remain visible. Ordinary playback
continues without a model stack, data writes or live inference.

`add_journeys`, `timeline_order`, `coverage_for`, `rank_locations` and `coverage_report`
extend app.py without a second data pipeline. Ranking considers bounded demo-only
visual review, coverage, analyzed count, comparability and meaningful date separation.
The optional ignored demo report binds recommendations to exact ordered membership
and current result hashes; changes invalidate that recommendation. It is never an
SFT response approval, training-rights decision or model-visible input.

Initial visual candidates were Alley Pond's daily autumn images, Sperry Glacier's
2015/2025 comparison and the Lincoln Memorial construction-era pair. Lincoln's
single permitted pair attempt failed JSON validation; its larger8-photo location
also has overlapping year precision and observations outside the original pair.
Added Acadia's12 daily fog/cloud observations as the third primary full-timeline
candidate. Inference uses overlapping **two-image windows** because existing v3
multi-image outputs had schema failures. Each pair is attempted once; no pair retry,
output repair or favorable sampling. The existing runner's adapter_factory reuses
one cached MPS model per batch. Larger UI journeys do not require larger model calls,
and no derived journey is fabricated as a manifest inference/training sequence.

The first13 attempts produced7 valid/6 invalid results in410.99 generation seconds:
Sperry1/1, Alley Pond6/11, Lincoln0/1. Acadia's11 attempts are a separate bounded
batch, with an episode ceiling of30. All attempts and exact memberships are preserved.
The restored source records, images and older results remain unchanged. Final coverage,
semantic review and browser/test outcomes are recorded below when preparation ends.

### Final demo and coverage results

**24 actual attempts:14 valid,10 invalid;798.27 generation seconds (13.30 minutes).**
All used cached Qwen/Qwen3-VL-4B-Instruct revision
 ebb281ec70b05090aa6165b016eac8ec08e71b17, metadata/profile ON, frozen temporal-v3,
MPSfloat16 SDPA, unchanged greedy generation settings. No checkpoint downloads.
Model loaded once per batch; per-result model_load_seconds measures the reuse factory,
not the initial checkpoint load. Every attempted pair is unique. No retry, repair or
smaller fallback occurred: all calls already had two images. The remaining6 of30
allowed attempts were not used to resample failures.

| Place | Active photos / duration | New valid / invalid attempts | Full-journey A coverage | Generation seconds | Demo assessment |
| --- | --- | --- | --- | --- | --- |
| Sperry Glacier | 2 /3,646 days | 1 /0 | 1/1, complete | 31.56 | Strongest complete candidate; opens automatically. |
| Acadia | 12 /11 days | 7 /4 | 7/11, partial | 387.28 | Dense weather example; explicit gaps and questionable claims. |
| Alley Pond | 12 /11 days | 6 /5 | 6/11, partial | 341.15 | Dense autumn example; explicit gaps and questionable claims. |
| Lincoln Memorial | 8 /732–1,460-day precision bounds | 0 /1 | 0/7, pending | 38.29 | Existing two-photo window failed; not a completed guided demo. |

The three primary full-location demos are Sperry, Acadia and Alley Pond; Lincoln was
an additional attempted historical candidate. **Only one location has complete new
AI-guided coverage**, not three. All photographs remain playable. Existing Park Street
v3 analysis is reused in its original four-photo group/explicit endpoint comparisons;
its seven-photo physical journey has0/6 analyzed adjacent transitions. No new Park
Street inference or invented bridging captions were produced. Likewise Harvard's
12-photo journey preserves all three years without inventing inter-sequence analysis.

Collection-wide snapshot:234 unique active photographs,25 physical locations and209
adjacent display transitions. Per condition:

| Condition | Valid adjacent transitions | Complete / partial / pending locations |
| --- | --- | --- |
| A: metadata ON/profile ON | 14/209 (6.70%) | 1 /2 /22 |
| B: metadata ON/profile OFF | 5/209 (2.39%) | 0 /2 /23 |
| C: metadata OFF/profile OFF | 1/209 (0.48%) | 0 /1 /24 |

The ignored `data/inference/demo_report.json` contains every physical location's
counts, three-condition coverage, available modes (including nonadjacent saved pairs),
chronology uncertainty, duration, all24 result filenames, tokens, errors, per-place
runtimes and demo-only review notes. The strongest result is
`data/inference/20261222T200604064861Z-950c148f8db8.json`. Other attempts are uniquely
saved from `20261222T200532232987Z-3c9b52d21227.json` through
`20261222T201914095612Z-36dbe13662ec.json`; the report lists the exact set.

Bounded visual inspection covered all12 Alley Pond and12 Acadia observations, both
Sperry photographs, the eight Lincoln photographs, and every new saved response.
Sperry's shared mountain contours and apparent reduction in visible snow/ice support
its cautious environmental interpretation, but differing views/lighting prevent an
area estimate or separating all snow from glacier ice. Its generic date uncertainty
is overstated. Acadia often describes visible fog/cloud/illumination differences,
but March18→19 snow disappearance is not established and gradual clearing overstates
unobserved continuity. Alley Pond often responds indeterminate/no change; claims of
sun-angle causation and an added vertical object in the final pair are unsupported.
These dense examples are marked limited for demos even when individual records pass
schema validation. None is approved SFT supervision; no training-rights values changed.

All10 new failures are malformed generated JSON (stray quotes/control characters or
missing delimiters), preserved with diagnostics. The fixed parser/harness did not
repair them. Informational visual inspection is not a benchmark, factual certification
or evidence of model improvement. Complete coverage remains blocked by these actual
outputs and, for broader historical/cultural journeys, source membership/chronology
boundaries that this episode does not rewrite.

### Final functional acceptance and hygiene

**97/97 tests pass**: all88 existing tests plus9 focused journey/deduplication/
ambiguity/coverage/ranking/report-binding/invalid-input tests. Red tests preceded the
new helpers. One new same-day fixture initially sorted before rather than between its
neighbors; corrected its deterministic ID tie-break before asserting lost coverage.
A nonobject/null-mode result regression exposed and fixed an invalid-result reporting
edge case. No existing test was removed. No collector or inference logic changed.

Final real Chrome acceptance: default strongest demo, full12-photo Alley Pond traversal,
109 synchronized-caption checks,20 intermediate crossfade opacity values, pause/resume,
native comparison drag, thumbnails, scrubbing, refresh, all12 Harvard observations,
Grinnell's same-day ambiguity, Eiffel missing-analysis fallback, Lincoln photographs,
Acadia's new analysis, Park Street advanced original-group v3 modes, and historical
v2 captions. Zero JavaScript exceptions or Gradio error toasts. Desktop/mobile-sized
screenshots were inspected and preserved as `data/inference/episode013-ui-desktop.png`
and `episode013-ui-mobile.png`. Other browsers/devices remain unverified.

Integrity audit: all258 pre-existing data files and manifest contents unchanged.
Profiler, both harnesses, adapter, SFT converter and collector retain their Episode012
bytes. New data artifacts are only24 inference results, one demo report and two UI
screenshots. No collection, migration, data approval, training or dependency changes.
README now describes the unified default and exact launch/demo/coverage commands;
ARCHITECTURE distinguishes physical playback, bounded inference windows and saved
analysis. Local PROJECT recorded continuity and limitations.

Closure checks:26 local documentation links/anchors and whitespace/ignore checks
pass. Live --coverage output matches the stored report. Temporary UI/Chrome/model
processes are stopped and investigation files removed; durable results/report/screenshots
remain ignored. Final dev:12 modified tracked files+5 intended untracked files across
Episodes012–013, nothing staged. HEAD2704e58 unchanged; no commit/push/merge.

## Episode014 — Collection-wide offline inference campaign

User accepted the UI. This episode adds a bounded, resumable inference entry point;
no UI, collection, temporal-profile, harness, schema, adapter or SFT changes.
Frozen inventory uses the existing UI's exact physical registry, verified-byte
deduplication and chronology:234 photographs/25 physical places/209 adjacent
transitions.14 valid temporal-v3 context/profile-ON transitions are reused;187
eligible missing pairs get one new attempt.8 same-day/overlapping-date transitions
are skipped because the harness asserts chronological order. Disjoint partial-year
bounds remain usable without invented exact dates. Difficult viewpoints remain.

`infer.py` factors its existing result generation into `execute_request` and shared
`runtime_info`; both ordinary CLI and `infer_campaign.py` call that implementation.
The campaign preserves exact manifest bytes, immutable membership/configuration and
harness/implementation hashes. A POSIX process lock and pre-generation journal
prevent concurrent duplicate calls; a saved result can recover a stale journal.
An interrupted started call with no response remains explicitly interrupted rather
than sampled again. Configuration/code changes block inconsistent resumption.
103 automated tests pass (97 existing+6 focused campaign tests).

Ten planned adjacent pairs cross original internal groups. Their result sequence
explicitly records a derived physical-location scope, original memberships and full
capture snapshot; original manifest sequences are untouched. The existing UI joins
these by canonical endpoints. This is an inference scope, not an invented collection
sequence. The unchanged SFT converter rejects non-manifest scopes and invalid teacher
originals. Exact
prompts, aliases, observations, raw answers/errors and provenance are retained for reproducibility. No result or image is automatically approved for training.

Campaign artifacts: `data/inference/campaigns/episode014/summary.json` and exact
`manifest.json` snapshot; individual immutable `data/inference/episode014-*.json`
attempts. The summary includes every reused/skipped/planned pair, attempt status,
validation errors, token/runtime totals and final per-place coverage. Runtime uses
one cached Qwen3-VL-4B model, unchanged checkpoint/generation settings and two-image
windows. Local-files-only and offline environment flags prohibit downloads.
Final measurements and verification follow after execution.

### Completed execution and consolidated findings

**187/187 new attempts saved:129 valid,58 invalid (68.98% structural validity).**
No retries/repairs, runtime failures or interruptions. One cached model load4.19s;
generation6,710.20s (111.84min), campaign session6,726.87s (112.11min).
Input366,841/output98,923 tokens; output382–726,median536, ceiling1,800 never reached.
Generation25.37–48.57s per pair,median36.10s. Actual MPSfloat16 SDPA, same pinned
Qwen4B revision and greedy seed0. No downloads/dependency changes. Later user steering
reduced monitoring to saved-state checks every five minutes; no additional research,
browser checks or individual-output inspection occurred during the remaining run.

Final A coverage**143/209 (68.42%)**, up from14/209;143/201 eligible pairs (71.14%).
**4 complete,20 partial,1 pending physical timelines.** B remains5/209, C1/209.
Complete:Sperry1/1 reused;amoladeras7 10/10;Jackson1/1;Piegan1/1. Admixpasture/amtsvenn
10/11 each;Victoria Memorial9/11;Harvard4/11;Eiffel2/3;ParkStreet2/6;Lincoln3/7.
Acadia7/11 andAlleyPond6/11 remain unchanged because their new attempts also failed.
Swiftcurrent0/1 is pending. All25 locations and exact attempts/paths are in the report.
The remaining66 gaps are58 invalid outputs and8 unresolved chronology pairs:
Grinnell1,ParkStreet3,Lincoln4. Ten derived cross-group attempts yielded7valid/3invalid.
No separate physical locations or original memberships were merged.

Sperry remains the prior visually reviewed complete demonstration, with existing
viewpoint/lighting/snow-versus-ice caveats. Amoladeras7 (11photos/12days),Jackson
(2/1,455days),Piegan (2/3,652days) are newly structurally complete playback candidates,
not semantically approved demos. New valid pair judgments:114good/11limited/
4unsuitable; these remain model claims. The campaign retained difficult comparisons.

Consolidated read-only failure analysis:53 malformed JSON syntax,5 invalid evidence
structures; no truncation, separate missing-field, incorrect-reference or other
contract failure detected. The five parsable failures place a bare `"I02"` string
where an evidence object is required. Syntax prevents full downstream schema checks;
zero observed reference errors does not prove malformed responses have correct
references.37 parser errors are control characters,14 missing delimiters,2 unexpected
values.38 raw responses show an extra quote before an object. All58 failures end
with a closing brace and fall below the ceiling; terminal EOS/stop reason is not saved.
Thus91.4% of rejection is syntactic, not a measured reasoning-error rate.

Representative immutable failures: `episode014-399e174f79b48a824a0d.json` (quote,
562tokens), `episode014-a0d207c5f4c6193e9a3d.json` (object/delimiter,543),
`episode014-b02954074a9111ced85c.json` (trailing comma,606),
`episode014-8c9fbebce462e6d807f7.json` (evidence string,552).
`episode014-1b9db914539c34c64612.json` also suggests unsupported seasonal canopy
growth/late-winter→spring for December2016→March2024. Bounded post-run inspection
shows largely leafless frames; darkening does not establish growth. Timestamps and
camera-temperature numerals are visible in the pixels, not metadata hallucinations;
the second frame has no visible temperature unit. Format constraints cannot establish
factual grounding. No collection-wide factual evaluation or training approval occurred.

Documentation-only feasibility: [LM Format Enforcer's Transformers callback](https://github.com/noamgat/lm-format-enforcer/blob/main/lmformatenforcer/integrations/transformers.py)
is the minimal optional intervention to test later: preserve current image processing
and prompts, supply an exact machine JSON schema to token filtering, keep the strict
validator and record decoder provenance. CPU token conversion may add MPS overhead;
exact Qwen3-VL/Transformers4.57.3/PyTorch2.9.1/MPS compatibility remains untested.
[Outlines documents multimodal Transformers](https://dottxt-ai.github.io/outlines/main/features/models/transformers_multimodal/)
with Qwen2.5-VL, but its wrapper/native mask backend needs additional version/device
and prompt-parity checks for this stack. Separate MLX support does not verify PyTorch
MPS. Neither library installed/executed; no constrained decoding implemented. Do not
raise the token limit as a blanket fix, repair saved answers, or replace evidence
validation/human review with a format guarantee. Further details/sources are in the
ignored consolidated report, not a new evaluation framework.

### Verification and continuity

103/103 automated tests pass. Existing real Chrome Refresh collection changed the
first new site's selector0→5/11 and displayed its exact saved caption without a server
restart; no UI source changes. Final coverage uses the same reader. Identical-command
resume performed zero new calls or model loads; all187 saved hashes remain intact.
All original images, manifest and historical inference results match the initial
snapshot, as do the eight protected code modules.283/285 original data-file hashes
match; only two ignored Finder `.DS_Store` files differ, left untouched. No data loss
or chronology/rights/review mutation. Campaign artifacts remain ignored.

Consolidated report:`data/inference/campaigns/episode014/report.md`; machine state:
`summary.json`; details:`failure_analysis.json`, `ui_refresh_verification.json` and
`integrity_verification.json`. Exact safe resume (now a completed no-op):

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 conda run --no-capture-output -n vlm-time-machine-inference python scripts/infer_campaign.py --campaign episode014
conda run --no-capture-output -n vlm-time-machine-ui python scripts/app.py --coverage
```

README records the campaign/resumption interface; ARCHITECTURE records shared
execution, derived scopes and the current converter gate. Existing implementation
changes were preserved. No commit/push/merge or training occurred during that campaign.


## Unified local environment — 2026-12-22

User authorized consolidation after a read-only audit against frozen Training Plan
V3.1. Standard local environment is now `vlm-time-machine`; the three original
Conda environments and YAML specifications remain intact pending personal acceptance.
No application, harness, adapter, profiler, collector or training-contract code changed.
The training plan PDF is unchanged; no student download or training was performed.

Preserved Python3.12.12, Pillow12.0.0, pip25.3, torch2.9.1, torchvision0.24.1,
Transformers4.57.3, Hub0.36.0, tokenizers0.22.1, safetensors0.7.0 and NumPy2.3.5.
Installed Gradio6.16.0/client2.5.0, PEFT0.18.0, Accelerate1.12.0 and
Matplotlib3.10.8; resolved psutil7.2.2. Previous Gradio6.34.0/client2.7.2 require
Hub>=1.16 while Transformers requires Hub<1.0. Choosing compatible Gradio preserved
the verified ML foundation. Actual browser checks confirm the existing APIs work;
no two-environment fallback or UI rewrite was necessary. CUDA was not verified.

Cloned inference offline rather than renaming/modifying it. Conda25.1.1's channel
plugin failed before cloning, including with conda-forge explicitly selected. A
command-local plugin disable and classic solver completed the cache-based clone:

```sh
CONDA_NO_PLUGINS=true CONDA_SOLVER=classic CONDA_REPORT_ERRORS=false conda create -n vlm-time-machine --clone vlm-time-machine-inference --offline --override-channels -c conda-forge -y
```

Installed exactly the pip entries from `environment-local.yml` into the clone using
a temporary requirements file; pip retained every ML pin. Fresh installations use
`conda env create -f environment-local.yml`. If the same local Conda plugin failure
occurs, prefix that command with `CONDA_NO_PLUGINS=true CONDA_SOLVER=classic
CONDA_REPORT_ERRORS=false`; no global Conda configuration or plugin was changed.

Verification:
- `pip check`: no broken requirements; all ML/UI/PEFT/Accelerate/plotting imports pass.
  A real Matplotlib Agg PNG renders successfully. Imports do not verify LoRA training.
- 103/103 regression tests pass in2.466s. All33 sequences load in original order with
  correct snapshot hashes/RGB images;225 unique sequence members. All234 registry
  images, including those outside sequences, resolve/checksum/decode successfully.
  The manifest has26 location records; UI identity grouping still yields25 places.
- Cached `nps-piegan` two-image generation is valid temporal-v3/schema2/envelope3,
  metadata/profile ON, MPSfloat16 SDPA, unchanged revision
  `ebb281ec70b05090aa6165b016eac8ec08e71b17` and generation settings. Model load7.71s,
  generation63.24s,1,957input/527output tokens; real pixels `[1976,1536]` and no limit
  exhaustion. Saved `data/inference/20261223T053622534092Z-c99c11915d8f.json`.
  An initial `nps-sperry` shorthand was rejected as an unknown sequence before any
  model load or generation; corrected to an actual manifest sequence, not a retry of
  a generated answer. Structural validity remains distinct from factual approval.
- Real isolated Chrome against Gradio6.16.0 verifies searchable Harvard/Victoria/
  Piegan selection, all12 Harvard photographs, loaded images, exact synchronized
  saved captions, comparison slider, scrub/thumbnails, play/pause/resume and multiple
  intermediate crossfade opacities. Refresh completes and the new Piegan result is
  selected without restarting the server. Initial browser-driver checks incorrectly
  required iframe replacement and used incomplete key events; correcting only the
  temporary driver verified normal behavior. No product fix was needed. Gradio emits nonblocking Starlette deprecation warnings.
- All476 pre-existing protected data/PDF file hashes match; original three pip
  inventories and Conda histories are unchanged. No caches cleaned or originals
  removed. Temporary browser/UI verification processes are stopped after checks.

Free disk17.21GiB before → approximately16.04GiB after installation/verification
(~1.17GiB net decrease, including temporary browser/cache activity);16.06GiB after
stopping verification processes. Values fluctuate
with the host; no model cache duplication was needed. This environment migration
did not establish MPS backward, masking, LoRA updates or fresh-process reload.

Standard verification/launch:

```sh
conda activate vlm-time-machine
python -m pip check
python -m unittest discover -s tests -q
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python scripts/infer.py --sequence nps-piegan --image-count 2 --device mps --local-files-only
python scripts/app.py
```

Retirement requires the user's later acceptance; no removal command was executed.
Rollback is activation of the original data/inference/UI environment. After acceptance,
activate `vlm-time-machine` and remove only the explicitly retired originals with
`conda env remove -n vlm-time-machine-data`,
`conda env remove -n vlm-time-machine-inference` and
`conda env remove -n vlm-time-machine-ui`. Do not clean shared caches as part of this.
No commit or push.


## Episode 015B — Schema 3 consolidation — verified 2026-12-23

Approved decision: one transition-centric generated contract removes parallel arrays,
window classification and bookkeeping from the small student's target. Application
computes calendar context; model supplies pairwise visual evidence and concise temporal
interpretation. Schema3/temporal-v4/envelope4 replaces active generation, not historical
files. Semantic grounding remains human/evaluation work, not keyword validation.

Inventory protects488 existing artifacts (SHA-256 ledger in ignored
`data/inference/schema3_migration/inventory.json`). Baseline103 tests pass; exact catalog
143/209 A transitions,234 photographs/25 physical places. Existing dependency pins held.
New active harness validators were tested failing before implementation; first integrated
suite113 tests passes. Seven tests tied exclusively to retired schema1/2 active validation
and byte-frozen generation were replaced; metadata routing, calendar arithmetic, adapter,
collection, historical display, provenance, approval and portable paths retain coverage.

`result_reader.py` is isolated read-only historical structure validation and display
projection, without old prompts or generation. `vlm_harness_v3.py` removed after routing
consumers/tests. Calendar profiler and Qwen adapter remain byte-identical. Historical
exact prompt reconstruction is intentionally retired; old raw messages/provenance persist.
New supervision requires exact temporal-v4 inputs, independent approved target, original
raw response (even invalid), rights review and registry-bound physical split. All three
export partitions supported. No approval has occurred. Uniform decoded frames are marked
unusable without a VLM call/output; near-uniform is advisory, darkness is not rejection.
Historical campaigns are read-only and refused before opening their journal/lock. New
campaigns explicitly identify contract/version2 and reuse only valid Schema3 analysis.
All143 historical usable A transitions remain visible; no bulk inference executed.

Completed exactly three cached Qwen3-VL-4B attempts; no retries or bulk campaign.
Revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`, MPS FP16/SDPA, existing
65,536–262,144 pixel bounds, greedy seed 0 and 1,800-token limit match the corresponding
historical runs. One model load took 7.263s. Generation totaled 45.825s; all three
responses passed strict JSON and Schema 3 validation. No generation-limit exhaustion.

| Pair / partition | Historical input/output tokens | Historical seconds | Schema 3 input/output tokens | Schema 3 seconds |
| --- | ---: | ---: | ---: | ---: |
| Harvard Mar15→Jun15 2026 / train | 2024 / 610 | 43.203 | 1805 / 239 | 15.596 |
| Acadia Mar21→22 2007 / validation | 1950 / 553 | 38.959 | 1731 / 271 | 15.677 |
| admixpasture Mar12→13 2021 / test | 1952 / 606 | 39.821 | 1733 / 259 | 14.552 |

All corresponding historical responses were also structurally valid. New results are
`data/inference/episode015b-{train,validation,test}.json`; exact comparisons, checksums,
input inspection, coverage, screenshots and browser verification are under
`data/inference/schema3_migration/`. Input inspection exercises A/B/C at the real message
boundary: A/B instructions/raw context are identical except the profile block; OFF
excludes prohibited metadata and clean image objects carry pixels only.

Visual review supports leaf development at Harvard and cloud-cover/illumination changes
at Acadia and admixpasture, with persistent scene features. Shorter output and measured
latency are observations from three checks, not evidence of improved reasoning or
statistical performance. Harvard's old “mid-summer” evidence and new “during summer”
caption overstate the seasonal description; new output also omits uncertainty. Both
Acadia captions assert dimming without sufficiently separating weather and exposure.
The new pasture uncertainty unnecessarily doubts the visible cloud-cover change; the
old answer better distinguishes lighting from physical transformation. These differences
require human review, not structural repair or another schema change.

Three concise, visually grounded corrected targets validate under Schema 3 and retain
requested evidence-first order. The new self-contained review is
`data/training/t0_review/schema3/review.html`, with six original embedded photographs,
raw new responses, dates/profiles, correction notes, exact prompt/provenance, pending
JSONL, per-partition reviews, split plan and checklist. The previous review remains
byte-identical in its parent directory. All six image records remain training hold;
all response approvals remain pending. Actual pending exports correctly fail approval.
Synthetic approved fixtures exercise all three exports, independent correction of an
invalid teacher response, integrity and physical-location isolation. No real dataset
was approved/exported and no training ran.

Final regression: **113 tests pass**. Browser Chrome 159.0.8154.113 on the local Gradio
server verifies historical Sperry analysis, new Harvard/Acadia/pasture analyses, all
12 photographs in each dense timeline, thumbnail/scrub selection, slider clipping,
caption synchronization, pause/resume, refresh and Eiffel's missing-analysis fallback.
Twelve distinct intermediate opacity samples verify an actual smooth crossfade; no
uncaught viewer errors. The six embedded review images also load in the browser.
Temporary browser-driver failures were stale/filtered dropdown selection after refresh;
using actual focused search input resolved them without changing product behavior.

All **488 protected preexisting artifacts** match their original SHA-256, including
234 photographs, the manifest, 224 historical inference files, original proposed review
materials, collector, profiler, adapter, environment and frozen PDF. Exactly three new
root inference result files exist. Overall and historical A coverage remain **143/209**;
Schema 3 coverage is **3/209** because all three new pairs were already historically
covered. Historical analyses remain visible with their original schema labels. The
remaining 206 transitions have no Schema 3 result; no historical campaign was repeated.

README and ARCHITECTURE describe only the current active workflow and its boundaries.
The temporal survey is explicitly historical. `docs/training_contract.md` amends frozen
V3.1 without rewriting it: entire Schema 3 JSON is the target, temporal interpretation
is evaluated externally, and classification accuracy is replaced by change-
presence/suitability agreement and multi-label change-type metrics. Existing 2B/PEFT,
assistant-only loss, 196 language projections, frozen vision/base, 1/1/1 split, five
updates and fresh-process reload were not implemented at that stage. No dependency versions changed.

Repository checks: local documentation links, ignore rules and `git diff --check` pass;
data, model caches, credentials and PROJECT.md remain untracked. The only removed source
is `scripts/vlm_harness_v3.py`: all active consumers now use the authoritative harness,
and historical validation/display is isolated in `result_reader.py`. Calendar-v1's old
provenance helpers remain solely for historical reads to preserve computation identity.
Temporary verification processes stopped and their isolated scripts/browser profile removed.
No commits or pushes. The user-supplied frozen PDF remains an existing untracked file.

Independent verification (no inference needed for these checks):

```sh
conda activate vlm-time-machine
python -m unittest discover -s tests -q
python scripts/infer.py --sequence phenocam-harvard-2026 --start-index 0 --image-count 2 --metadata on --temporal-profile on --inspect-inputs
python scripts/app.py --coverage
python scripts/app.py
open data/training/t0_review/schema3/review.html
```


### Episode 015B closure — user acceptance and measured efficiency

The user personally tested and accepted the updated UI and frozen Schema 3 contract.
Closure changes documentation and repository hygiene only; no new inference, UI/code
implementation, training, schema or dependency change. Recomputed measurements directly
from the six saved old/new result files, verifying matched model/revision, adapter,
MPS device/dtype, machine architecture, canonical IDs and photograph checksums:

- Mean measured generation latency: 40.660918 → 15.275073 seconds, **62.433% lower**
  (reported as 40.66 → 15.28s and 62.4%). Model loading is excluded.
- Generated tokens: totals 1,769 → 769; means 589.6667 → 256.3333, **56.529% lower**
  (56.5%). Approximately 590 → 256 gives 56.6% when calculated from rounded counts;
  the exact saved totals, not the rounded approximation, define the measured reduction.
- All three new responses pass structural validation. Sample size is three matched
  two-image comparisons on the same model, local hardware and actual photographs.

Engineering rationale: consolidate each transition's evidence, suitability, observations
and caption; remove redundant parallel arrays and unnecessary model-generated bookkeeping;
keep field meanings simple for a small student. This reduces the autoregressive output
burden and measured latency here. It does not establish better reasoning quality,
visual truth, domain generalization or statistical performance. The semantic limitations
and proposed corrections documented above remain unresolved pending human review.

Compatibility decision: retain one authoritative active inference harness and normalize
historical records through the lightweight read-only `result_reader.py` layer into one
common UI representation. This avoids parallel generation implementations and avoids
regenerating historical inference merely because the contract changed. Historical records
retain identity/provenance and useful visualization coverage, but cannot directly become
new-contract SFT targets: Schema 3 supervision needs exact temporal-v4 inputs and an
independently reviewed target. Overall metadata/profile-ON coverage stays **143/209**;
new-contract coverage stays **3/209**, reported separately rather than added together.

Closure regression: **113 tests pass**. All **488 protected artifact hashes match**.
The internal frozen PDF is explicitly Git-ignored; photographs, results, pending reviews,
local PROJECT.md and temporary artifacts are excluded from the commit. Documentation
links, staged whitespace and the full staged file list are checked before committing.
User-authorized commit on dev: `Simplify temporal VLM output contract and improve inference efficiency`.
No push or merge; the user will push manually.


## Episode 015C — Standalone supervision review

Added `scripts/review_sft.py` using the existing Gradio/Pillow environment. One pair is
shown at a time in the existing cream/green review style; concise target fields are
prominent, with full JSON, evidence, original output, rights and provenance expandable.
Partition/location/status filters, previous/next, keyboard shortcuts, persistent decisions
and pending/approved/rejected/export counts support a bounded local review queue.
`--import-result --partition` and pending Schema 3 JSONL import prepare further candidates
without generating inference or writing approval files manually. Only two-image exact
active-contract records are accepted; invalid teacher output may be corrected in the editor.

Approve combines explicit target approval and authorization for the stated data use.
It binds reviewer/time, source-result checksum, exact target checksum, partition, image
checksums and license/attribution snapshots. A minimal `convert_sft.scoped_rights` path
accepts that authorization alongside the existing registry-approval path. Collection
metadata remains untouched, registry rights rejections still block conversion, and no
approval is inferred from source licensing or JSON validity. The existing converter alone
performs prompt parity, integrity, schema and physical-location split validation/export.

`ReviewStore.publish` uses one atomic directory-symlink switch for decisions, individual
review records, split plan and all three JSONLs. Current/previous snapshots are retained;
older application-owned snapshots are discarded to avoid quadratic dataset storage.
A file lock serializes writers, and stale tabs cannot approve a changed displayed target.
Edit invalidates approval; reject removes export; skip stays pending. Restart/Refresh
rechecks approved inputs and removes any that fail. Bulk approval requires each unchanged
target to have been explicitly marked reviewed by the same reviewer before selecting it.
The local workflow is not an authenticated multi-user service; exported image hashes must
be verified at training startup. The app never starts training.

Archived six obsolete Schema 2 packet files under
`data/training/t0_review/historical_schema2/`, preserving every byte. The old review URL
now has a small locator, and the static Schema 3 packet's historical link was updated.
The Schema 3 packet remains the import/reference seed; the single active implementation
is the Python review app. Inventory:505 preexisting data files, with six verified moves
and only that one active HTML link change; images, manifest, inference and proposed target
JSONLs remain unchanged. Evidence is under ignored `data/training/episode015c_*` files.

Test-driven checks cover real converter eligibility, all three partitions, a disjoint
1/1/1 fixture reaching T0-ready, reject/skip/edit/restart, repeated approval, invalid targets,
changed pixels/prompts/authorization/targets, rights rejection, partition leakage, explicit
bulk marking, exact editor text, atomic-publication failure and archive preservation.
Browser testing found Gradio Code.postprocess strips whitespace, incorrectly flagging an
unchanged target as edited. Switched only the target editor to a multiline Textbox and
added an actual-component regression test; read-only JSON details still use Code.

Actual Chrome verification used temporary synthetic fixtures for every approval/edit/
rejection: approve→JSONL, automatic advance, skip, rejection, status filtering, edit→export
removal, malformed-target blocker, keyboard skip, marked/selected bulk approval, repeat
approval deduplication, refresh and reload persistence pass. The real page was only
navigated: Harvard, Acadia and admixpasture load all six actual photographs. No real target
or rights were approved. Three real candidates remain pending; train/validation/test
exports are empty. No inference, downloads, training, dependencies or visualization UI
changes. No commit/push. Broader 100–500-example throughput is not formally measured;
bulk publication validates all approved records and may take longer as the dataset grows.


Final verification: **130 automated tests pass** (113 existing plus17 review tests).
A complete fixture 1/1/1 dataset passes converter validation with physical locations
separated. Chrome159 confirms process-restart persistence, all three filters and keyboard
navigation in addition to the actions above. The only browser-test retry after the editor
fix corrected a test-driver dropdown selector; no product filter defect was found.
Gradio emits nonblocking Starlette deprecation and test event-loop ResourceWarnings;
no dependency changes were made. Saved screenshot and report:
`data/training/episode015c_review.png` and `episode015c_verification.json`.
All505 inventoried artifacts pass the relocation/link-aware integrity check. Real progress
is exactly3 pending /0 approved /0 rejected, with0/0/0 exports. Docs/ignore/whitespace
checks pass. Local UI verification processes and temporary fixture/browser files are
removed after verification. No commit or push.

Launch: `conda activate vlm-time-machine`, then `python scripts/review_sft.py` and open
http://127.0.0.1:7861. Review and Approve the three candidates personally; resulting
`data/training/review/current/{train,validation,test}.jsonl` needs no additional approval
command. The reviewer itself does not train a model.

## Episode 016 — Local multimodal SFT implementation and readiness

Date: 2026-12-23. **READY for the user's official five-update T0 launch.** The official
experiment was not executed. One isolated temporary optimizer update was executed
for mechanical verification; its adapter was removed and cannot initialize T0.
No commits, pushes, merges, dependency changes, teacher inference or data collection.

Read the continuity documents, frozen V3.1 PDF and authoritative amendment before
implementation. HEAD remains `c16a062` on `dev`. Existing uncommitted Episode015C
review/converter/docs work was preserved. The previous continuity file's pending
approval state was stale: the user has now personally approved all three exports.
Actual converter replay validates the exact prompt, complete Schema3 targets, scoped
authorizations, source-result provenance, image integrity/portable paths and the
physical-location-disjoint Harvard/Acadia/admixpasture 1/1/1 split. No approved bytes
were edited and no review actions were performed by the agent.

Frozen export SHA-256 values:

- Train: `1f9aff94dc166b1156405ea1ff1b708916d05c49423d8012ab69eacd6041c097`.
- Validation: `2dd58fd91b13333b851a539ff4a98022d49a872fa02c9c817bebd2b962ab2be5`.
- Test: `994960249a2549f35ad6e946e89d0aa45e4096e00132baba4df5c244a0d394bf`.

Implemented `sft_dataset.py`, `train_sft.py`, `evaluate.py`, `configs/sft_debug.json`
and focused `test_training.py`. Reuses the existing converter, harness validation
and Qwen loader/generation path. Minimal `--adapter-path` support checks base revision,
harness and processor bounds and records adapter identity in inference runtime.
The single training command freezes dataset bytes, audits masks, measures initial
losses/base test, initializes fresh LoRA, performs five train-only updates, verifies
frozen weights, saves adapter only, reloads in a fresh interpreter, measures final
losses/adapted test and writes reusable evaluation, report and loss/gradient plot.
Larger datasets use seeded shuffling and token-normalized accumulation, including
incomplete epoch groups; forward microbatch size remains explicitly one.

The unified environment was verified unchanged: Python3.12.12, torch2.9.1,
torchvision0.24.1, transformers4.57.3, PEFT0.18.0, accelerate1.12.0,
matplotlib3.10.8. Initial sandbox MPS=False was an access limitation; an authorized
unsandboxed probe returned MPS=True. Actual verification used **MPS / FP32 / SDPA**,
no CPU fallback, mixed precision, quantization or gradient checkpointing.

Downloaded only `Qwen/Qwen3-VL-2B-Instruct`, revision
`89644892e4d85e24eaac8bacfd4f463576704203`, into the existing Hugging Face cache.
The ten retained model/processor files total **4,266,640,306 bytes** (~3.97GiB).
Every file was SHA-256 recorded and the weight blob hash matched its content-addressed
cache name: `7de1838c87a5349b016c26a1c3f7d2bc400a3d485f95ef39a7059ffd734977a0`.
No duplicate/full pretrained model copy was written. Available space before download
was ~19.10GiB; projected reserve after download plus a 2GiB temporary allowance was
13.12GiB. A Transformers4.57 AutoProcessor discovery probe ignored local-only intent
and queried `main`; loading the processor from the resolved cached snapshot removes
that unintended network/revision ambiguity without changing image processing.

Actual loss-mask audit (same shapes for IDs, attention and labels):

| Split | Sequence shape | Pixel tensor | Grid shape | Supervised | Masked |
| --- | --- | --- | --- | ---: | ---: |
| Harvard train | `[1,2107]` | `[1872,1536]` | `[2,3]` | 302 | 1805 |
| Acadia validation | `[1,2040]` | `[1872,1536]` | `[2,3]` | 309 | 1731 |
| Pasture test target audit | `[1,2057]` | `[1872,1536]` | `[2,3]` | 324 | 1733 |

Each grid is `[1,26,36]`; 468 image placeholder tokens plus four visual boundary
positions are masked. Exact student inference-prefix IDs/attention/visual-tensor
parity passes for all three. Decoded supervised text equals the approved entire JSON
plus `<|im_end|>`; assistant template headers and terminal template newline are not
labels. No truncation; actual batch1 needs no padding, with padding behavior covered
by a focused test. Causal CE shifts once; tests verify alignment and the actual
accumulated optimizer update against a combined unequal-token-length objective.

Loaded-model audit: **196** targeted language projections, **392** LoRA tensors,
**8,716,288 trainable parameters**, **2,127,532,032 frozen original parameters**.
All vision/merger/base weights stay frozen. Standard initialization gave **196/392**
nonzero gradient tensors and **196/392** changed tensors on the first update, as
expected for initially zero B and nonzero A factors.

Measured temporary verification, using the official config except updates=1:

| Measurement | Actual value |
| --- | ---: |
| Initial train CE (eval) | 1.2138417959 |
| Initial validation CE (eval) | 1.5348193645 |
| Training forward CE | 1.2138431072 |
| Gradient norm before clip1.0 | 1.9567759037 |
| One-update LoRA delta L2 | 0.2139295505 |
| Maximum absolute parameter change | 0.0000999999902 |
| Update time, including gradient/delta checks | 4.6728616662s |
| Reloaded final train CE | 1.0702862740 |
| Reloaded final validation CE | 1.4290714264 |
| Complete temporary pipeline time | 58.5315070420s |
| Adapter directory bytes | 34,987,971 |
| Temporary run bytes before cleanup | 35,257,515 |

All gradients and updated factors were finite. Every **625** original parameter
tensor checksum matched before injection and after training; no frozen gradient was
present. Adapter tensors matched saved checksums in fresh process **91348**; training
process was **91326**. Both final loss paths used eval/no-grad. Only the train example
entered the optimizer, and neither validation nor test changed the configuration.

Test generation used the same1,733-token prefix, greedy decoding and1,800-token cap
for base/adapted models. Base generated253 tokens in11.274464s; adapted generated243
tokens in11.667209s. Base raw text had Markdown fences and failed strict JSON syntax;
it was preserved as invalid without stripping/repair. Adapted output passed JSON,
Schema3, image-reference and evidence-structure checks. Suitability and change presence
agreed with reference; change type did not (vegetation rather than weather_lighting;
precision/recall/F1=0, TP0/FP1/FN1). Human grounding/temporal/unsupported-claim/consistency
fields remain null, not automatically scored. This is mechanical evidence and a
preliminary observation; one held-out example establishes no quality/generalization gain.

Memory measured at100ms intervals: training sampled peak MPS allocation
**28,295,820,288 bytes (26.35GiB)**; sampled peak driver allocation
**32,034,914,304 bytes (29.83GiB)**. Process RSS high-water was
**13,243,809,792 bytes (12.33GiB)**, while sampled current RSS peaked at5.08GiB.
These unified-memory quantities overlap and must not be summed. Fresh-reload sampled
peak allocation/driver was8.84/11.04GiB. Swap was4,456,448 bytes. Lowest sampled free
disk was16,068,157,440 bytes (~14.96GiB); reserve stayed above10GiB. MPS peaks are
sampled, not exact allocator high-water values.

TDD began with failing imports for unimplemented modules, then added converter replay,
target isolation, mask/padding/terminator, causal CE, unequal-token accumulation,
incomplete groups, validation no-grad, resource guard, adapter compatibility and
invalid-output denominator tests. **144 tests pass**: all130 existing plus14 focused
new tests. Existing Gradio/asyncio unclosed-loop ResourceWarnings remain nonblocking.
`git diff --check` passes. Documentation now describes implemented behavior only;
the frozen PDF and active temporal/schema/calendar contracts remain unchanged.

Temporary verification adapter, snapshot, predictions, plot and run directory were
automatically removed after success. Temporary diagnostic log and PDF extraction
cache were removed after transferring measurements here. No official run directory
was created. Reusable implementation/tests and the single student cache are retained.

User launch (no manual preparation or intervention):

```sh
conda activate vlm-time-machine
python scripts/train_sft.py --config configs/sft_debug.json
```

Output: `data/training/runs/<UTC timestamp>-<id>/`. The original base is always loaded;
there is no adapter initialization/resume argument for training. Detailed commands,
tensor explanations, LoRA mathematics and evaluation denominator policy are in
`docs/training.md`. CUDA, checkpointing-enabled training, larger empirical datasets,
microbatch>1, semantic judgments and exact optimizer resume remain unverified at that milestone.

Final cleanup check: **15.084GiB free**; no verification directory or official run
exists. Final working tree has7 modified tracked files and8 untracked source/doc/test
files, including preserved Episode015C changes; PROJECT.md remains ignored. No files
were staged, committed, pushed or merged. Final regression144/144 passes and whitespace,
documentation links, export hashes and ignore checks pass.

## Episode 016 closure — Official five-update T0 completed

Date: 2026-12-23 local / 2026-12-24 UTC. **Official local multimodal SFT is complete
and verified.** The user executed run `20261224T003420.732021Z-3fc0a96d`, retained at
`data/training/runs/20261224T003420.732021Z-3fc0a96d/`. This supersedes the earlier
readiness-only state above. Closure reads and checks existing artifacts; it does not
rerun training, regenerate inference, change dependencies or modify approved data.

### Configuration, supervision and integrity

Actual student: `Qwen/Qwen3-VL-2B-Instruct`, revision
`89644892e4d85e24eaac8bacfd4f463576704203`, **MPS / FP32 / SDPA**. PEFT LoRA rank 8,
alpha 16 (scaling 2), dropout 0, bias none; explicit AdamW, constant LR 1e-4, weight
decay 0, clipping 1.0, microbatch 1, accumulation 1, seed 42, exactly five updates.
No quantization, checkpointing, backend fallback or dependency changes. The saved
configuration matches `configs/sft_debug.json` apart from the resolved data-root path.
Targets are language-only q/k/v/o and gate/up/down projections: **196 modules**, **392
LoRA tensors**, **8,716,288 trainable parameters**. All **2,127,532,032 original
parameters**, including vision encoder and mergers, remain frozen. The run records
byte-identical checksums for all **625 original parameter tensors**, with no frozen
gradients. The active temporal-v4 / Schema 3 / envelope 4 / calendar-v1 contract is unchanged.

Frozen train/validation/test files each contain one approved example and match the
current exports and recorded SHA-256 values exactly. Converter replay passes source,
review, prompt, image integrity and physical-location-disjoint split checks. Harvard
is training (92 days), Acadia validation (one day), admixpasture test (one day).
The whole approved assistant JSON plus `<|im_end|>` is supervised; system/user text,
image placeholders, visual delimiters, assistant header and padding are masked.
Saved decoded supervised spans match the approved targets byte-for-byte plus the
terminator. Prefix parity passes, causal shifting is once, and truncation is false.

| Partition | IDs / attention / labels | pixel_values | image_grid_thw | Supervised | Masked |
| --- | --- | --- | --- | ---: | ---: |
| Train | `[1,2107]` | `[1872,1536]` | `[2,3]` | 302 | 1805 |
| Validation | `[1,2040]` | `[1872,1536]` | `[2,3]` | 309 | 1731 |
| Test target audit | `[1,2057]` | `[1872,1536]` | `[2,3]` | 324 | 1733 |

Each image grid is `[1,26,36]`; 468 image tokens plus four visual delimiter positions
are masked. Actual microbatch-one inputs contain no padding. Test target tokenization
is an audit only; generation receives no reference answer, and test never enters CE
optimization. Validation uses eval/no-grad and never selects the final checkpoint.

### Actual optimizer and evaluation measurements

All five metrics records use only train index 0 and 302 supervised tokens. Forward
loss below is measured before the corresponding optimizer update; the final evaluation
loss is measured after update five and fresh reload.

| Update | Forward CE | Gradient norm before clipping | Changed tensors | Step delta L2 | Max absolute delta | Seconds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1.213843107 | 1.956775904 | 196/392 | 0.213929550 | 0.000099999990 | 2.985647 |
| 2 | 1.070285797 | 1.371755719 | 392/392 | 0.250006130 | 0.000100135701 | 2.919505 |
| 3 | 0.964477062 | 0.962981761 | 392/392 | 0.251537330 | 0.000100361081 | 2.986632 |
| 4 | 0.894414246 | 0.730374932 | 392/392 | 0.245969349 | 0.000100672973 | 3.030160 |
| 5 | 0.840927064 | 0.691467643 | 392/392 | 0.239186004 | 0.000101073150 | 3.031881 |

Finite gradients: 196 nonzero factor tensors at update one, then all 392 at updates
2–5, consistent with standard initially zero B factors. Total displacement from
initialization is **L2 1.106999806**. Independently reading the saved adapter gives a
nonzero B-factor norm of **0.911428881**. Initial train/validation eval CE was
**1.213841796 / 1.534819365**; final train/validation CE was
**0.792093039 / 1.208952427**. Final update five was predetermined; no validation/test
selection or reactive hyperparameter change occurred.

Five update times sum to **14.953825 s**, including gradient/delta checks. Recorded
pipeline duration is **64.329262 s**, including baseline/final evaluation, generation,
integrity checks, fresh reload and plotting. Adapter directory size is **34,987,971
bytes**; adapter weights alone are **34,922,600 bytes**. Current run files total
**35,281,190 bytes**, excluding Finder metadata. `status.json` records 35,280,302 bytes
at its earlier measurement point, before status/report were written; this is expected
from the artifact write order, not missing data. No full base checkpoint was copied.

Training memory sampled every 100 ms: MPS allocation peak **27,769,967,616 bytes
(25.86 GiB)**; driver peak **32,156,499,968 bytes (29.95 GiB)**; process RSS high-water
**13,217,333,248 bytes (12.31 GiB)**. Sampled current RSS peak was 5.24 GiB. Reload
sampled allocation/driver peaks were 8.84/11.04 GiB. Swap was 4,456,448 bytes.
Minimum sampled free disk across training/reload was **16,172,015,616 bytes (15.06
GiB)**, preserving the 10-GiB reserve. Unified-memory quantities overlap; do not add
them together. MPS maxima are sampled rather than exact allocator peaks.

Fresh-process reload is recorded with training PID **91543** and reload PID **91549**.
All saved adapter tensors matched after reload; final losses and adapted evaluation
match their separate result files. Closure independently verified all **392 adapter
tensor hashes**, FP32 dtype, language-only names and parameter count; all ten cached
model-file hashes; and all **625 baseline frozen hashes** against cached original
weights cast to FP32, without instantiating a model or executing forward/generation.
Runtime's final frozen-weight equality remains supported by its saved integrity
record and the trainer's mandatory before/after assertion.

### Held-out comparison and limits

Both generations used the same **1,733-token** test prefix, ordered images, image
bounds, revision, backend, precision and greedy configuration (1,800-token cap,
cache enabled, seed 42). Base: **253 generated tokens / 10.662932 s**. Adapted:
**279 tokens / 12.216844 s**. Neither reached the token cap; neither had a runtime error.

Base raw text is fenced with Markdown and therefore fails strict JSON and Schema 3;
no repair is applied. Adapted raw text is unfenced valid JSON and passes Schema 3,
image-reference and evidence-structure checks. Suitability `good` and change presence
`yes` match reference. **Change type is still wrong: `vegetation` rather than the
approved `weather_lighting`**; precision/recall/F1 are all zero (TP 0, FP 1, FN 1).
The base's literal text also says vegetation but remains unscorable under strict parsing.
Invalid attempts remain in all-attempt denominators; conditional multi-label scores
are not fabricated for the invalid base output.

The adapted response still uses generic evidence descriptions and claims unchanged
lighting/camera settings, conflicting with the reviewed reference's changed cloud
cover/illumination and exposure caution. Structural compliance improved on this one
example; this does not demonstrate visual grounding or improved temporal reasoning.
Human visual-grounding, temporal-appropriateness, unsupported-claim and consistency
scores remain null. A 1/1/1 dataset, one held-out example and a validation-loss decrease
cannot establish generalization, statistical benefit or production quality.

Closure rescored the saved raw predictions with the reusable evaluator and matched
all saved per-example metrics and aggregate summaries exactly. The saved PNG loss/
gradient plot decodes correctly and agrees with the logged trajectory. Original raw
predictions and all run artifacts remain untouched and Git-ignored.

### Closure checks

Full regression: **144 tests passed**. Existing nonblocking asyncio/Gradio unclosed-loop
warnings remain; no dependency change was made. The closure inventoried **553 data
artifacts**, excluding Finder `.DS_Store` files, to verify preservation through tests,
documentation and commit preparation. README and ARCHITECTURE now state official local
SFT is implemented and verified; `docs/training.md` records the actual official run,
not just the earlier one-update diagnostic. Ignored PROJECT.md has continuation details.

The user authorized a local commit of the existing review/converter integration,
training/evaluation implementation, focused tests and documentation. Explicit staging
excludes data, cached model weights, adapters, generated artifacts, PROJECT.md and the
internal PDF. No push or merge is authorized or performed.

Final closure checks: all **553 inventoried data artifacts remain byte-identical**;
all **556 protected paths** (including PROJECT.md, internal PDF and review symlink)
are Git-ignored. No dataset, model, adapter or generated run file is tracked or staged.
The explicit commit allowlist contains **15 source/config/test/documentation files**,
including the previously uncommitted review/converter prerequisite and its tests.
Staged whitespace and documentation-link checks pass; regression remains 144/144.


## Episode 017 — Product presentation and evidence consolidation

Date: 2026-12-23 local / 2026-12-24 UTC. Status: implemented and verified; uncommitted
for user review on dev. No new inference, training, model downloads, collection,
dependency changes, external publication, commit, push or merge were performed.
The official T0 measurements above remain historical evidence, unchanged.

### Active product and preservation decision

The completed Schema3 campaign removes the need for active historical fallback.
`app.py` and `result_reader.py` now select **valid Schema3 only**, by exact ordered
canonical endpoints and metadata/profile condition. Default remains ON/ON even if
only an ablation exists. Latest valid creation time/filename resolves duplicates.
`schema3_results` is a compatibility alias of the single current index for the existing
campaign planner, not a second product implementation. Schema1/2 validation moved
into isolated `research_results.py`; original result files did not move or change.

Current physical-location coverage: **234 photos /25 places /209 adjacent transitions**;
**190 valid,11 invalid,0 missing,8 chronology-unresolved** under metadata/profile ON.
All photographs remain visible. Invalid, missing and chronology-unresolved analyses
have explicit unavailable messages; no older answer or different condition fills them.
Coverage no longer mixes historical and active analyses. Pair-scoped interpretation
remains tied to its endpoints even when another photograph intervenes in a journey.
The frozen temporal-v4 contract, calendar-v1 and model adapter were not edited.

### Inference optimization before model fine-tuning, recomputed

`inference_benchmark.py` reads the two original campaign ledgers and nominated files,
including invalid outputs. It validates actual image bytes, attempt-file hashes,
model/revision, adapter, context/temporal provenance, generation/image settings and
complete recorded runtime. Original attempt before explicit reuse; earliest start/path
breaks duplicate nominations. No success/latency-based selection. No duplicate
nominations or pair/provenance mismatches occurred. Reused entries do not bind their
original file hash; the retrospective report stores present hashes and discloses this.

**201 pairs**,230 verified image identities:185 new/new,13 reused/new,2 new/reused,
1 reused/reused. Both ledgers omit the same8 chronology pairs.23 other result files
plus one demo-review report are excluded as non-nominated; every path/reason is in
`data/benchmarks/schema-optimization.json`. All original raw files are retained.

| Matched population | Schema2 | Schema3 |
| --- | ---: | ---: |
| Strict JSON valid | 148/201 | 201/201 |
| Schema-specific valid | 143/201 | 190/201 |
| Failures | 58 | 11 |
| Total input/generated tokens | 394036 /106127 | 350017 /52523 |
| Mean generated tokens | 527.995025 | 261.308458 |
| Median generated tokens | 536 | 260 |
| Mean generation seconds | 35.654605 | 16.936881 |
| Median generation seconds | 35.954284 | 16.742627 |

Paired new-minus-old latency:mean−18.717724s,median−19.011307s; generated tokens:
mean−266.686567,median−269; input tokens:−219 for every pair. Relative reductions:
52.497% generation time,50.509% output tokens,81.034% failure rate. Transition outcomes:
134 valid→valid,56 invalid→valid,9 valid→invalid,2 invalid→invalid. Regressions are explicit.

Restricting to185 newly attempted in both campaigns:127→174 structurally valid,
58→11 failures; mean35.822552→17.058205s,528.145946→262.562162 output tokens.
The original three-pair check also reproduces:40.660918→15.275073s (62.433% lower),
589.666667→256.333333 generated tokens (56.529% fewer),all three valid on both sides.
Those three are included in201; they are not independent additional replications.

Separate collection-wide **new-attempt** totals:

| Campaign | Attempts | Valid /invalid | Generation seconds | Input /generated tokens |
| --- | ---: | ---: | ---: | ---: |
| Historical Schema2 | 187 | 129 /58 | 6710.196224003332 | 366841 /98923 |
| Current Schema3 | 198 | 187 /11 | 3358.487928299932 | 344748 /51754 |

Schema3 new-attempt structural validity94.444444%;zero runtime errors in both.
Historical14 reuse/current3 reuse and8 skips each are excluded from new-attempt costs.
Recorded model-load4.194582/5.621340s and session elapsed6726.869870/3378.773886s
are reported separately from generation. Source summary counts/tokens/times agree
with sums recomputed directly from raw attempt records.

All matched records use Qwen3-VL-4B-Instruct revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`,adapter qwen3_vl/v1,no LoRA,MPS FP16,
SDPA,seed0,greedy,1800-token cap,2RGB images,65536–262144 pixel bounds. Runtime
versions/platform fields match. M4 Max is project provenance; machine serial/load,
thermal/power state and synchronized timing control were not recorded. Prompt and
contract changed together. No randomized experiment, isolated field-count effect,
semantic reasoning improvement or statistical generalization is claimed.

Representative failures remain documented: old Acadia JSON has an invalid control
character; all11 new failures are valid JSON violating unsuitable/indeterminate
consistency, including9 regressions. Structurally valid seasonal/viewpoint claims can
still be wrong. Full methods, denominators and limitations: docs/inference_benchmark.md.

### Presentation and documentation ownership

README shortened **262→108 lines**, with actual application hero, compact evidence table,
readable two-row Mermaid flow, honest fresh-clone prerequisites and documentation map.
Detailed operational instructions moved to docs/user_guide.md. ARCHITECTURE describes
implemented interfaces and current-only playback; training.md retains all measured
T0 mechanics. training_contract.md removes obsolete pending/planned status and adopts
V4. PROGRESS history is unchanged except this appended episode and the milestone index.
Ignored PROJECT.md is compact current continuity. Source research documents remain;
collection-plan operational pointers now use the unified environment/user guide.

Hero selection inspected real Harvard Forest, Sperry Glacier and Eiffel Tower UI
comparisons. Harvard2024 March→June was chosen for a coherent viewpoint and visible
bare-to-green foliage. Saved caption and AI caveat are unaltered. Main photos and
September/December thumbnails come from the actual four-photo group. Official
PhenoCam policy was checked directly: CC BY4.0 permits attributed redistribution,
independent of local training authorization. docs/showcase.md records credits, source
URLs, image identities/checksums and capture method. No candidate screenshots remain.

| Intentional asset | Dimensions | Bytes |
| --- | --- | ---: |
| docs/assets/time-machine.gif | 880×971;8.76s;20 encoded frames (25 captures coalesced) | 1560173 |
| docs/assets/time-machine.png | 1024×700 | 490825 |
| docs/assets/inference-comparison.svg | vector viewBox864×266.4 | 59982 |
| docs/assets/inference-paired.svg | vector viewBox648×288 | 108980 |

The GIF is real slider/playback capture, cropped/downsampled/palette-compressed with
Pillow; no fabricated UI or photograph. Text remains readable at native README width;
the static frame is available for zooming/accessibility. Plot SVGs embed glyph paths
for portable typography and are generated from actual matched aggregates/rows.

### Verification and cleanup

- Full offline regression: **150 tests passed**,2.273s; baseline144. New coverage
  exercises current-only selection, missing ablations, chronology states, archived
  reader isolation, deterministic benchmark nomination, invalid denominators, strict
  matching and paired differences. Existing nonblocking asyncio ResourceWarnings remain.
- **15 actual Chrome checks passed**: location/default selection,Schema3-only analysis,
  thumbnails,timeline,slider,play/pause/resume,crossfade,refresh,invalid current output,
  chronology unavailable,missing ablation and mobile navigation/overflow. Desktop1120px,
  initial1280px,and mobile390px inspected. No model stack in the UI import boundary.
- README/ARCHITECTURE Mermaid parsed/rendered with the already installed Gradio Mermaid
  bundle. Markdown rendered with installed markdown-it; real GIF inspected at880px
  and mobile358px. Both benchmark figures displayed correctly; mobile shell/player
  and README had no horizontal page overflow. No dependency installed for verification.
- Retrospective command rerun into temporary outputs: report and both SVG plots were
  **byte-identical** to durable outputs. Chart values derive from the same aggregates.
- All **759 protected-file SHA256 values unchanged**:243 collected files (including
  all234 original photographs),449 inference files,62 training files,3 frozen Python
  files,environment-local.yml and V4 PDF. Current T0 exports are1/1/1 and match the
  official run snapshot byte-for-byte. No raw result or training artifact was relocated.
- Baseline inventory digest (sorted compact JSON):
  `c6db90b7aabf72de4600e4c9b72a70443ed3532fc97f4228558b8b30643731b6`.
  Durable local verification and inventory: `data/benchmarks/episode017_verification.json`.
- Relative links/assets/anchors checked; all documented CLI interfaces inspected/help
  checked without expensive execution. Campaign help requires `--campaign NAME --help`;
  `--plan-only` can create a frozen journal and is correctly documented as a write.
- Git exclusions verified for PROJECT,V4PDF,data,approvals,adapters and run artifacts;
  no such files are tracked. `git diff --check` passes. Final diff reviewed.
- Temporary Chrome profile,capture frames,preview server,UI server,investigation scripts,
  rights-page cache,Swift/Matplotlib caches and reproduction outputs removed at handoff.
  Only reusable implementation/tests/docs,intentional assets and ignored durable
  benchmark/verification evidence remain. Work stays uncommitted on dev for review.

Independent UI verification:

```sh
conda activate vlm-time-machine
python scripts/app.py
# In another terminal, current structural coverage:
python scripts/app.py --coverage
```

Open http://127.0.0.1:7860,select Harvard Forest,then Compare or Play. Advanced can
select the2024 four-photo group used for the hero. Amherst includes invalid-current
pairs; Grinnell includes unresolved chronology; Context only on the2024 Harvard group
shows missing current analysis without historical fallback. All photographs remain.


## Episode 018 — Final visual polish

Presentation-only refinement on dev; no new inference, training, collection, model
or dependency changes. All 201 benchmark pairs and scientific conclusions are unchanged.

- Recaptured the actual Harvard 2024 application as a **17.00-second** GIF: slower
  20-step slider motion, 2.0-second photograph holds, 2.4-second crossfade and a final
  3-second June/caption hold. Forty real captures coalesce to 33 encoded frames.
  The fixed stage-to-thumbnails crop removes the long heading while retaining dates,
  caption, AI caveats, comparison controls and timeline. Native resolution replaces
  the prior downsample. Source photographs, saved explanations and credits are unchanged.
- Reworked inference-comparison.svg into horizontal comparisons with consistent colors
  and prominent 52.5% latency, 50.5% token and 81.0% failure reductions. Replaced scatter
  plots with actual paired-difference histograms, solid zero references and dashed
  median markers (−19.011307 s and −269 tokens). A compact validity matrix retains
  134 valid→valid, 9 valid→invalid, 56 invalid→valid and 2 invalid→invalid outcomes.
- Changed current terminology to **inference optimization before model fine-tuning**.
  README remains 108 lines; showcase.md records the revised capture/crop/timing details.

| Revised asset | Dimensions | Bytes |
| --- | --- | ---: |
| time-machine.gif | 1024×1014; 17.00 s | 2063724 |
| time-machine.png | 1024×584 | 444269 |
| inference-comparison.svg | vector viewBox 864×295.2 | 77811 |
| inference-paired.svg | vector viewBox 864×331.2 | 92450 |

Verification: 30 focused benchmark/UI tests and the full 150-test regression suite pass
(existing nonblocking asyncio warnings remain). Both histograms contain all 201 values;
zero lines, medians and matrix counts were independently checked during rendering.
Non-plot benchmark code is AST-identical to HEAD; the recomputed report is byte-identical
to the saved report. Both SVGs reproduce byte-for-byte through the existing script.
All 766 files under data/ retain their starting checksums; none was added or removed.
Chrome preview verified the 17-second animation, readable caption holds, both figures,
README/Mermaid and mobile layout. Relative links/assets resolve; git diff --check passes.
Temporary browser/capture/preview files and servers are removed at handoff. Changes
remain uncommitted for user review; no push or merge.


## Episode 018 — Bulk supervision preparation and scope correction

Date: 2026-12-24. This follows the separately preserved Episode 018 visual-polish
entry. Work stays on dev, starting at `c17d3e5`. The user explicitly replaced the
initial fixed-subset-plus-reserves request with **all eligible campaign examples**,
approximately **70% train / 15% validation / 15% test**, prioritizing whole-location
isolation. This supersedes the fixed-count planning in the unchanged V4 PDF. There
is one active reviewer/export dataset, no reserve dataset and no 140-example cap.

### Actual eligibility and allocation

Inspected all **190 structurally valid Schema 3 results** and the three existing T0
approvals. **180 unique ordered pairs** pass the converter's shared input checks:
exact temporal-v4 messages, original teacher text, aliases/image placement, calendar
provenance, registered contiguous sequence, image integrity and portable paths. No
equivalent ordered image-checksum duplicates occurred in this population; existing
approved sources take priority if duplicate attempts are imported later.

**Ten derived cross-sequence windows remain excluded**, all with the actual converter
error `Unresolved/changed sequence`: Harvard 2, Lincoln Memorial 3, Park Street
Kolkata 3, Grinnell Glacier 2. Their derived sequence IDs do not resolve to registered
manifest sequences. No provenance gate, source, sequence registry or teacher response
was altered to admit them. No new inference was run to replace them.

| Partition | Eligible | Share | Locations | Approved | Pending | Rejected |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 126 | 70.00% | 14 | 1 | 125 | 0 |
| Validation | 26 | 14.44% | 4 | 1 | 25 | 0 |
| Test | 28 | 15.56% | 4 | 1 | 27 | 0 |

- **train**: aafcottawacfiaf14e (11), aguamarga (11), aguatibianorth (11), ahwahnee (11), alercecosteroforest (11), alfacada (11), almondifapa (11), amherst (7), amoladeras7 (10), amtsvenn (11), apvcontrol (10), harvard (9), nps-glacier-jackson (1), nps-glacier-sperry (1).
- **validation**: acadia (11), alleypond (11), eiffel-tower (3), nps-glacier-swiftcurrent (1).
- **test**: admixpasture (11), alligatorriver (11), nps-glacier-piegan (1), victoria-memorial-kolkata (5).

All **22 physical locations** and **206 unique image hashes** are partition-isolated.
Harvard/train, Acadia/validation and admixpasture/test remain fixed. Each new candidate
has a null approval, unchanged original teacher target and empty decision history.
The three T0 candidate records (including approval/history) and current approved JSONL
bytes exactly match their preserved originals and the official T0 dataset snapshot.

Review ordering balances locations, prioritizes rare teacher-labeled gap/suitability/
change combinations, then minimizes shared endpoints. It keeps every eligible pair.
The pool remains limited: **154 one-day pairs**, **3 teacher-labeled no-change cases**,
**4 limited comparisons**, and no eligible unsuitable/indeterminate outputs. These
are unreviewed teacher labels, not verified visual observations. Rejections can alter
the approved split ratios; entire locations remain fixed rather than moving examples
to chase proportions. The retained T0 pasture test pair has already been inspected.

### Implementation and approval workflow

- Added `scripts/prepare_sft.py` and `configs/sft_review.json`; saved the reproducible,
  ignored per-source eligibility/partition audit at `data/training/preparation/local.json`.
- Shared input validation through `convert_sft.inspect_candidate`, with **no fabricated
  approval or image-use authorization**. The public converter still requires explicit
  human approval. Registered-sequence and exact prompt checks remain mandatory.
- Added one atomic pending bulk import to the existing ReviewStore. Re-imports preserve
  decisions and deduplicate ordered image checksums. All approved examples export;
  pending/rejected examples do not. The existing one-click approve/edit/reject workflow
  is unchanged. Counts now show pending/approved/rejected/exported totals per partition.
- Retained original T0 review snapshot directories. Expanding the partition plan does
  not rewrite unchanged approved JSONL lines or targets. The sole active pointer remains
  `data/training/review/current/{train,validation,test}.jsonl`.

### Dynamic larger-training configuration

Added **`configs/sft_local.json`**, starting from original pinned Qwen3-VL-2B-Instruct
revision `89644892e4d85e24eaac8bacfd4f463576704203`; no T0 adapter initialization.
MPS/FP32/SDPA; rank 8, alpha 16, dropout 0.05; seven language projection types;
frozen pretrained/vision/merger weights; two images; existing pixel bounds; microbatch
1, accumulation 4, AdamW constant 1e-4, weight decay 0.01, clip 1.0, seed 42; five epochs.

Actual approved count N determines **5 × ceil(N/4) optimizer updates** and **5 × N
microbatches**. If all 126 train candidates are approved: **160 updates / 630
microbatches**, with 31 full groups and one two-example group per epoch. Current
read-only preflight reports **1/1/1 approved, five updates, five microbatches**; there
is deliberately no fixed-count threshold or wait for pending approvals. Review first.

Every epoch deterministically shuffles all training examples once. Accumulation weights
mean CE by actual supervised-token counts, including short groups; clipping/AdamW step
occurs once per group, with no cross-epoch carry. Epoch train/validation CE uses eval and
no gradients. Every epoch saves an adapter: checkpoints/epoch-001 through epoch-004,
then adapter/ for the predetermined final fifth epoch. No checkpoint selection by loss.
Final adapter reload still occurs in a fresh process before paired test evaluation.

Approved exports are fully validated before model loading, then exact bytes are frozen
automatically under the unique run directory. New schedule.json, epoch_metrics.jsonl
and training_throughput.json complement existing provenance, mask audits, losses,
gradients, parameter deltas, frozen checks, memory, runtime, raw predictions and reports.
The loss plot now includes every epoch's training/validation evaluation. The basic
evaluator adds aggregate valid-output precision and recall alongside F1 and explicit
coverage; invalid outputs remain preserved and semantic-review fields remain unscored.

### Verification and limits

- **163 regression tests pass** (baseline 150). Focused fixtures cover pending bulk
  import, idempotence, rollback, unchanged approval/export bytes, no automatic approval,
  derived-window rejection, duplicate pairs, 100→125 and 126→160 dynamic update counts,
  deterministic epoch traversal, short accumulation groups and final-epoch checkpoints.
- Actual small-tensor PyTorch updates with unequal response lengths, weight decay and
  multiple epochs match a reference token-normalized AdamW calculation. Validation
  preserves parameters and does not accumulate gradients. This is not new VLM training.
- Launched the existing reviewer on localhost:7861 and exercised its read-only Gradio
  partition filters: **125/25/27 pending choices**, with actual image cards, original
  text, null approval and provenance. No real approve/edit/reject action was invoked.
- Rendered the actual epoch-aware loss plot in a temporary fixture (1500×600); verified
  both train/validation curves contain intermediate epoch points, then removed it.
- Read-only `train_sft.py --config configs/sft_local.json --check-data` passes with the
  current approved exports. Disk guard passes at 11.19 GiB free versus the configured
  10 GiB reserve plus 1 GiB artifact allowance; headroom is limited. All **766 pre-existing data files** retain their checksums,
  including photographs, inference, T0 supervision and official run artifacts.
- Full original harness/calendar/image/model behavior and environment pins remain
  unchanged. Git exclusions cover data, internal PDFs and PROJECT.md. `git diff --check`
  passes. Temporary fixtures, captures/debug files and the verification server are
  removed at handoff; intentional pending reviewer snapshots and the audit remain.

No larger training, diverse real-model probe, inference, collection, model download,
dependency change, automatic approval, commit or push occurred. The larger schedule is
software-verified; its diverse-example MPS throughput/memory and learning quality are
not yet measured. T0 remains the model-level training evidence. Human review and
scoped image-use authorization remain necessary for all 177 new candidates.

Continuation:

```sh
conda activate vlm-time-machine
python scripts/review_sft.py
# Review at http://127.0.0.1:7861, then inspect actual approved size:
python scripts/train_sft.py --config configs/sft_local.json --check-data
# Explicit training launch after review (not executed in this episode):
python scripts/train_sft.py --config configs/sft_local.json
```

Runs create `data/training/runs/<UTC timestamp>-<id>/`. To reproduce candidate inspection
and idempotent pending import: `python scripts/prepare_sft.py --import-pending`.


### Episode 018 follow-up — No change shortcut

Added **No change [N]** to the existing reviewer controls and keyboard map. It prepares
an in-browser draft using the existing Schema 3 validator and verified calendar profile:
change_present=no, empty change_types, and an interval-aware caption/interpretation.
The interpretation distinguishes unchanged photographed endpoints from unobserved events.
Aliases, suitability, limitations, endpoint evidence, persistent elements and uncertainty
are preserved. Unsuitable or known-unreadable comparisons are blocked.

The existing JSON editor opens with the draft and a reminder to check retained fields.
Obvious change words in retained descriptions/uncertainty trigger a conservative warning
and require manual editing/saving before approval. An unchanged flagged draft cannot be
saved or approved directly. This lexical warning is not a semantic correctness test;
humans must still check both photographs and all retained descriptions. No visual evidence
is invented. Ordinary drafts are saved via the existing edit mechanism only when the
user explicitly presses Approve [A]; No change alone writes no review state or exports.
Navigation/reload discards an unsaved draft. Original teacher responses remain immutable.

All tests used isolated temporary fixtures, including browser correction and approval.
**167 regression tests pass** (163 before this change); **16 actual Chrome checks pass**:
button/N, exact field/duration updates, no automatic persistence/approval/export, explicit
A export, contradictory-field safeguards, manual edit/save, unsuitable/unreadable blocking,
editor typing, existing A/S/R/E and arrow navigation, live counts and all three filters.
The reviewer layout uses the existing wrapping controls; no other annotation feature,
schema/harness change, dependency change, inference or training was introduced.

Before and after real-data inventory (unchanged):

| Partition | Approved / exported | Pending | Rejected |
| --- | ---: | ---: | ---: |
| Train | 18 | 108 | 0 |
| Validation | 2 | 24 | 0 |
| Test | 1 | 27 | 0 |

All **819 real files**, **28 directories**, the current snapshot symlink and **180 review
records** retain their original inventory/checksums, including corrected targets, all
snapshots/partition assignments, exports, original photos/manifest/inference and T0 artifacts.
Inventory SHA-256: `fec502e4edea211d81aebe3bdf85b8e4eec10e549e423b1050793d7f94c593f5`.
No real review store was initialized, refreshed or used for mutation during verification.
Temporary fixture datasets, browser profiles/screenshots, servers and debug files are
removed at handoff. `git diff --check` passes; existing bulk-preparation work is retained.
No commit or push. Restart the user's reviewer with Ctrl-C in its terminal, then
`conda activate vlm-time-machine` and `python scripts/review_sft.py` (localhost:7861).


## Episode 019 — Frozen first local SFT experiment

Prepared the user's **40 train / 10 validation / 10 test** experiment without launching
training. Active review remains **180 candidates / 61 approvals**, with unchanged
40/10/11 exports and all human-corrected targets, partitions and historical snapshots.
Current source review snapshot: `training/review/versions/snapshot-nniv2ccv`.
The 180 candidates comprise 40/86 approved/pending train, 10/16 validation and 11/17
test; no rejected candidates. No review store was initialized or refreshed.

### Exact experiment snapshot

Frozen directory: `data/training/experiments/local_40_20261225T073727.815935Z/`.
It contains train.jsonl, validation.jsonl, test.jsonl and snapshot.json, totaling
**2,160,652 bytes**. The sidecar records every selected sample ID (original source-result
SHA-256), image IDs/checksums, approved target hash, exact JSONL-line hash, source export
hashes, location/class/duration distributions and the sole exclusion. Retained lines
preserve original bytes and ordering; train/validation are exact copies of active
exports, while test removes exactly the specified record.

Excluded **only from this experiment**: official T0 admixpasture 2021-03-12→03-13,
source `inference/episode015b-test.json`, sample ID
`a73a0766c69bc68318b5452d95b9491523c3910181606c381858b23afa8c4dc0`.
Matched the original ordered image checksums, not a caption/location heuristic. The
remaining ten test pairs contain neither T0 endpoint image. The original test approval
and the full 11-example active test export remain untouched.

| Partition | Examples | Locations | Change yes / no | Good / limited |
| --- | ---: | ---: | ---: | ---: |
| Train | 40 | 14 | 31 / 9 | 38 / 2 |
| Validation | 10 | 4 | 9 / 1 | 10 / 0 |
| Test | 10 | 4 | 8 / 2 | 8 / 2 |

Approved multi-label supports (labels can overlap):

| Change type | Train | Validation | Test |
| --- | ---: | ---: | ---: |
| vegetation | 13 | 3 | 4 |
| weather_lighting | 26 | 7 | 7 |
| water_ice | 2 | 1 | 0 |
| built_environment | 1 | 0 | 1 |
| other | 0 | 0 | 0 |

There are no unsuitable/indeterminate targets. One-day intervals account for 29/7/5
examples. The selected data are small, class-imbalanced and densely sampled at some
locations; ten held-out pairs cannot establish broad generalization. Full location
counts and interval histograms are recorded in snapshot.json.

Frozen JSONL SHA-256 values:

- train: `63e703d15da07f5f6f05035dd60c06247ccc05d7ab5e9e0f2deae215c202dec3`
- validation: `b5bef21db03599ffd3add3b4ee7f92911fbb130cac84a137dd086c9a1a7e9d53`
- test: `f01af5450a576a8bca7bd7b5825f9bdffc8851acecfed24a53dbf95566817c6d`

### Configuration and verification

Added `configs/sft_local_40.json`, preserving `configs/sft_local.json` byte-for-byte for
dynamic approved-export training. Settings are identical except fixed dataset paths and
optional exact count/checksum expectations. The small trainer guard enforces those
expectations in both readiness and training paths before model loading or run creation.
Dynamic configs without expectations keep their existing behavior.

Original Qwen3-VL-2B-Instruct, revision
`89644892e4d85e24eaac8bacfd4f463576704203`, cache-only, MPS FP32/SDPA. Rank 8,
alpha 16, dropout 0.05, the existing seven language projection types (196 modules /
8,716,288 LoRA parameters), frozen original/vision/merger weights, two-image windows,
existing 65,536–262,144 pixel bounds. Microbatch 1, accumulation 4, assistant-only
token-normalized CE, AdamW constant LR 1e-4, weight decay 0.01, clip 1.0, seed 42.
Five complete seeded epochs yield **200 microbatches / 50 optimizer updates**, with
10 updates per epoch. Epoch validation/checkpoint steps are 10/20/30/40/50; epoch 5
is primary. The existing fresh-process reload, identical base/adapted test generation,
raw-invalid preservation, deterministic/human-unscored metrics, loss curves, gradients,
throughput, runtime and memory reporting remain unchanged. Each run still copies exact
frozen JSONL bytes into its independent timestamped run directory.

- Existing converter replay validates all 61 source approvals and all 60 selected
  examples, including image decode/checksums, exact saved temporal-v4 prompt parity,
  calendar provenance and physical-location/image isolation. All accepted corrections
  equal their existing approval records. Actual student tensor/mask audits remain part
  of the training launch; no model-level probe or generation was run here.
- Readiness command reports **40/10/10, five epochs, 200 microbatches, 50 updates**.
- **170 regression tests pass** (167 before this episode), including exact snapshot
  count/hash gates, unchanged full-dataset settings, fixed schedule and failure before
  model loading/run creation. Tests use isolated fixtures; no temporary checkpoints or
  datasets remain.
- Cached pinned student files are present (10 files, expected recorded sizes). Installed
  torch 2.9.1 / transformers 4.57.3 / PEFT 0.18.0 are unchanged. MPS availability is true
  outside the sandbox; the sandbox's false device report was diagnosed, with no fallback
  or precision change. Read-only system available-memory sample: **36.3 GiB**.
- Disk guard passes with **11.20 GiB free**, against a 10 GiB reserve plus 1 GiB artifact
  allowance. Headroom is tight and must be rechecked at launch; existing guards remain.
- All **898 pre-existing data files**, original directory/snapshot structure and current
  review symlink remain unchanged. Reviewer, harness, environment and full-dataset
  config hashes also match the baseline. Only the new experiment snapshot is added.
  Git exclusions and `git diff --check` pass. No inference/training/download, dependency,
  schema, reviewer, architecture, approval, commit or push changes were made.

Runtime planning estimate: **20–40 minutes end-to-end**, not a measured new-run result.
T0's 2.99 seconds per single-example update suggests roughly ten minutes for 200 training
microbatches, and its 10–12-second generations suggest around four minutes for 20 base/
adapted test attempts. Initial, five epoch and final loss passes total 350 evaluation
examples; these, integrity checks, checkpoints, reload and diverse inputs add time.
Accumulation changes overhead and longer/different examples can change timing. Larger-run
throughput, peak memory and semantic quality remain unmeasured.

```sh
conda activate vlm-time-machine
python scripts/train_sft.py --config configs/sft_local_40.json --check-data
# Explicit launch by the user; not executed during preparation:
python scripts/train_sft.py --config configs/sft_local_40.json
```

Run artifacts: `data/training/runs/<UTC timestamp>-<id>/`. There is no current data,
configuration or backend blocker; disk headroom and unmeasured diverse-example resource
usage remain practical limitations. Temporary verification scripts/logs are removed.


## Episode 019B — Failed-run evidence and compute assessment

Investigated `data/training/runs/20261225T074406.760082Z-ae3caf44/` without rerunning
or changing the model/configuration. The 60 mask audits passed; initial train/validation
CE was 0.621431/0.729220. Ten base generations took211.292 s (2,912 tokens), all rejected
as fenced JSON. LoRA initialized, but no optimizer-update record or adapter exists.

Kernel logs confirm PID16476, matching model provenance, was killed at **2026-12-24
23:51:54.217 PST** during **“no paging space action”**, after swap-file **ENOSPC (28)**
errors. The reported **58,984 MB** is kernel compressed-process accounting, not an MPS
peak. This establishes memory-pressure/paging-space termination; the exact microbatch,
operator and allocator peak remain unknown. Sequential backward does not retain four
explicit graphs; dropout0.05 and an uncleared, longer evaluation prelude differ from T0.

Five-page local report: `docs/SFT_Crash_Analysis_and_Compute_Assessment.pdf`, excluded
via `.git/info/exclude`. It documents sources, memory/FLOP/token calculations and estimated
resource requirements. Post-crash free disk was 28.25 GiB. The archived assessment
recorded an A40 48 GB list price of $0.59/h; no cloud execution occurred.
Stabilized/checkpointed local runtime estimate32–60 min supersedes20–40 min; unverified.

All five PDF pages were rendered/inspected. All **954** baseline data/code/config/test
files (916 data files) remain SHA-256-identical, including failed-run artifacts; frozen
JSONL copies match. Temporary investigation/render files removed; exclusion/diff checks
pass. No training, inference, downloads, dependency changes, cloud expense, commit or push.


## Episode 020 — Configurable memory controls, ready for manual diagnostics

Extended the existing trainer with sequential baseline/training/reload processes,
optional phase cache cleanup, non-reentrant checkpointing with dropout RNG preservation,
independent loading dtype/autocast, FP32 LoRA/AdamW and cross-entropy, and scaled FP16 AMP.
Added incrementally flushed phase/microbatch telemetry, sampled memory extrema and
RAM/disk safeguards. MPS watermarks only lower existing limits and are applied before
accelerator initialization. Guards stop at safe boundaries; they cannot interrupt a
native kernel or guarantee prevention of an OS kill. CUDA interfaces are implemented,
not hardware-verified. No separate training engine or dependency change was introduced.

`configs/sft_memory_experiment.json` preserves the exact frozen 40/10/10 dataset,
original pinned 2B revision and training settings. It enables isolation, cleanup,
checkpointing, telemetry and guards; FP32 loading, AMP off; start disk 40 GiB,
abort disk 15 GiB, available RAM 8 GiB, MPS high/low 0.8/0.7. Reference configs remain
byte-identical. Full schedule remains five epochs /200 microbatches /50 updates.
Repeatable `--set KEY=VALUE` saves/prints the fully resolved configuration.

Bounded diagnostics allow 1–3 updates, first group **[9,3,10,36]**, optional baseline
prelude and maximum-grid inclusion in group two. They verify updates/frozen weights,
save an adapter and reload in a fresh process for one validation example. Outputs stay
under `data/training/diagnostics/`; official runs remain under `data/training/runs/`.
The four exact FP32/BF16 × checkpoint-off/on commands, independent cache/AMP controls
and full-study reproduction are in [training.md](docs/training.md#manual-controlled-comparisons).
**No Qwen command was executed during implementation testing.** Actual diagnostic
and full-run evidence is recorded in the following completed-study entry.

Verification: **188 regression tests pass in 8.332 s**, using synthetic tensors, tiny
random non-Qwen PEFT models and isolated temporary fixtures. Covered FP32/BF16 updates,
checkpoint/dropout RNG parity, BF16 autocast, unequal-token/incomplete accumulation,
sequential process identity, adapter byte-exact reload, generation/evaluation integration,
guard stops, independent controls and telemetry surviving abrupt subprocess exit.
A six-parameter synthetic MPS Linear test exercised FP16 AMP/GradScaler, optimizer state,
watermarks, actual MPS counters and safeguards: loss 0.6692591905593872, parameter-change
L2 **0.002008076524361968**, seven telemetry rows, no sampling error. This is primitive
verification only: **real Qwen MPS precision/checkpoint/memory behavior and all CUDA
execution remain unverified**. Existing asyncio/PEFT fixture warnings did not fail tests.

Final SHA-256 comparison: all **916 pre-existing data files**, 32 directories and the
active review symlink unchanged, including 61 approvals/corrected targets, exports,
frozen snapshots, photographs/inference and T0/failed-run artifacts. All seven protected
reference files also unchanged (three configs, harness, reviewer, environment and crash
PDF). No data files were added. Disk availability was 104.05 GiB initially and 103.80 GiB
at final inspection; these are host observations, not training usage. Temporary test
checkpoints, datasets, plots and logs were removed; reusable fixture code is retained.
Git exclusions and `git diff --check` pass. Work remains uncommitted on dev; no Qwen
training/inference, downloads, cloud expense, commit, push or merge occurred.


## Episode 020B — Completed local training optimization study

Inspected the original failed FP32 run, successful T0, all four matched one-update
FP32/BF16 × checkpoint-off/on diagnostics, the three-update BF16+GC stability diagnostic,
and completed BF16/FP32+GC runs `20261225T173717.824170Z-cfb4ed85` /
`20261225T181610.510414Z-72b84d8c`. This episode ran analysis only; the user had already
executed these experiments. Earlier Episode020 statements about unverified real-model
paths describe that implementation-stage evidence, now superseded for this MPS workload.

Created the six-page, visually inspected local report
`docs/VLM_Training_Optimization_Report.pdf`. Git-excluded supplementary table, PNG/SVG,
read-only analysis/report builders, unrounded metrics and source hashes are under
`docs/local_training_optimization/`. README is unchanged. Reproduce without model use:
`python docs/local_training_optimization/analyze.py`, then
`python docs/local_training_optimization/build_report.py` in the existing environment.

Matched A→D: sampled live MPS memory **37.639903→5.394457 GiB (−85.668%)**;
driver **40.041290→10.807587 GiB (−73.009%)**; update-loop time
**11.576362→14.735197 s (+27.287%)**. FP32 checkpointing alone saves 74.325% live memory;
BF16 alone saves 16.542%. No independent benefit is assigned to isolation, cleanup, LoRA,
image bounds or SDPA. AMP was **off** in every real study run.

Sustained BF16+GC versus FP32+GC: end-to-end **1772.114633 /2004.345065 s**;
update-loop **993.498956 /1059.940068 s** (includes preparation/checks, not pure GPU kernels).
Sampled live/driver peaks **5.708254/16.620514 versus 9.797457/21.214279 GiB**;
minimum available RAM 30.118759/23.981598 GiB; zero sampled system swap growth.
Each completed 50 updates, 200 microbatches, 402,440 processed and 54,040 supervised tokens;
625 frozen tensors unchanged and fresh-process reload verified. Independently verified
all 392 primary adapter tensor hashes per run directly from safetensors bytes.

Independent rescoring agrees with saved summaries. Both epoch-5 adapters achieve 10/10
JSON and 9/10 strict Schema 3 validity; suitability 9/10 and change presence 7/10.
Exact change types: BF16 3/10, FP32 4/10; conditional per-example multi-label F1
0.537037/0.574074 over nine valid outputs. Both base precisions fail strict parsing due
to fences, with distinct token/latency values reported separately. Validation minima:
BF16 epoch 4 CE 0.490138; FP32 epoch 3 CE 0.486708. Those checkpoints are candidates only;
their test-generation quality is unmeasured. Epoch 5 remains the primary endpoint.

The measured BF16 + checkpointing configuration retained AMP off and all supporting
controls. Single seed, unreplicated conditions, partial test inspection and unscored semantics
limit claims. Validation reversal indicates emerging overfitting here, not a universal
precision effect. Pure kernel timing, exact activation attribution, M3 Max 48 GB, CUDA and
real-model AMP were unverified. Resource estimates explicitly included evaluation overhead.

All **1,256 protected pre-existing files (1,212 data files)**, 64 data directories and
active review symlink remain SHA-256/structure-identical, including every approval,
dataset, adapter, run, source/config/test file and original PDF in the initial inventory.
Analysis assertions, visual inspection, Git exclusions and `git diff --check` pass.
Temporary render/inspection files removed; only intended local analysis assets remain.
No implementation/configuration/dependency changes, new model execution, cloud expense,
commit, push or merge. Work remains on dev at `c17d3e5`.

## Episode 021 — Unified evaluation and model comparison

Implemented a registry-driven evaluator around the existing Qwen adapter, exact temporal-v4
inputs, Schema 3 parser, dataset provenance checks and resource monitor. No production
contract or training algorithm changed. Six pinned entries distinguish training dtype from
inference dtype: Base 2B, BF16 E4/E5, FP32 E3/E5 and Teacher 4B. Four adapters pass all 392
saved tensor hashes each. The existing frozen test SHA-256 remains
`f01af5450a576a8bca7bd7b5825f9bdffc8851acecfed24a53dbf95566817c6d`.

Separate strict/fence-only-normalized scoring reports all-attempt and valid-only results,
three-class suitability/change-presence confusion matrices, multi-label micro and class-macro
F1, the separately named historical per-example F1, timing and sampled memory. Undefined
metrics remain null. Invalid predictions remain stored and counted. Six historical summaries
(T0 and both full runs, base/adapted) reproduce directly from original raw responses.

Benchmark: `data/evaluation/benchmarks/20261225T201052.870986Z-97c8a670/`.
All **60/60 attempts** are accounted for with **zero runtime errors**: 20 provenance-matched
historical BF16 Base/E5 predictions, plus exactly 40 new generations. Four one-pair loading
probes became benchmark predictions; the remaining nine per model ran sequentially. Eight
new, non-overlapping worker PIDs cover the four probes and four remainder batches. No new
training, downloads or cloud resources. Historical FP32 predictions were rejected for this
common-precision benchmark and remain separate and unchanged.

Common settings: **MPS, BF16 base-model loading, AMP off, SDPA, greedy decoding, seed 42,
65,536–262,144 image pixels, 1,800 maximum new tokens**. All models receive identical
ordered image identities/checksums and prompts; observed input-token counts, image grids
and pixel tensor shapes agree per example. This verifies input provenance and dimensions,
not a separately recorded byte hash of every encoded tensor. Teacher revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`; student revision
`89644892e4d85e24eaac8bacfd4f463576704203`.

The table uses all ten attempts per model. Classification is **normalized**, so invalid
responses remain abstentions; it does not silently condition on valid predictions.

| Model | Strict JSON | Strict / normalized Schema 3 | Suitability accuracy | Change accuracy | Types exact | Types class-macro F1 | Mean inference s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base 2B | 0/10 | 0/10 → 7/10 | 5/10 | 5/10 | 0/10 | 0.060606 | 7.938797 |
| BF16 SFT E4 | 10/10 | 9/10 → 9/10 | 7/10 | 8/10 | 6/10 | 0.333333 | 10.746474 |
| BF16 SFT E5 | 10/10 | 9/10 → 9/10 | 9/10 | 7/10 | 3/10 | 0.333333 | 12.171594 |
| FP32 SFT E3 | 10/10 | 9/10 → 9/10 | 7/10 | 6/10 | 4/10 | 0.288462 | 10.348825 |
| FP32 SFT E5 | 10/10 | 8/10 → 8/10 | 8/10 | 7/10 | 5/10 | 0.444444 | 11.967973 |
| Teacher 4B | 10/10 | 8/10 → 8/10 | 8/10 | 7/10 | 6/10 | 0.527778 | 17.934800 |

Normalization removes all ten Base 2B JSON fences, but three responses still fail Schema 3.
Remaining failures include text-length violations and persistent-element endpoint references;
the teacher's two failures violate unsuitable/indeterminate/persistent-element consistency.
Among normalized-valid predictions, false-positive/false-negative change counts are respectively
Base 2/0, BF16 E4 0/1, BF16 E5 0/2, FP32 E3 2/1, FP32 E5 0/1 and Teacher 1/0. Full invalid
abstention denominators, per-example disagreements and checkpoint differences are in the report.
E4 improves exact-set agreement over BF16 E5 here, while E5 improves suitability agreement.
There is no universal winner or composite ranking. **Epoch 5 remains the original primary
endpoint**; validation-selected candidates are now evaluated, not silently substituted.

New inference workers: sampled live/driver maxima **9.407389/11.530655 GiB**, minimum
available RAM **31.947845 GiB**, minimum free disk **102.490940 GiB**, zero sampled swap
growth, no guard or sampling errors. Live/driver/RSS/system memory are not additive.
Historical reused memory summaries also include loss evaluation, unlike new generation
workers. Timing includes preprocessing, transfer, generation and text decoding, excludes
loading/external image decoding, and is neither TTFT nor decode-only throughput. Thermal
state/background activity were not controlled and timings are not repeated trials.

The automatic offline report, metrics, CSV tables, failure-analysis JSON and 11 PNG/SVG
plots are under `reports/ee639b8f52a5b311/`; `latest_report.json` selects that revision.
The original optimization PDF is unchanged; these assets support its later targeted update.
The existing app now has a **Model comparison** tab consuming saved artifacts only, with
independent model selectors, dates/pairs, raw invalid responses, reference toggle, report
access, label blinding and separate append-only optional human review. No Torch, Transformers
or model-adapter import occurs in the saved UI path. Human writes were tested only against
an isolated synthetic fixture; all real semantic scores remain null.

Gates A–D passed: registry/provenance and historical reproduction; manually checked metric,
normalization, empty-class/invalid-denominator, cache and process-resume fixtures; offline
HTML/CSV/embedded-JSON agreement and visual inspection; real browser model/pair selection,
missing/invalid states, refresh and report access. The existing viewer's exact sandboxed
srcdoc passed browser thumbnail, slider and play/pause checks. Final browser checks selected
all six real models and pairs 1/3/10. Screenshots and audits are in `verification/`.
Completed-run resume generates no new predictions or workers. **203 regression tests pass**.

All **1,226 inventoried protected files (1,212 data files)**, 64 existing data directories and
the active review symlink remain unchanged, including photographs, approvals, corrected
exports, snapshots, adapters, failed/successful runs, reference configs and the optimization
PDF. New real outputs remain Git-ignored. Temporary synthetic datasets, browser profile,
verification servers and investigation scripts were removed. `git diff --check` passes.
No commit, push or merge; existing uncommitted work is retained on dev.

Limitations: ten partly inspected pairs, one seed, imperfect approved references, no positive
water_ice/other labels and only one built_environment label. The teacher is not ground truth.
Automated structural/classification improvements do not establish improved visual or temporal
reasoning or generalization. Human semantic review remains incomplete. CUDA, other model families and external/counterfactual
dataset adapters are unverified or not implemented.
Commands and interfaces: [evaluation guide](docs/evaluation.md).

## Episode 022 — Documentation and verified public presentation

Completed a documentation/visual audit against both five-epoch runs and the **final**
`20261225T201052.870986Z-97c8a670` benchmark, using report revision
`ee639b8f52a5b311`. Re-scored all **60 predictions (10/model, zero pending/errors)**;
strict/normalized scores and aggregate metrics match. Regenerated the complete offline
report in an isolated temporary copy; its metrics match the canonical final report.
No training, inference, model downloads, dependencies or application algorithms changed.

README changed from **108 to 90 lines**, approximately **530 words excluding tables/code**.
It now presents the actual application, three measured engineering highlights, a compact
Base/BF16 E4/Teacher table, three responsive evidence plots, one qualitative comparison
and a short accurate fresh-clone guide. Figures preserve all denominators and show
teacher micro/class-macro F1 advantages. Teacher mean latency rounds to **17.93 s** from
17.934799541 s, rather than the provisional 17.94 s.

Primary browser capture: **Piegan Glacier, 2015-09-14 → 2025-09-13, 3,652 days**;
`docs/assets/glacier-demo.gif`, **11.00 s / 32 frames / 1024×640 / 4,801,490 bytes**.
Actual timeline-slider captures are followed by six seconds of the saved **BF16 E4**
comparison panel. Student text is not substituted into the timeline's teacher analysis.
The static fallback and three-model caption figure retain original predictions and
explicitly disclose questionable vegetation labels; no glacier-retreat measurement is
claimed. USGS McKeon/NPS Lombardi credits and specific agency-authored image provenance
were rechecked. Harvard assets remain unchanged with their existing CC BY 4.0 attribution;
the PhenoCam policy endpoint was unavailable during this audit, so no fresh fetch is claimed.

`docs/generate_presentation.py` reproduces the public plots from original telemetry,
epoch losses and verified final predictions. Controlled A→D sampled live memory is
37.639903→5.394457 GiB (**85.668% lower**); the BF16 full run completed50 updates in
1772.114633 s. The separate schema study reproduced **201 matched pairs**,143→190 valid,
35.654605→16.936881 s mean latency,58→11 failures. Neither study is pooled with the
10-example post-training benchmark. No semantic reasoning improvement is inferred.

Consolidated ARCHITECTURE, training, evaluation, user guide, supervision contract,
source/collection history, temporal-context record and visual credits. The local optimization
PDF now has **eight inspected pages**, preserving computational analysis and native-precision
historical evaluation while adding completed common-BF16 six-model results and failure analysis.
The previous PDF and unabridged pre-edit documentation are preserved byte-identically in
`data/documentation_history/episode022-before/`; original analysis sources/metrics remain intact.
A current directory-size recomputation differs from the original BF16 study inventory by
2,048 bytes; the PDF labels its storage figure as the original study measurement.

Public/private audit: active plans, priorities and obsolete roadmap sections were removed
from public documentation. Completed experiments, numerical evidence, failures and historical
decisions remain; unabridged copies preserve relocated material. PROJECT.md alone contains
active internal planning. PROJECT.md, internal PDFs, local report sources and archives are
Git-excluded and untracked. Copyright © 2026 Shubhabrata Mukherjee applies only to original
code/documentation, using the owner-supplied name; Git metadata identifies shubha07m.
No software LICENSE exists and none was added or changed. Third-party rights are separate.

Verification: **203 regression tests passed in 20.324 s**. Read-only browser checks covered
all six model selectors, aligned glacier dates/images, invalid raw responses, playback,
pause/resume, thumbnails and slider. The final report renders offline (126 tables, 11 SVGs).
GitHub-compatible Markdown preview passed desktop/narrow-screen inspection; responsive
plots preserve readable labels, and the architecture diagram parsed/rendered with local
Mermaid. All 99 Markdown-relative links/anchors resolved, with HTML image/source paths
checked separately. Documented CLI options were inspected without expensive execution.
Model-free training readiness confirms40/10/10,5epochs,200microbatches,50 updates.
Campaign bare `--help` requires a campaign argument; the documented `--campaign HELP_ONLY
--help` workaround works. This existing usability issue was not changed.

Integrity: of **1,559 inventoried files, 1,557 are byte-identical**. The PDF is the sole
intentional replacement, with its exact original archived. **`data/.DS_Store` differs**;
it is Finder directory metadata, and the writer is not established. No matching original
copy was available for restoration. Every inventoried photograph, manifest, inference
record, review decision/corrected target, export, snapshot, adapter, experiment artifact,
source/config/test/environment file is unchanged. All 98 original directories and the
active-review symlink are preserved. The review state remains 180 candidates / 61 approvals,
exports 40/10/11 and 119 pending / 0 rejected. Private inventories record the explicit exceptions;
no blanket byte-identity claim is made. Temporary fixtures, captures, browser profile and
verification servers were removed. `git diff --check` passes. Nothing staged, committed,
pushed, merged or published; work remains on dev at c17d3e5.
