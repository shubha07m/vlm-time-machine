# Temporal-context implementation record

This document records the completed temporal-v3 investigation (2026-12-22), whose
Schema 2 output was superseded by temporal-v4 / Schema 3. It is historical evidence,
not the active contract. Current interfaces are in [ARCHITECTURE](../ARCHITECTURE.md),
[training contract](training_contract.md) and [user guide](user_guide.md).

## Verified historical design decisions

| Survey question or proposal | Historical decision and behavior at that stage |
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

## Completed verification

88 automated tests passed at that milestone, including historical compatibility,
concurrent snapshot replacement, processor-bound A/B/C isolation, variable-length
contracts and approved synthetic conversion. Six cached Qwen3-VL-4B MPS attempts
were preserved: both Park Street outputs valid; both Harvard outputs invalid evidence
structures; both Grinnell outputs invalid JSON. All raw categories were seasonal.
These checks did not establish comparative accuracy or generalization.

Browser checks covered slider, crossfade intermediates, pause/resume, caption alignment,
location/sequence selection, missing/unsuitable analyses, refresh and mobile layout.
A stale dependent-dropdown error was diagnosed and fixed; the final verification had
zero JavaScript errors or Gradio error toasts.

## Current boundary

The application computes date arithmetic and supplies selected-window temporal context.
The model interprets visual evidence; it does not learn a separate temporal regression
head. Partial dates remain partial, sparse photographs cannot prove continuous change,
and fixed crossfades do not reconstruct intervening events. The completed Schema 3
[inference study](inference_benchmark.md) and [training study](training.md) report their
own populations and measurements separately. Full historical survey material is preserved
in the local documentation archive; speculative proposals are not active instructions.
