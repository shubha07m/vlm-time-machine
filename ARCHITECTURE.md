# Architecture

VLM Time Machine is a local temporal visual reasoning pipeline. Collection stores real
observations; inference adds saved explanations; ordinary visualization reads both.
The application computes time from trusted metadata. The VLM interprets visible
adjacent transitions in that context. The official five-update local multimodal LoRA
T0 experiment is complete, including frozen-weight checks and fresh-process reload.

```mermaid
flowchart TD
  C[Implemented: diversified collection] --> R[Unified image and metadata registry]
  R --> L[RGB loader and integrity checks]
  L --> P[Application: calendar-v1 full and selected-window profiles]
  P --> H[temporal-v4 harness: permitted pixels and context]
  H --> A[Qwen adapter: processor, template, tensors, generation]
  A --> V[Schema 3 validation and canonical reference mapping]
  R --> E[Envelope 4: trusted metadata and provenance]
  V --> E
  E --> J[Saved timed JSON, including invalid attempts]
  R --> U[Read-only interactive UI]
  J --> U
  OLD[Historical immutable Schema 1/2 results] --> HR[Read-only historical reader]
  HR --> B[Retrospective benchmark only]
  J --> REVIEW[Local human review and scoped data-use authorization]
  REVIEW --> S[Implemented: exact-prompt SFT converter]
  S --> DATASET[Atomically published train / validation / test JSONL]
  DATASET --> T[Explicit PyTorch and PEFT multimodal LoRA]
  T --> Q[Fresh adapter reload and reusable basic evaluation]
  Q -. next .-> D[Planned: 100 / 20 / 20 approved examples and larger local 2B SFT]
```

## Actual files and responsibilities

```text
configs/
  collection.json               # Unified diversified discovery and limits
  collection_pilot.json         # Reproducible fixed pilot
  inference.json                # Only active temporal-v4 inference configuration
  sft_debug.json                # Frozen five-update T0 student configuration
scripts/
  collect_data.py                # Discovery, downloads, registry and RGB loading
  migrate_collection.py          # Explicit historical migration utility; not ordinary execution
  temporal_profile.py           # Unchanged calendar-v1 arithmetic and historical provenance checks
  vlm_harness.py                # Sole active prompt builder and Schema 3 validator
  vlm_adapter.py                # Existing Qwen3-VL processor/tensor/generation mechanics
  infer.py                      # Config, window preparation, frame checks, result storage
  infer_campaign.py             # Versioned, bounded, resumable adjacent-pair attempts
  result_reader.py              # Active Schema 3 validation and pair display projection
  research_results.py           # Isolated archived Schema 1/2 validation
  inference_benchmark.py         # Ledger-based retrospective comparison; no model calls
  convert_sft.py                # Approved exact-prompt train/validation/test exports
  review_sft.py                 # Local review UI, candidate preparation and atomic export snapshots
  app.py                       # Physical-location inventory, coverage and Gradio shell
  ui_viewer.html               # Playback, crossfade, slider and saved-analysis details
  sft_dataset.py                # Approved export replay, snapshot and assistant-only masks
  train_sft.py                  # Explicit CE/backward/AdamW, integrity and fresh reload
  evaluate.py                   # Raw predictions, deterministic metrics and unscored human fields
tests/                          # Offline collection, schema, routing, campaign, UI and SFT tests
docs/training_contract.md       # Active supervision contract; V4 governs current planning
environment-local.yml           # Standard unified local dependency pins
```

`environment-collection.yml`, `environment-inference.yml` and `environment-ui.yml` retain
original rollback specifications. Data, outputs, model caches and local PROJECT.md
remain untracked. The source tree has no parallel legacy generation harness.

## Collection and image registry

`collect_data.read_config`, discovery functions and `collect` preserve fixed-pilot and
elastic modes. Supported provider methods, geography/query selection, temporal groups,
request/storage budgets, bounded retries, HTTP429 handling, duplicate checks and atomic
incremental manifest writes are unchanged. Requested counts are upper bounds on new
observations. `sample_dates` selects temporal observations; collection does not derive
transformation labels or overwrite reviewed results.

`load_observations(manifest_path, sequence_id=...)` reads one byte snapshot, validates
records/checksums/dimensions, returns ordered RGB images and original metadata, and hashes
those exact manifest bytes. `validate_local` verifies files; `resolve_image` uses canonical
IDs and the unified registry. `capture_interval` preserves day/month/year precision.
Dates, source text, licensing, review status and coordinates remain application-owned.

### Migration and historical references

