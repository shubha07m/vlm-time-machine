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
configs/collection.json          # One advanced discovery/routing/budget configuration
configs/collection_pilot.json    # Unchanged reproducible 24-observation pilot
configs/inference.json           # Model/runtime/metadata controls
scripts/collect_data.py          # Discovery, incremental collection, registry resolution, loader
scripts/migrate_collection.py    # Offline inventory/copy/verify/retirement
scripts/infer.py                 # Sequence listing/selection, request preparation, storage
scripts/vlm_harness.py           # Unchanged model-independent task and JSON validation
scripts/vlm_adapter.py           # Unchanged Qwen3-VL preprocessing/generation
scripts/convert_sft.py           # Approval-gated exact-message JSONL conversion
scripts/app.py                   # Read-only Gradio catalogue, image/result joins and UI
scripts/ui_viewer.html           # Sandboxed browser comparison, timeline and animation
tests/test_collect_data.py       # Source parsing, budgets, reuse and discovery fixtures
tests/test_unified_collection.py # Routing, incremental storage, migration and portability
tests/test_inference.py          # Configuration, model boundary and output behavior
tests/test_sft.py                # Exact prompts, historical resolution, approval/split gates
tests/test_ui.py                 # Read-only rendering, refresh, result matching and portability
environment-collection.yml       # CPU-only Python/Pillow
environment-inference.yml        # Versioned Transformers/PyTorch
environment-ui.yml               # Python/Pillow/Gradio only; no model stack
README.md / PROGRESS.md / docs/  # Usage, history, source evidence and fixed pilot plan
PROJECT.md                      # Ignored local continuity
data/                           # Ignored, configurable portable root
  collected/
    manifest.json               # Growing schema 2 registry, storage_version 1
    images/                     # Flat SHA-256 filenames; original bytes
  inference/                    # Original and new immutable result files
  training/                     # Created only for approved conversion, absent now
