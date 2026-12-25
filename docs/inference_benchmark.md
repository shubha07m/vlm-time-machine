# Less repetition, cheaper inference

**Inference optimization before model fine-tuning:** changing the prompt and output contract reduced
measured generation cost and improved structural compliance for a frozen 4B VLM.
No student adapter is involved in this comparison. These results remain independent
of subsequent SFT success or failure.

[Project overview](../README.md) · [Architecture](../ARCHITECTURE.md) · [Training evidence](training.md)

![Matched generation cost and structural validity](assets/inference-comparison.svg)

## Why change the contract?

Schema 2 repeated image references and evidence across parallel arrays for persistent
elements, changes, suitability, captions and a window-wide temporal interpretation.
This cost output tokens and created more opportunities for malformed JSON, wrong keys
and inconsistent references. The application already knew IDs, dates and versions.

Schema 3 groups each adjacent pair into one `transitions` object: image-linked evidence,
suitability/limitations, persistent elements, change presence/types, concise temporal
interpretation, uncertainty and caption. Bookkeeping stays in the result envelope.
Field semantics and text limits are simpler; no separate transformation-category head
is requested. The frozen contract is [documented here](../ARCHITECTURE.md#active-inference-and-output-contract).

**Instructions and contract changed together.** This is neither a randomized experiment
nor an isolated field-count ablation. Structural validity does not measure visual
truth, reasoning quality, or semantic usefulness.

## Original matched three-pair check

The existing Harvard Forest, Acadia and admixpasture comparisons used the same images,
Qwen3-VL-4B checkpoint, MPS FP16 backend and generation settings. Both outputs were
valid for all three pairs.

| Mean per pair | Schema 2 | Schema 3 | Reduction |
| --- | ---: | ---: | ---: |
| Generation latency | 40.660918 s | 15.275073 s | 62.433% |
| Generated tokens | 589.666667 | 256.333333 | 56.529% |
| Input tokens | 1,975.333333 | 1,756.333333 | 11.087% |

The new responses are `episode015b-{train,validation,test}.json`; the existing
`data/inference/schema3_migration/comparison.json` records this experiment. The script
recomputes these figures from the actual nominated response files, rather than trusting
rounded numbers in that report. These three pairs also occur in the larger population
below; the evidence sets are **not independent replications**. Three successful responses
alone cannot establish collection-wide reliability.

## Retrospective matching policy

Input ledgers, relative to the data root:

- `inference/campaigns/episode014/summary.json` — historical Schema 2.
- `inference/campaigns/schema3-collection/summary.json` — Schema 3.

For each ordered canonical pair, use the original ledger-nominated job, including
invalid results. If no job exists, use the ledger's explicitly nominated reused result.
A duplicate nomination is resolved by attempt before reuse, then earliest recorded
start time and filename. Never select by output quality, validity or speed.
There were **no duplicate nominations** in these ledgers. Attempt-file checksums
are verified against the ledger. Reuse entries name a file but do not bind its original
content hash; the retrospective report computes and retains its present SHA-256.

Each accepted pair requires equality of:

1. Ordered canonical image IDs and recorded SHA-256, byte size and dimensions, verified
   against actual local images. All **230 image identities** represented in the matched
   population pass; the remaining four collection images are outside this population.
2. Full model identity, requested/resolved revision and adapter implementation identity;
   runtime LoRA identity must match if present. Neither campaign uses LoRA.
3. Metadata/profile condition, capture records, location, full/window temporal profiles
   and their deterministic provenance.
4. Generation settings: seed, token cap, sampling/cache settings, attention, backend,
   dtype, image count and processor pixel bounds; actual image grids and tensor shapes.
5. Complete saved runtime provenance, including Python/dependency versions, platform,
   architecture, MPS fallback and CUDA metadata. Missing required fields fail visibly;
   provenance mismatches are excluded and reported, not silently relaxed.

Common model: `Qwen/Qwen3-VL-4B-Instruct`, revision
`ebb281ec70b05090aa6165b016eac8ec08e71b17`, `qwen3_vl` adapter version 1, MPS FP16,
SDPA, two RGB images, 65,536–262,144 pixels, seed 0, greedy generation, 1,800-token cap,
cache ON. Stored temperature 0.7/top-p 0.8 are inactive under greedy decoding.
Python 3.12.12 / torch 2.9.1 / Transformers 4.57.3 are identical.

The recorded hardware fields agree: `macOS-26.6.2-arm64-arm-64bit`, `arm64`, MPS.
Project continuity identifies the local M4 Max. The files do **not** record a machine
serial, instantaneous load, thermal/power state or a synchronized hardware experiment;
matching does not establish equality of those unrecorded conditions.

## Matched results: 201 pairs

Both ledgers nominate the same **201/209** pairs. All 201 pass recorded-provenance
matching; none is excluded for a pair/provenance mismatch. Eight adjacent pairs were
skipped in each campaign because chronology was unresolved. Outside the nominated
population, **23 result files and one demo-review report** are excluded; the generated
report lists every filename and its reason. They include other context conditions,
older contracts/windows and non-nominated attempts. No later favorable response replaces
an original attempt. Raw invalid outputs remain part of every cost denominator.

| Measure | Schema 2 | Schema 3 |
| --- | ---: | ---: |
| Strict JSON valid | 148/201 (73.63%) | 201/201 (100%) |
| Schema-specific structural validity | 143/201 (71.14%) | 190/201 (94.53%) |
| Structural failures | 58/201 (28.86%) | 11/201 (5.47%) |
| Total input tokens | 394,036 | 350,017 |
| Mean / median input tokens | 1,960.38 / 1,952 | 1,741.38 / 1,733 |
| Total generated tokens | 106,127 | 52,523 |
| Mean / median generated tokens | 528.00 / 536 | 261.31 / 260 |
| Total generation time | 7,166.575693 s | 3,404.313148 s |
| Mean / median generation latency | 35.654605 / 35.954284 s | 16.936881 / 16.742627 s |

Paired **new minus old** differences: latency mean **−18.717724 s**, median
**−19.011307 s**; generated tokens mean **−266.686567**, median **−269**;
input tokens mean/median **−219**. Median differences are computed per pair, not by
subtracting marginal medians. Aggregate reductions: **52.497%** latency, **50.509%**
generated tokens, **11.171%** input tokens. Failure rate falls **81.034% relatively**,
from 58 to 11 failures on an identical denominator (23.38 percentage points).

| Schema 2 → Schema 3 | Count |
| --- | ---: |
| Valid → valid | 134 |
| Invalid → valid | 56 |
| Valid → invalid | 9 |
| Invalid → invalid | 2 |

![Histograms of paired latency and token differences, with all four validity outcomes](assets/inference-paired.svg)

Both histograms include all 201 pairs, including invalid responses. Differences are
Schema 3 minus Schema 2: negative values mean lower generation cost. Solid lines mark
zero change; dashed lines mark the paired medians (−19.011307 seconds and −269 tokens).
The compact matrix retains all four structural-validity outcomes, including regressions.

### Sensitivity: original new attempts in both campaigns

The 201 pairs comprise **185 attempt/attempt**, **13 reuse/attempt**, **2 attempt/reuse**
and **1 reuse/reuse**. Reused records had already passed validation; this can bias the
all-nominated population. Restricting to the 185 originally scheduled new attempts in
both campaigns avoids those reused records without filtering by outcome:

| Measure | Schema 2 | Schema 3 |
| --- | ---: | ---: |
| Strict JSON valid | 132/185 | 185/185 |
| Structural validity | 127/185 (68.65%) | 174/185 (94.05%) |
| Failures | 58 | 11 |
| Input tokens, total / mean / median | 362,865 / 1,961.43 / 1,952 | 322,350 / 1,742.43 / 1,733 |
| Generated tokens, total / mean / median | 97,707 / 528.15 / 534 | 48,574 / 262.56 / 262 |
| Generation seconds, total / mean / median | 6,627.172098 / 35.822552 / 36.051340 | 3,155.767898 / 17.058205 / 16.898627 |

Paired latency difference: mean **−18.764347 s**, median **−19.035153 s**;
output-token difference: mean **−265.583784**, median **−266**; input difference
**−219** for every pair. Latency/output reductions are **52.381% / 50.286%**.
Transitions: **118 valid→valid, 56 invalid→valid, 9 valid→invalid, 2 invalid→invalid**.
The relative failure-rate reduction remains **81.034%**.

## Collection-wide operational comparison

These are **different attempt populations**, not the paired experiment above.
Both start from the same 209 adjacent transitions and eight chronology skips.

| New campaign attempts only | Schema 2 | Schema 3 |
| --- | ---: | ---: |
| Attempts | 187 | 198 |
| Valid / invalid | 129 / 58 | 187 / 11 |
| Structural validity | 68.984% | 94.444% |
| Previously valid results reused | 14 | 3 |
| Runtime errors | 0 | 0 |
| Generation seconds | 6,710.196224 | 3,358.487928 |
| Input tokens | 366,841 | 344,748 |
| Generated tokens | 98,923 | 51,754 |
| Model-load seconds, one session | 4.194582 | 5.621340 |
| Recorded session elapsed seconds | 6,726.869870 | 3,378.773886 |

Generation time is the sum of saved per-response `inference_seconds`; it excludes
model loading and campaign bookkeeping. Session elapsed time includes more than
generation and is not substituted for it. Reused results contribute no new generation
to these campaign totals. The script recomputes attempt totals from result files and
asserts agreement with the saved summaries, including counts and denominators.

## Actual failure cases

- `episode014-399e174f79b48a824a0d.json` (Acadia, March 19→20, 2007): the raw
  Schema 2 response contains an invalid control character at line 33, column 12.
  Its Schema 3 counterpart is valid. Across the matched population, 53 old outputs
  fail strict JSON parsing and five more fail schema validation.
- `schema3-collection-7d295c4cc45ea14f1ae1.json`: valid JSON violates the rule
  that an unsuitable comparison must have indeterminate change and no persistent
  elements. The old response was structurally valid: this is a regression, not a
  successful migration. All 11 new failures hit this consistency rule.
- A structurally valid Harvard March→June 2026 caption describes the interval as
  summer. Other valid outputs make questionable viewpoint/vegetation claims.
  Structural compliance alone does not certify season labels, grounding or causation.

The report retains filenames, hashes, validity/error fields and measured costs for
both members of every pair. Original raw responses remain unchanged in `data/inference/`.

## Reproduce without a model

With the existing authorized data root and pinned local environment:

```sh
conda activate vlm-time-machine
python scripts/inference_benchmark.py
# Optional: regenerate the two documentation figures from that same analysis.
python scripts/inference_benchmark.py --plots docs/assets
python -m unittest tests.test_inference_benchmark -q
```

Default output: `data/benchmarks/schema-optimization.json` (Git-ignored). Use
`--data-root PATH`, `--old-campaign PATH`, `--new-campaign PATH`, and `--output PATH`
for other saved ledgers. Campaign paths are relative to the data root. The script is
small, deterministic and read-only with respect to source artifacts; no network,
model load, generation, teacher repair or training occurs. Plot values come directly
from the report's matched aggregate. A fresh clone excludes the private raw collection
and campaign files, so reproducing these exact numbers requires that data root.

## Interpretation limits

This is one collection, one checkpoint and recorded local runtime configuration.
Pairs share locations and photographs; observations are not independent random samples.
No significance test, external benchmark, VLM judge or semantic-quality score is claimed.
Schema-specific validators enforce different contracts. The prompts are intentionally
different, historical hardware telemetry is incomplete, and reused outputs are selected
for prior validity. The 185-pair sensitivity analysis addresses reuse, not every confound.
The evidence supports cheaper saved generation and better structural compliance here.


## Relationship to the SFT benchmark

This study compares output contracts on **201 retrospective matched 4B image pairs**
and separately reports collection-campaign operations. Its historical FP16 inference
and prompt/contract changes are distinct from the ten-example, common-BF16
[post-training model comparison](evaluation.md). Neither population is pooled with the
other. The 201-pair counts and all plotted values were reproduced from saved artifacts
during the documentation audit; no inference was rerun.
