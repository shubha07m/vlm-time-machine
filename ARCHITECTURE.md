# System architecture

VLM Time Machine separates recorded observations, model-generated interpretation and
human judgment. Saved-result browsing runs on CPU; model execution is explicit and offline.

```mermaid
flowchart TD
    P[Photographs and source provenance] --> C[Collection registry and dated sequences]
    C --> T[Deterministic calendar context]
    T --> I[Pinned VLM inference]
    I --> S[Strict Schema 3 results]
    S --> A[Interactive timeline and comparison slider]
    S --> R[Human supervision review]
    R --> D[Approved location-disjoint exports]
    D --> F[Frozen experiment snapshot]
    F --> L[Isolated multimodal LoRA training]
    L --> K[Epoch adapters and validation losses]
    K --> E[Unified evaluation: model and dataset registries]
    F --> E
    E --> B[Immutable predictions, metrics and offline reports]
    B --> U[CPU-only model comparison and semantic review]
```

## Collection and image registry

`scripts/collect_data.py` maintains `data/collected/manifest.json` and content-addressed
photographs in `images/`. Observations preserve original source/credit, capture precision,
rights evidence, image hash and acquisition provenance. Resumable requests freeze selection;
collection does not authorize training. Physical locations group compatible observations,
while sequences describe an explicit ordered window. Files travel with the data root.

`collect_data.load_observations` resolves images and records the manifest bytes actually read.
`scripts/temporal_profile.py` computes calendar-v1 interval/duration/sampling context. Partial
or unknown dates remain uncertain; display order does not manufacture elapsed time.

## Active inference and output contract

`scripts/vlm_harness.py` owns **temporal-v4 / generated Schema 3 / envelope 4**. A response
contains only `transitions`; each adjacent transition has the following required fields:

| Field group | Fields |
|---|---|
| Image identity | `from_image_id`, `to_image_id` (opaque I01/I02 aliases) |
| Evidence and suitability | `evidence`, `suitability`, `limitation_tags`, `persistent_elements` |
| Observed change | `change_present`, `change_types` |
| Interpretation | `temporal_interpretation`, `uncertainty`, `caption` |

The validator enforces endpoints, field limits, enums and cross-field consistency.
For example, unsuitable requires indeterminate change and no persistent elements;
no/indeterminate requires an empty change-type set. The harness is authoritative;
[the training contract](docs/training_contract.md) fixes input/target provenance.

`scripts/vlm_adapter.py` supplies the shared Qwen processor, pinned local checkpoint,
backend/dtype and optional PEFT adapter loading. Image bounds remain 65,536–262,144
pixels per image. `infer.py` runs explicit inference; `infer_campaign.py` resumes
bounded collection campaigns. Results retain raw output, validation, exact prompts,
checksums, generation settings and timing. Reference answers never enter generation.

`scripts/result_reader.py` translates result envelopes for consumers. The active product
selects valid **Schema 3 only**, without Schema 1/2 fallback. Historical parsers and
schemas remain isolated research utilities for the [inference benchmark](docs/inference_benchmark.md).
Metadata and selected-window temporal profile default ON; saved ablations remain selectable.

## Human supervision and dataset boundary

`scripts/review_sft.py` uses one active candidate pool. Targets are independently editable;
original teacher responses never change. Approve validates the Schema 3 target and records
scoped rights/partition approval before automatic export through `convert_sft.py`.
Pending/rejected examples are excluded. No change [N] prepares a draft without approving;
contradictory evidence needs manual correction. Review and semantic evaluation are separate.

`scripts/prepare_sft.py` imports converter-eligible candidates deterministically;
physical-location assignments and existing approvals are preserved. `sft_dataset.py`
revalidates source, image and target hashes, prompt parity, aliases and split isolation.
At training start it freezes approved JSONL and provenance in a new run directory.
The completed controlled study uses the immutable 40/10/10 snapshot, not mutable live exports.

## Multimodal SFT and model lifecycle

