# Demonstration assets and attribution

## Primary demonstration: Piegan Glacier

`assets/glacier-demo.gif` is an **11.00-second, 1024 × 640** recording assembled from
actual local Chrome captures. It shows the existing photograph comparison slider,
then the application's saved **BF16 SFT — E4** and Teacher 4B comparison panels.
The static fallback is [glacier-demo.png](assets/glacier-demo.png). No model was run,
UI rewritten, photograph synthesized or prediction changed for the capture.

The first five seconds use the actual `ui_viewer.html` document emitted by the running
application for Piegan Glacier. The unchanged iframe document was opened separately
for chrome-free capture: a 1.2-second earlier-photo hold, 2.9 seconds of incremental
slider motion and a 0.9-second later-photo hold. The slider is a wipe between the real
photographs, not registration or reconstructed footage. That crop excludes the ordinary
timeline's teacher caption. A direct cut then holds the actual Model comparison panel
for six seconds, showing the BF16 E4 student caption and the teacher caption. No teacher
response is presented as the student response. Captures were framed on a 1024 × 640
canvas; 31 slider states plus one comparison frame are encoded. Normal playback is
continuous; text and photo provenance are also available in this static documentation.

Pair: **2015-09-14 → 2025-09-13**, **3,652 calendar days**, source-asserted dates.
Example ID: `f7fdaef59c3fc8fbd9951000244c1fa781566bdf6fbabc3e67b60f693e7afb89`.
The prediction comes from the completed benchmark
`data/evaluation/benchmarks/20261225T201052.870986Z-97c8a670/models/bf16_e4/predictions/`;
adapter `data/training/runs/20261225T173717.824170Z-cfb4ed85/checkpoints/epoch-004`.
Training and common inference loading precision are **BF16**, with AMP off—not FP16.

The complete student caption, quoted verbatim:

> Glacier appears more exposed under bright sunlight, with clearer sky and reduced overcast.

This is an **unverified AI prediction**, not a measured glacier-retreat result. Its
`vegetation` category is questionable. The base caption claims advance; the teacher also
assigns vegetation. Differences in lighting, snow cover and framing complicate interpretation.
The showcase demonstrates the system and its inspectable limitations, not validated glacier science.

## Photograph rights and exact credits

