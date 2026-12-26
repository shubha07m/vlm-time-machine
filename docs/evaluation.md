# Model evaluation and saved-prediction comparison

The benchmark runner compares pinned models against a frozen dataset, then builds an
offline report. The application's **Model comparison** tab reads these saved artifacts;
changing a model or photograph never starts inference. Human semantic reviews are
stored separately from supervision approvals.

## Run, resume and report

Use the existing environment and locally cached checkpoints. A fresh clone does not
include photographs, adapters or benchmark data. No command downloads missing models.

```sh
conda activate vlm-time-machine
# Validate every model, adapter tensor checksum, dataset, image and prompt:
python scripts/benchmark.py inspect --config configs/evaluation.json
# All six models on the registered ten-pair test set:
python scripts/benchmark.py run --config configs/evaluation.json --dataset local40_test
# An explicit subset creates its own independent benchmark:
python scripts/benchmark.py run --config configs/evaluation.json --dataset local40_test --models base_2b bf16_e4 bf16_e5
# A different inference precision also requires a new benchmark:
python scripts/benchmark.py run --config configs/evaluation.json --models base_2b --dtype float32
# Resume an existing benchmark; completed attempts are never repeated:
python scripts/benchmark.py resume --run data/evaluation/benchmarks/RUN_ID
# Regenerate all metrics, HTML, CSV and plots from raw predictions, without a model:
python scripts/benchmark.py report --run data/evaluation/benchmarks/RUN_ID
# Existing timeline and saved model comparison:
python scripts/app.py --port 7860
```

Open <http://127.0.0.1:7860> and select **Model comparison**. The dataset/run selector,
pair selector and two independent model selectors determine the displayed predictions.
Raw invalid responses remain inspectable. The aggregate report is embedded in its own
accordion. Blinding hides model labels in this view; exported files are not anonymized.
Scores use 0 incorrect, 1 partially correct, 2 correct; blank means unreviewed. For
unsupported claims, 2 means no unsupported claims. Saving requires an explicit button
click and appends a separate record. Regenerate the report to incorporate new reviews.

`--data-root /path/to/data` or `VLM_DATA_DIR` relocates data without editing algorithms.
Registry dataset/adapter/output paths are relative to that root. Run paths passed to
`--run` are ordinary filesystem paths. `run --prepare-only` validates and imports only
compatible historical predictions. `resume --models NAME --limit 1` runs at most one
pending pair for that model as a compatibility probe; the prediction is reused when
resuming. `--no-reuse` starts a new run without historical prediction reuse. Avoid using
it simply to repeat an already complete benchmark.

## Registry and execution boundary

[configs/evaluation.json](../configs/evaluation.json) contains six logical entries:
Base 2B; BF16 SFT E4/E5; FP32 SFT E3/E5; Teacher 4B. Model-loading inference dtype is
separate from the precision used during training. E5 is the original primary endpoint;
E4/E3 are evaluated validation-selected checkpoints. Teacher predictions are a reference, not truth.

The current dataset is the SHA-256-pinned test export from
`data/training/experiments/local_40_20261225T073727.815935Z/`. It contains ten pairs from
four physical locations, disjoint from training/validation locations. It is a small,
partially inspected internal benchmark, not an untouched external test. The approved
annotations are reference labels, not guaranteed visual truth.

`benchmark_registry.py` resolves local model snapshots, verifies cache blobs and all
adapter tensor hashes, and reuses `sft_dataset.load_partitions` for approved data validation.
Adding another compatible Qwen3-VL checkpoint or adapter requires a registry entry;
inference and metrics remain shared. Other model families need an inference adapter. Dataset
adapters return canonical input/target records at `DATASET_LOADERS`. Evaluation-only,
external, counterfactual and public benchmark adapters are extension points, not currently
implemented datasets. Public benchmark downloads are outside this workflow.

`benchmark.py` starts **one fresh subprocess per model**, waits for exit, then starts the
next. It reuses `Qwen3VLAdapter`, `sft_dataset.input_messages`, the exact temporal-v4 prompt
and existing processor. The reference assistant target is never sent to generation.
The default common inference configuration is BF16 loading, AMP off, MPS/SDPA, two
images at the existing 65,536–262,144 pixel bounds, greedy decoding, seed 42 and 1,800
maximum new tokens. No silent precision/backend fallback is permitted. MPS guards retain
40 GiB starting disk, 15 GiB running disk and 8 GiB available system RAM, with 0.8/0.7
allocator watermarks. Guards cannot interrupt an active native kernel or guarantee
prevention of an OS termination. Close unrelated training/inference jobs first.

Inference uses the existing backend interfaces; CUDA execution remains unverified here.
The CPU-only report/UI path never loads model weights or allocates accelerator memory.
The runner uses advisory locks to prevent overlapping benchmark workers. This cannot
coordinate an unrelated model process started outside the benchmark runner.

## Cache identity and artifacts

