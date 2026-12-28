# VLM Time Machine

### Down the Live Memory Lane

VLM Time Machine analyzes how real-world scenes evolve across time by combining dated photographs, visual evidence and chronological context to produce structured change descriptions.

[Quick start](#quick-start) · [Results](#results) · [Architecture](ARCHITECTURE.md) · [Documentation](#documentation)

[![Slide between actual Piegan Glacier photographs from September 2015 and September 2025, 3,652 days apart](docs/assets/glacier-demo.gif)](docs/assets/glacier-demo.png)

*Piegan Glacier, 2015 → 2025: the actual photograph slider, across 3,652 days. Photographs: USGS McKeon / NPS Lombardi, U.S. public domain. [Static view, sources and capture details](docs/showcase.md).*

> **AI-generated · fine-tuned Qwen3-VL-2B, BF16 LoRA epoch 4**\
> “Glacier appears more exposed under bright sunlight, with clearer sky and reduced overcast.”\
> September 2015 → September 2025 · 3,652 calendar days. An unverified model observation, not a scientific conclusion.

**[Run the saved-result demo](#quick-start)** · **[BF16 E4 LoRA adapter on Hugging Face](https://huggingface.co/shubha07m/vlm-time-machine-qwen3-vl-2b-lora)**

Explore chronological photographs, compare before/after views, and read explanations grounded in recorded dates. Playback and model comparison use saved results **without loading a VLM**. Environmental and glacier monitoring, seasonal vegetation assessment, urban change and longitudinal scientific observations are potential applications—not validated domain-general capabilities.

## Engineering highlights

- **Location-disjoint multimodal post-training:** Qwen3-VL-2B, **40/10/10** train/validation/test examples and **8.72M** trainable LoRA parameters. Audited assistant-only masking, frozen-base integrity checks and validation-selected **BF16 epoch 4**; strict schema validity rose **0% → 90%**.
- **Inference optimization before fine-tuning:** A separate frozen **4B** study across **201 matched pairs** reduced generation latency **52.5%**, generated tokens **50.5%**, and structural failures **81.0%** through combined prompt/output-contract redesign.
- **Memory-efficient local training:** Matched FP32/BF16 × checkpointing diagnostics measured **85.7% lower sampled peak live memory** with BF16 + checkpointing. Five epochs and 50 updates completed in **29.54 minutes** on Apple M4 Max; BF16 loading used **AMP off**.

## Results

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

The student improved normalized change-presence accuracy **50% → 80%** and exact change-type agreement **0% → 60%**, with **40.1% lower mean latency** than the teacher. The teacher retains higher micro F1 (**0.762 versus 0.500**) and class-macro F1. This benchmark has **ten partially inspected, location-disjoint examples**; human semantic scoring remains incomplete. Formatting, loss and label agreement do not establish improved general visual or temporal reasoning. [Complete six-model results and metric definitions →](docs/evaluation.md)

### Prompt and output-contract optimization

**35.65 → 16.94 seconds**, **528.00 → 261.31 generated tokens**, **58 → 11 structural failures**.
All 201 matched pairs include invalid outputs. Prompt instructions and contract changed together;
this separate frozen 4B experiment predates LoRA and does not establish semantic improvement.
[Matching policy and reproduction](docs/inference_benchmark.md).

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/inference-comparison-mobile.svg">
  <img src="docs/assets/inference-comparison.svg" alt="Matched 201-pair inference optimization: latency, generated tokens and structural failures">
</picture>

### Training memory and computation

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/training-memory-mobile.svg">
  <img src="docs/assets/training-memory.svg" alt="Four matched single-update diagnostics: FP32/BF16 with checkpointing off/on; 85.7% lower sampled peak live memory">
</picture>

Combined BF16 + checkpointing reduced sampled live memory **37.64 → 5.39 GiB**, while
update time increased **11.58 → 14.74 seconds** (**27.3%**) for the same four microbatches.
These are single-update diagnostics, not full-run peaks. The completed BF16 run's sampled
live-memory maximum was **5.71 GiB**. [Training study and convergence](docs/training.md).

### One qualitative comparison

<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/glacier-model-comparison-mobile.png">
  <img src="docs/assets/glacier-model-comparison.png" alt="Actual glacier photographs and verbatim caption excerpts from three models">
</picture>

*One selected case, not a representative performance claim. Better formatting does not make every observation correct. [Prediction provenance and limitations](docs/showcase.md).*

## Quick start

```sh
git clone https://github.com/shubha07m/vlm-time-machine.git
cd vlm-time-machine
conda env create -f environment-local.yml
conda activate vlm-time-machine
python scripts/demo.py
```

Open **http://127.0.0.1:7860**. The command downloads and verifies the **0.93 MB**
[sample bundle](demo/samples-v2.zip), installs it separately under `.demo-data/v2`, and
launches the existing application. **No model weights, Hugging Face token, GPU or MPS are
required.** Time Machine provides playback/slider controls; Model comparison reads saved
responses. The seven photographs from Piegan Glacier, Lincoln Memorial and Acadia are selected demonstrations,
not representative benchmark evidence. [Sample credits and provenance](demo/SOURCES.md).

Offline alternative: `python scripts/demo.py --bundle demo/samples-v2.zip`.
Private collections remain separate: `python scripts/app.py --data-root /path/to/data`.
A fresh clone excludes the full collection, approvals, weights, adapters and evaluation
runs; launching `app.py` without supplied data still shows an empty state.

## Documentation

| Guide | Contents |
|---|---|
| [User guide](docs/user_guide.md) | Setup, collection, inference, reviewer, training and application commands |
| [Architecture](ARCHITECTURE.md) | Data flow, module boundaries, provenance and execution lifecycle |
| [Training](docs/training.md) · [Contract](docs/training_contract.md) | Completed optimization/SFT study; input, masking and approval safeguards |
| [Evaluation](docs/evaluation.md) | Registry, metrics, six-model results, report reproduction and comparison UI |
| [Inference benchmark](docs/inference_benchmark.md) | Separate 201-pair schema-optimization experiment |
| [Visual credits](docs/showcase.md) | Demonstration provenance, limitations and third-party attribution |

### Scope and product direction

VLM Time Machine is a research and engineering prototype demonstrating temporal visual analysis, multimodal post-training and resource-efficient local execution. A natural product extension is to let users upload photographs, optionally provide dates and contextual metadata, and explore AI-generated change descriptions through an interactive timeline. The current model was adapted using 40 training examples; broader validation across diverse scenes and incomplete metadata is necessary before dependable general-purpose use.

Verified on local Apple MPS; CUDA compatibility is unverified. Results use a small dataset and one seed. Copyright © 2026 Shubhabrata Mukherjee, original project code and documentation. Licensed under [MIT](LICENSE). Third-party assets retain their own rights; see [authorship and attribution](AUTHORSHIP.md).