Unified storage is `data/collected/manifest.json` plus flat `images/` files. Historical
manifest/path references resolve through canonical IDs and recorded relocation evidence
in `result_registry`. That reader permits path relocation and explicit rights-review
updates, not arbitrary changes to original capture/source metadata. Do not rerun migration
for ordinary use. Original sequence IDs/membership and all historical result bytes remain.

## Temporal computation and model input

`temporal_profile.build_profile`, `capture_inputs`, `inputs_digest` and `temporal_metadata`
remain byte-identical calendar-v1. Separate full-sequence and selected-window profiles
record observation count, nominal calendar duration, signed adjacent gaps, positive-only
median, partial-date bounds and uncertainty. Regularity precedence remains uncertain →
insufficient → regular/irregular, with the documented 10% engineering heuristic.

The module's older `profile_mode`/`validate_temporal_result` functions remain only for
historical envelope-3 reading. Active configuration routing and envelope-4 provenance
checks live in `vlm_harness.profile_mode`/`validate_temporal_result`, reusing the same
calendar computations. This preserves original computation identity without retaining
an old generation pathway.

`infer.prepare_request` selects a contiguous ordered window and assigns I01, I02, … .
It projects permitted context and passes images to `vlm_harness.build_messages`.
The latter rebuilds RGB images from pixel bytes to remove filename/EXIF/PIL metadata,
and emits canonical system/user text and interleaved image blocks. `message_record`
stores exact text/block order and image dimensions, not model tensors.

- A: metadata ON/profile ON, the product default. Dates/recorded precision/qualifiers,
  location name, adjacent elapsed days and selected-window profile accompany pixels.
- B: metadata ON/profile OFF. Same instructions and raw context as A; only the profile
  block is absent.
- C: metadata OFF/profile OFF. Pixels, aliases, asserted chronology and task only.

Missing date/location is `unknown`; partial precision never becomes a fabricated exact
date. Full-sequence profiles never enter the prompt. Neither mode supplies source
captions, coordinates, prior alignment/review/change judgments, rights, paths or reference
answers. Pixels may contain timestamps/signage. Profile ON/metadata OFF is invalid.

`infer.frame_quality` records per-channel RGB extrema. Exactly uniform pixels are
confirmed blank and produce `unusable_input`, no VLM call or generated output, and
`response_origin=application_input_check`. Range 1–2 is only suspected low information;
otherwise usable. There is no absolute-brightness rejection. Decode/integrity errors
fail before request execution. No application fallback is disguised as supervision.

## Active inference and output contract

Only temporal-v4/Schema3/envelope4 is generated. `vlm_harness.identity` hashes active
prompt/context/contract code plus the unchanged profiler identity. `Qwen3VLAdapter`
continues resolving and pinning model+processor revision, applying the model's chat
template, preparing visual tensors and generating under inference mode. Device/dtype,
cache, attention, image bounds and generation settings remain in inference config.

`infer.execute_request` preserves raw text, strict parsed data, canonical output,
validation errors, timings, tokens, model/adapter/harness identities, effective settings,
full metadata, exact messages, frame checks and full/window profile provenance. Model
load or preflight failures stop visibly; generation failures save `runtime_error`.
`save_result` creates unique files. No historical result is rewritten.

Consolidated transitions replace redundant parallel output arrays, use simpler field
semantics and keep bookkeeping application-owned. In three matched checks on the same
model, MPS hardware and photographs, mean generation latency fell 40.66 → 15.28s
(62.4%); mean generated tokens fell 589.67 → 256.33 (56.5%, approximately 590 → 256;
56.6% from rounded counts). All three new outputs were structurally valid. This measures
inference efficiency on three samples, not a demonstrated reasoning-quality gain.

The VLM generates **only** this shape (illustrative, not approved supervision):

```json
{
  "transitions": [
    {
      "from_image_id": "I01",
      "to_image_id": "I02",
      "evidence": [
        {"image_id": "I01", "description": "Mostly bare deciduous branches; tower and cables visible."},
        {"image_id": "I02", "description": "Dense green foliage; tower and cables visible."}
      ],
      "suitability": "good",
      "limitation_tags": [],
      "persistent_elements": [
        {"description": "Tower and support cables.", "image_ids": ["I01", "I02"]}
      ],
      "change_present": "yes",
      "change_types": ["vegetation"],
      "temporal_interpretation": "Foliage development over 92 days is consistent with seasonal change.",
      "uncertainty": "Exact timing and progression of leaf development are unknown.",
      "caption": "Bare deciduous branches give way to dense green foliage over 92 days."
    }
  ]
}
```

