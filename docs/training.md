# Multimodal LoRA training and memory optimization

[User guide](user_guide.md) · [Supervision contract](training_contract.md) · [Six-model evaluation](evaluation.md)

Two completed **40/10/10** experiments verified sustained Qwen3-VL-2B LoRA on Apple
M4 Max, 64 GB unified memory. Both executed five epochs / 200 microbatches / 50 updates,
preserved every frozen base tensor and reloaded adapters in fresh processes. T0's five
updates on one training example are historical feasibility evidence, not the principal study.

## Completed workload

| Setting | Actual configuration |
|---|---|
| Base | Qwen/Qwen3-VL-2B-Instruct, revision `89644892e4d85e24eaac8bacfd4f463576704203` |
| Environment | Python 3.12.12; PyTorch 2.9.1; Transformers 4.57.3; PEFT 0.18.0; Accelerate 1.12.0 |
| Backend / attention | Apple MPS / SDPA |
| Dataset | 40 train / 10 validation / 10 test; 14 / 4 / 4 disjoint physical locations |
| LoRA | Rank 8, alpha 16, dropout 0.05; seven language projection types |
| Batch / accumulation | Microbatch 1; accumulation 4; token-normalized assistant-only CE |
| Optimizer | AdamW; constant 1e-4 learning rate; weight decay 0.01; gradient clip 1 |
| Schedule | Five epochs, seed 42; deterministic shuffling; 50 optimizer updates |
| Precision | FP32 or BF16 model loading; LoRA/optimizer/CE FP32; AMP **off** |
| Memory controls | Checkpointing, process isolation, cache cleanup, persistent telemetry and guards ON |

Snapshot: `data/training/experiments/local_40_20261225T073727.815935Z/`.
The original inspected T0 test pair is excluded from this experiment, without changing
active review exports. Every run freezes counts, sample IDs, image/JSONL hashes and exact
prompt provenance. A changed source, target, image or split fails validation.

## Controlled single-update diagnostics

Same original base, frozen first group **[9,3,10,36]**, 8,255 processed tokens and 1,152
supervised tokens. One run per cell; isolation, cleanup, guards and AMP-off settings fixed.
Memory values are **sampled MPS maxima**, not exact hardware peaks.

| Condition | Live GiB | Driver GiB | Update-loop seconds |
|---|---:|---:|---:|
| A: FP32 | 37.640 | 40.041 | 11.576 |
| B: FP32 + checkpointing | 9.664 | 15.401 | 15.312 |
| C: BF16 | 31.413 | 36.916 | 12.059 |
| D: BF16 + checkpointing | 5.394 | 10.808 | 14.735 |

![Matched memory diagnostic](assets/training-memory.svg)

D versus A saves **85.7% live / 73.0% driver memory**, with a **27.3% longer update**.
Checkpointing alone saves 74.3% live memory; BF16 alone saves 16.5%. Recomputing language
intermediates reduces activation lifetimes; smaller weights do not halve FP32 LoRA/CE or
all temporary buffers. Individual benefits of isolation, cache cleanup, LoRA and SDPA were
not independently ablated. All four runs had finite updates, unchanged frozen weights,
verified reload and zero sampled swap growth. A separate three-update BF16+GC diagnostic
also passed; it is additional stability evidence, not a matched single-update cell.

The original FP32 attempt completed initial losses, ten base predictions and LoRA setup,
then terminated before recording an update. Kernel logs confirmed memory-pressure termination
with swap-file allocation failure (ENOSPC). The precise failing operator/peak remains unknown.
Disk headroom was restored before the controlled study; recovery cannot be attributed solely
to precision. The local crash investigation preserves the original evidence.

## Sustained five-epoch results

