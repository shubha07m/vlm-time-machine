# Collection plan and fixed-pilot record

> Source research and historical collection design are preserved here. Current commands
> and environment setup live in the [user guide](user_guide.md).

The Episode 007 pilot is retained for reproducibility. Episode 010 introduced one
flat image directory and one growing registry; current commands and controls are
in the [user guide](user_guide.md#collect-or-preview) and the actual workflow is in
[ARCHITECTURE](../ARCHITECTURE.md#collection-and-image-registry).

## Current interface and storage

```sh
python scripts/collect_data.py --count 300
python scripts/collect_data.py --query "Kolkata India" --count 50
python scripts/collect_data.py --query "Park Street Kolkata Christmas" --count 20
python scripts/collect_data.py --query "India festivals" --count 100 --preview
python scripts/collect_data.py --config configs/collection_pilot.json
```

Use the unified environment from environment-local.yml. Collection itself runs on
the CPU and does not load a model. Advanced source,
scene/tag, date/sampling and budget settings live in configs/collection.json;
configs/collection_pilot.json remains unchanged. --count limits new observations,
not total dataset size. Preview requests metadata only and writes nothing. Same
command resumes its stored selection; --new-batch explicitly seeks another batch.

```text
data/
  collected/
    manifest.json
    images/                 # Flat content-addressed JPEG/WebP originals/renditions
  inference/                # Unchanged historical results plus new results
  training/                 # Created only for approved conversion
```

Root precedence is --data-root, VLM_DATA_DIR, central default. Schema-2 image paths
resolve relative to collected/manifest.json. Capture, source/rights, geography,
context and reviews stay in metadata. Source descriptions are separate from reference
answers and excluded from the finalized harness. The existing exact-message SFT
converter keeps rights/response approval and physical-location split gates.

## Guardrails and source scope

At least two observations per proposed temporal sequence; default maximum 12 images
per known physical location across requests. Preserve historical above-cap locations
without adding more. Balance eligible candidates by underrepresented source then
country, within bounded discovery/transfer/storage budgets. Discovery reserves
request and transfer capacity for image retrieval. Provider rate limits, retries,
HTTPS validation, decoding, checksums and atomic manifest updates remain in force.

General and targeted discovery routes configured named scenes, never a city-wide
photo bucket. Commons supports category/search discovery, LOC only the verified
Harris & Ewing collection, NPS published comparison blocks, and PhenoCam camera
indexes. Unsupported queries/providers are skipped with reasons. Counts are ceilings,
not guaranteed yields. Metadata grouping does not prove same-view comparison.
Geographic labels and cross-source place identity still require review.

## Verified collection at Episodes 010–011 closure

The user's final manifest inspection confirms **49 collected images, 11 locations,
18 temporal sequences and approximately 20 MB** of collected storage. The closure
read-only check agrees (20,877,783 bytes under collected/).

| Source | Collected images |
| --- | ---: |
| Wikimedia Commons | 20 |
| PhenoCam | 12 |
| NPS | 12 |
| Library of Congress | 5 |

The stored request sought at most 300 new observations, discovered 23 eligible
candidates and added those 23 to the prior 26. Its recorded shortfall is **277**;
49 is the accumulated dataset size, not the campaign yield or a 300-image success.
PhenoCam returned HTTP 429 with no specified Retry-After. Commons recorded search-busy
errors, bounded/truncated discovery and date, subject, own-work, license and rendition
rejections. LOC excluded ambiguous years and reached its catalogue/candidate bound.
NPS remains limited to supported published repeat-photo blocks. These constraints
were respected; no unrelated images were added to fill the request.

Future geographical-proximity metadata needs reliable coordinates and a distinction
between site and photograph locations. Proximity does not establish visual overlap.
Retain imperfect comparisons for uncertainty-aware reasoning and possible training
under the existing approval gates; this is a future direction, not implemented analysis.

## Fixed-pilot targets (collection only)

| Source / priority | Locations and observations | Retrieval / constraints |
| --- | --- | --- |
| PhenoCam / 1 | Harvard `harvard`: March/June/September/December 15 in 2016, 2024, 2026; **12 images** | Configured camera/midday APIs → archive JPEG paths. Exact date first; nearest ±3 days if absent, ties earlier then source ID. Day precision; clock discrepancy retained. CC BY 4.0 plus site/network credits. |
| USGS/NPS / 2 | Swiftcurrent 2015-08-05/2025-08-30; Grinnell 2016-09-27/2025-09-06; Piegan 2015-09-14/2025-09-13; **6 images** | Six configured caption-associated URLs, provider WebP up to 1300px. Check date/agency credits. Selected agency works: US public domain; retain photographer attribution. |
| Library of Congress / 3 | Lincoln Memorial IDs `2016866919` (1915), `2016867126` (1917); **2 images** | Configured item JSON → largest supplied JPEG ≤1280px. `created_published` years, not normalized January 1. Harris & Ewing collection rights/credits; approximate overlap. |
| Wikimedia Commons / 4 | Eiffel Tower IDs `16471778`, `67416194`, `178495650`, `82065700`: 2010-07-26, 2017-05-26, 2018-06-16, 2019-08-15; **4 images** | Action API `action=query`, `pageids`, `prop=imageinfo|revisions`, `iiprop=url|extmetadata|commonmetadata`, `iiurlwidth=1280`, `rvprop=ids|timestamp|content`, `rvslots=main`, `format=json`. Photo-level CC BY/BY-SA, creator and revision checks; approximate overlap. |

**24 images, six locations**, estimated **8–15 MiB** images, under 20 MiB with
metadata; actual referenced images total **7,950,712 bytes (7.58 MiB)**.
Counts are targets/ceilings, not availability guarantees. Missing or
unsuitable items produce a shortfall; do not expand targets or substitute sources.

Retain configured caps: 24 campaign image records, 64 MiB transfer **per invocation**
(including metadata/retries), 80 MiB total referenced image bytes, 4 MiB/image,
2 MiB/metadata response, 40 megapixels, minimum short edge 480px. Enforce response
byte and decoded-pixel limits. Run transfer counters are in memory; existing
image count/bytes come from the manifest. No persistent transaction accounting.

## Fixed-pilot verification history

The user-run pilot completed with seven fresh downloads, 17 validated sample
references and zero failures. All 24 stored images and eight sequences passed
integrity/loading checks. A full rerun skipped all 24 with zero requests. At that
milestone, the two-directory collected/inference_test layout was intentional.

The initial elastic extension introduced isolated campaign roots and frozen plans.
Offline tests passed before live PhenoCam pagination exposed an HTTP next-link bug.
The narrow HTTPS normalization fix then passed a four-image/two-location download
and a zero-request rerun, respecting a 429 cooldown. Diversification later verified
Commons/LOC/NPS metadata-only discovery. These historical choices and evidence remain
in PROGRESS; the old campaign-directory commands are superseded by unified storage.

## Verified migration and compatibility

Episode 010 consolidation inventoried pilot, validation and user-collected Kolkata
records before changing paths. It preserved 33 photographs byte-for-byte, including
seven validation-only images whose eligibility was not upgraded. Twenty-six collected
observations, 13 sequences and 17 legacy-ID aliases remain accessible. The contact
sheet image is preserved as a flat artifact; original manifests, HTML, plans and
other legacy documents are archived exactly inside the registry. No historical
inference response or provenance file was rewritten.

Migration publishes only after integrity checks; retirement removes only inventoried,
unchanged originals with verified replacements/archives. Conflicts retain originals
and stop the operation. The original pilot membership remains in the migration record;
its unchanged command now skips all 24 with zero requests while preserving the Kolkata
observations. Historical results resolve through collect_data.result_registry and
resolve_image rather than obsolete literal paths, including after root relocation.

Both metadata modes were inspected on migrated Harvard and Kolkata sequences. One
cached Qwen3-VL-4B run on Kolkata produced valid JSON in 21.03 seconds, marking the
pair unsuitable. This verifies execution and storage, not general reasoning accuracy.
No new images, training dataset, UI or evaluation framework were created during
unification. Large collection campaigns and broad scene coverage remain unverified.
