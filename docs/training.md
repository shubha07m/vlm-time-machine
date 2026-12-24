# Local multimodal SFT

The pipeline is implemented and verified by the user's completed **official five-update
T0 experiment**, run `20261224T003420.732021Z-3fc0a96d`. It started from the original
Qwen3-VL-2B checkpoint; the earlier one-update verification adapter had been removed.
Closure inspected saved artifacts without rerunning training or inference. See
[PROGRESS.md](../PROGRESS.md) for the development history and closure checks.

## Reproduce T0

From the repository root:

```sh
conda activate vlm-time-machine
python scripts/train_sft.py --config configs/sft_debug.json
```

No conversion, target editing or further approval step is required. The existing
`data/training/review/current/{train,validation,test}.jsonl` exports contain one
personally approved example each: Harvard Forest (92 days), Acadia (one day) and
admixpasture (one day). Whole physical locations are reserved to their partitions.
All three targets and source photographs remain unchanged.

The official run is already complete. This command starts a new experiment and
creates a unique directory under `data/training/runs/`, with a UTC
timestamp and random suffix. It never overwrites a prior run. Configuration fixes
five updates, FP32, MPS, seed 42, AdamW at constant 1e-4, weight decay zero, gradient
clip 1.0, microbatch one, accumulation one, rank eight, alpha sixteen and dropout zero.
The pinned student revision is `89644892e4d85e24eaac8bacfd4f463576704203`.
The existing Hugging Face cache contains the checkpoint; default execution is local-only.

`--verify` runs the same sequence with **one** update in a temporary directory, prints
measurements and removes its adapter, snapshot, predictions and plot automatically.
It is a mechanical diagnostic, not an official T0 artifact or initialization source.

## Official T0 measurements

Artifacts are retained locally under
`data/training/runs/20261224T003420.732021Z-3fc0a96d/` and remain Git-ignored.
`status.json`, `integrity.json` and the five metrics records agree on exactly five
updates. Every update used only training example index 0, with 302 supervised tokens.
The saved configuration matches `configs/sft_debug.json` apart from the resolved
absolute data root. Backend/precision were MPS/FP32 with SDPA; no fallback,
checkpointing, quantization or dependency changes were used.

| Update | Forward CE | Gradient norm before clip | Changed factors | Step delta L2 | Maximum absolute delta | Seconds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1.213843107 | 1.956775904 | 196/392 | 0.213929550 | 0.000099999990 | 2.985647 |
| 2 | 1.070285797 | 1.371755719 | 392/392 | 0.250006130 | 0.000100135701 | 2.919505 |
| 3 | 0.964477062 | 0.962981761 | 392/392 | 0.251537330 | 0.000100361081 | 2.986632 |
| 4 | 0.894414246 | 0.730374932 | 392/392 | 0.245969349 | 0.000100672973 | 3.030160 |
| 5 | 0.840927064 | 0.691467643 | 392/392 | 0.239186004 | 0.000101073150 | 3.031881 |

Each forward CE is measured **before that row's optimizer update**. Initial eval-mode
train/validation CE was **1.213841796 / 1.534819365**; after update five and fresh
reload it was **0.792093039 / 1.208952427**. Validation was diagnostic only; final
update five was predetermined. All gradients were finite. Nonzero gradient counts
were 196 on step one and 392 thereafter. Total adapter displacement from initialization
was **L2 1.106999806**; step norms do not sum to the total displacement norm.

The five measured update durations total **14.953825 s**, including gradient and
parameter-change checks. Recorded pipeline time was **64.329262 s**, including
baseline/final evaluation, generation, integrity checks, reload and plotting.
Sampled training peaks were **27,769,967,616 bytes (25.86 GiB)** of MPS allocation
and **32,156,499,968 bytes (29.95 GiB)** of driver allocation. Process RSS high-water
was **13,217,333,248 bytes (12.31 GiB)**; sampled current RSS peaked at 5.24 GiB.
Sampling was every 100 ms, so MPS values are sampled maxima, not exact peaks. These
unified-memory measurements overlap and must not be added. Minimum sampled free disk
across training/reload was **15.06 GiB**, above the ten-GiB reserve.

