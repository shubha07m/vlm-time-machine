# Architecture

## System boundaries

VLM Time Machine combines deterministic capture-time processing, offline multimodal
reasoning, a read-only visualization product and an approval-gated SFT converter.
It supports irregular observations at different temporal scales without equating
duration with transformation. Training and formal evaluation remain planned.

Core inference uses Hugging Face Transformers/PyTorch. One local Conda environment,
`vlm-time-machine`, supplies collection, inference, CPU-only UI and future training/
reporting dependencies. Sharing packages does not couple playback to model loading. Configuration
controls checkpoint, device, dtype, memory/generation limits and portable paths.
No model-specific formatting belongs in the task harness; no task or date logic
belongs in the model adapter. Ordinary playback makes no VLM calls.

## Local runtime boundary

`environment-local.yml` pins Python 3.12.12, Pillow 12.0.0, PyTorch 2.9.1,
torchvision 0.24.1, Transformers 4.57.3, Hub 0.36.0, tokenizers 0.22.1,
safetensors 0.7.0 and NumPy 2.3.5. Gradio 6.16.0/client 2.5.0 avoid the previous
UI release's incompatible Hub requirement without changing application code.
PEFT 0.18.0, Accelerate 1.12.0 and Matplotlib 3.10.8 provide upcoming training and
reporting dependencies; imports do not establish MPS backward or LoRA correctness.

The local environment was cloned from inference; all three original environments
remain intact until user acceptance. Package caches and model weights remain shared
outside environment specifications. Future CUDA execution uses a separate environment
with matching application versions and explicitly selected PyTorch CUDA wheels,
not an export of Mac-specific builds. No CUDA environment or training was created.

## Files and responsibilities

| File / major methods | Responsibility |
| --- | --- |
| `configs/collection.json`, `collection_pilot.json` | Unified discovery/budget controls and unchanged reproducible pilot. |
| `collect_data.py`: `discovery_routes`, `discover_elastic`, provider discovery methods | Query-compatible source selection, bounded automatic discovery, temporal sampling and diversity. |
| `collect_data.py`: `collect`, `store_image`, `manifest_for` | Incremental retrieval/reuse, flat byte-addressed storage, preserved memberships and atomic registry updates. |
| `collect_data.py`: `capture_interval`, `load_observations` | Interpret recorded precision; validate/load RGB observations and metadata; return SHA-256 of the exact manifest bytes parsed. |
| `collect_data.py`: `resolve_image`, `result_registry` | Canonical/historical reference resolution, unchanged metadata and image-integrity checks. |
| `migrate_collection.py`: `migrate`, `verify_registry`, `retire_originals` | Existing explicit offline migration; not invoked by inference or UI. |
| `temporal_profile.py`: `build_profile`, `capture_inputs`, `identity` | Shared deterministic full/window profiles and computation identity; no ML frameworks or file writes. |
| `temporal_profile.py`: `profile_mode`, `temporal_metadata`, `validate_temporal_result` | Effective profile routing; capture snapshots; replay/validate scope, arithmetic and source provenance. |
| `configs/inference.json`; `infer.py`: `read_config`, `paths` | Central inference controls and CLI overrides, including supported harness/profile modes. |
| `infer.py`: `prepare_request`, `execute_request`, `runtime_info`, `run`, `save_result` | Contiguous window selection, permitted metadata projection, shared single-pass execution/runtime provenance and immutable result files. |
| `infer_campaign.py`: `snapshot`, `plan`, `prepare`, `execute`, `statistics` | Frozen UI-equivalent transition inventory, explicit cross-sequence scopes, verified pixels, one shared model, at-most-once attempt journal and coverage summaries. |
| `vlm_harness.py` | Frozen temporal-v2 instructions, context formatter, messages, schema-1 validation/parser and original file hash. |
| `vlm_harness_v3.py`: `build_messages`, `validate`, `parse_response` | Model-independent temporal-v3 instructions, optional profile block and schema-2 interpretation. Reuses frozen v2 base validation/JSON decoding. |
| `vlm_harness_v3.py`: `harness_for`, `result_harness`, `identity` | Explicit two-version dispatch and contract identity; no generic plugin framework. |
| `vlm_adapter.py`: `prepare_inputs`, `Qwen3VLAdapter.generate` | Qwen-owned chat template, processor/tensors, single-pass generation and measured runtime/token statistics. Adapter remains version 1. |
| `convert_sft.py`: `reviewed`, `training_location`, `convert`, `write_example` | Response/rights/split gates, exact prompt replay and portable alias-answer JSONL without copying images. |
| `app.py`: `read_catalog`, `add_journeys`, `timeline_order` | Read active registry/results; verified identity deduplication; physical-location journeys and explicit chronology ambiguity. |
| `app.py`: `coverage_for`, `coverage_report`, `rank_locations`, `location_label` | Exact adjacent coverage per condition, read-only JSON reporting, demo ranking and selector labels. |
| `app.py`: `profile_for`, `profile_summary` | Reuse the unchanged temporal profiler for trusted display summaries. |
| `app.py`: `select_sequence`, `make_payload`, `image_uri`, `viewer_html`, `build_app` | Place-scoped selection, canonical endpoint/window joins, in-memory display images, isolated viewer and controls. |
| `ui_viewer.html` | Manual reveal, chronological scrub, fixed-timing browser animation, synchronized captions, scoped interpretations and collapsed detail. |
| `tests/test_temporal_profile.py`, `test_temporal_inference.py` | Date arithmetic, scope, evidence-first contract and actual adapter-bound input isolation. |
| Existing collection/inference/SFT/UI tests | Regression, concurrent snapshots, legacy/new conversion, rights/splits, historical paths and read-only rendering. |
| `environment-local.yml` | Standard local environment: preserved ML pins, compatible Gradio, PEFT/Accelerate and plotting dependencies. |
| `environment-collection.yml`, `environment-inference.yml`, `environment-ui.yml` | Preserved original specifications and rollback environments pending user acceptance. |

