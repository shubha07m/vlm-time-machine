# VLM Time Machine

### Down the Live Memory Lane

**See how real places change over time—with dated photographs and AI-generated visual explanations.**

[Explore the app](#quick-start) · [Measured results](docs/inference_benchmark.md) · [User guide](docs/user_guide.md) · [Engineering history](PROGRESS.md)

![Actual Harvard Forest application: chronological playback, dated photographs and before/after comparison](docs/assets/time-machine.gif)

*Harvard Forest, March–June 2024. Real photographs, saved model output and actual browser interaction.*
[Static view](docs/assets/time-machine.png) · [Image credits and capture details](docs/showcase.md)

## Explore a place through time

- **Follow the photographs.** Browse dated observations, thumbnails and chronological playback.
- **Compare visible changes.** Drag between two views; inspect evidence and comparison limitations.
- **Put changes in context.** Recorded dates and computed intervals inform the model's explanation.
- **Play it locally.** The application reads saved analyses—ordinary playback loads no VLM.

The collection spans seasonal forests, environmental observations, glaciers and landmarks.
These are real examples, not evidence of domain-general expertise. AI explanations can be wrong;
uncertainty and source attribution remain visible.

## Measured engineering results

| Evidence | Verified result | What it establishes |
| :--- | :--- | :--- |
| **Matched inference, 201 pairs** | Mean generation **35.65 → 16.94 s**; output **528.00 → 261.31 tokens** | 52.5% lower latency, 50.5% fewer generated tokens |
| **Structural reliability, same 201 pairs** | **143 → 190** schema-valid responses; **58 → 11** failures | 81.0% lower failure rate; includes invalid outputs |
| **Original matched pilot, 3 pairs** | **40.66 → 15.28 s**, **589.67 → 256.33 tokens** | Small controlled-input efficiency check |
| **Collection-wide campaigns** | Schema 2: **129/187** valid; Schema 3: **187/198** valid | Separate operational populations; 69.0% → 94.4% validity |
| **Current product collection** | **234 photographs · 25 places · 190/209** analyzed transitions | Schema 3 only; 11 invalid and 8 chronology-unresolved |
| **Local multimodal LoRA T0** | **2B student · 5 MPS FP32 updates · 8,716,288 trainable parameters** | Real updates, frozen-weight integrity and fresh-process adapter reload |

**[Read the reproducible inference benchmark →](docs/inference_benchmark.md)**

The matched comparison uses the same recorded checkpoint, image identities/checksums,
context and generation settings. Prompt instructions and output contract changed together.
It is retrospective, includes reused attempts, and is not a semantic-quality evaluation.

T0 improved structural compliance on its one held-out answer, but still predicted the
wrong change type. Its 1/1/1 split establishes working training mechanics, **not generalization**.
[Training measurements and implementation](docs/training.md).

## How it works

```mermaid
flowchart TB
  subgraph product[Explore]
    direction LR
    P[Photographs + capture metadata] --> T[Temporal context]
    T --> V[Saved VLM analysis]
    V --> U[Interactive Time Machine]
  end
  subgraph learning[Review and learn]
    direction LR
    R[Human review + approval] --> L[Multimodal LoRA SFT]
    L --> E[Validation + evaluation]
  end
  product --> learning
```

The application computes calendar arithmetic; the model interprets visible evidence.
A strict output contract links each explanation to its ordered photograph pair.
Invalid or missing analysis leaves the photographs available, with an explicit unavailable state.

## Quick start

**Fresh clone:** code and documentation are included; datasets, saved analyses and model weights are not.
From the repository root:

```sh
conda env create -f environment-local.yml
conda activate vlm-time-machine
```

**With an existing authorized collection** at `data/`:

```sh
python scripts/app.py
```

Open **http://127.0.0.1:7860**. Choose a place, press **Play**, or select **Compare**.
For data elsewhere, add `--data-root /absolute/path/to/data`. An empty clone shows an empty state.
See the [user guide](docs/user_guide.md) for collection prerequisites, installation, inference,
review, training and troubleshooting. No model download is needed to play existing results.

## Documentation

| Start here | Read next |
| :--- | :--- |
| [User guide](docs/user_guide.md) | Setup, data paths and exact operational commands |
| [Architecture](ARCHITECTURE.md) | Implemented modules, interfaces, contracts and data flow |
| [Inference benchmark](docs/inference_benchmark.md) | Matched comparisons, failure cases, plots and reproduction |
| [Local SFT](docs/training.md) | Tensors, loss masks, LoRA, T0 measurements and evaluation |
| [Training contract](docs/training_contract.md) | Authoritative supervision and partition requirements |
| [Progress log](PROGRESS.md) | Complete chronology, experiments, failures and decisions |
| [Sources and provenance](docs/data_source_validation.md) | Collection research, rights and limitations |

## Project status

**Implemented and verified:** local interactive exploration, Schema 3 collection-wide inference,
standalone supervision review, explicit PyTorch/PEFT multimodal SFT and basic evaluation.

**Next:** prepare **100 training / 20 validation / 20 test** approved examples with disjoint
physical locations, then larger local SFT using the **2B student**. The expanded dataset and
experiment are not complete. Larger-model training and RunPod are deferred.