The adapter directory is **34,987,971 bytes**, including **34,922,600 bytes** of
adapter safetensors. No full pretrained model was saved. Runtime integrity records
confirm all **625 original parameter tensors** were unchanged. Closure independently
matched their recorded baseline hashes to the cached pretrained tensors cast to FP32,
verified all cached model-file hashes, and checked all **392 saved adapter tensors**
against their saved checksums and the 8,716,288-parameter audit. Final B-factor norm
is nonzero (0.911428881), consistent with the logged updates. The fresh-process record
reports matching adapter tensors: trainer PID **91543**, reload PID **91549**. Its
losses and evaluation exactly match the final result files. No model execution was
needed for these closure checks.

| Held-out admixpasture result | Base | Adapted after five updates |
| --- | --- | --- |
| Input tokens | 1,733 | 1,733 |
| Generated tokens | 253 | 279 |
| Generation latency | 10.662932 s | 12.216844 s |
| Strict JSON / Schema 3 | Invalid: Markdown fences | Valid |
| Image references / evidence structure | Invalid/unscorable output | Valid structure |
| Suitability / change presence | Unscorable under strict parsing | Matches reference: good / yes |
| Change type | Raw text says vegetation; no valid parsed score | vegetation; reference weather_lighting |
| Change-type precision / recall / F1 | Unscored (invalid output) | 0 / 0 / 0; TP 0, FP 1, FN 1 |

The adapted response removed the Markdown fences, but still repeats generic
"Visible evidence in first image" / "Visible evidence in second image" descriptions.
It claims the same lighting conditions and camera settings, whereas the approved
reference describes changed cloud cover/illumination and cautions about exposure.
This is **improved structural compliance on this one example, not established visual
grounding or temporal-reasoning quality**. Both predictions are retained verbatim;
closure recomputed their deterministic scores and summaries from the saved raw text.
Human grounding, temporal appropriateness, unsupported-claim and internal-consistency
scores remain null. The one-example validation decrease and one-example test result
cannot establish generalization or statistical improvement.

## Input and labels

`sft_dataset.py` reads complete exported JSONL records. It replays the authoritative
`convert_sft.convert` checks using the embedded approval and split plan: source result,
approved target, current image rights, image checksums and decode, physical identity,
exact temporal-v4 prompt and calendar-v1 provenance. Only the original review/split
JSON whitespace hashes are exempt from reconstructed-file comparison, because exports
embed parsed objects rather than their original whitespace. Export bytes themselves
are SHA-256 frozen in each run. Approval is the existing trusted local review record,
not inferred from target validity or source licensing.

The loader resolves the published snapshot, rejects empty or leaking partitions, and
copies exact JSONL bytes into the run. Images remain portable data-root-relative paths;
they are checked again when read, never duplicated. `VLM_DATA_DIR` can relocate the
complete data root. Paths escaping it are rejected. A changed source, target or image
fails visibly rather than silently changing the experiment.

Each model input contains the saved system instructions, saved user instructions,
two ordered RGB photographs, opaque I01/I02 aliases, dates and deterministic selected-
window temporal context. Filename/EXIF metadata is stripped. The target is the **entire
approved Schema 3 JSON**: evidence, suitability, limitations, persistent elements,
change presence/types, temporal interpretation, uncertainty and caption. There is no
classification head, regression objective or image generation. Calendar arithmetic is
application-owned; the model learns to interpret pixels in that supplied context.

The same Qwen processor and chat template serve inference and training. Image bounds
remain 65,536–262,144 pixels, with `use_fast=False`. The adapter resolves its exact
cached processor snapshot so nested Transformers discovery cannot probe an unpinned
`main` revision during local-only execution.

Actual official T0 FP32 tensors (also matched the earlier temporary verification):

| Partition | input_ids / attention_mask / labels | pixel_values | image_grid_thw | Supervised | Masked |
| --- | --- | --- | --- | ---: | ---: |
| Train | `[1, 2107]` | `[1872, 1536]` | `[2, 3]` | 302 | 1805 |
| Validation | `[1, 2040]` | `[1872, 1536]` | `[2, 3]` | 309 | 1731 |
| Test target audit | `[1, 2057]` | `[1872, 1536]` | `[2, 3]` | 324 | 1733 |