A prediction request fingerprints the exact model revision/cache contents, adapter file
and tensor identity, inference dtype/backend, software versions, prompt, ordered image
checksums, metadata/profile condition, preprocessing, decoding and frozen dataset hash.
Stale entries fail clearly. Historical reuse requires the same evidence and records its
source path/hash. Historical FP32 predictions are not relabeled as BF16. Predictions are
immutable per-example JSON files, atomically written and flushed; interrupted workers
resume from the first missing attempt. Failed attempts remain recorded, not silently retried.

Each `data/evaluation/benchmarks/RUN_ID/` contains:

- `manifest.json`, `resolved_config.json`, `dataset.jsonl`: frozen identities and inputs.
- `models/NAME/predictions/`: raw and normalized responses, validation, scores, timing,
  request identity and source provenance, including failures.
- `models/NAME/sessions/`: process identity, loading time, incrementally flushed resource
  telemetry, sampled summaries and exit status; worker logs are alongside the sessions.
- `human_reviews/`: optional append-only semantic reviews, separate from training data.
- `reports/CONTENT_HASH/`: metrics JSON, per-example JSON, comparison/per-class CSV,
  self-contained HTML, failure-analysis JSON and PNG/SVG figures. New report revisions preserve previous reports.
- `latest_report.json`: pointer to the current report; `status.json`: attempt/failure counts.

Open the HTML file directly without a server or network. Report regeneration re-scores
raw responses through the same parser and metric implementation. Embedded JSON and CSV
are checked against the report tables. All real benchmark artifacts are Git-ignored.

## Metric definitions and denominators

Strict scoring uses the original response and the unchanged production Schema 3 validator.
Normalized scoring removes only surrounding whitespace and an unambiguous enclosing
Markdown JSON fence. It does not repair content, missing fields, lengths or semantic
contradictions. Production acceptance remains strict. Both representations are retained.

JSON syntax, strict schema, image-reference and evidence-structure validity are distinct.
Runtime error rate includes failed attempted generations. Pending examples are listed
separately and do not count as attempts. Each classification metric is reported twice:
all attempts, and conditional on that mode's schema-valid predictions.

- Suitability: accuracy; per-class precision, recall, F1 and support; class-macro F1;
  confusion matrix over good / limited / unsuitable, with an extra invalid prediction column.
- Change presence: the same metrics over yes / no / indeterminate. The positive “yes”
  precision/recall/F1 are also explicitly exposed; indeterminate is never collapsed into no.
- Change types: exact-set accuracy; micro precision/recall/F1 from pooled TP/FP/FN;
  class-macro F1 and per-class supports for all five production categories.
- Historical conditional per-example multi-label F1 is retained under that explicit name;
  it averages valid examples and assigns empty/empty = 1. It is **not** class-macro F1.

In all-attempt classification, invalid predictions abstain: the reference label becomes
a false negative and the prediction appears in the invalid column. Invalid empty-set
predictions never earn exact-set credit. Undefined precision/recall/F1 is null / N/A.
Class-macro F1 averages classes with reference or predicted support; absent-both classes
remain listed as N/A. A valid empty/empty pair earns exact-match credit but adds no TP,
FP or FN to micro metrics. Therefore label F1 alone cannot penalize an invalid response
whose reference has no positive category: inspect validity and exact accuracy alongside it.

Human scores and rationales are separate; unreviewed remains null, never zero. No model
judge or automatic semantic score is implemented. Automated labels/loss do not establish
visual grounding, temporal reasoning or generalization.

Latency is synchronized `adapter.generate` wall time: preprocessing, device transfer,
generation and text decoding. It excludes model loading and external image-file decoding.
Output tokens per second = total generated tokens / summed measured inference seconds;
it is not decode-only throughput or time to first token. Reports include per-pair latency,
mean/median, token counts, loading time where measured, sampled live/driver memory and
available system RAM. Memory quantities are not additive. Historical worker memory also
includes loss evaluation, so it is explicitly marked as a different scope. Timings share
a scope/settings but do not control thermal state, warm-up or background activity. Greedy
decoding and a fixed seed do not guarantee bitwise identity across hardware/library versions.

## Completed six-model benchmark

Canonical completed run: `data/evaluation/benchmarks/20261225T201052.870986Z-97c8a670/`.
**60 attempts; ten per model; zero pending and zero runtime errors.** Twenty predictions
were reused only after exact provenance compatibility checks; forty were generated in
sequential fresh workers, including the bounded probes. Intermediate probe reports are
not the final evidence.

| Model | Strict / normalized Schema 3 | Suitability accuracy | Change accuracy | Exact types | Micro F1 | Class-macro F1 | Mean s | Output tokens/s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base 2B | 0% / 70% | 50% | 50% | 0% | 0.105 | 0.061 | 7.94 | 35.18 |
| BF16 E4 | 90% / 90% | 70% | 80% | 60% | 0.500 | 0.333 | 10.75 | 25.42 |
| BF16 E5 | 90% / 90% | 90% | 70% | 30% | 0.500 | 0.333 | 12.17 | 23.74 |
| FP32 E3 | 90% / 90% | 70% | 60% | 40% | 0.417 | 0.288 | 10.35 | 24.95 |
| FP32 E5 | 80% / 80% | 80% | 70% | 50% | 0.600 | 0.444 | 11.97 | 24.34 |
| Teacher 4B | 80% / 80% | 80% | 70% | 60% | 0.762 | 0.528 | 17.93 | 14.23 |