All scripts are under `scripts/`, configuration under `configs/`. README describes
usage; PROGRESS preserves decisions and measurements; ignored PROJECT is local
continuity. The original survey and its finalized decision addendum live in
`docs/temporal_intelligence_plan.md`.

## End-to-end workflow

Solid arrows show implemented flow. Dashed arrows/boxes show planned work.

```mermaid
flowchart TD
    C[Diversified collection] --> R[Unified photographs and trusted metadata]
    R --> L[Snapshot loader and selected window]
    L --> P[Deterministic full and window temporal profiles]
    L --> H[Metadata routing and model-independent task harness]
    P -->|Selected window only when enabled| H
    H --> A[Model adapter and offline VLM generation]
    A --> V[Strict JSON validation and canonical reference mapping]
    V --> J[Saved model interpretation, claims and captions]
    P --> M[Application-owned profiles and capture provenance]
    L --> M
    J --> U[Read-only interactive visualization]
    M --> U
    R --> PLY[Physical-location journeys from all active photographs]
    PLY --> U
    J --> S[Approved-record SFT converter]
    M --> S
    R --> S
    S -.-> T[Planned local toy and student LoRA SFT]
    J -.-> G[Planned reviewed teacher supervision]
    G -.-> S
    T -.-> E[Planned independent evaluation framework]
    J -.-> E
    U -.-> D[Planned production deployment and GitHub Actions]
    A -.-> O[Planned vLLM optimization]
    classDef planned stroke-dasharray:5 5
    class T,G,E,D,O planned
```

`J` and `M` are separate fields in the same result envelope, not separate databases.
Computed timing is application metadata; transformation interpretation is a fallible
model prediction. Neither model prose nor classification can overwrite source dates,
location, rights or image identity.

## Collection and unified storage

```text
data/                         # Configurable, ignored portable root
  collected/
    manifest.json             # Collection schema 2 / storage_version 1
    images/                   # Flat SHA-256 filenames, exact original bytes
  inference/                  # New unique JSON results; historical files unchanged
  training/                   # Created only when approved conversion needs it
```

Sources remain Commons categories/search for configured scenes, LOC Harris & Ewing,
NPS/USGS Glacier comparison blocks and PhenoCam catalogue/midday observations.
Queries route to compatible configured scenes/coverage; providers are not treated as
universal free-text search. Contextual narratives retain source/text-rights provenance
separately from reference assessments and model targets. They do not enter inference.

One growing registry stores observations, locations, sequences, rights, source
context and frozen collection requests. Same request resumes without rediscovery;
`--new-batch` starts another. Counts are upper limits on new observations. Sampling
prefers complete temporal groups, source/country diversity and bounded physical
capacity. Default minimum is two observations and maximum 12 per physical location.
HTTP timeouts/retries, conservative pacing, provider stop on 429, separate discovery
and download budgets, checksums/decoding and atomic writes remain unchanged.