The [NPS Glacier Repeat Photos source page](https://www.nps.gov/glac/learn/nature/glacier-repeat-photos.htm)
identifies the specific dates and credits, independently rechecked for this publication audit.

| Photograph | Credit | Original SHA-256 |
|---|---|---|
| Piegan, 2015-09-14 | USGS McKeon (Lisa McKeon appears in the image credit) | `d8d8333b4e9bd10acff8b8d4719c0c46bcb97498042d6fcf636f2ee24d3d16c7` |
| Piegan, 2025-09-13 | NPS Lombardi | `56b19fee727b026e2a7704601c70e73a0db388b9e71d09f772dba55c0cbb0512` |

These selected agency-authored photographs are U.S. public-domain works, not merely
images hosted on an agency website. [USGS copyrights and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)
distinguishes USGS-produced work from third-party material. The [NPS photo policy](https://www.nps.gov/media/photo/gallery-item.htm?gid=001E37CF-451C-478E-A1C1-8C250020BDC1&id=b075bf6e-3e12-4cad-8bdf-051937792a10)
identifies NPS-credited images without a copyright symbol as public domain. The generic
NPS disclaimer endpoint returned a server error during this audit; the indexed photo
policy and image-specific source credits support the scoped determination. Agency
logos are not reused as project branding and no agency endorsement is implied.

Both stored provider renditions are 1257 × 838 WebP. Visual assets resize them for display;
original source bytes remain unchanged. Publication rights are assessed independently
from the existing local training approvals. Other collection photographs are not cleared
for redistribution by this statement.

## Evidence figures and qualitative comparison

`assets/training-memory.svg`, `training-convergence.svg` and `quality-latency.svg` are
recomputed from saved telemetry, epoch losses and the **final completed** benchmark.
PNG companions are supplied for document rendering. Narrow-screen variants contain
the same measurements and verbatim excerpts in a readable stacked layout. The script re-scores all 60 predictions
with the existing evaluator and checks them against saved aggregate metrics:

```sh
python docs/generate_presentation.py
# Portable local evidence root / output directory:
python docs/generate_presentation.py --data-root /path/to/data --output /path/to/figures
```

`assets/glacier-model-comparison.png` is a designed evidence figure, **not an application
screenshot**: actual photographs, verbatim complete caption excerpts, original change-type
labels and strict/normalized statuses. Excerpting omits other response fields; it does
not rewrite claims. This selected illustration is not a representative aggregate sample.
All three captions are traceable to the same benchmark example ID above. The figures
contain no private filesystem path, raw dataset export or model weight.

# Showcase provenance and credits

[README](../README.md) · [Static frame](assets/time-machine.png) · [Animation](assets/time-machine.gif)

The hero is an actual Chrome capture of the local Gradio application, using the
existing `phenocam-harvard-2024` photograph group and saved Schema 3 analysis.
The main comparison is **March 15 → June 15, 2024 (92 calendar days)**. September 15
and December 15 appear only as real timeline thumbnails. No inference was run for
these assets; no photograph, caption, date or application control was invented.

## Verified Harvard Forest capture

The **17.00-second** animation was recaptured from the unchanged local application
in Chrome at a **1080×1400** viewport. The actual player was 1024 pixels wide.
A fixed crop begins at the photograph stage and ends after the timeline thumbnails,
removing the long location heading and surrounding controls. This keeps the two dates,
slider, saved caption, AI caveats, interpretation, Play/Pause control and timeline in view.
The README identifies the location above/below the asset; no UI styling was changed.

The GIF is **1024×1014**, retained at native capture resolution rather than the previous
880-pixel downsample. It uses 40 actual browser captures and a shared 256-color palette;
identical frames are coalesced to **33 encoded frames**. The static fallback is a fresh
**1024×584** crop of the same real comparison, including both dates and the AI-caption caveat.

| Segment | Encoded time | Actual UI interaction |
| --- | ---: | --- |
| Read the March/June comparison | 2.40 s | Slider at 50%; saved caption visible |
| Compare the seasonal views | 7.20 s | 20 smaller slider steps, endpoint and center holds |
| Chronological playback | 4.40 s | Original March photo, then actual crossfade to June |
| Read the June frame and caption | 3.00 s | Playback paused on the real June photograph |

The existing playback controls were set to **2.0 seconds per photograph** and a
**2.4-second crossfade**, increased from the earlier 1.0/1.6-second capture settings.
Frame durations were edited to this 17-second presentation; playback captures are
retimed to the configured 4.4-second transition segment. Crossfade remains a display
effect, not reconstructed motion between observations. No intermediate photograph,
explanation or application control was generated. Image sources, saved AI text,
attribution and the visible AI-content caveats are unchanged.

## Why this pair

The visible forest canopy changes from largely bare branches to dense green foliage;
the second view also has brighter skies. The saved caption describes those differences.
Capture dates are source assertions with day precision, not calibrated exposure times.
The camera view is broadly consistent but images are not geometrically registered.
The saved explanation remains **AI-generated and not human-verified**; showcase selection
is not approval of a training target or a semantic benchmark score.

Sperry Glacier and Eiffel Tower were also inspected in the real application. Different
viewpoints and stronger, less secure model interpretations made them poorer hero choices.
No copies of those candidate captures are retained in the repository.

## Image rights and attribution

**Photographs: PhenoCam Network / Harvard Forest EMS site**, Petersham, Massachusetts.
[Original site and imagery](https://phenocam.nau.edu/webcam/sites/harvard/) ·
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ·
[Official PhenoCam fair-use policy](https://phenocam.nau.edu/webcam/fairuse_statement/).

The policy was checked directly during the original showcase review: archive imagery is available under
CC BY 4.0, including attributed redistribution. This is the basis for these derived
README assets, independent of any local training authorization. Changes consist of
application display, comparison/crossfade, cropping, resizing and GIF quantization.
There is no claimed PhenoCam, Harvard Forest or funder endorsement.

Site acknowledgment from the saved source metadata (wording preserved):

> The Harvard EMS site is supported is an AmeriFlux core site supported by the AmeriFlux Management Project with funding by the U.S. Department of Energy’s Office of Science under Contract No. DE-AC02-05CH11231, and a part of the Harvard Forest LTER site supported by the National Science Foundation (DEB-1237491).

We acknowledge PhenoCam's network support from the Northeastern States Research
Cooperative, NSF, USDA's LTAR network, NEON/Battelle, DOE and Oak Ridge/UT-Battelle,
NPS Inventory and Monitoring, USA National Phenology Network, and USGS's North Central
Climate Science Center. See the policy for its full acknowledgment and dataset citations.
For the imagery acquisition methods: [Richardson et al., 2018](https://doi.org/10.1038/sdata.2018.28).
These assets use archived camera images, not a newly analyzed curated phenology dataset.

## Exact local source identities

All four IDs begin `phenocam-harvard_2024_` and end `-original_jpeg`:

| Middle identifier | SHA-256 of original photograph |
| --- | --- |
| `03_15_115905` | `2f1ab0bc4488814bf4d82d2faef5b7a743e8b73f2fd721b0b3871e1e787231a6` |
| `06_15_115906` | `e8cc40c98d7c2a2ca3ea253a1026833dfa89ac5e5a63cb2429805b349fdbf69e` |
| `09_15_115906` | `99e62a25768afcd2e5f9a47a130a3b2aa561a5df48ce922498717469cb9bb69f` |
| `12_15_115905` | `b5986c1e96666a6da2fb41aed25f45b9c7617d43e90e12a9c5df0219e36476c9` |

Main explanation: `data/inference/schema3-collection-0bc4e00e54e72f445728.json`.
The original photos, raw inference and other datasets remain Git-ignored.
Only the compact derived showcase and measured benchmark figures live in `docs/assets/`.


The PhenoCam policy endpoint returned Service Unavailable during this audit. The retained
Harvard assets are unchanged and retain their documented prior CC BY 4.0 rights review
and attribution; this audit does not claim a fresh successful policy fetch.


## Asset inventory

| Asset | Dimensions / format | Size |
|---|---|---:|
| `glacier-demo.gif` | 1024 × 640; 32 frames; 11.00 s | 4,801,490 bytes |
| `glacier-demo.png` | 1024 × 640 | 451,784 bytes |
| `glacier-model-comparison.png` | 1300 × 845 | 643,250 bytes |
| `glacier-model-comparison-mobile.png` | 559 × 1144 | 255,775 bytes |
| `training-memory.svg` | 864 × 336 CSS pixels; scalable | About 12 KiB |
| `training-convergence.svg` | 864 × 346 CSS pixels; scalable | About 15 KiB |
| `quality-latency.svg` | 864 × 346 CSS pixels; scalable | About 14 KiB |

Narrow-screen plot SVGs are 413 × 422 CSS pixels; PNG companions are 1080 × 420/432
(desktop) and 516 × 528 (narrow). These are alternate layouts of the same three plots,
not additional experiments. The README selects the narrow layouts below 600 pixels.