Classification uses normalized **all-attempt** scoring, denominator ten per model.
Raw JSON validity is 0/10 for Base 2B (all responses fenced), 10/10 for every other model;
normalized JSON validity is 10/10 for all six. Fence removal raises base Schema 3 validity
from 0% to 70%, but does not repair the remaining content violations.

BF16 E4 has higher exact type agreement than E5 (60% vs 30%), with equal micro/class-macro
F1 (0.500/0.333). FP32 E5 exceeds E3 on these type metrics (50% vs 40% exact; 0.600 vs
0.417 micro F1). Validation loss alone does not rank generated-answer quality. E5 remains
the original endpoint, not retroactively replaced by a selected checkpoint.
Teacher 4B matches BF16 E4 exact agreement but retains higher micro and class-macro F1.

Failures include length/endpoint violations (base, student) and unsuitable comparisons
with asserted change (teacher). Among normalized valid outputs, false-positive/false-negative
change counts are Base 2/0, BF16 E4 0/1, E5 0/2, FP32 E3 2/1, E5 0/1, Teacher 1/0;
schema-invalid attempts remain separately penalized. Reference type supports are vegetation 4,
weather/lighting 7, built environment 1, water/ice 0 and other 0. The absent classes limit
interpretation. All five human semantic dimensions remain unscored for all models.

The canonical final report (open this one, not intermediate probe reports):

```sh
open data/evaluation/benchmarks/20261225T201052.870986Z-97c8a670/reports/ee639b8f52a5b311/report.html
```

Its directory also holds `metrics.json`, `comparison.csv`, `per_class.csv`, per-example
scores, failure analysis and eleven PNG/SVG plot pairs. It is self-contained and works
offline. The same benchmark appears in the application's Model comparison selector.

Model revisions: 2B `89644892e4d85e24eaac8bacfd4f463576704203`;
4B `ebb281ec70b05090aa6165b016eac8ec08e71b17`. Frozen test SHA-256:
`f01af5450a576a8bca7bd7b5825f9bdffc8851acecfed24a53dbf95566817c6d`.
The two training run identities and validation checkpoints are recorded in
[training.md](training.md). Historical native-FP32 training predictions remain separate.

## Completed benchmark figures

These public figures contain aggregate measurements from the canonical completed
benchmark above: **60 attempts, ten per model, zero pending and zero runtime errors**.
They do not distribute test photographs, reference labels or raw prediction files.
Click a figure to inspect its full-size SVG.

[![Six-model strict and normalized structural validity](assets/benchmark-structural.svg)](assets/benchmark-structural.svg)

[![Six-model normalized all-attempt classification metrics](assets/benchmark-classification.svg)](assets/benchmark-classification.svg)

Structural compliance and classification agreement measure different properties;
neither substitutes for human assessment of visual or temporal reasoning.

[![Per-class normalized F1, with reference support and undefined cells](assets/benchmark-change-types.svg)](assets/benchmark-change-types.svg)

Each cell includes reference support. Water/ice and other have no reference or
predicted positives here, so their F1 is **N/A**, not zero. Built environment has
one reference example and zero F1 for every model; these small supports constrain
class-level conclusions.

[![Measured inference latency distribution for all ten examples per model](assets/benchmark-latency.svg)](assets/benchmark-latency.svg)

[![Normalized exact change-type agreement versus mean inference latency for six models](assets/benchmark-tradeoff.svg)](assets/benchmark-tradeoff.svg)

BF16 E4 and Teacher 4B both reach 60% exact change-type agreement; E4 has lower
mean latency, while the teacher has higher micro and class-macro F1. There is no
composite ranking or claim of general student superiority. These timing measurements
include the documented inference scope, not model loading or decode-only timing.

The aggregate figures are copied from the completed report by
`python docs/generate_presentation.py`, which first re-scores and checks all 60 saved
attempts. No inference is performed. The full local report remains Git-excluded;
these linked figures are tracked public assets.

## Design references and verification

The implementation follows small task/model/metric/report boundaries rather than importing
an evaluation framework. Relevant conventions: [LMMS-Eval task definitions](https://github.com/EvolvingLMMs-Lab/lmms-eval/blob/main/docs/guides/task_guide.md),
[VLMEvalKit inference/evaluation separation](https://github.com/open-compass/VLMEvalKit/blob/main/run.py),
[LM Evaluation Harness task filters and aggregation](https://slyracoon23.github.io/lm-evaluation-harness/task_guide/),
and [Hugging Face Evaluate metric interfaces](https://huggingface.co/docs/evaluate/a_quick_tour).
No additional package is required.

```sh
python -m unittest tests.test_benchmark -v
python -m unittest discover -s tests -v
```

Fixtures cover manually calculated metrics, malformed/fenced/schema-invalid responses,
undefined classes, empty label sets, stale-cache rejection, fresh-process resume, report
reproduction, isolated human reviews and CPU-only UI construction. The completed benchmark results are documented above; local benchmark artifacts retain
the full verification evidence.