| Measurement | BF16 + checkpointing | FP32 + checkpointing |
|---|---:|---:|
| End-to-end runtime | 1,772.115 s (29.54 min) | 2,004.345 s (33.41 min) |
| Update-loop time | 993.499 s | 1,059.940 s |
| Peak sampled live / driver | 5.708 / 16.621 GiB | 9.797 / 21.214 GiB |
| Minimum available RAM | 30.119 GiB | 23.982 GiB |
| Sampled swap growth | 0 GiB | 0 GiB |
| Processed / supervised tokens | 402,440 / 54,040 | 402,440 / 54,040 |
| Final train / validation CE | 0.186154 / 0.523332 | 0.164822 / 0.528773 |
| Lowest validation CE | E4: 0.490138 | E3: 0.486708 |
| Frozen parameter tensors | 625 unchanged | 625 unchanged |
| Fresh-process adapter hashes | 392 verified | 392 verified |
| Final adapter size | 33.367 MiB | 33.367 MiB |

Update-loop timings include preparation, synchronization, instrumentation and checks;
they are not pure GPU kernel time. Remaining wall time includes loading, losses, generation,
checkpointing and integrity verification. Live memory, driver memory, RSS and available
unified memory are distinct and not additive.

![BF16 convergence](assets/training-convergence.svg)