```

## Collection and Registry Responsibilities

| Method/file | Actual responsibility |
| --- | --- |
| collect_data.collection_args / validate_config | Simple --count/--query/--preview plus optional advanced overrides; fixed pilot remains explicit. |
| discovery_routes | Literal query tokens select configured physical subjects or provider coverage; report searched/skipped sources and reasons. |
| discover_elastic | Gather bounded candidates, exclude stored IDs, prefer underrepresented sources then countries, select complete temporal groups under physical-location/count limits. |
| discover_phenocam_elastic / sample_dates | Verified HTTPS catalogue pagination, camera discovery, nearest-date grid, distinct within-year samples; binary search for long ranges. |
| discover_commons_elastic / commons_candidate | Category/search continuation; own-work CC photograph, revision/date/subject checks. |
| discover_loc_elastic / discover_loc | Harris & Ewing catalogue/item API; exact source years, not normalized indexing days. |
| discover_nps_elastic | Published comparison blocks with per-image dates/agency credits; separate viewpoints, shared glacier cap. |
| archive_sample / physical_location | Disjoint capture intervals/minimum gaps; configured identity or named NPS glacier. No general geocoder. |
| source_context | Separate source narrative, URL/revision, retrieval time, text-rights evidence and uncertainty; no answer labels. |
| HttpClient | Approved HTTPS hosts, same-provider redirects, conservative pacing, bounded retries/bytes and provider stop on 429; separate discovery/download accounting. |
| elastic | Freeze/resume an embedded collection request in the unified registry; --new-batch explicitly starts another matching selection. |
| collect / store_image / manifest_for | One incremental download/reuse path, flat byte-addressed files, integrity checks, atomic manifest updates and preserved prior sequences. |
| load_observations / resolve_image / result_registry | Load RGB observations; resolve canonical/legacy IDs and validate unchanged historical metadata plus authorized path relocation. Shared by inference and conversion. |
| migrate_collection.migrate / verify_registry / retire_originals | Inventory before changes, preserve original bytes/metadata, refuse conflicts, verify copies and historical references before retiring inventoried originals. |

## Unified Storage and Request Semantics

Unified storage removes campaign-directory choices from normal use and gives future
UI/training consumers one registry. Source, geography, dates, context, rights,
provenance and sequence membership belong in metadata, not directory names.

The existing manifest schema remains 2; `storage_version: 1` identifies the unified
layout. `images` holds validated collected observations; `retained_images` preserves
validation-only records without changing uncertain dates, rights or review status.
`locations`, `sequences` and `image_limits` retain their contracts. A content-addressed
`images/<sha256>.<extension>` filename stores exact bytes. Equal bytes can share one
file without merging distinct observation IDs. Conflicting bytes/metadata fail;
valid existing records are not silently dropped. Existing samples can still be read
for fixed-target reuse, but new references point into the flat image directory.

`collection_requests` stores each selection hash, effective discovery configuration,
frozen records/targets/report and creation time. Same query/count/settings resumes
the last matching request; completed targets are skipped. A new query/count or
explicit --new-batch creates another entry in the same manifest. Runtime request/
byte limits can change for resumption. Discovery failure/shortfalls stay explicit;
a completed partial-yield request is not silently expanded later. Count limits new
records per request, not existing dataset size. Fixed-pilot targets remain unchanged
and their original membership is archived during migration.

New plans require at least two observations per temporal group, with a default
maximum 12 photographs per known physical location across requests. Existing
above-cap locations are retained and receive no additions. Frozen requests recheck
current physical capacity before retrieval, including after other commands add images.
Candidate balancing
uses current source/country counts with deterministic ties; it is best-effort, not
a guarantee of equal global coverage. Configured scenes supply geographical labels;
unknown camera geography stays unknown. Multiple views of a named glacier share a
cap; unrecognized cross-source place equivalence still needs review, especially for
training/evaluation splits. Migration retains that distinction rather than inferring
new eligibility. Newly arriving observations do not rewrite prior sequence membership;
an expanded sequence gets a deterministic membership suffix when needed.

Discovery has its own request/byte ceiling (at most half the total invocation budget),
with per-provider shares when several sources are selected. Image requests consume
the remaining total budget; counters distinguish metadata attempts and image attempts,
including retries. urllib retains its bounded same-provider HTTPS redirects. Preview
writes no files and requests no image bytes; image storage estimates remain unknown
where rendition metadata is insufficient, so ceilings are reported. Image count,
location count, unique stored-photo bytes, per-file decoding limits, transfer budgets,
timeouts and 429 stops remain enforced. Download failures can leave a partial group;
no complete sequence is claimed until distinct, ordered observations exist. Single
foreground writer only; no scheduler, database or concurrency framework.

## Migration and Historical References

Migration inventories every old manifest/image/plan and existing inference reference.
It validates source images, maps identical source identities and bytes to canonical
IDs, keeps conflicting records as blockers, and copies bytes without re-encoding.
Existing active records change only path. Existing sequence IDs/memberships remain;
compatible v1 validation sequences use canonical aliases. Validation-only records
remain separate; unverified Digitraffic update times do not become capture dates.

`legacy_documents` stores original UTF-8 documents (or base64 for non-text artifacts)
with their original checksums. It includes old manifests, plans, contact-sheet HTML
and folder metadata; the contact-sheet PNG is a flat `legacy_assets` image. Original
v1 review fields, assessments, pairs and excluded sequences remain in their archived
documents, outside model inputs. `image_aliases` maps verified v1 IDs to collected IDs.
`migration` retains original file inventory, original collection memberships, result
checksums and retirement status. `legacy_references` records verified old result
manifest/path/hash associations. No historical model response/provenance is rewritten.

`verify_registry` checks flat paths, bytes, aliases, sequence membership and archived
documents. Migration verifies historical references before publishing atomically;
retirement verifies again and deletes only unchanged inventoried originals with exact
replacements/archives. An interrupted copy can resume; unexpected destination files
or conflicts stop it. Unknown/new user files are not removed. The real migration
preserved 33 photographs (26 active, 7 validation-only), 13 sequences and 17 aliases.

Consumers should resolve images through `resolve_image(root, canonical_id)` rather
than old literal paths. `result_registry(result, root)` finds the current registry,
requires saved observation metadata to match except rights-review fields, and permits
path changes only when backed by an archived manifest or verified legacy reference.
Image identity, dimensions, byte count and checksum are checked. The SFT converter
uses this shared resolver and preserves original manifest provenance alongside the
current manifest hash. Whole-root relocation is tested; old directories are not needed.

## Collection-to-Inference Workflow

Solid arrows show implemented data flow. Dashed arrows and boxes mark planned work.

```mermaid
flowchart LR
    C[Diversified collection] --> R[Unified images + metadata registry]
    R --> I[Configurable offline VLM inference + task harness]
    I --> J[Validated timed JSON + trusted provenance]
    R --> U[Read-only Gradio visualization]
    J --> U
    J --> S[SFT converter: approval, rights and exact prompts]
    R --> S
    R -. Planned .-> T[Reviewed teacher supervision]
    T -. Planned .-> S
    S -. Planned .-> M[Student LoRA SFT]
    I -. Planned .-> E[Dedicated evaluation framework]
    M -. Planned .-> E
    U -. Planned .-> D[Online deployment + GitHub Actions]
    I -. Planned .-> V[vLLM serving and optimization]
    classDef planned stroke-dasharray:5 5
    class T,M,E,D,V planned