One transition is required for each adjacent pair in order, for 2–21 images. Eleven
mandatory fields; no extra keys/nulls. Evidence: exactly two endpoint objects in order,
nonblank descriptions≤200 characters. Persistent elements: 0–3, descriptions≤100 and
both endpoint IDs in order. Interpretation≤200, nonblank; uncertainty≤200, conditionally
empty; caption≤160, nonblank. Requested evidence-first generation order is not enforced
as JSON key order.

Enums: suitability good/limited/unsuitable; change_present yes/no/indeterminate;
change_types 0–3 unique vegetation/weather_lighting/water_ice/built_environment/other;
limitation_tags 0–6 unique unreadable_frame/viewpoint_shift/low_overlap/exposure_difference/
date_uncertainty/other. Yes requires nonempty change_types; no/indeterminate requires
empty. Unsuitable requires indeterminate and no persistent elements. Limited/unsuitable
requires tags and nonblank uncertainty; indeterminate also requires uncertainty.

`decode_json` rejects malformed JSON, duplicate keys and non-JSON constants without
repair. `validate` checks references, bounds, ordering and cross-field consistency.
`resolve_references` changes structured reference fields only, never descriptive strings.
`parsed_output` remains alias-based; `output` uses canonical IDs. Application-owned schema
versions are outside the model answer. Visual truth, causal support and whether an
unsuitable caption genuinely explains limitations require semantic review; there is no
keyword truth detector.

## Campaigns and display

`infer_campaign.plan` uses UI identity/deduplication/chronology rules, skips unresolved
ordering, prefers existing original windows and records derived physical scopes when
needed. It reuses valid current-contract A results only. `execute` loads once, journals
before calls and never repeats terminal attempts or uncertain interrupted calls.
Campaign version2 binds config, active contract, implementation and exact manifest bytes.
Older campaigns are refused before their lock/journal is opened. The subsequent Schema 3 collection
campaign completed; this episode reads its saved artifacts only.

`result_reader.read_output` accepts only Schema 3 and checks saved structure, alias
mapping, canonical output and envelope provenance. `display_transitions` is one
pair-scoped projection. Archived Schema 1/2 parsing lives in `research_results.py`,
imported by the retrospective benchmark, never the active UI. No historical prompt
reconstruction or parallel product implementation exists.

`app.read_catalog` builds one current-result index. For each exact ordered pair and
metadata/profile condition, the latest valid `(created_at, filename)` wins. Invalid
current files are indexed separately; valid historical records never substitute for
them. `schema3_results` is an alias of that same dictionary for the existing campaign
planner interface. The active default is always metadata ON / profile ON; ablations
are explicit selections, not automatic coverage-based switches.

`coverage_report` returns disjoint current states: **190 valid, 11 invalid, 0 missing,
8 chronology-unresolved**, totaling 209 adjacent transitions. Validity is not visual
truth. `unavailable_state` checks exact endpoints, then current failures, then unknown,
overlapping/reversed or conflicting capture records. `add_journeys` retains every
physical-location observation except verified byte duplicates. `make_payload` loads
photos and exact-pair explanations; an intervening photo does not broaden an analysis.

`ui_viewer.html` maps captions to playback, suitability to conservative comparison,
and evidence/change types/interpretation/uncertainty to details. Invalid, missing and
chronology-unresolved analyses leave original photographs visible. Thumbnails, timeline,
play/pause/resume, suitable crossfades, slider and refresh run without a model. Frame
spacing is ordinal; a crossfade is a display effect, not captured motion.

### Retrospective evidence boundary

`inference_benchmark.py` nominates attempts from the two immutable campaign ledgers,
verifies recorded result hashes and actual image integrity, and requires matching
model/revision, adapter, context, processing, runtime and generation provenance.
It includes invalid outputs, reports exclusions and separates 201 nominated pairs
from 185 newly attempted in both campaigns. It calls existing validators, never a VLM.
See [benchmark methods and results](docs/inference_benchmark.md); original artifacts
stay in their historical locations. Outputs under `data/benchmarks/` are Git-ignored.

## SFT preparation and training

`review_sft.ReviewStore.import_result/import_jsonl` prepare only pending Schema 3
pairs. `build_app` displays original photographs and exact proposed text with partition,
location and status filters. `decide` implements approve/reject/skip/edit, checks the
shown revision against current state and invalidates approval after edits. Bulk approval
requires explicit per-reviewer marking of the unchanged target, then selected approval.
The multiline editor preserves whitespace; Gradio Code is used for read-only details
because its postprocessing strips target whitespace.

Approve records reviewer/time, source-result hash, exact target hash, intended use,
partition and original image/license/attribution snapshots. `convert_sft.scoped_rights`
checks that explicit authorization; existing registry approvals remain supported.
Scoped authorization never mutates collection metadata, overrides a registry rights
rejection, or grants permission automatically. The original teacher response is immutable.