Both image grids are `[1, 26, 36]`. Each image has 936 patch rows, merged into 234
visual tokens. There are 468 image placeholders and four visual boundary positions;
all 472 are masked. `pixel_values` contains flattened visual patches, not RGB image
files or a conventional `[batch, channels, height, width]` tensor. IDs and labels are
integer tensors; visual/model computation is FP32. Actual examples need no padding;
the label helper also masks padding, exercised by a focused test.

## Teacher forcing and causal cross-entropy

During training the full correct assistant response follows the input prefix. At
position `t-1`, the model predicts the token at position `t`, seeing only preceding
tokens through causal attention. This is teacher forcing: the previous correct token
is supplied, rather than feeding back an independently generated answer.

Labels start as `-100`. System/user text, visual tokens and assistant template header
remain masked. Only the exact response tokens and `<|im_end|>` are supervised. The
template newline after that terminator is excluded. The code independently processes
the inference-only prefix, checks exact token/attention/visual-tensor equality with
the training prefix, checks the full template boundary and decodes the supervised
span back to the exact accepted string plus terminator. Truncation is disabled.

Labels retain their original positions. `causal_loss` shifts **once**, pairing
`logits[:, :-1]` with `labels[:, 1:]`, and applies PyTorch cross-entropy with
`ignore_index=-100`. It averages over supervised tokens only. The first JSON token is
predicted by the final prefix state; the final response token predicts the terminator.
For memory efficiency, `logits_to_keep` projects only the response's preceding states
and final state to the large vocabulary. Every preceding multimodal state still
participates in the causal transformer computation. This gives the same objective as
full-sequence masked CE without materializing unused prompt vocabulary logits.

## LoRA and the update

For an original matrix `W`, LoRA uses `W + (alpha / r) B A`. Here `r=8`, `alpha=16`
and scaling is two. `A` and `B` are the only learned factors. Standard PEFT
initialization makes the initial product zero; the first backward pass can have zero
gradients for A while B has nonzero gradients. Requiring every tensor to change on
the first update would incorrectly reject normal LoRA initialization.

Targets are explicitly enumerated under `model.language_model.layers.*`:
`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`.
The actual loaded student has 28 language layers, **196** targeted projections and
**8,716,288** trainable parameters in **392** LoRA tensors. Its **2,127,532,032**
original parameters remain frozen, including vision encoder, all visual mergers,
embeddings and output head. The combined model has 2,136,248,320 parameters.

An update sets training mode, zeroes gradients, runs explicit forward CE, calls
`backward`, checks that all LoRA gradients exist and are finite with some nonzero,
clips their combined norm once, and calls `AdamW.step`. It then checks finite adapter
weights and measures actual tensor changes. Before injection and after training it
hashes every original parameter byte; all **625** original parameter tensors were
unchanged in official T0, with no frozen gradients.

`use_cache=False` is passed for loss computation. Gradient checkpointing was **not
needed**. If explicitly enabled in another config, the implementation enables input
gradients and non-reentrant checkpointing; that optional configuration has not been
model-verified. No backend or precision changes happen automatically.

Larger approved datasets use the same loader and seeded per-epoch shuffle. Each
forward processes one example; `gradient_accumulation` controls examples per update.
Each mean microbatch loss is multiplied by its supervised-token count and divided
by the group's total supervised-token count before backward. An incomplete epoch
group uses its actual denominator. A focused test compares the actual accumulated
optimizer update against the combined token objective with unequal response lengths.
Microbatch sizes above one are explicitly rejected by this implementation.

## Validation, testing and reload

The fixed sequence is: freeze/validate data → load base → audit masks → measure
initial train/validation CE → generate base test prediction → initialize fresh LoRA
→ execute exactly five train-only updates → verify frozen weights → save adapter
→ unload → reload in a fresh interpreter → measure final train/validation CE →
generate adapted test prediction → write evaluation/report/plot.