`scripts/train_sft.py` uses explicit PyTorch and PEFT. Only the 196 language projection
modules receive rank-8 LoRA; all 625 original parameter tensors, vision and mergers remain
frozen. The complete approved assistant JSON and terminator receive causal CE; prompts,
images and padding are masked. Each microbatch backpropagates independently, with losses
weighted by the accumulation group's supervised-token count. Incomplete groups use their
actual denominator. Seeded epoch shuffling, per-epoch validation and adapter-only saves
are shared across the T0 and five-epoch schedules.

With `isolate_training_process=true`, baseline evaluation exits before a fresh training
worker loads the original base. Final evaluation always reloads the adapter in another
process. No overlapping model lifetimes or T0 adapter initialization occurs. Epoch 5 is
the predetermined endpoint; BF16 E4 and FP32 E3 are separately identified validation selections.

`scripts/sft_runtime.py` centralizes precision, synchronization, cache cleanup, telemetry and
resource guards. Model-loading `dtype` is independent of `mixed_precision` autocast.
Measured runs use FP32 or BF16 loading with **AMP off** and non-reentrant gradient checkpointing.
LoRA/optimizer state and CE stay FP32. Input gradients and dropout RNG are preserved;
training generation cache is disabled. Telemetry flushes incrementally and reports sampled
MPS live/driver maxima and available-RAM/disk minima, not exact hardware peaks. Guards cannot
preempt a native kernel. CPU/tiny-model tests cover additional precision paths; real CUDA
execution and real-model AMP remain unverified. [Mechanics and measurements](docs/training.md).

## Unified evaluation and prediction identity

| Module | Responsibility |
|---|---|
| `benchmark_registry.py` | Resolve config entries; verify pinned base/adapter tensors and frozen dataset |
| `benchmark.py` | Sequential fresh workers, compatible reuse, incremental predictions and resume |
| `benchmark_metrics.py` | Shared strict/normalized parser calls, classification and efficiency aggregation |
| `benchmark_report.py` | Offline HTML, JSON/CSV, PNG/SVG and per-example failure analysis |
| `benchmark_ui.py` | Read-only prediction comparison; separate append-only human semantic reviews |
| `evaluate.py` | Training-run scoring reused by the unified evaluator |

`configs/evaluation.json` registers six models and one frozen ten-pair dataset. Adding a
compatible Qwen checkpoint/adapter is principally a registry change; other model families
and external dataset adapters are not implemented. Inference precision is recorded separately
from training precision. All six completed benchmark entries use common BF16 inference.

A cache request fingerprints model revision/files, adapter tensors, dtype/backend, software,
ordered image hashes, exact prompt/context, preprocessing, decoding and dataset identity.
Incompatible reuse is rejected. Per-example predictions are immutable and atomically saved;
resume skips completed attempts. Failed attempts stay visible. Reports are content-addressed
revisions and do not overwrite earlier summaries. Advisory execution locks serialize this
runner, not unrelated processes.

Strict evaluation preserves the response. Normalization removes only unambiguous enclosing
Markdown fences/whitespace before the same validator. It never repairs content or changes
production acceptance. All-attempt metrics count invalid predictions as abstentions; valid-only
metrics expose their smaller denominators. Undefined scores are null. Human 0/1/2 scores
remain null until reviewed. [Definitions and complete results](docs/evaluation.md).

## Application and storage boundaries

`scripts/app.py` serves one Gradio application: **Time Machine** and **Model comparison**.
`ui_viewer.html` implements chronological playback, thumbnails, pause/resume, crossfades
and comparison slider. Unavailable/invalid/chronology-unresolved analyses retain photographs.
Captions are explicitly AI-generated. Crossfades are display effects, not reconstructed events.

The comparison tab reads standardized evaluation artifacts only. Independent model selectors
preserve pair alignment and expose raw invalid responses, recorded dates, elapsed interval,
timing/tokens and the aggregate report. Changing selectors never loads a model. Human semantic
reviews are saved under the benchmark, never in training approvals.

All paths resolve relative to `--data-root` / `VLM_DATA_DIR`. Photographs, approvals, frozen
snapshots, raw inference/benchmark artifacts, adapters and local technical PDFs are excluded
from Git. Public documentation assets contain only verified measurements and specifically
attributed, redistribution-eligible visual excerpts. [Operational guide](docs/user_guide.md).
