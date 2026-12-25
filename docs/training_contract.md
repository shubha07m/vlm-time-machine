# Active supervision and training contract

The authoritative contract is **temporal-v4 / generated Schema 3 / result envelope 4**,
with unchanged **calendar-v1** arithmetic. This document owns supervision safeguards;
[training.md](training.md) documents completed mechanics and experiments.

## Target and exact input

The entire alias-based `{"transitions":[...]}` response is the supervised target.
Use the [complete contract/example](../ARCHITECTURE.md#active-inference-and-output-contract).
Its central learnable temporal field is the concise `temporal_interpretation` string,
not a classification head or temporal category. Duration influences reasoning but does
not dictate conclusions. Sparse observations cannot prove continuity, recurrence,
causation or unobserved intermediate events.

New targets require exact temporal-v4 model-visible records: ordered RGB pixels,
opaque aliases, asserted chronology, permitted context and selected-window profile.
Historical prompts/results stay immutable in the isolated research pathway, but cannot
supply claimed
Schema3 prompt parity. Teacher raw output, independent corrected target and input
provenance remain separate. Invalid teacher JSON can support a corrected candidate only
with verified original inputs and an independently approved valid target. No repair or
automatic promotion. Uniform blank-frame application rejections are not VLM supervision.

Converter JSONL schema1 remains portable. Explicit train/validation/test exports retain
exact saved text, image placement/order/aliases, relative image references, hashes,
rights approval, review identity, source-result bytes and model/harness/profile provenance.
Model-specific tokenization and tensors belong to the student processor. Preserve current
image bounds65,536–262,144, RGB handling and resize policy. Never supervise canonical UI IDs.

## Historical T0 scope and mechanics

- Train: Harvard Forest,2026-03-15→2026-06-15.
- Validation: Acadia,2007-03-21→2007-03-22.
- Test: admixpasture,2021-03-12→2021-03-13.

The exact approved records are exported under `data/training/review/current/`;
at T0 execution each split contained one personally approved example. New human approvals
now expand these exports; original T0 targets and historical snapshots remain intact.
The original Schema 3 packet under `data/training/t0_review/schema3/` is provenance, not the active export.
Reserve each whole physical location to its partition; no related observation,
alias or duplicate image may cross splits. New imports start pending until an
explicit target review and scoped image-use approval. The existing reviewer records
that approval and invokes the converter; it neither changes collection rights nor
starts training. T0's three provider-related examples test mechanics, not generalization.

Retain Qwen3-VL-2B-Instruct, pinned student revision89644892e4d85e24eaac8bacfd4f463576704203,
explicit PyTorch+PEFT, MPS FP32 initially, rank8/alpha16/dropout0/bias none. The actually verified
28 language layers ×7 attention/MLP projections give196 targeted modules and
8,716,288 LoRA parameters. Freeze vision encoder, all mergers and every pretrained
parameter, including embeddings/head. Every run audits module matching on
loaded weights. T0 completed actual forward,
backward, parameter-change, frozen-weight and fresh-process reload verification.

One training example, five optimizer updates, batch1/accumulation1, AdamW constant
LR1e-4, weight decay0, clip1.0. Assistant-only next-token cross-entropy supervises JSON
and intended terminator; mask system/user, image/padding tokens and template headers.
Assert exact student inference-prefix parity, actual image tensors and mask boundaries;
account for model-internal causal shifting. The inspected template lacks automatic
generation-span annotations, so verify masks explicitly. No quantization is used.

Measure initial train/validation loss; generate base test prediction; run five train-only
updates with finite-gradient/parameter-delta/frozen-weight checks; save adapter only;
reload in a fresh process; measure final train/validation loss and adapted test prediction.
Validation uses eval/no-grad, never optimizer updates. Test inputs/reference cannot guide
training, hyperparameters or checkpoint selection. Final update5 is predetermined.
Valid output or loss improvement is not a mechanical acceptance requirement.

## Evaluation and approved exports

The reusable `scripts/evaluate.py` runner is implemented and verified. Base and adapter use
identical images, prompt, processing, revision, backend/dtype and generation settings.
Preserve every raw response, including invalid answers. Record per-example results,
comparison summary, loss plot, runtime/tokens, sampled memory, loss/gradient curves,
actual LoRA changes, frozen integrity and fresh-reload verification.

Automated metrics: strict JSON syntax, Schema3 validity, endpoint/evidence validity,
change-presence agreement, suitability agreement, and multi-label change-type
precision/recall/F1 where reviewed references support them. Define zero-positive and
invalid-output denominators explicitly; report raw counts, per-example sets and invalid
attempts rather than hiding failures. No transformation_type accuracy remains.

Human rubric: evidence grounding, temporal appropriateness, caption/interpretation
consistency, unsupported causal claims and appropriate abstention. Missing semantic
judgments remain explicitly unscored/null. Structural checks do not establish visual
truth. The unified evaluator keeps strict and normalized scoring separate; see
[evaluation.md](evaluation.md) for denominators and the semantic rubric.

Maintain a projected 10 GiB disk reserve and verify actual training memory; FP32
base size is not total training memory. Use the pinned unified local environment.
Do not silently change backend or precision. The controlled full runs use additional
40 GiB starting / 15 GiB running disk and 8 GiB available-RAM safeguards.

The existing review pool has 180 converter-eligible candidates, partitioned 126/26/28
by physical location. At the documented snapshot, 61 are approved and exported 40/10/11;
119 remain pending, none rejected. Every approved eligible example exports; there is no
reserve cap. Harvard remains train, Acadia validation and admixpasture test. Ten derived
cross-sequence results are ineligible under the unchanged registered-sequence gate.
The inspected T0 test pair remains approved but is excluded from the completed 40/10/10
experiment snapshot. It is not removed from active review or historical records.

`configs/sft_local.json` implements five epochs, accumulation four, dropout 0.05 and
weight decay 0.01. Actual approved training size determines `5 × ceil(N / 4)` updates.
Every epoch evaluates loss and saves an adapter. Final epoch is the primary endpoint;
validation-selected checkpoints are explicitly distinguished in evaluation. All partitions
must be nonempty and pass existing provenance, rights and leakage checks. Training freezes
exact approved exports automatically; pending/rejected candidates cannot enter the snapshot.
The completed FP32/BF16 40/10/10 runs retain the same target/prompt contract, with actual
memory/precision configuration documented in [training.md](training.md).
