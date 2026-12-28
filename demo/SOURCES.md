# Three selected demonstrations — v2

These are selected demonstrations, **not a representative benchmark or a training dataset**.
Seven original photographs provide five forward comparisons, each with saved Base 2B,
BF16 LoRA epoch-4 student and Teacher 4B responses. No inference runs in the demonstration.
The demo uses **Context + timing ON/ON**; private collections retain context ablation controls.
No human-approved targets, review records or full experiment logs are distributed.

## Piegan Glacier: September 2015 → September 2025

Recorded dates: 2015-09-14 and 2025-09-13, 3,652 calendar days.
Photographs: **USGS Lisa McKeon (2015)** and **NPS Lombardi (2025)**.
[NPS image-specific source and credits](https://www.nps.gov/glac/learn/nature/glacier-repeat-photos.htm).
These agency-authored photographs are U.S. public-domain works. Source pixels and embedded
credits are unchanged; application display resizes them. No agency endorsement is implied.

The existing three common-BF16 comparison responses, original timeline teacher analysis,
photographs and chronology are unchanged from v1. The timeline's archived teacher result
used FP16/seed 0; it is separate from the common-BF16 comparison responses. Vegetation
labels and glacier advance/retreat claims remain questionable: lighting, snow and framing
differ; no scientific retreat measurement is established. The README hero is unchanged.

## Lincoln Memorial: 1915 → 1917

Photographs: **Library of Congress, Prints & Photographs Division, Harris & Ewing**,
[LC-DIG-hec-07003](https://www.loc.gov/item/2016866919/) and
[LC-DIG-hec-07379](https://www.loc.gov/item/2016867126/).
Both item records state no known publication restrictions; the
[collection policy](https://www.loc.gov/collections/harris-ewing/about-this-collection/)
records expired restrictions and copyrights. Source photographs are unchanged.

Capture dates have **year precision**, not known January 1 capture days. The application
shows the resulting interval bounds. Viewpoints differ; alignment remains approximate,
and the slider does not register the photographs. The two-image curated sequence is used,
not the larger location collection.

Model errors remain visible: Base 2B contradicts itself about construction completion dates;
Base and student assign questionable vegetation labels. The teacher identifies construction
change. Captions and interpretation text are verbatim, not historical fact-checks.

## Acadia National Park: March 19 → 21, 2007

Three photographs: **PhenoCam Network; Camera images from Acadia National Park are
provided courtesy of the National Park Service Air Resources Program.**
[Source/site](https://phenocam.nau.edu/webcam/sites/acadia/) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[Official imagery policy](https://phenocam.nau.edu/webcam/fairuse_statement/).

Original sequence indices 4, 5 and 6 have day-level captures 2007-03-19, 2007-03-20 and
2007-03-21. Camera-clock uncertainty is retained. All three comparisons are included:
19→20, 20→21 and non-adjacent 19→21. Original image bytes are unchanged; display resizes them.
Base and teacher label vegetation change on 20→21, while the student reports no discernible
change. Small brightness/color differences do not establish vegetation growth.

Data were provided by the PhenoCam Network. We acknowledge its support from the
Northeastern States Research Cooperative, NSF, USDA LTAR, NEON/Battelle, DOE and
Oak Ridge/UT-Battelle, NPS Inventory and Monitoring, USA National Phenology Network,
and USGS North Central Climate Science Center. See the policy for full acknowledgments.
Imagery methods: [Richardson et al., 2018](https://doi.org/10.1038/sdata.2018.28).
No PhenoCam, agency, photographer or funder endorsement is implied.

## Prediction provenance and rights boundaries

The bundle contains five timeline analyses and **15 completed comparison responses**.
Three Piegan comparison responses were reused; the other 12 were generated solely to
complete this demo, with pinned Qwen3-VL-2B/4B, MPS BF16, SDPA, seed 42, greedy decoding,
65,536–262,144 pixel bounds, 1,800 maximum tokens and the unchanged temporal-v4 harness.
The student is the original validation-selected BF16 epoch-4 adapter. No training occurred.

All **15/15 inferences are completed**; **14/15 normalized responses satisfy Schema 3**.
The one accepted exception is the original Piegan Base 2B response: its temporal
interpretation has 208 characters against the 200-character limit. It remains readable
and explicitly invalid; its glacier-advance claim is unsupported by the available evidence.
One same-settings recheck reproduced it exactly; no replacement or repair was made.

Raw responses are preserved, including Markdown fences and semantic errors. The existing
normalized view removes only unambiguous enclosing fences/whitespace; it does not repair
content. Validation status remains explicit. Human semantic scores remain unscored.
`DEMO_FILES.json` records file hashes; `DEMO_PROVENANCE.json` records source selections and
response identities. New timeline envelopes express filesystem locations relative to the
public data root; their source hashes and untouched model-visible prompts/responses remain
recorded. Full original records, Harvard Forest data and benchmarks remain private and unchanged.
The software MIT license does not relicense photographs or pretrained models.
