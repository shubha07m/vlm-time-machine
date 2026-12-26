# VLM Time Machine

### Down the Live Memory Lane

VLM Time Machine analyzes how real-world scenes evolve across time by combining dated photographs, visual evidence and chronological context to produce structured change descriptions.

[Quick start](#quick-start) · [Results](#results) · [Architecture](ARCHITECTURE.md) · [Documentation](#documentation)

[![Slide between actual Piegan Glacier photographs from September 2015 and September 2025, 3,652 days apart](docs/assets/glacier-demo.gif)](docs/assets/glacier-demo.png)

*Piegan Glacier, 2015 → 2025: the actual photograph slider, across 3,652 days. Photographs: USGS McKeon / NPS Lombardi, U.S. public domain. [Static view, sources and capture details](docs/showcase.md).*

> **AI-generated · fine-tuned Qwen3-VL-2B, BF16 LoRA epoch 4**\
> “Glacier appears more exposed under bright sunlight, with clearer sky and reduced overcast.”\
> September 2015 → September 2025 · 3,652 calendar days. An unverified model observation, not a scientific conclusion.

Explore chronological photographs, compare before/after views, and read explanations grounded in recorded dates. Playback and model comparison use saved results **without loading a VLM**. Environmental and glacier monitoring, seasonal vegetation assessment, urban change and longitudinal scientific observations are potential applications—not validated domain-general capabilities.

## Engineering highlights

- **Multimodal post-training:** A **40/10/10 location-disjoint experiment**, **8.72M trainable LoRA parameters**, assistant-only supervision and validation-based checkpoint selection. Base → BF16 E4 strict schema validity: **0% → 90%** on ten test examples.
- **Memory-efficient local training:** **85.7% lower sampled peak live memory** in matched single-update diagnostics. BF16 + checkpointing completed **five epochs / 50 updates in 29.54 minutes** on Apple M4 Max, with isolated execution and resource safeguards; AMP stayed off.
- **Reproducible evaluation:** **Six model/checkpoint entries, 60 completed attempts**, standard classification metrics, provenance-aware caching, automated reports and interactive comparison. BF16 E4 mean inference latency was **40.1% lower** than Teacher 4B under common settings.

## Results

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/training-memory-mobile.svg">
  <img src="docs/assets/training-memory.svg" alt="Four matched single-update memory measurements; combined reduction 85.7%">
</picture>

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/training-convergence-mobile.svg">
  <img src="docs/assets/training-convergence.svg" alt="BF16 training and validation losses from the original base through five epochs">
</picture>

The collection contains **234 photographs across 25 places**, with **190/209 structurally valid Schema 3 transitions**. An independent [inference-optimization study](docs/inference_benchmark.md), conducted before model fine-tuning, found **52.5% lower mean generation latency** across 201 matched pairs. Prompt and output contract changed together; this is separate from SFT.

### Common-BF16 model benchmark

| Metric | Base 2B | BF16 SFT E4 | Teacher 4B |
|---|---:|---:|---:|
| Strict Schema 3 validity | 0% | 90% | 80% |
| Normalized Schema 3 validity | 70% | 90% | 80% |
| Change-presence accuracy | 50% | 80% | 70% |
| Exact change-type agreement | 0% | 60% | 60% |
| Change-type micro F1 | 0.105 | 0.500 | 0.762 |
| Change-type class-macro F1 | 0.061 | 0.333 | 0.528 |
| Mean inference latency | 7.94 s | 10.75 s | 17.93 s |

Classification uses **normalized all-attempt** scoring: normalization removes only enclosing Markdown fences and whitespace; strict scoring leaves responses unchanged.

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/prediction-performance-mobile.svg">
  <img src="docs/assets/prediction-performance.svg" alt="Three models on ten examples each: strict schema validity, normalized change-presence accuracy and exact change-type agreement">
</picture>

The teacher retains higher micro and class-macro F1. This benchmark has **ten partially inspected, location-disjoint examples**; human semantic scoring remains incomplete. Formatting, loss and label agreement do not establish improved general visual or temporal reasoning. [Complete six-model results and metric definitions →](docs/evaluation.md)

### One qualitative comparison

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/glacier-model-comparison-mobile.png">
  <img src="docs/assets/glacier-model-comparison.png" alt="Actual glacier photographs and verbatim caption excerpts from three models">
</picture>

*One selected case, not a representative performance claim. Better formatting does not make every observation correct. [Prediction provenance and limitations](docs/showcase.md).*

## Quick start

From a fresh clone:

```sh
git clone --branch dev https://github.com/shubha07m/vlm-time-machine.git
cd vlm-time-machine
conda env create -f environment-local.yml
conda activate vlm-time-machine
python scripts/app.py --port 7860
```

Open **http://127.0.0.1:7860**. Use **Time Machine** for playback or **Model comparison** for compatible saved benchmarks. The clone contains code and documentation, **not private datasets, cached weights, adapters or evaluation artifacts**. Without supplied data the application shows an empty state. An authorized collection can be selected with `--data-root /path/to/data`; saved-result browsing needs no model checkpoint.

## Documentation

| Guide | Contents |
|---|---|
| [User guide](docs/user_guide.md) | Setup, collection, inference, reviewer, training and application commands |
| [Architecture](ARCHITECTURE.md) | Data flow, module boundaries, provenance and execution lifecycle |
| [Training](docs/training.md) · [Contract](docs/training_contract.md) | Completed optimization/SFT study; input, masking and approval safeguards |
| [Evaluation](docs/evaluation.md) | Registry, metrics, six-model results, report reproduction and comparison UI |
| [Inference benchmark](docs/inference_benchmark.md) | Separate 201-pair schema-optimization experiment |
| [Engineering history](PROGRESS.md) · [Visual credits](docs/showcase.md) | Completed experiments, failures, evidence and attribution |

### Scope and product direction

VLM Time Machine is a research and engineering prototype demonstrating temporal visual analysis, multimodal post-training and resource-efficient local execution. A natural product extension is to let users upload photographs, optionally provide dates and contextual metadata, and explore AI-generated change descriptions through an interactive timeline. The current model was adapted using 40 training examples; broader validation across diverse scenes and incomplete metadata is necessary before dependable general-purpose use.

Verified on local Apple MPS; CUDA compatibility is unverified. Results use a small dataset and one seed. Copyright © 2026 Shubhabrata Mukherjee, original project code and documentation. Third-party assets retain their own rights. [Authorship and license status](AUTHORSHIP.md).