`build_sequences()` groups PhenoCam by camera/year and other observations by
source/location. It refuses overlapping capture intervals in newly built groups.
`manifest_for()` preserves earlier memberships; expanded membership gets a stable
suffix. Calendar profiling does not change these groups or require recollection.
The collector has one writer; the UI/inference read atomic snapshots, not a database.

### Migration and historical references

The existing migration inventories files, refuses identity conflicts, copies/verifies
bytes, publishes a unified registry and retires only verified originals when explicitly
requested. `legacy_documents`, `legacy_references`, `image_aliases`, retained validation
records and migration inventory preserve historical semantics. Unknown capture times
are not promoted to precise dates or training eligibility. Do not run migration during
collection. For an older independent dataset copy, the existing commands are:

```sh
python scripts/migrate_collection.py --data-root /path/to/old-data
python scripts/migrate_collection.py --data-root /path/to/old-data --apply
python scripts/migrate_collection.py --data-root /path/to/old-data --apply --retire
```

`resolve_image(root, canonical_id)` validates identity, bytes and current paths.
`result_registry(result, root)` additionally requires historical observation metadata
to match, except approved rights-review fields and verified path relocations. Consumers
must use this registry, not old literal directories. Derived temporal profiles live
outside original image records, preserving historical equality checks.

## Actual inference flow

1. `read_config()` applies CLI/root overrides, validates supported versions and
   resolves profile policy. Older v2 configs may omit `temporal_profile`; auto keeps
   their profile OFF. Other unknown/missing required configuration keys fail.
2. `load_observations()` reads manifest bytes once, hashes those same bytes, preserves
   explicit sequence order and validates image metadata/paths/decoding/checksums.
   It returns `{location, sequences, observations, manifest_sha256}`. Location-based
   loading still sorts known capture intervals. Collector writer behavior is unchanged.
3. `prepare_request()` selects `start_index:image_count`, verifies unique IDs and
   assigns opaque I01/I02 aliases. It routes only allowed context; the model receives
   RGB copies without EXIF, filenames or Pillow metadata. V3 optionally adds an aliased
   **selected-window** profile. Full-sequence statistics never enter the prompt.
4. The selected harness builds canonical text/image blocks. `prepare_inputs()` in
   the unchanged Qwen adapter applies the checkpoint processor's chat template and
   tensor conversion. `generate()` performs one generation and records actual vision
   tensor shape, input/output token counts and synchronized duration.
5. The selected validator preserves raw/invalid output and maps structured alias
   references to canonical IDs only after success. No repair/retry/field fabrication.
6. Shared `execute_request()` attaches original selected observation/location/sequence metadata and
   exact snapshot hash. V3 also attaches full/window profiles and complete original
   full-sequence capture projection. `save_result()` atomically creates a unique
   timestamp/UUID file. Prior files are never overwritten.

The runner validates/materializes requested windows before model loading and runs
one window per selected sequence. `--sequence all` does not enumerate all adjacent
windows. There is no unbounded sequence aggregation or automatic OOM recovery.

`infer_campaign.py` separately enumerates the unchanged UI's physical-location
journeys, reuses valid v3 metadata/profile-ON transitions and skips unresolved capture
order. It prepares two-image requests through `prepare_request()` and calls the same
`execute_request()` with one cached adapter. Native sequence membership is preferred;
cross-group pairs carry an explicit derived physical scope and source-sequence IDs,
not a fabricated manifest membership. Full-scope capture inputs and exact original
manifest bytes remain reproducible. The unchanged SFT converter rejects such derived
scopes until a separately reviewed curation contract supports them.

A named campaign stores its frozen snapshot/plan and per-attempt journal beneath
`inference/campaigns/<name>/`; result JSON stays directly under `inference/` for the
existing UI reader. A process lock plus a pre-generation started record prevents
repeat attempts on resume, including invalid responses. Saved-file recovery verifies
prompt/membership/provenance; an uncertain interrupted call without a response is
not regenerated. Configuration, harness or execution-code changes block inconsistent
resume. Runtime failure stops the pass. No retries, output repair or approval occurs.

## Deterministic temporal profile

Computation identity is **calendar-v1**, profile schema **1**. The hash covers the
profile module and reused `capture_interval()` source. Inputs are ordered
`{image_id, capture}` records. A full-sequence profile describes that exact sequence;
a selected-window profile describes exactly the supplied model images. Scope is not
physical-location-wide or a claim of continuous coverage.

