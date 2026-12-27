# Two selected demonstrations

These are inspectable examples, **not a representative benchmark or a training dataset**.
All explanations are saved AI-generated responses; no inference runs in the demonstration.
No human-approved reference targets, review records or full experiment logs are distributed.

## Piegan Glacier: September 2015 → September 2025

Recorded dates: 2015-09-14 and 2025-09-13, 3,652 calendar days.
Photographs: **USGS Lisa McKeon (2015)** and **NPS Lombardi (2025)**.
[NPS image-specific source and credits](https://www.nps.gov/glac/learn/nature/glacier-repeat-photos.htm).
These agency-authored photographs are U.S. public-domain works. Source pixels and embedded
credits are unchanged; application display resizes them. No agency endorsement is implied.

The comparison view includes the existing Base Qwen3-VL-2B, BF16 LoRA epoch-4 student,
and Qwen3-VL-4B teacher predictions from the completed common-BF16 benchmark. The timeline
uses its original saved teacher analysis. Vegetation labels and glacier advance/retreat
claims are questionable: lighting, snow and framing differ; no scientific retreat measurement
is established. Prediction text is unchanged, including invalid output.

## Harvard Forest: March → June 2024, with December context

Photographs: **PhenoCam Network / Harvard Forest EMS site**, Petersham, Massachusetts.
Dates: 2024-03-15, 2024-06-15 and 2024-12-15. March→June spans 92 calendar days.
[Original imagery/site](https://phenocam.nau.edu/webcam/sites/harvard/) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[Official imagery policy](https://phenocam.nau.edu/webcam/fairuse_statement/).

Source image bytes are unchanged; only application display is resized. The December
photograph is retained because it formed part of the original temporal context. Its adjacent
saved analysis is unavailable. Only the existing Teacher 4B response is available for
March→June, generated using FP16 loading. Do not compare its latency directly against the
common-BF16 Piegan responses. Missing student/base responses are displayed as unavailable.

Site acknowledgment: The Harvard EMS site is an AmeriFlux core site supported by the
AmeriFlux Management Project with funding by the U.S. Department of Energy’s Office of
Science under Contract No. DE-AC02-05CH11231, and part of the Harvard Forest LTER site
supported by the National Science Foundation (DEB-1237491).

Data were provided by the PhenoCam Network. We acknowledge its support from the
Northeastern States Research Cooperative, NSF, USDA LTAR, NEON/Battelle, DOE and
Oak Ridge/UT-Battelle, NPS Inventory and Monitoring, USA National Phenology Network,
and USGS North Central Climate Science Center. See the policy for full acknowledgments.
Imagery methods: [Richardson et al., 2018](https://doi.org/10.1038/sdata.2018.28).
No PhenoCam, Harvard Forest or funder endorsement is implied.

## Provenance and rights boundaries

The bundle includes five original photographs, their source/date/credit metadata,
two original Schema 3 inference envelopes, and four saved comparison responses. Exact
file hashes are in `DEMO_FILES.json`. Each comparison response records its source-file hash;
model identity, pinned base revision and available adapter hash are retained. No response
or observation is invented. Original full collection and benchmark files remain private.
The software MIT license does not relicense these photographs or pretrained models.
See [full showcase attribution](https://github.com/shubha07m/vlm-time-machine/blob/main/docs/showcase.md).