```

Source context and reference assessments stay application-owned. Model-generated
visual claims are distinct from manifest dates, locations, paths, licenses and reviews.
The finalized ON/OFF harness, output contract and adapter remain unchanged.
`infer --list-sequences` and repeated `--sequence` selections use the existing runner.
UI playback consumes saved JSON and photographs, with no inference dependency.

## Read-only Interactive Visualization

| File / method | Responsibility |
| --- | --- |
| app.read_catalog | Read a manifest snapshot; build searchable labels for all nonempty sequences; validate saved raw/parsed/canonical output and historical references; retain the previous catalogue when refresh cannot read the manifest. |
| app.chronological / date_label | Stable ordering by capture intervals, unknown dates last; display recorded precision without fabricating dates. |
| app.make_payload | Load via load_observations, falling back to per-image resolve_image when a neighbour is unavailable; join analysis by canonical endpoints and metadata mode. |
| app.image_uri | Resize a display copy within 1440×1000 without stretching, encode JPEG in memory. Original files remain read-only. |
| app.viewer_html | Encode data safely into the local HTML template inside a sandboxed iframe. |
| app.build_app / main | Searchable Gradio selection, saved Context ON/OFF, refresh, portable root/timing/port flags; local-only server and temporary cache lifetime. |
| ui_viewer.html | Lightweight range-based before/after reveal; date selectors, ordinal timeline, attribution, analysis and requestAnimationFrame playback. |

Gradio 6.34.0 HTML/js_on_load and ImageSlider availability were checked against official
[component documentation](https://www.gradio.app/docs/gradio/html) and the installed
package. A small HTML range comparator is used instead of a second Gradio image
component so comparison, transitions, date labels and captions share one browser
state. A separate template keeps CSS/JavaScript out of Python. No frontend build
system, third-party component or model-specific adapter was introduced.

Refresh rereads the growing registry and saved results; selection is retained when
available, but playback is reset. Per-session catalogue state avoids shared selection
state. Atomic manifest replacement by the collector is supported; malformed/missing
snapshots retain the previous catalogue with a notice. Individual unavailable images
show placeholders while available neighbours remain visible. No UI path writes to
collected images, manifest, inference or training. Gradio caches use a temporary
external directory, original data paths are blocked from generic file serving, and
images travel as bounded in-memory display copies. Text is rendered with textContent;
source/license links allow HTTP(S) only. The iframe has no same-origin authority;
source links can open separately. A source-checked resize message fits mobile layout.

read_catalog accepts generated output schema1 and valid mode-tagged saved records.
It reparses raw output with the existing strict validator, compares saved parsed and
canonical outputs and calls result_registry for original metadata/image integrity
and recorded historical relocations. No current-harness-hash equality is required
for visualization of an otherwise compatible schema; training retains its stricter
prompt-parity gate. Invalid/unresolved records cannot contribute displayed claims.
Latest created_at/file-name ordering selects one valid result per endpoints/mode.
No transition caption is synthesized for missing results. Sequence IDs alone are
never enough to join analysis: an older pair can appear in an expanded sequence.

Trusted source capture dates/precision, location and attribution remain separate
from saved AI captions/reasoning. Persistent elements require evidence covering both
selected endpoints; changes match exact endpoints, uncertainties overlap the pair.
Collection review/alignment is displayed separately; a rejected collection comparison
cannot enable blending. Good model suitability permits a reveal/crossfade but remains
explicitly unverified. Limited/unsuitable/unknown pairs remain separate photographs.
No numerical confidence, registration or human approval is inferred.

Playback predecodes the selected sequence, holds each observation for 3.5 seconds
and interpolates opacity across one second for good pairs. requestAnimationFrame
updates the actual blend; the caption switches to the matching pair at transition
start and remains with its endpoint. Pause freezes animation progress; resume
continues. Scrubbing and mode changes pause; background tabs pause; the last frame
stops rather than crossfading backward into the first. Reduced-motion settings use
separate photographs. All blending is a labeled display effect, not observed motion.
Timeline stops represent observations rather than equal elapsed intervals. Dates
and analysis are never interpolated. Playback makes no Python or VLM request.

The user accepted the existing UI as P0 after inspecting Harvard Forest and Victoria
Memorial. Saved-analysis coverage remains incomplete; additional offline inference
is needed, without changing ordinary playback into live inference.

Future proximity metadata must distinguish site-level coordinates from photograph
locations and retain provenance/uncertainty. The existing PhenoCam site-spacing
filter is a discovery control, not a cross-source proximity or visual-overlap system.
Geographical proximity alone cannot establish overlap. Imperfect comparisons remain
useful for uncertainty-aware reasoning and potential training after rights/response
review; no automatic supervision approval follows from retaining them.

The dedicated future evaluation framework remains a fundamental milestone: configurable
benchmark runner, per-example records, aggregate summaries, teacher/student and
pre/post-training comparisons, metadata ablations and public-benchmark feasibility.
UI/browser smoke checks do not constitute that framework. Prioritize teacher selection,
reviewed supervision generation, multimodal LoRA SFT architecture and local training
verification before GPU execution. None is implemented here. GitHub Actions, online
deployment and vLLM remain planned.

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

The product has offline inference and visualization pipelines; supervision and
training extensions remain planned:

1. Intelligence pipeline:
   - Time-aligned images and contextual queries.
   - VLM-based temporal change understanding.
   - Offline generation and validation of image-linked temporal JSON.
   - Reviewed teacher-generated supervision for smaller-model SFT.
   - Optional human corrections as an additional signal.
   - Continuous multimodal post-training.

2. Visualization pipeline:
   - Chronological ordering of real observations.
   - Aspect-preserving display; geometric registration remains unimplemented.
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

Implemented `schema_version:1`, intended for zero-shot, teacher and post-trained
student models; Qwen/Qwen3-VL-4B-Instruct has run on real collected pairs.
Exact teacher/student checkpoints await practical testing. The caller supplies
2+ validated image aliases/pixels in application-asserted chronological order.
Metadata ON additionally supplies allowlisted date/location context; neither mode
supplies prior viewpoint, suitability or human-review judgments. An application-owned
envelope contains sequence ID, capture labels/precision, location, relative paths,
source URLs and attribution; the VLM cannot write those fields.

Model output is strict JSON with these fields (arrays may be empty). The example
below illustrates the format, **not an executed inference result**:

```json
{
  "schema_version": 1,
  "image_ids": ["I01", "I02"],
  "persistent_elements": [
    {
      "description": "The ridge and foreground instrument remain visible.",
      "evidence": [
        {"image_id": "I01", "description": "Ridge behind the canopy; instrument at lower right."},
        {"image_id": "I02", "description": "Corresponding ridge and instrument in the later frame."}
      ]
    }
  ],
  "changes": [
    {
      "description": "Dense green foliage gives way to visible bare branches.",
      "from_image_id": "I01",
      "to_image_id": "I02",
      "evidence": [
        {"image_id": "I01", "description": "Green crowns cover much of the slope."},
        {"image_id": "I02", "description": "Branch patterns are exposed across the slope."}
      ]
    }
  ],
  "uncertainties": [
    {
      "image_ids": ["I01", "I02"],
      "description": "Seasonal foliage and illumination differ; this does not establish tree loss."
    }
  ],
  "pair_suitability": [
    {
      "from_image_id": "I01",
      "to_image_id": "I02",
      "status": "good",
      "reason": "Shared ridge and foreground instrument support comparison."
    }
  ],
  "transition_captions": [
    {
      "from_image_id": "I01",
      "to_image_id": "I02",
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
chosen/rejected responses. The small approved-record converter resolves image references and copies exact
saved messages plus the accepted response into multimodal training examples without
copying images. Collected images alone are not supervised examples. Training requires
rights review and independent evaluation separation by physical location across
sources. Inference and record conversion are implemented; no real training dataset
or training pipeline has been created.


## Implemented Offline Inference Flow

```mermaid
flowchart TD
    A[Collected images + original metadata] --> B[collect_data.py: load_observations]
    B --> C[infer.py: read_config / prepare_request]
    C --> D{prepare_request: metadata mode}
    D -->|ON: allowed date/location context| E[vlm_harness.py: format_context / build_messages]
    D -->|OFF: pixels, aliases, asserted order only| E
    E --> F[vlm_adapter.py: prepare_inputs]
    F --> G[vlm_adapter.py: generate — VLM generation]
    G -->|Model-generated raw JSON text| H[vlm_harness.py: parse_response / validate]
    H --> I[infer.py: run — trusted metadata attachment]
    B -->|Application-owned original metadata; bypasses VLM| I
    I --> J[infer.py: save_result — saved timed JSON]
    J --> K[app.py + ui_viewer.html: interactive visualization]
    J --> L[convert_sft.py: approval and integrity gates / exact-message JSONL]
    L -. Planned .-> M[Future training]
```

This shows data flow: configuration is read before loading observations, and the
application initializes the result envelope before generation, then adds the raw
response and validation. Both routes include the harness task/JSON contract and
ordered pixels with opaque aliases. Model-generated descriptions stay separate
from application-owned dates, location, source records and runtime provenance.
Visualization and the converter are implemented; training remains planned. Conversion has
separate approval, rights, integrity and location-split gates.

1. `infer.read_config()` applies explicit CLI overrides to the central JSON config.
   Root precedence is CLI, VLM_DATA_DIR, config. Manifest/output paths are relative
   to that root (absolute manifest paths are accepted); output must remain below
   the root. Model/cache paths are independent of the task harness.
2. `load_observations()` verifies and returns RGB images plus trusted metadata.
   `infer.prepare_request()` selects a contiguous chronological window, default
   two adjacent images, and retains a deterministic alias-to-canonical-ID mapping.
   All requested windows are checked before model download/load. Sequence loading
   preserves manifest order; it permits absent capture dates/location records.
   `validate_record(require_capture=False)` is used only for explicit sequences;
   collection retains required dates and location-based loading retains sorting.
3. `infer.prepare_request()` routes `metadata=on|off`. ON projects only
   capture.value/precision/uncertainty and location.name; OFF routes no contextual
   fields. `vlm_harness.format_context()` normalizes missing values, validates
   precision and computes adjacent signed calendar-day differences. The harness
   `build_messages()` combines this context with fixed task/contract text, explicit
   application-asserted order, opaque aliases and fresh RGB pixel copies. EXIF,
   Pillow info and filename attributes are removed. No sequence judgments,
   captions, coordinates, IDs, URLs, attribution, rights or paths enter this boundary.
4. `Qwen3VLAdapter` resolves the configured Hugging Face model ID/revision, verifies
   dense `qwen3_vl` compatibility and loads processor/weights at the same commit.
   `prepare_inputs()` applies its model-owned chat template, passes actual Pillow
   images to the processor, verifies vision tensors/count, and moves inputs to the
   selected device. The adapter owns no task instructions, metadata routing or output parsing.
5. `generate()` runs a single `torch.inference_mode()` generation, trims input
   tokens and returns raw response, vision grid/tensor shape, token counts and
   synchronized duration. Model loading/download time is recorded separately.
6. `vlm_harness.parse_response()` requires one strict JSON object; no Markdown
   stripping, extraction, automatic retries or missing-field fabrication. It
   rejects duplicate JSON keys, non-JSON constants, unknown keys/IDs, wrong types,
   reversed/self transitions, missing evidence and incomplete adjacent coverage.
   It retains parsed-but-invalid content, resolving reference fields only after
   validation succeeds. Free text is never rewritten during alias resolution.
7. `infer.run()` attaches trusted sequence, location and observation metadata,
   effective config, model commit, independent harness hash/version, adapter
   identity, dependency/backend details and exact model-visible message audit.
   `save_result()` uses a UTC timestamp plus random suffix and atomic JSON write.
   Different models/configurations and failed attempts do not overwrite each other.

The current result envelope has `result_schema_version:2`,
`generated_output_schema_version:1`, `metadata_mode` (`on|off`), `status` (`valid`, `invalid`,
`runtime_error`), `validation`, `raw_response`, `parsed_output` (aliases) and
`output` (canonical references, null unless valid). `image_ids` is the selected
window; `sequence.image_ids` retains the full manifest sequence. `observations`
contains unchanged selected manifest records, including `capture` precision,
source/rights and relative `path`; current paths resolve relative to `manifest.path`
under the data root. Historical paths use `result_registry` and the canonical-ID registry
when migration has retired their original directories. `location` and capture labels come from trusted metadata.
The full selected observation records, full sequence and original location record
(or null if absent) are preserved in both modes. `run()` constructs this envelope
before generation and fills the response/validation afterward. `created_at` and
inference durations are application runtime measurements, not capture timestamps.
Future visualization/training preparation must check validation and human-review
status before use; generated text cannot supply authoritative dates or places.
Runtime generation exceptions save a failed envelope and stop the batch; model
load/config/data errors fail before generation and report on stderr.

## Configuration, Adapter and Harness Boundaries

Configuration includes model ID/revision, adapter, backend/dtype, cache and offline
mode, attention, image pixel limits, generation/sampling/KV cache/seed, data root,
manifest, sequences/window, output, metadata mode and harness version. CLI exposes those settings.
Automatic CUDA/MPS/CPU and dtype choices are resolved into stored effective config;
explicit unavailable devices fail. Qwen3-VL uses its slow Pillow image processor
(`use_fast=False`) to keep preprocessing explicit across backends. SDPA is default;
eager attention is configurable. One complete model on one device; no offload,
quantization, model-parallelism or unused family integrations.

A different compatible dense Qwen3-VL checkpoint changes config, including a
checkpoint-specific revision. Another family needs an adapter plus dispatch in the
runner, not changes to task instructions, canonical messages or validation.
The adapter has its own version. The harness has a semantic identifier and source
content hash independent of checkpoint/runtime configuration. Any task change
receives a new harness version; it does not require an output schema change.

## Context Policy and Versioning (Episode 009)

`metadata: "on"` is the central default; CLI `--metadata on|off` overrides it.
The same single pipeline, output contract and adapter serve both modes. ON is a
product-context choice for inference and future teacher supervision, pending an
organized evaluation; no superiority claim follows from the functional checks.

| Field | ON | OFF |
| --- | --- | --- |
| Ordered RGB pixels, opaque aliases, application-asserted order, task/contract | Included | Included |
| capture.value, capture.precision, capture.uncertainty | Included via formatter | Excluded |
| location.name | Included via formatter | Excluded |
| Adjacent elapsed calendar days | Calculated for two day-precision dates | Excluded |
| Alignment, alignment_basis, review_status, sequence notes, prior assessments/reference answers | Excluded | Excluded |
| Image viewpoint/pair_suitability, source captions/title, coordinates | Excluded | Excluded |
| Canonical/source IDs, filenames, paths, attribution, license/storage fields | Excluded | Excluded |

`format_context(captures, location_name)` owns all formatting/calculation in the
hashed harness file. Context uses location_name, captures[{image_id, capture_date,
precision, uncertainty}] and elapsed_days[{from_image_id, to_image_id, days}].
Missing values become `unknown`, while any available recorded precision is retained.
Year/month strings are validated and displayed as recorded, with no invented exact
dates. Differences use Python date subtraction only when both dates have day
precision; otherwise days=`unavailable`. Same-date inputs yield 0; reversed dates
yield signed negative gaps without silently reordering images. These are nominal
calendar-date differences, not measured exposure intervals; source uncertainty is
not removed. Malformed dates at declared day/month/year precision and unsupported
precision values fail rather than get repaired. Unknown precision is preserved
and never enables elapsed-day calculation.

The prompt requires visual grounding, context used as supporting information,
separation of observations from explanations, independent suitability, uncertainty
and temporal-conflict reporting in existing uncertainties/pair_suitability fields.
ON captions may use relevant context without repeating every field. OFF forbids
invented dates/durations/location metadata. Pixel-supported landmark recognition
and visible text reading remain permitted. Neither mode removes pixel overlays.
Human review remains application-owned and authoritative for downstream acceptance;
it is not supplied as a model judgment. There is no semantic-truth validator.

Previous temporal-v1/v1.1/v1.2 excluded dates/location but supplied alignment and
review enums. That controlled baseline aimed to reduce textual shortcuts; it is not a
permanent product constraint. `temporal-v2` changes the input policy and task while
keeping generated schema 1 and adapter qwen3_vl version 1. Envelope schema 2 adds
explicit metadata_mode and generated_output_schema_version; effective_config also
records metadata. Harness SHA-256 covers its instructions, mode-specific prompts,
formatter, message construction and validation. Both modes share the same harness
hash; their separately recorded mode and exact canonical message text identify the
actual request. The image audit substitutes sizes for pixels; model-specific chat
template rendering stays in the unchanged adapter. Old result files remain untouched.

Hugging Face Transformers/PyTorch remains the core inference/training stack. vLLM
serving/optimization is a later-stage activity. Future verified model families need
an adapter, not a rewritten task. Chitrarth-1 is an unverified optional Indian-context
teacher candidate; PROGRESS records documentation-only feasibility and blockers.
Teacher selection is not final. Context-aware multimodal SFT is the primary
candidate, with visual-only, visual-only→context-aware two-stage, and mixed-input
SFT alternatives. Use the strongest verified teacher with relevant available
context, subject to rights and supervision quality. Separate evaluation will later
cover teacher selection, student pre/post comparisons and metadata ablations.
No training, supervision generation or evaluation framework is implemented here.

Only macOS arm64 MPS float16 SDPA and Qwen3-VL-4B-Instruct are model-tested here.
CPU/CUDA selection paths are implemented but actual inference is unverified;
longer windows are structurally tested only. README contains fresh installation,
backend wheel choices, commands and memory limits; PROGRESS records actual attempts
and known factual/uncertainty failures. No elastic collection, UI or training was
added in Episodes 008–009.


## Approved Record Conversion

`convert_sft.convert(result_path, review_path, split_path, data_root)` returns one
portable schema-1 multimodal SFT record. `write_example` publishes one JSONL line
at a new path atomically; it refuses overwrite. `main` exposes these paths through
CLI and restricts output/source-result paths to the configured data root. It uses
stdlib + Pillow, with no processor, model, tokenizer or training framework loaded.

The separate response review has this shape (illustrative, not an approval):

```json
{
  "schema_version": 1,
  "source_result_sha256": "SHA256_OF_EXACT_RESULT_FILE",
  "status": "approved",
  "reviewer": "REVIEWER_ID",
  "reviewed_at": "ISO_TIMESTAMP",
  "accepted_response": "EXACT_ALIAS_BASED_JSON_TEXT"
}
```

`reviewed` requires explicit approved status and nonempty reviewer/time.
Every current manifest image must separately have `training_status: approved` and
`training_review: {status: approved, reviewer, reviewed_at, evidence}`. Evidence is
an attributable rights-review reference or rationale, not inferred from public
access. This episode does not modify actual records or implement an approval UI.
The converter cannot authenticate reviewer identities or establish legal rights.

A required shared split plan uses source/location keys:

```json
{
  "schema_version": 1,
  "locations": {
    "phenocam:harvard": {"physical_location_id": "harvard-forest", "split": "train"},
    "another-source:same-place": {"physical_location_id": "harvard-forest", "split": "train"},
    "phenocam:independent-site": {"physical_location_id": "another-place", "split": "test"}
  }
}
```

`training_location` checks the entire supplied registry for physical groups that
cross train/validation/test; all selected references must resolve to one train
physical location. It rejects held-out locations and missing mappings. Reviewers
must identify equivalent locations across sources and reuse a consistent registry;
there is no automatic geospatial identity resolver or formal evaluation framework.

Conversion flow:

1. Verify response review binding to the exact source-result SHA-256. Accept only
   valid envelope 2/output 1 and the current harness identity. Reparse original raw
   output; compare saved parsed and canonical representations. Independently validate
   the exact reviewed assistant response against the alias-based schema.
2. Resolve historical/current references through collect_data.result_registry.
   Check unique IDs, alias order, sequence membership/contiguous window, and unchanged
   observation metadata except explicit training_status/training_review fields and
   verified migration paths. Resolve current paths relative to the unified manifest.
   `collect_data.validate_local` verifies decoding, dimensions, byte count and SHA-256.
   Manifest bytes may differ after rights review; preserve original and current hashes.
3. Enforce per-image training rights and the physical-location split plan. Rebuild a
   request through `infer.prepare_request` only to check exact equality with saved
   model_visible_messages under the identified harness; never emit rebuilt prompt text.
4. Deep-copy the saved system/user blocks unchanged. Replace each ordered image-size
   audit block with `{type: image, path: DATA_ROOT_RELATIVE_PATH}`. Keep original
   text blocks, aliases and context exactly. Append `{role: assistant, content:
   [{type: text, text: EXACT_ACCEPTED_RESPONSE}]}`. Canonical visualization IDs are
   never substituted into the assistant training answer.
5. Return messages, metadata_mode, ordered canonical image_ids/alias_map, image
   paths/checksums/rights reviews, split/physical_location_id and provenance:
   model, harness, adapter, effective config, original observations/sequence/location,
   source result path/hash, original/current manifest hashes, full response review
   and split plan with their hashes. Existing image files are referenced, never copied.

The selected student's processor must load those paths as pixels and apply its own
chat template/tensor preparation. No teacher-specific tokens/tensors are stored.
Tests restore the image-size audit from converted references and assert complete
message equality with actual inference harness requests for ON and OFF, exact
accepted assistant text, valid alias schema and unchanged pixels after relocation.
Prompt parity does not promise identical cross-family tokenization. Historical
harness hashes fail rather than silently receive a new prompt. Historical path
migration is supported; no prompt migration or bulk dataset generator is implemented.