Fields: `schema_version`, `scope`, `image_ids`, `observation_count`, `known_date_count`,
`missing_date_count`, `partial_date_count`, `duration_days`, `adjacent_intervals`,
`median_gap_days`, `sampling_regularity`, `repeated_day_pairs`, `order_status` and
`date_issues`. Conditional `duration_bounds_days` and interval `bounds_days` appear
only when partial precision warrants bounds and the required dates are known.

- Complete day dates yield nominal span `max(date)-min(date)`. Adjacent intervals
  preserve signed/zero day differences and supplied order. These are calendar-date
  differences, not calibrated exposure durations.
- Year/month dates retain their recorded precision. For date bounds `[L,U]`, adjacent
  gap bounds are `[L_next-U_previous, U_next-L_previous]`. Overall span bounds are
  `[max(0,max(L)-min(U)), max(U)-min(L)]` for two or more observations; a known
  singleton spans zero. These are precision bounds, not numeric estimates of source
  uncertainty. Missing dates make the complete span unavailable.
- Median gap requires every adjacent gap to be known and strictly positive; otherwise
  null. Empty profiles have no duration; singleton inference remains disallowed.
- Regularity precedence: **uncertain** for missing/partial dates, repeats or reversed
  chronology; otherwise **insufficient** for fewer than three gaps; otherwise
  **regular** when `10*(max_gap-min_gap) <= median_gap`, else **irregular**.
  The 10% boundary is an engineering heuristic, not scientifically validated.
- Date qualifiers remain available; contradictory chronology is flagged, not repaired
  by sorting. No `temporal_scale`, event-frequency estimate or transformation label
  is derived. Active date handling supports day/month/year, not verified sub-day time.

## Metadata modes and task versions

Default harness: **temporal-v3**. Profile `auto` resolves ON for v3 + metadata ON,
otherwise OFF. Explicit profile ON with metadata OFF or v2 is rejected.

| Condition | Input policy |
| --- | --- |
| A: metadata ON/profile ON | Ordered pixels/aliases/asserted order; dates, precision, qualifiers, location, existing adjacent elapsed days; task/contract; one additional window-profile text block. |
| B: metadata ON/profile OFF | Identical A system/task/contract and raw contextual metadata, including existing elapsed days; only the additional profile block is absent. |
| C: metadata OFF/profile OFF | Ordered pixels/aliases/asserted order and task/contract; no contextual manifest fields or computed temporal values. |

Missing date/location text is `unknown`; exact elapsed days require day precision,
otherwise the legacy context uses `unavailable`. Numeric profile fields use null.
Both modes exclude prior alignment/review/suitability judgments, reference answers,
source captions/context, coordinates, attribution, licensing, canonical IDs and
paths. Pixel-visible timestamps and landmarks remain available. Application profiles
are saved in all modes and can support the UI without entering OFF prompts.

V2 source remains **byte-for-byte unchanged** in `vlm_harness.py`, identity
`8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975`.
V3 reuses its formatter/base contract and strict decoding without mutating v2 globals.
V3 identity covers its own module, frozen v2 bytes and profile computation identity.
Harness, computation, adapter, model revision and effective modes remain distinct.

## Generated output and result envelope

Generated schema **2** retains all schema-1 fields and adds exactly one
`temporal_interpretation` per input window. Requested inner order is
`image_ids`, `evidence`, `observed_pattern`, `transformation_type`. Object key order
is not an inference-validity requirement. This evidence-first ordering is a design
hypothesis, not a proven reasoning improvement.

Closed primary-category enum: `seasonal`, `construction_progress`,
`historical_transformation`, `event_related`, `environmental`, `other`, `indeterminate`.
The instructions prioritize specific seasonal evidence over generic environmental
change; historical transformation needs built/cultural evidence, not duration alone.
Construction and event categories need corresponding visible evidence; overlaps are
explained in the pattern. **Duration should influence reasoning, not dictate
conclusions.** Sparse samples do not establish continuous progression, recurrence,
causation or intermediate events.

Illustrative complete schema-2 answer, not an actual generation:

```json
{
  "schema_version": 2,
  "image_ids": ["I01", "I02"],
  "temporal_interpretation": {
    "image_ids": ["I01", "I02"],
    "evidence": [],
    "observed_pattern": "The views do not establish a shared transformation.",
    "transformation_type": "indeterminate"
  },
  "persistent_elements": [],
  "changes": [],
  "uncertainties": [{"image_ids": ["I01", "I02"], "description": "Insufficient visual overlap to interpret temporal change."}],
  "pair_suitability": [{"from_image_id": "I01", "to_image_id": "I02", "status": "unsuitable", "reason": "No established overlapping visual features."}],
  "transition_captions": [{"from_image_id": "I01", "to_image_id": "I02", "text": "Different views prevent a reliable change comparison."}]
}
```