`ReviewStore.publish` calls the existing converter for every approved example, writes
state/reviews/split plan and three JSONL files into one complete snapshot, then atomically
switches `data/training/review/current`. A filesystem lock serializes writers; only
current and previous snapshots are retained. Failed approval leaves the prior snapshot
intact. Startup/Refresh revalidates approved inputs; changed targets/images/provenance
become pending with a blocker and are excluded from the next exports. This is a local
trusted-filesystem workflow, not cryptographic reviewer authentication. Downstream
consumers must still verify image checksums when loading exported datasets.

`archive_historical` moves the six old T0 packet files byte-for-byte into
`t0_review/historical_schema2/`; a locator preserves the previously shared review URL.
Only Schema 3 candidates enter the active interface. The old schema has no active review
implementation. The static `t0_review/schema3/` packet remains an immutable-target
reference/import seed except for its updated archive link.

`convert_sft.convert(..., split='train')` requires attributable explicit response and
image-rights approvals, exact temporal-v4 identity, original input/provenance replay,
image integrity and independently validated accepted alias JSON. A valid corrected target
can originate from an invalid teacher response; raw teacher text/status is retained as
provenance, never used as malformed labels. Application input rejections are not teacher
supervision. Only original contiguous manifest windows are currently exportable.

`partition_location` verifies requested train/validation/test assignment against registered
physical identity and prevents cross-partition physical-group/image-hash reuse. Every
partition retains the same rights/approval gates. Portable JSONL schema1 is unchanged:
exact saved system/user text, image placements/paths, accepted assistant string, aliases,
image checksums/reviews, split and source/model/harness/profile/review provenance.
`write_example` atomically creates one record without overwriting another export.
Historical schema2 inputs cannot be paired with Schema3 targets and called prompt parity.

`sft_dataset.load_partitions` replays existing converter validation, checks physical
location/image isolation and freezes exact approved JSONL bytes. `prepare_example`
uses the existing student processor, checks exact inference-prefix token/vision parity
and supervises the complete approved Schema3 response plus terminator. System/user,
images, template header and padding are masked. Images stay referenced and checksum-
verified; approved targets are never rewritten.

`train_sft` loads the original cached student through the shared adapter, measures
initial train/validation loss and base test generation, then targets only the 196
language projections with PEFT LoRA. Explicit shifted cross-entropy, backward, finite
gradient checks, clipping and AdamW update 8,716,288 parameters. Original vision,
mergers and language weights remain frozen and byte-hashed before/after. Accumulation
normalizes by actual supervised-token counts, including incomplete epoch groups.

The default config fixes five updates and final-checkpoint selection. Adapter-only
save is followed by a fresh interpreter loading the base plus adapter, verifying saved
tensor checksums and measuring final losses/test generation. Validation is eval/no-grad;
test generation gets no reference answer. `vlm_adapter` and `infer --adapter-path`
check base revision, harness identity and image-bound compatibility and record adapter
provenance. No backend/precision fallback occurs silently.

`evaluate` preserves invalid raw predictions and reports strict syntax, Schema3,
references/evidence, suitability/change agreement, multi-label change metrics, tokens
and latency. Human semantic fields remain null. Each unique ignored run contains
config, dataset/model provenance, audits, per-update metrics, adapter, predictions,
initial/final losses, evaluation, report and plot. No full model is copied.
See [training.md](docs/training.md) and [training_contract.md](docs/training_contract.md).
Larger benchmarks, teacher scaling, CUDA, deployment, Actions and vLLM remain future work.

## Verified milestone boundary

The user personally tested and accepted the visualization UI and frozen Schema 3 contract.
Episode016 passed 144 regression tests; Episode017 adds active-selection
and benchmark coverage. Official run
`20261224T003420.732021Z-3fc0a96d` completed five MPS FP32 updates on the approved
1/1/1 split. Real assistant-only masks, finite gradients, changed LoRA factors, all
625 frozen parameter checksums, adapter save/fresh reload, validation and both test
generation paths pass. Train/validation CE fell from 1.213842/1.534819 to
0.792093/1.208952. The adapted answer passes Schema 3 but predicts vegetation instead
of the reviewed weather/lighting change. This demonstrates mechanics and improved
structural compliance on one example, with no generalization evidence.

The next milestone is 100 approved training, 20 validation and 20 test examples with
physical-location-disjoint partitions, followed by larger local SFT. Training Plan V4
governs current planning. Preparation and
that larger 2B experiment remain future work; the T0 artifacts and approved data are
preserved. Closure inspects saved evidence without rerunning training or inference.
