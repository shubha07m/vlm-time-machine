# Showcase provenance and credits

[README](../README.md) · [Static frame](assets/time-machine.png) · [Animation](assets/time-machine.gif)

The hero is an actual Chrome capture of the local Gradio application, using the
existing `phenocam-harvard-2024` photograph group and saved Schema 3 analysis.
The main comparison is **March 15 → June 15, 2024 (92 calendar days)**. September 15
and December 15 appear only as real timeline thumbnails. No inference was run for
these assets; no photograph, caption, date or application control was invented.

## Revised Episode 018 capture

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

The policy was checked directly during Episode017: archive imagery is available under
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