Strict validation rejects unknown keys/types/aliases, duplicate JSON keys, nonfinite
values and malformed structures. Interpretation IDs must exactly equal ordered input
aliases; non-indeterminate evidence needs two distinct images. Indeterminate needs
an uncertainty record; semantic adequacy still needs review. Persistent claims need
two images; changes need both endpoints. Exactly one suitability/caption covers each
adjacent pair. Caption limit:160 characters; other text:500; observation arrays:20.
Input windows:2–21 images. No confidence score or learned classification head exists.

| Contract | Supported versions |
| --- | --- |
| Collection / storage | 2 / 1, unchanged |
| Legacy task / generated output / envelope | temporal-v2 / 1 / 2 |
| Current task / generated output / envelope | temporal-v3 / 2 / 3 |
| Profile computation / profile schema | calendar-v1 / 1 |
| Model adapter | qwen3_vl / 1, unchanged |
| Portable SFT JSONL structure | 1, with versioned output/provenance fields |

Both result envelopes preserve `sequence`, selected `image_ids`, `alias_map`,
`observations`, `location`, `manifest`, model/harness/adapter/config/runtime,
`model_visible_messages`, raw/parsed/canonical output, validation/status and durations.
V3 adds `temporal_profile_mode`, `temporal_profiles` (full and selected) and
`temporal_provenance` (schema, computation identity, full capture inputs and their hash).
`effective_config.temporal_profile` is the resolved mode. The exact loader snapshot
hash is used even if collection publishes a newer manifest during inference.

Invalid outputs have no canonical output. Initialization failures occur before a
result exists; generation failures save an error envelope. Historical files stay
unchanged. Old schema-1 outputs simply lack interpretation; consumers must not invent
one. UI compatibility does not grant training approval.

## Read-only product integration

Three different scopes remain explicit:

- **Physical-location journey:** the default UI view of every active observation
  associated with a known place, including observations outside any internal sequence.
- **Internal sequence/window:** original manifest membership, retained under advanced
  controls and used unchanged for bounded offline inference. A location journey is
  not written back as a new sequence or silently substituted into training provenance.
  Campaign cross-group windows explicitly record derived scope; they do not pass the
  current manifest-sequence SFT gate.
- **Saved analysis:** validated captions match exact directed canonical endpoints and
  metadata/profile condition. Interpretation belongs only to its original window.

`add_journeys()` groups using registry physical IDs and the existing source/location
identity fallback. Similar names or nearby coordinates never merge places. It
verifies actual bytes/decoding through `resolve_image()` before deduplicating equal
SHA-256/size/dimension identities within a place. Duplicate IDs remain in internal
provenance; conflicting capture records are visibly flagged. Unverified files remain
visible as unavailable records instead of being silently deduplicated.

`timeline_order()` orders capture intervals by their lower bound with a stable ID
presentation tie-break, marks overlapping interval groups/same-day captures, and puts
unknown dates last with an explicit uncertainty label. This is not a fabricated exact
capture order. Original sequence ordering and all manifest records remain unchanged.
The unchanged temporal profiler describes the selected display scope and nominal gaps.

`read_catalog()` reparses valid v2/v3 responses, verifies raw/parsed/canonical equality,
resolves historical references and checks v3 profile provenance. Invalid attempts are
indexed separately from missing analysis. An interpretation is shown only if its exact
ordered window is contiguous in the displayed group; other endpoint captions may still
be available through Compare. A shorter analyzed group never grants coverage to a
longer location timeline with intervening photographs.

`coverage_for()` counts valid analyzed adjacent endpoint pairs divided by all adjacent
pairs for each A/B/C condition. Missing and invalid-only transitions remain separate;
zero/one-photo places are pending, not vacuously complete. Coverage is structural,
not a factual score. The selector shows place, photo count, analyzed/total and status;
`--coverage` prints the same live calculation without Gradio or a model.

Ranking considers a separate demo visual-review record, coverage fraction, analyzed
transition count, model-reported comparability and meaningful date separation. An
unreviewed structurally complete answer is not automatically marked recommended.
Optional `data/inference/demo_report.json` records demo-only recommendations and
limitations, bound to exact ordered image membership and reviewed result-file hashes.
Changed membership/current results invalidate that recommendation. It is not a
training approval, rights review or reference answer and never enters model prompts.
The UI reads this report; only explicit offline preparation writes it.