Validation-loss reversal with continued training-loss reduction indicates emerging overfitting
in this study, not a universal precision effect. **Epoch 5 remains the predetermined primary
endpoint.** BF16 E4 and FP32 E3 are validation-selected checkpoints and were separately evaluated
in the completed [common-BF16 six-model benchmark](evaluation.md#completed-six-model-benchmark).
Original precision-specific training evaluations remain unchanged and separate.

Artifact roots under `data/training/`:

| Evidence | Directory |
|---|---|
| BF16 full run | `runs/20261225T173717.824170Z-cfb4ed85` |
| FP32 full run | `runs/20261225T181610.510414Z-72b84d8c` |
| A / B diagnostics | `diagnostics/20261225T153805.411726Z-bcfa2234` / `20261225T162248.679315Z-4944cb30` |
| C / D diagnostics | `diagnostics/20261225T165351.602101Z-8ce809ec` / `20261225T172247.894996Z-ca507dc2` |
| Three-update stability | `diagnostics/20261225T173307.583808Z-bbb70699` |
| Original failed FP32 | `runs/20261225T074406.760082Z-ae3caf44` |
| Successful T0 | `runs/20261224T003420.732021Z-3fc0a96d` |

Each full run contains resolved config/model provenance, frozen `dataset/`, `loss_mask_audit.json`,
initial/final losses, `training_metrics.jsonl`, `epoch_metrics.jsonl`, incremental telemetry,
`integrity.json`, `reload.json`, raw predictions, evaluation summaries and plots. Per-epoch
adapters live under `checkpoints/epoch-NNN`; `adapter/` is the final epoch. No full base-model
copies or optimizer-state checkpoints are saved. Total five-adapter storage is 166.836 MiB.
The detailed optimization PDF and analysis sources are local-only; all principal findings
and reproduction commands are documented here.

## Input and assistant-only supervision

Full-study training sequences contain **1,894–2,130 tokens**, of which **223–325** are
supervised per example. Shapes: `input_ids`, `attention_mask`, `labels` = `[1,L]`;
`pixel_values` = `[1848–2016,1536]`; `image_grid_thw` = `[2,3]`. Every train/validation/test
target audit verifies prefix parity and no truncation. Test targets are audited but never
supplied to generation.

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
unchanged in T0 and both completed five-epoch runs, with no frozen gradients.

`use_cache=False` is passed for loss computation. Non-reentrant gradient checkpointing
with input gradients and preserved dropout RNG was verified in the controlled diagnostics
and both full runs. No backend or precision changes happen automatically.

Larger approved datasets use the same loader and seeded per-epoch shuffle. Each
forward processes one example; `gradient_accumulation` controls examples per update.
Each mean microbatch loss is multiplied by its supervised-token count and divided
by the group's total supervised-token count before backward. An incomplete epoch
group uses its actual denominator. A focused test compares the actual accumulated
optimizer update against the combined token objective with unequal response lengths.
Microbatch sizes above one are explicitly rejected by this implementation.

## Isolation, precision and resource controls

`--set KEY=VALUE` accepts JSON values or bare strings; repeat it for independent
changes. Unknown keys, invalid types and incompatible precision combinations fail.
The resolved defaults/overrides and effective allocator watermarks are printed and
saved in each run's `config.json`. Requested MPS ratios must be in (0,1]; existing
stricter environment limits win. Watermarks are applied before torch accelerator
initialization, never disabled or raised. CUDA ignores MPS-specific controls.

Isolation uses sequential baseline, training and final-reload worker processes, with
no overlapping model lifetimes. Each revalidates frozen JSONL checksums and records
its PID/config/dataset identity. Training reloads the original pinned base; baseline
and training weights/processor provenance must agree. With isolation off, baseline
and training share one lifecycle; final adapter evaluation still uses a fresh process.
Worker console output is retained in `*_process.log`.

Optional cleanup synchronizes, collects garbage and clears unused accelerator cache
between loss/generation/training/epoch-evaluation phases, never every microbatch.
Final model disposal at process handoff remains mandatory even when optional cleanup
is off. Cache cleanup cannot free live tensors. Checkpointing is non-reentrant, preserves
dropout RNG, enables input-embedding gradients and disables training generation cache.
Every path uses the original assistant mask and one causal shift. Each microbatch
backpropagates separately; accumulated gradients are normalized by the group's actual
supervised-token total, including incomplete groups. No graph list is retained.

### Precision and resource evidence

| Backend | Loading dtype | Autocast modes |
| --- | --- | --- |
| CPU | `float32`, `bfloat16` | `off`, `bf16` |
| MPS | `float32`, `bfloat16`, `float16` | `off`, `bf16`, `fp16` |
| CUDA | `float32`, `bfloat16`, `float16` | `off`, `bf16`, `fp16` |

Autocast requires FP32 loading or the matching lower dtype; cross-combinations such as
BF16 weights + FP16 autocast are rejected. MPS BF16 requires macOS14+, and CUDA BF16
requires device support. Device/autocast availability is checked; no silent fallback.
Loading BF16 with AMP off and loading FP32 with BF16 autocast are different experiments.
LoRA/AdamW states stay FP32; CE explicitly runs in FP32. FP16 AMP scales each normalized
microbatch loss, unscales once per group, checks gradients, clips, then steps/updates the
scaler. Nonfinite loss/gradients stop the run without counting a skipped optimizer update;
`grad_scaler_init_scale` can be lowered explicitly. AMP off does not use gradient scaling.

`*_telemetry.jsonl` flushes every sample and explicit boundary: phase, epoch/update/
microbatch, sequence/image-grid/token sizes, forward/backward/step timings, throughput,
RSS/peak RSS, available RAM, swap, free disk and backend allocation counters. Summaries
in `*_memory.json` record sampled maxima, **minimum** available RAM/free disk and swap
growth. MPS peaks are sampled, not exact; CUDA also reports its allocator peak. Process
summaries are separate and must not be added as simultaneous memory usage.

The guard checks starting disk/RAM before loading; a background sampler latches violations
and the main thread raises at the next safe boundary. `status.json` records `guard_stopped`;
logs and partial results remain. It cannot preempt a running native kernel or guarantee
protection from an OS kill. Abrupt termination can lose the final summary, but flushed
telemetry and parent-observed worker exit codes survive. No exact optimizer resume exists.

### Manual controlled comparisons

From the repository root, after activating the existing environment:

```sh
conda activate vlm-time-machine
# A: fresh-process FP32, checkpointing OFF
python scripts/train_sft.py --config configs/sft_memory_experiment.json --diagnostic-updates 1 --set dtype=float32 --set gradient_checkpointing=false
# B: fresh-process FP32, checkpointing ON
python scripts/train_sft.py --config configs/sft_memory_experiment.json --diagnostic-updates 1 --set dtype=float32 --set gradient_checkpointing=true
# C: fresh-process BF16, checkpointing OFF
python scripts/train_sft.py --config configs/sft_memory_experiment.json --diagnostic-updates 1 --set dtype=bfloat16 --set gradient_checkpointing=false
# D: fresh-process BF16, checkpointing ON
python scripts/train_sft.py --config configs/sft_memory_experiment.json --diagnostic-updates 1 --set dtype=bfloat16 --set gradient_checkpointing=true
```

All four keep AMP **off**, cleanup/isolation/profiling/guard **on**, and identical remaining
settings. All four configurations completed actual Qwen diagnostics. Each uses the original
first group **[9,3,10,36]**, verifies finite gradients/updates/frozen weights, saves an
adapter, then reloads it in a fresh process and measures one validation example. It skips
the full baseline and test generation by default. Artifacts stay under
`data/training/diagnostics/<timestamp>-<id>/`; `diagnostic_summary.json` summarizes them.

Use `--diagnostic-updates 2` or `3` for longer bounded probes. Add
`--diagnostic-max-grid` with at least two updates to include the maximum patch-grid example
in group two (longest sequence breaks ties). Group one stays unchanged; selected indices
are saved in `schedule.json`. Diagnostics neither select a checkpoint for official training
nor initialize its adapter. Full training always begins from the original base.

Independent variations (append to the chosen command):

- Disable optional cleanup: `--set clear_device_cache=false`.
- FP32 loading with BF16 AMP: `--set dtype=float32 --set mixed_precision=bf16`.
- FP32 loading with scaled FP16 AMP: `--set dtype=float32 --set mixed_precision=fp16`.
- Reproduce the full baseline prelude in the training process:
  `--diagnostic-prelude --set isolate_training_process=false --set clear_device_cache=false`.
  Keeping isolation on instead places that prelude in its own process.
- Disable either evidence collection or the new guard independently with its boolean
  option; the original reserve/artifact disk checks remain active. CUDA is selectable with `--set device=cuda`, but is not verified on a real GPU.

Full-study reproduction (creates an independent run; original artifacts remain intact):

```sh
# Verified BF16 + checkpointing configuration; AMP off.
python scripts/train_sft.py --config configs/sft_memory_experiment.json --set dtype=bfloat16
# Verified FP32 + checkpointing comparison.
python scripts/train_sft.py --config configs/sft_memory_experiment.json --set dtype=float32
# Model-free snapshot and schedule validation.
python scripts/train_sft.py --config configs/sft_memory_experiment.json --check-data
```

Both full commands execute five epochs / 50 updates, per-epoch losses and adapters,
base/final test generation, integrity checks and fresh-process final reload. They require
the pinned local model and frozen data; no automatic download is authorized by these configs.
The reference config defaults to FP32; the explicit BF16 override reproduces the lower-memory
completed configuration. `configs/sft_debug.json`, `sft_local.json` and `sft_local_40.json`
remain original reference configurations. `sft_local.json` consumes all approved exports
and derives updates as `5 × ceil(N / 4)`; it does not select a fixed subset.

## Verification boundaries

Real Qwen MPS FP32/BF16 loading, checkpointing, finite gradients, updates, frozen hashes,
adapter saving/reload, losses and generation are verified. Additional AMP/CPU paths use
synthetic tensors and tiny models; real-model AMP, CUDA, M3 Max and larger input distributions
are unverified. No exact optimizer-state resume or microbatch size above one is implemented.
Small data, one seed and sampled telemetry limit inference. Lower loss and formatting
compliance do not establish visual grounding or generalization.

```sh
python -m unittest discover -s tests -v
```

## Released checkpoint

The validation-selected **BF16 epoch-4** adapter is distributed separately on
[Hugging Face](https://huggingface.co/shubha07m/vlm-time-machine-qwen3-vl-2b-lora).
It is the same adapter evaluated in the six-model benchmark, not the final epoch-5 adapter.
Its weight SHA-256 is `6a764f53d5c396ccf4dde74b70f1b4ce8d7c39070b9a988366b89e514d74c067`.
The model card documents pinned loading, source attribution and adapter licensing separately
from the MIT software. The original five-epoch experiment and its endpoint remain unchanged.
