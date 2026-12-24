# Training contract amendment to frozen V3.1

Episode015B adopts temporal-v4, generated Schema3 and result envelope4. This amendment
supersedes V3.1's temporal-v3/schema2 supervision and transformation-category metrics.
The frozen PDF is unchanged. No trainer, student download or actual training is part
of this migration.

## Target and exact input

The entire alias-based `{"transitions":[...]}` response is the supervised target.
Use the [complete contract/example](../ARCHITECTURE.md#active-inference-and-output-contract).
Its central learnable temporal field is the concise `temporal_interpretation` string,
not a classification head or temporal category. Duration influences reasoning but does
not dictate conclusions. Sparse observations cannot prove continuity, recurrence,
causation or unobserved intermediate events.

New targets require exact temporal-v4 model-visible records: ordered RGB pixels,
opaque aliases, asserted chronology, permitted context and selected-window profile.
Historical prompts/results stay immutable and visible, but cannot supply claimed
Schema3 prompt parity. Teacher raw output, independent corrected target and input
provenance remain separate. Invalid teacher JSON can support a corrected candidate only
with verified original inputs and an independently approved valid target. No repair or
automatic promotion. Uniform blank-frame application rejections are not VLM supervision.

Converter JSONL schema1 remains portable. Explicit train/validation/test exports retain
exact saved text, image placement/order/aliases, relative image references, hashes,
rights approval, review identity, source-result bytes and model/harness/profile provenance.
Model-specific tokenization and tensors belong to the student processor. Preserve current
image bounds65,536–262,144, RGB handling and resize policy. Never supervise canonical UI IDs.

## Fixed T0 scope and mechanics

- Train: Harvard Forest,2026-03-15→2026-06-15.
- Validation: Acadia,2007-03-21→2007-03-22.
- Test: admixpasture,2021-03-12→2021-03-13.

The actual canonical IDs/hashes/prompts are in the pending persistent review packet
`data/training/t0_review/schema3/`. Reserve each whole physical location to its partition;
no related observation/alias/duplicate may cross splits. All targets and rights remain
pending until explicitly reviewed. The standalone review app records combined target
and scoped image-use authorization on an explicit approval action, then calls the existing
converter; it does not change original collection rights or automatically start training. These three provider-related examples test mechanics,
not domain generalization; M1/M2's larger requirements remain future work.

Retain Qwen3-VL-2B-Instruct, pinned student revision89644892e4d85e24eaac8bacfd4f463576704203,
explicit PyTorch+PEFT, MPS FP32 initially, rank8/alpha16/dropout0/bias none. The previously
inspected28 language layers ×7 attention/MLP projections give196 targeted modules and
8,716,288 LoRA parameters. Freeze vision encoder, all mergers and every pretrained
parameter, including embeddings/head. Module matching must be explicitly audited again
on loaded weights. Structural inspection is not backward-pass verification.

One training example, five optimizer updates, batch1/accumulation1, AdamW constant
LR1e-4, weight decay0, clip1.0. Assistant-only next-token cross-entropy supervises JSON
and intended terminator; mask system/user, image/padding tokens and template headers.
Assert exact student inference-prefix parity, actual image tensors and mask boundaries;
account for model-internal causal shifting. The inspected template lacks automatic
generation-span annotations, so verify masks explicitly. No quantization initially.

Measure initial train/validation loss; generate base test prediction; run five train-only
updates with finite-gradient/parameter-delta/frozen-weight checks; save adapter only;
reload in a fresh process; measure final train/validation loss and adapted test prediction.
Validation uses eval/no-grad, never optimizer updates. Test inputs/reference cannot guide
training, hyperparameters or checkpoint selection. Final update5 is predetermined.
Valid output or loss improvement is not a mechanical acceptance requirement.

## Basic evaluation, then broader evaluation

A reusable runner is planned, not implemented by this amendment. Base and adapter use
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
truth. Later counterfactual-duration diagnostics keep pixels fixed while consistently
changing hypothetical dates and every derived field, separate from original provenance.
Do not require a classification switch or claim improvement from three samples.

Retain local verification before RunPod, the two-hour MPS debugging boundary and measured
CPU fallback. Maintain10GiB projected disk reserve and verify actual training memory;
FP32 base size is not total training memory. The unified local environment supersedes
the PDF's earlier separate-environment suggestion; no dependency upgrade is needed by
this contract. CUDA requires its own verified environment and user-authorized execution.