The main UI selects one physical place and defaults to single-photograph playback.
Original groups and A/B/C saved-result choices are collapsed under Advanced. Dates,
photo counter, thumbnail strip and ordinal timeline synchronize with actual incoming
transition captions. Compare retains the optional reveal slider and date selectors.
`requestAnimationFrame` animates real opacity crossfades for suitable pairs; otherwise
playback advances to the next original photograph without blending. Compare shows
separate photographs for limited/unsuitable/unknown cases. Rejected collection pairs
and ambiguous chronology also prevent blending. Unverified labels and material
limitations remain uncollapsed; details and attribution are collapsed.

Pause freezes animation; thumbnail selection/scrubbing pauses; Play resumes; the last
photo stops playback. Holds remain3.5 seconds and fades1 second by default. Reduced
motion disables blending. No synthetic frames, adaptive timing or VLM calls exist.
`image_uri()` creates bounded aspect-preserving JPEGs in memory; the sandboxed viewer
renders untrusted text with textContent and restricts source links to HTTP(S).

Refresh retains the previous catalog on transient manifest failure and preserves
selection where possible. Place-scoped selection validation handles stale Gradio
queued choices. All dataset access is read-only; runtime caches live outside it.
Identity checks and image preloading cost CPU/memory as collections grow. Desktop
and mobile-sized Chrome are verified; other browsers/devices remain unverified.

## Approved record conversion

`convert()` accepts supported legacy/current envelope/output/harness identities and
returns one portable multimodal JSONL example. `write_example()` atomically creates
a new output path and refuses overwrite. Real data remains unapproved; automated
conversion tests use synthetic approvals only.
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

Conversion verifies raw/parsed/canonical consistency, accepted alias JSON, ordered
contiguous membership, current bytes/checksums and original metadata through the shared
registry. V3 also verifies full capture snapshots, computation identity, arithmetic and
mode. It reconstructs the identified task only to check equality with every saved text
block and image position, then **copies the saved text**. Image-size audit blocks become
portable paths; the accepted alias-based assistant text is appended unchanged.
Curated v3 targets must retain evidence-first inner field order; the converter rejects
wrong order rather than silently rewriting an approved answer. Runtime inference
validation accepts any object-key order.

Provenance preserves teacher/checkpoint, harness/adapter, config, sequence/location,
original observations/manifest, original and current hashes, source result, reviews,
split plan and v3 profiles/mode. Images are never duplicated. The student's processor
owns chat templates/tokenization/tensors; exact prompt parity is not identical
cross-family tokenization. No real training dataset or Trainer integration exists.

## Planned training, evaluation and production

Immediate next milestone: local toy multimodal LoRA SFT before CUDA execution.
Verify PEFT/MPS compatibility, actual module names, assistant-only loss masking,
gradient flow, finite loss, trainable-parameter updates and adapter save/reload.
Language-model attention and MLP projections are the initial LoRA candidate; freeze
the vision encoder/merger and verify targeting rather than assuming generic names.
These are plans, not tested training capabilities.

Context-aware SFT with profile ON remains the primary candidate, retained by a
predeclared learnability hypothesis even when zero-shot behavior is unchanged.
Visual-only, two-stage and mixed-mode alternatives remain open. Qwen4B supervision
is only an approved smoke-test candidate; assess stronger teachers empirically
before scaled supervision. Rights and supervision-quality review are independent.
Chitrarth-1 remains an optional, unverified Indian-context teacher candidate; the
earlier documentation-only feasibility findings remain in PROGRESS.

Investigate literature and existing public benchmarks before building the dedicated
configurable evaluation runner. Planned outputs include per-example raw/validated
results, aggregate reports, teacher/student and pre/post comparisons, metadata/profile
ablations and variable-length/irregular-sampling strata. Separate deterministic
metadata correctness from learned visual-temporal reasoning. Combine deterministic
metrics with human-calibrated multimodal semantic judging. Keep training, validation
and independent test partitions separate by reviewed physical location across sources.
Report class support, uncertainty and demonstrated domain coverage; tiny pilot samples
cannot establish improvement or generalization. Formal benchmark infrastructure,
teacher selection, real supervision generation and SFT remain unimplemented.

Transformers/PyTorch remains the core stack. Production deployment, GitHub Actions
and vLLM optimization remain later activities. No new providers, dependency changes,
model downloads or collector restructuring were required for temporal integration.
