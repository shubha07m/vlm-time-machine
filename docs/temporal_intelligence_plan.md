# Episode 012 — Temporal intelligence plan

> Historical Episode 012 survey and implementation record. Episode 015B supersedes
> its active schema, harness, classification and supervision decisions with
> temporal-v4 / Schema 3 / envelope 4. Calendar-v1 is unchanged. See the current
> [architecture](../ARCHITECTURE.md) and [training amendment](training_contract.md).
> The record below is retained as history, not current execution instructions.

## Finalized integration — 2026-12-22

The subsequent implementation specification supersedes the original survey below.
Temporal intelligence and product integration are now implemented; training and
formal evaluation remain planned. Current interfaces are documented in
[ARCHITECTURE](../ARCHITECTURE.md), commands in [README](../README.md), and actual
measurements/failures in [PROGRESS](../PROGRESS.md#episode-012--pre-sft-temporal-intelligence-integration).

| Survey question or proposal | Final decision and implemented behavior |
| --- | --- |
| Temporal scale categories | No `temporal_scale` in the prompt. Deterministic duration/sampling and learned transformation are separate. |
| Full versus window scope | Compute both; only the exact selected-window profile enters the model. Preserve the full original capture-input snapshot in the result. |
| Dates and regularity | Exact nominal calendar span needs complete day dates. Partial dates produce precision bounds; missing dates make complete span unavailable. Preserve zero/negative gaps. Median requires all positive known gaps. Regularity precedence: uncertain, insufficient (<3 gaps), regular (range/median ≤10%), otherwise irregular. The threshold is an engineering heuristic. |
| Profile ablation | A=metadata ON/profile ON, B=ON/OFF, C=OFF/OFF. A/B retain identical raw context **and existing adjacent elapsed days**, task and output contract. Only the extra profile block differs. Reject OFF/ON. Default auto resolves to A for v3 with metadata ON. |
| Interpretation | One schema-2 object per window: ordered aliases, image-linked evidence, observed pattern, then primary closed-enum category. No new confidence/uncertainty field. Evidence-first ordering is a hypothesis, not a proven improvement. |
| Categories | seasonal, construction_progress, historical_transformation, event_related, environmental, other, indeterminate. Duration cannot determine the category; sparse observations cannot prove recurrence or continuous progression. |
| Versioning | Frozen temporal-v2 remains in its original file, byte-for-byte. A small temporal-v3 module reuses it; envelope 3/output 2/profile schema 1/calendar-v1. Adapter qwen3_vl/1 is unchanged. |
| Provenance | Hash the exact loader bytes, not a later manifest read. Save both profiles, effective mode, computation identity and source capture snapshot. Historical files stay unchanged. |
| SFT parity | Support exact v2/v3 prompt reconstruction and accepted alias answers with existing approval/rights/split gates. Curated v3 targets require evidence-first order; runtime JSON validity does not depend on object-key order. Portable JSONL structure remains schema 1. |
| Product integration | Known physical place first, sequence second; prominent photos/captions, collapsed detail and A/B/C selection. Predictions are labeled unverified and scoped to the exact contiguous inference window. Timing remains fixed; no generative interpolation. |
| Collection | No discovery/writer changes or restructuring. Only the observation loader gains its snapshot hash. Existing data and ongoing campaigns remain compatible. |

Acceptance: **88 automated tests pass**, including legacy compatibility, concurrent
snapshot replacement, actual processor-bound A/B/C isolation, variable-length
contracts and approved synthetic SFT conversion. Six actual cached Qwen3-VL-4B MPS
attempts were saved once each: both Park Street outputs valid; both Harvard outputs
invalid evidence structures; both Grinnell outputs invalid JSON. All raw categories
were seasonal. No comparative accuracy or generalization claim follows. Profile ON
remains the predeclared candidate for learnability through SFT, not a measured winner.

Browser verification covers slider, crossfade intermediates, pause/resume, caption
synchronization, location/sequence selection, new/legacy modes, missing analysis,
unsuitable fallback, refresh and mobile layout. Screenshot review found a stale
Gradio dependent-dropdown error; catalog-based selection validation fixed it, and
the final browser run recorded zero JavaScript errors or Gradio error toasts.

Next, **local toy multimodal LoRA SFT**: verify PEFT/MPS, assistant-only masking,
gradient flow, parameter updates and adapter save/reload before CUDA. Start by
investigating language-model attention/MLP projections with frozen vision components.
Teacher assessment and independent evaluation require literature/public-benchmark
review, separate physical-location partitions and human-calibrated semantic judging.
These are future milestones; no training or benchmark infrastructure was added.

## Original survey — historical reference

Survey of `dev` at **2704e58**, 2026-12-22. **At survey time, these proposals were not implemented.**
Reviewed README, ARCHITECTURE, PROGRESS, local PROJECT, the inference/collection/UI/
conversion code, configurations and relevant tests. The concurrent 1,000-image
campaign remains untouched. Only metadata/result JSON was read; no images were
loaded, collection or inference run, dependencies installed or training performed.

## 1. Purpose and scope

Treat the product as a general-purpose, context-aware temporal visual reasoning
system. Historical photographs are one application, not its organizing assumption.

| Example | Required distinction |
| --- | --- |
| Four garden photographs across seasons | Foliage differences can suggest seasonality; one sparse series cannot establish periodic recurrence. |
| Twenty bridge photographs over a month | Describe visible construction stages; missing intervals do not establish continuous or monotonic progress. |
| A few observations decades or centuries apart | Preserve partial dates and large gaps; duration alone does not identify a physical transformation. |
| Dense festival observations | Separate decorations/activity from viewpoint changes; day-level dates cannot establish within-day timing. |

Introduce two separate products: an **application-computed temporal profile** of
the observations and a **model-predicted interpretation** supported by image
evidence. Neither sampling frequency nor elapsed duration is a transformation label.

## 2. Verified current behavior

Source links: [collector/registry](../scripts/collect_data.py),
[runner](../scripts/infer.py), [harness](../scripts/vlm_harness.py),
[adapter](../scripts/vlm_adapter.py), [converter](../scripts/convert_sft.py),
[UI backend](../scripts/app.py), [browser viewer](../scripts/ui_viewer.html),
[inference config](../configs/inference.json), [collection config](../configs/collection.json).

1. `load_observations()` validates records, paths, checksums and decoding, returning
   RGB images, original metadata, location and sequence. Explicit sequence loading
   preserves manifest membership order; location loading sorts capture intervals.
2. `infer.read_config()` requires exactly the central configuration's keys.
   `prepare_request()` selects a contiguous `start_index`/`image_count` window,
   default two images, allowed **2–21**, and assigns `I01`, `I02`, etc.
   `--sequence all` runs one configured window per sequence, not every adjacent pair.
3. Metadata ON projects only `capture.value/precision/uncertainty` and
   `location.name`. `vlm_harness.format_context()` adds signed adjacent calendar-day
   gaps only for day-precision dates. OFF supplies pixels, aliases, asserted order
   and instructions/contract. Both exclude prior judgments, source narratives,
   coordinates, rights, paths and canonical IDs; fresh RGB copies strip image metadata.
4. `vlm_adapter.prepare_inputs()` applies the processor's chat template, builds
   image/text tensors and verifies
   image count. `Qwen3VLAdapter.generate()` performs one generation. There is no
   task-specific temporal logic in this adapter.
5. `vlm_harness.parse_response()/validate()` enforce output schema **1**, including
   exactly one caption and suitability record per adjacent pair. They preserve
   invalid responses and map aliases to canonical IDs only after validation.
6. `infer.run()/save_result()` save envelope **2**, harness **temporal-v2** with a
   whole-file SHA-256, adapter **qwen3_vl/1**, checkpoint/runtime/config provenance,
   exact textual messages, raw/parsed/canonical outputs and trusted metadata.
   `sequence.image_ids` covers the full sequence; `observations` covers only the window.
7. `app.read_catalog()` accepts output schema 1, validates raw/parsed/canonical
   consistency and resolves historical references. It indexes latest valid analysis
   by canonical pair endpoints and metadata mode. The UI has one flat searchable
   sequence selector and an ordinal timeline. Playback is model-free.
8. `convert_sft.convert()` requires envelope 2, output 1 and the **exact current
   harness identity**, plus human response approval, image-rights approval, integrity
   and physical-location split gates. It reconstructs a request to check parity,
   then copies saved text and the exact accepted alias-based answer into JSONL.

There is no full temporal profile, transformation classifier, training pipeline or
organized benchmark runner. PROGRESS records 65 passing tests at milestone closure;
this survey did not rerun them. Six saved results were inspected: all record valid
schema-1 outputs, including four-image Harvard 2026 and Park Street runs
(`20261222T163739416531Z-16e5bca0b932.json` and
`20261222T163843702308Z-a7a2d3c1be19.json`, 70.07 s and 44.85 s). These extend the
earlier pair-only record, but are not an accuracy assessment or proof that 20-image
generation fits the current memory/output budget.

## 3. Proposed contracts

### Deterministic profile and scope

Add a small shared `scripts/temporal_profile.py`: metadata-only computation, no
model imports, file writes, image decoding or task instructions. Proposed functions:
`build_profile(ordered_capture_inputs, scope)` and `identity()`. Reuse the existing
calendar interpretation in `capture_interval()`; do not create a competing date
parser. Formatting into model-visible text remains in the harness.

Compute **two profiles from the same loaded manifest snapshot**:

- `full_sequence`: all members of that specific sequence, not all photographs at
  the location and not a claim about continuous coverage.
- `selected_window`: exactly the images passed to this inference call. Only this
  profile reaches the model by default. Do not imply the model examined other frames.

Proposed profile schema **1** has the following fixed fields. Application records
use canonical IDs; the model-facing window projects them to input-local aliases.

| Field | Definition |
| --- | --- |
| `schema_version`, `scope`, `image_ids`, `observation_count` | Version 1; `full_sequence` or `selected_window`; exact ordered membership and count. |
| `known_date_count`, `missing_date_count`, `partial_date_count` | Known = valid day/month/year value; missing includes unknown precision; partial is a subset of known. No guessed dates. |
| `duration` | `{days, bounds_days, coverage}`; overall span, not sum of assumed activity. `days` is nominal calendar span only when every date is day-precision. Bounds are `[minimum, maximum]` or null; coverage is `complete` or `incomplete`. |
| `adjacent_intervals` | Ordered `{from_image_id, to_image_id, days, bounds_days}`. Exact nominal day gap only for two day-precision dates; bounds may describe partial precision. Unavailable numbers are JSON null. |
| `median_gap_days` | Median of all adjacent nominal day gaps only when all dates have day precision and gaps are strictly positive; otherwise null. Describes observed sampling, not event frequency. |
| `sampling_regularity` | `approximately_regular`, `irregular`, `insufficient` or `uncertain`; rule below. |
| `temporal_scale` | A descriptive duration bin, never a transformation type; `unknown` when precision does not support one bin. |
| `repeated_day_pairs`, `order_status`, `date_issues` | Count of adjacent equal recorded day dates; order `strict`, `uncertain` or `contradictory`; issues as `{image_ids, reason}`. Preserve source qualifiers in capture context, without interpreting their prose as numeric bounds. |

Rules to version and test:

- Treat `capture_interval()` bounds `[L,U]` as **recorded-precision bounds**, not
  fabricated exposure dates. Adjacent interval bounds are `[L_next-U_prev,
  U_next-L_prev]`. A nominal gap is never populated for year/month precision.
  Bounds do not quantify additional source uncertainty such as “approximately 1915.”
- With all dates known, overall span bounds are
  `[max(0, max(L)-min(U)), max(U)-min(L)]`. For complete day dates both equal
  `max(date)-min(date)`. If any date is unknown, full span is unavailable; do not
  label the dated subset's span as the full sequence duration.
- Preserve signed adjacent gaps and input order. A negative upper bound signals a
  contradiction; overlapping intervals or zero-day gaps leave strict timing
  uncertain. Same-day photographs are distinct observations, not automatically
  duplicates or simultaneous exposures. Do not divide by zero to report frequency.
- Proposed regularity rule: at least three adjacent gaps (four observations), all
  strictly positive day gaps; `(max_gap-min_gap)/median_gap <= 0.10` means
  approximately regular, otherwise irregular. Fewer gaps means insufficient;
  missing/partial dates, repeats or contradictions mean uncertain. This is a
  **sampling heuristic**, not a test of periodic visual change.
- Proposed neutral duration bins in nominal days: `same_day` = 0; `days` = 1–6;
  `weeks` = 7–59; `months` = 60–729; `years` = 730–36,499;
  `centuries` = 36,500+. Bounds must fit one bin, otherwise `unknown`. These are
  presentation thresholds, not exact calendar-unit conversions. Thresholds and
  the regularity tolerance belong to the versioned computation, pending review.
- Empty/singleton profiles must be representable for UI fallbacks: empty span
  unavailable; one known date spans zero nominal days, with no gaps. Inference
  still requires at least two images. Malformed declared dates remain errors at
  inference preparation; the UI reports unavailable profile information.

### Metadata modes and independent ablation

Propose `temporal_profile: "auto"|"on"|"off"` in inference config and
`--temporal-profile auto|on|off`. Default `auto`: ON for v3 metadata ON, OFF for
metadata OFF and legacy v2. Reject explicit profile ON with metadata OFF or v2.
Record requested and effective values separately. This preserves the simple
`--metadata off` command without silently leaking a computed date summary.

| Effective mode | Model-visible context |
| --- | --- |
| Metadata ON, profile ON | Existing allowed date/precision/qualifier/location fields plus selected-window profile. |
| Metadata ON, profile OFF | Same allowed raw context, without computed temporal summaries. Dates still permit the model to calculate gaps. |
| Metadata OFF, profile OFF | Pixels, opaque aliases, asserted order and fixed task/output contract only. |

For **v3**, replace the separate `elapsed_days` context field with profile
`adjacent_intervals`; do not maintain two elapsed-time calculators. Profile OFF
therefore also removes precomputed gaps. This ablates supplied computation, not all
temporal information. Freeze v2's existing text and elapsed-day behavior for old
results. A later date-versus-location factorial experiment would need an additional
reviewed policy; it is not required for this feature.

Compute and store application profiles even when excluded from model inputs. They
may support UI/evaluation, but must not leak into OFF prompts, labels, filenames or
Pillow metadata. Source descriptions, coordinates, attribution, judgments and
reference answers stay excluded in both modes. Visible timestamps/signage remain
part of the pixels. Metadata ON remains a design default, not a proven advantage.

### Complete illustrative context and answer

**Synthetic examples, not generated results or claims about existing photographs.**
Suppose a sequence contains garden observations on 2024-03-15, 06-15, 09-15 and
12-15. Its full profile is four observations, 275-day span, gaps 92/92/91, median
92 and approximately regular sampling. Selecting only the first two yields the
following **complete proposed contextual input**; full-sequence statistics are
not supplied. The canonical message layout remains: fixed system text; user text
containing the complete output contract, asserted order and this context; `I01`
text then RGB image; `I02` text then RGB image. Paths and canonical IDs are absent.

```json
{
  "location_name": "Example Garden",
  "captures": [
    {"image_id": "I01", "capture_date": "2024-03-15", "precision": "day", "uncertainty": "unknown"},
    {"image_id": "I02", "capture_date": "2024-06-15", "precision": "day", "uncertainty": "unknown"}
  ],
  "temporal_profile": {
    "schema_version": 1,
    "scope": "selected_window",
    "image_ids": ["I01", "I02"],
    "observation_count": 2,
    "known_date_count": 2,
    "missing_date_count": 0,
    "partial_date_count": 0,
    "duration": {"days": 92, "bounds_days": [92, 92], "coverage": "complete"},
    "adjacent_intervals": [
      {"from_image_id": "I01", "to_image_id": "I02", "days": 92, "bounds_days": [92, 92]}
    ],
    "median_gap_days": 92,
    "sampling_regularity": "insufficient",
    "temporal_scale": "months",
    "repeated_day_pairs": 0,
    "order_status": "strict",
    "date_issues": []
  }
}
```

In profile OFF, the same context has `temporal_profile: null`. In metadata OFF,
the entire context block is absent. Missing date/location/precision/qualifier text
retains the v2 literal `unknown`; unavailable *numeric* profile fields use null.

Propose generated output schema **2**: retain every existing field and add exactly
one `temporal_interpretation` object with `image_ids`, `transformation_type`,
`observed_pattern` and `evidence`. Its IDs must equal the selected input order.
Existing `uncertainties` carries interpretive/temporal limitations and
`pair_suitability` carries comparison limitations; no redundant confidence or
second uncertainty field. Evidence uses the existing image-reference structure.

Candidate single-primary-type vocabulary: `seasonal`, `construction_progress`,
`historical_transformation`, `event_related`, `environmental`, `other`,
`indeterminate`. Seasonal/event/historical interpretations require compatible
visible differences, not just dates, location or duration. `other` covers supported
changes outside the taxonomy; `indeterminate` covers inadequate or conflicting
evidence, including no supported transformation. Mixed changes can be described in
text; multilabel classification is deferred. Category boundaries remain reviewable.

Require evidence from at least two distinct input images for a non-indeterminate
interpretation. Indeterminate may have empty evidence but must have an explanatory
uncertainty. Apply existing length/array limits, strict keys and reference checks.
These checks establish structure, not factual correctness. Sparse observations
must not establish unseen events, continuous progress, recurrence or causation.

```json
{
  "schema_version": 2,
  "image_ids": ["I01", "I02"],
  "persistent_elements": [
    {"description": "The path and stone wall remain visible.", "evidence": [
      {"image_id": "I01", "description": "A curved path runs beside a low stone wall."},
      {"image_id": "I02", "description": "The corresponding path and wall remain visible."}
    ]}
  ],
  "changes": [
    {"description": "Branches with little foliage give way to dense green leaves.",
     "from_image_id": "I01", "to_image_id": "I02", "evidence": [
       {"image_id": "I01", "description": "Exposed branches dominate the trees beside the path."},
       {"image_id": "I02", "description": "Green foliage covers the corresponding trees."}
     ]}
  ],
  "uncertainties": [
    {"image_ids": ["I01", "I02"], "description": "Seasonal growth is plausible, but two observations do not establish recurrence or what happened during the gap."}
  ],
  "pair_suitability": [
    {"from_image_id": "I01", "to_image_id": "I02", "status": "good", "reason": "The matching path and wall provide comparable visual anchors."}
  ],
  "transition_captions": [
    {"from_image_id": "I01", "to_image_id": "I02", "text": "From March to June, the garden trees appear more densely leafed around the same path."}
  ],
  "temporal_interpretation": {
    "image_ids": ["I01", "I02"],
    "transformation_type": "seasonal",
    "observed_pattern": "A sparse-to-leafy difference is consistent with seasonal growth; intermediate stages were not observed.",
    "evidence": [
      {"image_id": "I01", "description": "Mostly exposed branches beside the path."},
      {"image_id": "I02", "description": "Dense green foliage on corresponding trees."}
    ]
  }
}
```

The profile, dates and location are application-owned. The entire second example
is a model-answer shape, subject to review. Neither its prose nor its classification
may overwrite trusted metadata or become an approved training label automatically.

## 4. Exact implementation impact and compatibility

**E** = essential for this proposal; **O** = optional follow-up; **N** = no required change.

| File / methods | Current → proposed change; reason and dependencies | Risk / priority |
| --- | --- | --- |
| `collect_data.py`: `capture`, `capture_interval`, `validate_record`, `build_sequences`, `sample_dates`, `archive_sample`, `manifest_for` | Day/month/year records, bounded sampling and preserved sequence memberships already support downstream profiles. Keep discovery, storage, image bytes and manifest schema 2/storage 1 unchanged. | N. Never add derived profile fields to original image records: historical metadata equality checks would reject them. |
| `collect_data.py`: `load_observations`; `infer.run` | Loader currently parses one read; runner hashes a later read. Add the SHA-256 of the exact bytes parsed to the returned bundle and use it in each envelope. This is a read-boundary change only, needed for reproducible full/window profiles during concurrent collection. | E in later implementation; no collector algorithm/writer change. Prevents a result's hash referring to a newer manifest snapshot. |
| New `temporal_profile.py`: `build_profile`, `identity` | Pure shared date/count/interval/statistics calculation from ordered metadata. UI and inference use the same implementation; conversion verifies saved profile inputs. | E. Preserve qualifiers, deterministic arithmetic and explicit scope. No redundant manifest fields or new dependency. |
| `configs/inference.json`; `infer.read_config` | Add profile control and accept explicitly versioned v2/v3 harness choices. Normalize the missing new key for old configs instead of letting exact-key comparison break them; still reject unknown keys. | E. Existing model/device/pixel/generation controls remain. New central default can select v3; old configs must retain v2 semantics. |
| `infer.prepare_request`, `run`, `save_result` | Compute full/window profiles before routing; expose only aliased window profile; persist computation identity, effective mode, both profiles and full-sequence capture-input snapshot in envelope 3. Keep selected original records, raw responses and unique atomic saves. | E. Full-sequence inputs cannot be reconstructed later from today's selected-only `observations`. No dependence on a changing registry for historical profile math. |
| `vlm_harness.py`: `SYSTEM`, `MODE_INSTRUCTIONS`, `CONTRACT`, `format_context`, `build_messages`, `validate`, `parse_response`, `identity` | New temporal-v3 task, output schema 2, profile formatting and classification validation. Retain explicit visual-evidence limits. Generic reference resolution already recognizes nested `image_ids`/`image_id`; test it instead of introducing another mapper. | E. Unknown-key validation currently rejects the new field. Hash must cover prompt, contract and imported profile logic, not just the top-level file. |
| Versioned harness preservation | Preserve the exact v2 implementation bytes in a small legacy module before changing behavior; explicitly dispatch supported version/hash/schema combinations. V2 identity remains `8eface2d9f7ff38f4b7d833ace0a74dee4b768331a6dcc815ee2fe346610f975`. | E. A new module name is acceptable; rewriting v2 source or trusting arbitrary recorded hashes breaks exact replay. No generic plugin framework. |
| `vlm_adapter.py`: `prepare_inputs`, `Qwen3VLAdapter.generate` | Existing ordered multimodal messages already carry the new text and multiple images. Keep adapter version 1 and HF Transformers/PyTorch. | N. Longer output/token and image-memory budgets need empirical checks, not task logic in the adapter. |
| `convert_sft.py`: `convert`, `reviewed`, `training_location` | Dispatch envelope/output/harness versions; validate saved profile inputs/hash/mode and exact reconstructed messages for v3. Copy saved prompts and accepted alias answer unchanged. Derive generated-output version instead of hardcoding 1; extend provenance. | E. Keep JSONL schema 1 if message/path structure remains unchanged; do not confuse its version with generated-output version 2. Preserve approval, rights and physical-split gates. |
| `collect_data.py`: `resolve_image`, `result_registry`; `migrate_collection.py` | Existing canonical/historical resolution remains sufficient. Temporal profiles live outside original observations. | N. Do not rewrite old results, expand registry mutation permissions or run migration. |
| `app.py`: `read_catalog`, `make_payload`, `build_app` | Dispatch output validators; keep pair captions keyed to endpoints. Separately index interpretations by exact ordered window, mode and profile setting; expose profiles and location-first/sequence-second selection. | E for new-result compatibility and requested simplification. A four-frame interpretation is not a pair label or a full-location classification. Do not collapse profile ON/OFF experiments into one undifferentiated “latest” result. |
| `app.py`: `chronological`, `date_label`; `ui_viewer.html`: `analysis`, `dates`, `render`, `advance`, `tick` | Preserve precision and alias-independent captions; show scope/gaps, collapse detail; optional timing presets use the shared profile. UI currently sorts while inference preserves membership order: retain recorded order for ties/unknowns and flag contradictions; never silently remap an interpretation to reordered frames. | E for scope/order/fallback presentation; O for adaptive timing. Browser must not reimplement profile date arithmetic. |
| `infer.run` batching; UI image preloading | Currently materializes all selected requests before model load; loader/UI decode whole sequences. Keep bounded windows initially. Later consider one-window-at-a-time loading and explicit window iteration for long sequences. | O for initial feature; necessary before claiming arbitrary-scale inference. No automatic aggregation into a full-sequence answer. |

New result envelope **3** should retain existing fields and add
`temporal_profile_mode`, `temporal_profiles: {full_sequence, selected_window}` and
`temporal_provenance: {schema_version, computation_version, sha256, inputs}`.
`inputs` preserves ordered full-sequence canonical IDs and recorded capture objects;
window membership is already explicit. Keep the exact manifest snapshot hash and
exact model-visible text. Harness v3 identity must incorporate the profile module,
contract and reused `capture_interval()` source so imported date logic is covered;
checkpoint and adapter identities remain separate.

Old envelopes stay byte-for-byte unchanged. Old schema-1 outputs have **no predicted
temporal interpretation**, rather than a fabricated `indeterminate` answer. The UI
may compute a current application profile, clearly distinguished from what a past
model saw. Unknown versions fail explicitly. Historical conversion uses frozen v2
messages/validation, not v3 reconstruction. V3 conversion verifies recorded inputs
and their provenance without letting later sequence growth change the training prompt.

## 5. Collection compatibility and genuine limits

A read-only snapshot during this survey contained **101 active images**, 15
locations and 22 sequences: 93 day-precision and eight year-precision records,
with no missing active capture values. Snapshot SHA-256:
`7a03238e10397be702892671567bde3a8ff5280835190877ec007c78c0dd4c97`.
This is a transient snapshot, **not the campaign's final yield**. Code supports
month precision too. Seven retained validation-only records retain their legacy
date fields, including three unknown Digitraffic capture times; do not promote them.

Existing capture objects preserve `value`, `precision`, `timezone`, `raw`,
`evidence_url` and `uncertainty`. This is sufficient for the proposed calendar-date
profiles. Derive downstream; **the ongoing download, datasets, manifests, filenames
and photographs can remain unchanged**. No new collection dependency or migration
is required.

Limits are specific:

- `build_sequences()` rejects an entire new group if adjacent precision intervals
  overlap, including repeated dates; equal bytes are removed from candidate
  sequencing. Existing memberships survive in `manifest_for()`. The profile must
  nevertheless handle repeated/unknown dates for explicit or future sequences.
- PhenoCam is grouped by camera/year. Multi-year *location* loading exists, but
  `infer.run()` selects stored sequences. Combining years into a new analysis window
  is a later selection-policy change, not a reason to recollect images.
- The default physical-location cap is 12, so a new 20-photo bridge collection needs
  later configuration changes to the existing cap/selection settings. Twenty images
  fit the structural 21-image inference ceiling; runtime feasibility is not established.
  The default discovery date range starts in 1900; centuries-old sources may require
  different configuration and a suitable supported archive, not fabricated coverage.
- No validated sub-day capture contract exists for active records. PhenoCam deliberately
  uses day precision because camera clock/filename/overlay timing is uncertain.
  Reliable within-day event reasoning would later require verified timestamps,
  timezone semantics and a reviewed precision/sequence extension. Do not recover
  “exact” seconds from filenames or substitute upload/publication time.
- In the snapshot, 53 image records carry coordinates explicitly marked `role: site`;
  48 have none. `site_distance()` controls PhenoCam discovery diversity only.
  Migration's `physical_locations` map and `physical_location()` provide partial
  identity grouping, not global geocoding. Site proximity is neither camera position
  nor visual overlap and is unnecessary for temporal arithmetic.

## 6. UI, supervision and evaluation

### Presentation

Use one searchable **physical location** selector, then a secondary sequence/view
selector. Resolve known registry physical IDs first, with source/location identity
as a conservative fallback. Do not merge distinct sites by display name or nearby
coordinates; unresolved cross-source identity needs review. Preserve sequence IDs
and memberships, including legacy/expanded alternatives. UI grouping must not
silently replace the independently reviewed training split map.

Keep photographs, dates and saved captions prominent. Collapse evidence, detailed
uncertainties and advanced metadata/profile/timing controls by default. Keep the
unverified-AI label, missing-analysis state and material comparison limitations
visible. Show “Sequence: 4 observations / 275 days” separately from “Viewed window:
2 observations / 92 days”; partial/unknown dates retain their qualifications.

Default playback remains ordinal, 3.5-second holds, bounded labeled crossfades only
when existing pair suitability/review permits. Optional presets: denser monitoring
can use shorter holds; seasonal browsing can emphasize date comparison; sparse
historical sequences can use longer holds and gap labels. Never proportionally wait
decades, imply uniform capture intervals or interpolate event dates. Model predictions
may suggest a preset, never override visual-comparability gates. Unknown/invalid/missing
interpretation falls back to normal playback and separate images where suitability
is unknown. A blend is a display effect, never an observed intermediate frame.

### Training

Teacher and student receive the same saved system/user text, profile context,
ordered image placements and aliases. Accepted **schema-2 alias JSON** is the target;
the deterministic profile is input/provenance, not a teacher-generated fact or a
labeling shortcut. Review visual grounding, uncertainty and category applicability
before approving supervision. Preserve source/image rights and independent physical
location splits; no automatic approval from structural validity or a class label.

Context-aware multimodal LoRA SFT remains the primary candidate; visual-only,
two-stage and mixed-mode alternatives remain open. Mixed-mode data must retain
per-example mode and exact prompts. Student processors own chat templates and image
tensors: text/image-placement parity does not imply identical tokenization across
families. Before CUDA execution, verify a tiny approved or synthetic local training
example: image loading/order, assistant-only loss masking, finite loss/gradients,
actual LoRA parameter updates and save/reload behavior. Platform/memory feasibility
and teacher choice remain unverified; no training is authorized in this survey.

### Dedicated evaluation milestone

Keep **deterministic metadata tests** separate from **learned reasoning evaluation**.
Correct calendar arithmetic does not establish that construction, seasonality or
causation was recognized correctly.

Plan a configurable runner with immutable per-example records and aggregate reports.
Include model/checkpoint, harness/profile versions, metadata/profile modes, full and
window membership, count/precision/gaps, raw/validated responses, latency, failures
and reviewed scores. Compare teachers, student baseline and post-SFT student;
investigate public benchmark task/license/sequence compatibility separately without
claiming any benchmark is already integrated.

Independent examples should span 2, 4, 20 and bounded windows from longer sequences;
regular/irregular sampling; missing, partial, repeated and contradictory dates;
short events and long histories; comparable and imperfect viewpoints. Hold out
physical locations across sources and detect duplicate-image/overlapping-window
leakage. Reviewed transformation labels must derive from visual/context evidence,
not duration-bin rules. Assess classification (including abstention), evidence
grounding, unsupported temporal/causal claims, uncertainty and pair limitations.
Report invalid generations and results stratified by count, scale, sampling,
precision and source, not just an overall score.

Match images/windows across metadata ON + profile ON, metadata ON + profile OFF,
and metadata OFF + profile OFF. The first comparison tests supplied computation;
the latter removes dates **and** location. It cannot isolate dates alone. Sampling
density/window changes are separate experiments and must not be mistaken for prompt
ablations. Formal evaluation remains planned, not replaced by smoke checks.

## 7. End-to-end plan

Solid edges show existing flow; dashed edges show proposed additions/future work.
The running collector and unified registry need no restructuring.

```mermaid
flowchart TD
    C[Implemented diversified collection] --> R[Unified images and trusted metadata]
    R --> L[Observation loader]
    L --> I[Inference selection and metadata routing]
    L -.-> P[Proposed full-sequence and window profiles]
    P -. Selected window only when enabled .-> I
    I --> H[Model-independent task harness]
    H --> A[Model-specific adapter and VLM]
    A --> V[Strict JSON validation and alias resolution]
    V --> J[Saved result: model output and trusted envelope]
    P -. Both profiles and input provenance .-> J
    R --> U[Read-only interactive UI]
    J --> U
    P -. Proposed display summaries .-> U
    J --> S[Existing approved-record SFT converter]
    R --> S
    S -.-> T[Planned student LoRA SFT and local verification]
    J -.-> G[Planned reviewed teacher supervision]
    G -.-> S
    J -.-> E[Planned independent evaluation framework]
    T -.-> E
    classDef planned stroke-dasharray:5 5
    class P,T,G,E planned
```

The v3 harness adds predicted interpretation inside model output; profiles bypass
the model into the application envelope. Ordinary UI playback still loads no VLM.
Transformers/PyTorch remains the core stack. Deployment, GitHub Actions and vLLM
remain later activities, with no new requirements from this survey.

## 8. Minimal implementation order

1. Review the profile rules, category definitions and mode matrix. Freeze v2
   behavior/hash and fixtures. Implement the shared pure profile with deterministic
   edge-case tests; no collection changes.
2. Add exact-snapshot provenance, profile routing/config normalization, temporal-v3
   instructions/output schema 2 and envelope 3. Keep one inference pipeline and
   adapter. Inspect actual model-bound messages before any authorized model run.
3. Add dual-version SFT/UI readers before making v3 the default. Verify historical
   resolution, approved-fixture conversion and exact prompt parity. Then add
   location-first selection, scope-aware summaries and collapsed detail; defer
   adaptive presets if they slow contract verification.
4. After the concurrent task constraints are lifted and execution is authorized,
   run bounded cached-model checks on pairs/four-frame windows and then a memory-
   budgeted longer window. Preserve raw failures and new results; do not rewrite old
   ones or claim general accuracy from these checks.
5. Establish the independent benchmark specification/splits and runner; use it for
   teacher selection and metadata/profile ablations. Proceed to reviewed supervision,
   LoRA architecture and local toy training verification before CUDA execution.

## 9. Acceptance tests and open decisions

Extend existing tests rather than build a parallel framework:

- New focused `tests/test_temporal_profile.py`: leap dates, month/year bounds,
  missing/unknown/qualified dates, repeated/reversed intervals, irregular sampling,
  empty/singleton cases, bin boundaries and full-versus-window differences. Verify
  identical inputs always produce identical profiles; precision never increases.
- `tests/test_inference.py` (`ConfigurationTests`, `ContextTests`, `HarnessTests`,
  `AdapterAndStorageTests`): old configs, mode matrix, snapshot hash under simulated
  manifest replacement, new strict output checks, nested alias mapping and 2/4/20/21
  frame contracts. Inspect **actual adapter-bound messages** for OFF leakage and
  excluded judgments; confirm the adapter remains task-independent.
- `tests/test_sft.py` (`ConversionTests`): frozen-v2 and v3 approved fixtures,
  exact system/user/context/image order/aliases/accepted answer, altered profile
  provenance rejection, historical relocation and all existing rights/review/split
  gates. Confirm exported text is copied, not reformatted or retokenized.
- `tests/test_ui.py` (`UITests`): mixed old/new results, exact window-scoped
  interpretation, profile variants, unique-known-location grouping, ambiguous
  identity fallback, incomplete/invalid analysis, stable refresh and data read-only
  behavior. Later browser checks cover collapsed controls, pause/scrub/caption sync
  and suitability-gated effects without fabricated frames.
- Rerun the complete existing suite during implementation. Collection and migration
  tests must remain unchanged in behavior; no live collection is needed.

Open decisions: approve or revise category boundaries (especially historical versus
environmental change), regularity/scale thresholds and v3 defaults; decide whether
full-sequence summaries should ever become model inputs (recommend **not initially**);
confirm reviewed cross-source physical identities; measure practical longer-window
image/output budgets. Dense within-day events genuinely need stronger timestamp
data and a later precision contract. Unknown historic dates and unobserved
intermediate events cannot be recovered deterministically.

**No collection or data blocker prevents calendar-date profiles now.** Compatibility
dispatch and snapshot provenance are required implementation work, not reasons to
stop the ongoing campaign. This episode changes only this plan and local continuity;
public usage/architecture documents and all implementation/data files remain unchanged.