Validation uses `eval()` and `no_grad()` with teacher-forced reference responses. It
never calls an optimizer. Testing supplies **only system/user messages and images**
to generation; the reference is used afterward for scoring. Base and adapted tests
share model revision, processor bounds, backend, dtype, seed and generation settings:
greedy decoding, cache on, maximum 1,800 new tokens. Neither validation nor test
selects a checkpoint or changes hyperparameters. Final update five is predetermined.

Only adapter weights/config are saved, plus compatibility identity and tensor
checksums. The fresh process loads the original cached student and the saved PEFT
adapter, verifies every adapter tensor checksum, then evaluates. It does not load
full copied model weights or optimizer state. These checkpoints support inference;
they do not support exact mid-run training resumption.

Existing inference also accepts a saved adapter:

```sh
python scripts/infer.py --model-id Qwen/Qwen3-VL-2B-Instruct \
  --revision 89644892e4d85e24eaac8bacfd4f463576704203 \
  --device mps --dtype float32 --local-files-only \
  --adapter-path data/training/runs/RUN/adapter \
  --sequence phenocam-harvard-2026 --start-index 0 --image-count 2
```

An adapter with a different base revision, harness identity or image bounds is
rejected. Saved inference runtime records include the adapter weight checksum.

## Evaluation and artifacts

`evaluate.score_prediction` and `generate_predictions` operate on arbitrary test-set
lengths. Every attempt retains raw output, including malformed JSON and runtime
failures. Strict JSON syntax, full Schema 3, image references and evidence structure
are reported independently. Reviewed-reference comparisons cover suitability, change
presence and multi-label change-type exact match, precision, recall and F1.

Validity and agreement rates include every attempt; invalid outputs count as
disagreement. Multi-label macro F1 is conditional on valid outputs, with its valid
denominator, invalid count and TP/FP/FN counts explicit. Two empty label sets score
one; exactly one empty set scores zero. Per-transition predictions/reference sets
remain available. Tokens and latency measure actual generation, not estimates.

Visual grounding, temporal appropriateness, unsupported claims and internal
consistency are explicit **null/unscored** human fields. No VLM judge is used.
Structural validity is not semantic correctness. Recompute aggregate metrics from a
saved prediction file without loading a model:

```sh
python scripts/evaluate.py --predictions data/training/runs/RUN/adapted_predictions.jsonl \
  --output data/training/runs/RUN/recomputed_evaluation.json
python -m unittest discover -s tests -q
```

Each official run saves effective config; frozen JSONLs and checksums; model revision,
file hashes and package versions; loss-mask audit including decoded supervision;
LoRA target audit; per-update JSONL loss, gradient norm, deltas, runtime and memory;
initial/final train/validation losses; original-weight checksums and integrity result;
adapter; raw base/adapted predictions; reload evidence; evaluation summary; status;
`report.md`; and `training_loss.png` with loss and gradient traces.

Disk checks reserve ten GiB plus a configurable artifact allowance. MPS memory is
sampled every 100 ms: device allocations and driver memory are sampled maxima, not
exact hardware peaks. Process RSS high-water mark is separately reported. These
figures overlap on unified memory and must not be added together.

## Next milestone

Prepare **100 training, 20 validation and 20 test examples**, with personally approved
targets/image-use authorization and physical-location-disjoint partitions, then run
larger local SFT. These are planned counts, not the current dataset: T0 remains 1/1/1.
Preserve the approved T0 records and run artifacts; freeze the expanded partition plan
and exports before training. Use the existing review/converter, trainer and evaluator;
the larger experiment needs its own declared configuration and starts from the base
student, not the diagnostic T0 adapter. Training Plan V4 supersedes V3.1 for current
planning. Keep the 2B student primary;
larger-model training and RunPod are deferred. Preserve Harvard/train, Acadia/validation
and admixpasture/test assignments if reused; prefer fresh held-out test pairs and disclose
prior T0 test exposure. V4's proposed five-epoch L1 schedule and epoch checkpoints need
implementation/verification; the current trainer is update-based. No L1 configuration
is claimed ready and no 140-example import has been performed.

The larger dataset is not yet prepared and larger local SFT has not been run. No such
work was performed during closure. Current T0 verifies working mechanics and one
observed formatting change, not model quality. CUDA, larger empirical training,
checkpointing-enabled execution, semantic review and exact resume remain future work.
