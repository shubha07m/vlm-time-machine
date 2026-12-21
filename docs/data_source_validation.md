# Data source validation

**Current decision:** Episode 006 finalizes PhenoCam, USGS/NPS, Wikimedia Commons
and selected Library of Congress photographs. See [Episode 006](#episode-006--final-validation)
and the [collection plan](data_collection_plan.md). The Episode 005 investigation
below is preserved as historical evidence; its open-ended next step is superseded.

## Episode 005 — initial investigation

Validated **2026-12-21**, on `dev`. No credentials, paid services, model inference,
training, or collector implementation were used. Findings are from official
documentation, public HTTP requests, and visual inspection of downloaded files.
This is a small feasibility sample, not a coverage or model-quality benchmark.

## Recommendation

**Primary: PhenoCam**, initially one approved camera and a few daylight dates.
Its public API, original image downloads, recent observations, fixed-site metadata,
and CC BY 4.0 imagery license all worked. Six Harvard Forest images span
2008–2026; two seasonal pairs have strong overlap. The trade-off is ecological
scenes rather than general street coverage, and cameras can move.

**Fallback: USGS/NPS repeat photography** for curated change comparisons.
Six agency-authored glacier photographs provide three strong temporal pairs,
published capture dates and approximate camera coordinates. This is a small,
irregularly updated collection, not a continuous feed.

**Supplement: Wikimedia Commons** for landmarks and historical urban imagery.
Six downloads succeeded, but matching viewpoints and validating dates/licenses
require more curation. Two pairs share recognizable structures; neither is an
aligned street-scene pair. There is **no validated recurring urban source yet**:
Mapillary needs a token and terms review; KartaView metadata worked but image
delivery failed. Do not substitute Google-derived datasets to bypass restrictions.

## Candidate comparison

“Verified” means the stated sample access and visual overlap were checked, not
that every image, location, timestamp or future training use is cleared.
“Partially verified” means some documentation/metadata worked but useful pairs
were not established. “Blocked” identifies an access prerequisite or failure.

| Source / status | Access, authentication and limits | Coverage, time and metadata | Storage, inference and future training |
| --- | --- | --- | --- |
| **PhenoCam — verified** | Free [REST API/schema](https://phenocam.nau.edu/api/docs/) and archive URLs; tested anonymously. Bulk-download UI may require an account. No numeric request quota found; use slow bounded requests. | Ecosystem cameras internationally, concentrated in North America. API counted 1,096 camera records, including inactive sites; only Harvard tested. That site lists 2008-04-04–2026-12-20, coordinates, UTC offset and orientation. | Current [data policy](https://phenocam.nau.edu/webcam/fairuse_statement/) explicitly covers imagery with CC BY 4.0. Suitable candidate for inference/SFT with attribution, site credits and review. |
| **USGS/NPS repeat photos — verified** | Free anonymous published image URLs; [ScienceBase collection JSON](https://www.sciencebase.gov/catalog/item/5ff72f2ad34ea5387df03a0e?format=json) also worked. No image-download quota found. | [USGS collection](https://www.usgs.gov/centers/norock/science/repeat-photography-project) documents historical 1887–1943 and repeat 1997–2019 imagery. [NPS page](https://www.nps.gov/glac/learn/nature/glacier-repeat-photos.htm) adds pairs through 2025, dates, camera coordinates and approximate focal lengths. Glacier National Park only in this test. | Agency-authored works are U.S. public domain under [USGS](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) / [NPS](https://www.nps.gov/aboutus/disclaimer.htm) policies. Check each credit: third-party website content is not automatically public domain. Good training candidate for landscape change. |
| **Wikimedia Commons — verified downloads; limited pair quality** | Free anonymous [Action API](https://commons.wikimedia.org/wiki/Commons:API/MediaWiki). Current [limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits): 200 requests/minute for compliant identified anonymous bots, 10 for unidentified clients; at most 3 concurrent requests. These are published limits, not load-tested. | Worldwide, historical and recent, uneven coverage. Categories/search, file IDs, author, license, EXIF/description dates and sometimes GPS. Tested Eiffel Tower images dated 2010–2019. | Per-file license. Retained photos use CC BY 2.0/4.0 or CC BY-SA 3.0/4.0, verified against description revisions. Candidate use under those terms, not blanket training clearance; see [reuse guidance](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia). |
| **KartaView — partially verified; image downloads blocked in this test** | Free public [API](https://kartaview.org/doc/); no token for tested location queries. [FAQ](https://kartaview.org/doc/faq) advertises 100 requests/hour anonymous, 1,000 authenticated; enforcement not tested. | Crowdsourced road coverage; 11 Times Square records across two pages, capture dates 2018–2024, coordinates, heading, sequence, image processing state and GPS accuracy. No useful image pair verified. | [Terms](https://kartaview.org/terms) license imagery CC BY-SA 4.0; credit Grab and KartaView contributors. Potential storage/inference/training input subject to attribution, share-alike and downstream rights review. |
| **Mapillary — blocked** | [API](https://www.mapillary.com/developer/api-documentation) requires an access token. [FAQ](https://help.mapillary.com/hc/en-us/articles/8348198426396-Mapillary-FAQ) says access is free. Current numerical quota could not be verified: developer documentation/FAQ returned a login page. | Global crowdsourced street imagery with repeated visits; requested capture time, geometry, heading and thumbnail URL, but received no records. Geographic or temporal pair coverage untested. | [Imagery license](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data) is CC BY-SA. Full [terms](https://www.mapillary.com/terms) were login-gated here. Training suitability remains unresolved until terms and authenticated samples are checked. |
| **AMOS / generic public webcams — blocked / unsuitable without rights evidence** | [AMOS owner](https://mvrl.cse.wustl.edu/datasets/amos/) requires an access request for its approximately 55 TB archive. No request submitted. Ordinary public webcams have provider-specific access and quotas. | Repeated outdoor views are attractive, but cameras may pan, stop or overwrite frames. AMOS is an archive, not a demonstrated live collection service here. | Public visibility and research citation do not grant image rights. No adequate blanket imagery/training license established; no images downloaded. PhenoCam is the validated webcam option. |
| **Oxford RobotCar — blocked; unsuitable as default** | [Official site](https://mrg.robots.ox.ac.uk/) announces withdrawal dated 2026-10-22. No mirror downloads attempted. | Over 100 repeated Oxford traversals over more than a year, with sensor timestamps and positioning; excellent conceptual pairing potential, now unavailable officially. | Official CC BY-NC-SA 4.0, intended for noncommercial academic use. Not a generally deployable training source. |
| **Mapillary Street-Level Sequences (MSLS) — partially verified** | [Maintainer README](https://github.com/mapillary/mapillary_sls) links the [download portal](https://www.mapillary.com/dataset/places); HTTP 200 returned a JavaScript application shell, no usable image links in this probe. Authentication, quota and dataset terms not established. | Maintainer documents 1.6M street images and long-term place-recognition sequences. Static benchmark, not recurring coverage; no samples/pairs tested. | Verify dataset-specific agreement separately from general Mapillary imagery and repository code licenses. Deferred. |
| **NUS Global Streetscapes — partially verified; deferred** | [Official project](https://ual.sg/project/global-streetscapes/) links Hugging Face metadata and image-subset instructions. [Official dataset card](https://huggingface.co/datasets/NUS-UAL/global-streetscapes) describes large tabular downloads. No bulk files downloaded or quota measured. | 10M images, 688 cities, Mapillary/KartaView coverage through early 2024, enriched capture/location attributes. Not a ready-made temporal-pair collection or independent live imagery source. | Project CC BY-SA 4.0; retain underlying contributor attribution and source obligations. A possible later discovery index, not a shortcut around upstream access/rights. |
| **Google Street View — unsuitable** | [Static API](https://developers.google.com/maps/documentation/streetview/usage-and-billing) requires a key and production billing setup. [Global pricing](https://developers.google.com/maps/billing-and-pricing/pricing) lists 10,000 free Static Street View events/month; excess use is billable. Metadata is free. No key/billing created or imagery downloaded. | Broad street coverage; [metadata](https://developers.google.com/maps/documentation/streetview/metadata) supplies location/panorama ID and optional year/month or year. [Static request API](https://developers.google.com/maps/documentation/streetview/request-streetview) has no capture-date/history-selection parameter; consumer historical viewing is not a licensed archive-download API. | [Terms §3.2.3](https://cloud.google.com/maps-platform/terms) restrict extraction/caching and using content to train, test, validate or fine-tune AI. Reject for this stored-imagery/post-training workflow; free quota does not grant reuse rights. |

KartaView documentation was readable through the indexed official pages, while
direct `curl` returned the site’s JavaScript shell. Its quota statements are thus
documented, not independently demonstrated. No source was stress-tested.

## Actual tests and failures

All retained images were decoded/displayed and visually inspected. File signatures,
dimensions, byte sizes and SHA-256 checksums were checked/recorded. No image
registration, timestamp calibration, VLM scoring or training was performed.

| Test | Observed outcome |
| --- | --- |
| PhenoCam discovery | `/api/?format=json`, schema, camera query and midday list: HTTP 200 without authentication. `Sitename__iexact=harvard` returned exactly one site. Midday list contained 6,726 dated paths, 2008-04-04–2026-12-20. |
| PhenoCam downloads | Six selected original JPEGs: HTTP 200, all 1296×960. Two seasonal pairs and one coarse cross-year pair accepted; another cross-year pair flagged for camera shift. |
| PhenoCam exploratory failures | Guessed `.../ROI/harvard_meta.json`: HTTP 404. Lowercase `?sitename=harvard` silently returned unrelated cameras; the schema specifies `Sitename__iexact`. Do not trust HTTP success without checking identity. |
| Commons discovery | Search returned HTTP 200 with `cirrussearch-too-busy-error`. A bounded category-members query succeeded with 12 file records; selected six daytime photographs. File-description revision query also succeeded. |
| Commons downloads | Six 1280-pixel-wide JPEG thumbnails: HTTP 200 and readable. Two landmark-overlap pairs; one additional viewpoint and one negative pairing example. Only 2/6 records had GPS. |
| KartaView discovery | `lat=40.7580&lng=-73.9855&radius=100&itemsPerPage=10`, pages 1 and 2: HTTP 200, API code 600; 10 + 1 records. API `distance` was not treated as camera-to-query distance. |
| KartaView downloads | Six `fileurlProc` URLs (storage9/storage13) timed out at 30 seconds, curl exit 28, HTTP 000. API-provided `imageProcUrl` CDN alternatives for two images returned HTTP 500 with 20-byte text bodies. **Zero valid images**, no temporal pairs. This is an observed access failure, not proof the service is globally unavailable. |
| Mapillary | Anonymous `/images` bounding-box query: HTTP 500, JSON error code 190, `Invalid OAuth 2.0 Access Token`. No credentials searched for, supplied or used. |
| USGS/NPS | ScienceBase collection JSON and NPS page: HTTP 200. Six image URLs yielded readable WebP files; Piegan 2015 timed out once and succeeded on one retry. Collection JSON lists a 78 KB CSV and approximately 40.6 MB ZIP; neither was downloaded. |
| Other datasets / Google | Official pages investigated; MSLS portal HTTP 200 application shell only. RobotCar withdrawal and AMOS access request prevent immediate validation. Google excluded by usage terms before downloading. No successful image/pair claims for these sources. |

The initial sandbox DNS failure on Commons was resolved through approved network
access before source testing; it is not recorded as a Commons outage. Temporary
response dumps and unsuccessful image bodies were not retained in the repository.
The six attempted KartaView image IDs were 303143441, 321798039, 335866379,
362899861, 364286515 and 2481577465; CDN retries used the first two.

## Retained observations and pair quality

Local samples: `data/inference_test/`, **18 images / 7,254,887 image bytes
(6.92 MiB)**, plus `manifest.json`. All are Git-ignored. The manifest contains
relative paths, source/download URLs, IDs, attribution, license evidence,
capture-time provenance/precision, locations, dimensions, checksums and nine
pair assessments. Source assertions are distinguished from visual observations.

| Pair | Retained observations | Verified evidence and limits |
| --- | --- | --- |
| P1 — strong | `harvard_2024_06_15_115906.jpg` ↔ `harvard_2024_12_15_115905.jpg` | Same ridge/instrument; green canopy versus bare deciduous branches. Seasonal change, not demonstrated forest loss. |
| P2 — strong | `harvard_2026_06_15_115906.jpg` ↔ `harvard_2026_12_20_115905.jpg` | Same ridge, instrument and tower; strong summer/winter overlap. |
| P3 — strong | `nps-swiftcurrent-2015.webp` (2015-08-05) ↔ `nps-swiftcurrent-2025.webp` (2025-08-30) | Matching peaks/ridges, visibly different snow/ice extent. Approximate viewpoint: 48.785642, −113.766939. |
| P4 — strong | `nps-grinnell-2016.webp` (2016-09-27) ↔ `nps-grinnell-2025.webp` (2025-09-06) | Matching cliffs/lake basin; different ice margin and exposed water/rock. Viewpoint: 48.765787, −113.740898. |
| P5 — strong | `nps-piegan-2015.webp` (2015-09-14) ↔ `nps-piegan-2025.webp` (2025-09-13) | Matching cirque walls/notch; snow/ice boundary differs. Viewpoint: 48.717609, −113.658733. |
| P6 — limited | `commons-67416194.jpg` (2017-05-26) ↔ `commons-82065699.jpg` (2019-08-15) | Same tower arch/platform/lattice; substantial camera and tree-occlusion differences. Not a matched foreground. |
| P7 — limited | `commons-16471778.jpg` (2010-07-26) ↔ `commons-178495650.jpg` (2018-06-16) | Tower and Palais de Chaillot through the arch. Different viewpoints, no camera GPS; monochrome versus colour is photographic processing, not scene change. |
| P8 — coarse | `harvard_2008_06_15_120139.jpg` ↔ `harvard_2016_06_15_120139.jpg` | Same site/ridge/instrument eight years apart. Framing shifts; growth needs closer alignment/review. |
| P9 — review required | Harvard 2024-06-15 ↔ 2026-06-15 | Tower/guy wires appear, but camera framing changes. Do not infer construction from visibility alone. |

Two additional Commons images: `commons-82065700.jpg` (2019-08-15) is another
clear tower view; `commons-37657507.jpg` (2014-06-24) is a basketball scene with
the tower behind it, deliberately retained as a **negative pairing example**.
The latter has no matching foreground and identifiable people; training is on hold.
These two images are not counted as additional temporal pairs.

For glacier images, season, shadows and residual snow confound interpretation;
the photographs do not establish glacier volume, annual change rate or causation.
Published coordinates are approximate shared viewpoints, not surveyed positions
for each exposure. All pair judgments above are visual reviews, not ground truth.

### Timestamp and licensing checks

- **PhenoCam:** Harvard metadata gives 42.5378, −72.1715 and UTC−5; overlays
  also say EST/UTC−5 in summer. Do not apply automatic daylight-saving conversion.
  Filename times differ from displayed camera times by 1 second in 2008/2016 and
  32–33 seconds in 2024/2026. Dates agree; precise capture seconds remain uncertain.
- **Commons:** `imageinfo.timestamp` is upload time. Use the description’s
  `DateTimeOriginal`, retaining its source and unknown timezone; contributor dates
  are not independently authenticated. Six retained photograph licenses were
  checked against file-description revisions, preserved as links in the manifest.
- **Licensing trap:** the initial [2009 Eiffel Tower probe](https://commons.wikimedia.org/wiki/File:Tour_Eiffel_Wikimedia_Commons.jpg)
  returned `LicenseShortName=Public domain`, but its wikitext separately identifies
  the tower artwork as public domain and the photograph as CC BY-SA 3.0. That
  image was not downloaded. A single machine-readable license label is insufficient.
- **KartaView:** `shotDate` differs from `dateAdded`, e.g. image 321130722 was
  captured 2018-09-27 and uploaded 2018-10-18. Timezone was not established.
  Several records report GPS accuracy 9.5–53 m; zero on the 2024 record is not
  evidence of perfect accuracy. Nearby coordinates/compatible heading are only
  candidate-pair filters. The newer record is spherical, unlike older planar images.
- **Future training:** CC BY permits reuse/adaptation with attribution; BY-SA
  additionally imposes share-alike where applicable. [Creative Commons’ AI guidance](https://creativecommons.org/2023/08/18/understanding-cc-licenses-and-generative-ai/)
  makes applicability context-dependent. Do not declare all model weights subject
  to share-alike, or exempt from it, without review. Preserve source/creator/license
  links, modifications and required credits in future datasets/model documentation.
  Copyright licenses also do not resolve privacy, publicity or third-party rights.
  No retained sample has been designated a training example or evaluation split.

## Reproduce the key checks

Requires `curl` and Python 3 standard library only. Run from the repository root.
Set `VLM_CONTACT_URL` to a reachable project/contact URL for API identification.
Set `VLM_DATA_DIR` to relocate local data; paths in the manifest remain relative
to its containing directory. These are bounded validation commands, not a collector.

```sh
VLM_DATA_DIR="${VLM_DATA_DIR:-data}"
: "${VLM_CONTACT_URL:?Set a reachable project/contact URL}"
VLM_USER_AGENT="VLMTimeMachine/0.1 ($VLM_CONTACT_URL)"
VLM_SCRATCH=$(mktemp -d)

# One camera, then its list of midday paths (metadata only).
curl --fail --max-time 30 -sS \
  'https://phenocam.nau.edu/api/cameras/?Sitename__iexact=harvard&format=json'
curl --fail --max-time 30 -sS \
  'https://phenocam.nau.edu/api/middayimages/harvard/?format=json' \
  -o "$VLM_SCRATCH/midday.json"

# One small original image; scratch storage avoids overwriting retained samples.
curl --fail --max-time 30 --max-filesize 10000000 -sS \
  'https://phenocam.nau.edu/data/archive/harvard/2024/06/harvard_2024_06_15_115906.jpg' \
  -o "$VLM_SCRATCH/harvard.jpg"

# Bounded Commons category discovery, including per-file metadata/thumbnail URLs.
curl --fail --max-time 30 -sS -A "$VLM_USER_AGENT" --get \
  'https://commons.wikimedia.org/w/api.php' \
  --data 'action=query&format=json&generator=categorymembers&gcmtype=file&gcmlimit=12' \
  --data-urlencode 'gcmtitle=Category:Eiffel Tower from Champ-de-Mars in the 2010s' \
  --data-urlencode 'prop=imageinfo' \
  --data-urlencode 'iiprop=url|extmetadata|size|timestamp' \
  --data 'iiurlwidth=1280' -o "$VLM_SCRATCH/commons.json"

# KartaView metadata (page=2 retrieved the eleventh record during this test).
curl --fail --max-time 30 -sS \
  'https://api.kartaview.org/2.0/photo/?lat=40.7580&lng=-73.9855&radius=100&itemsPerPage=10' \
  -o "$VLM_SCRATCH/kartaview.json"

# ScienceBase collection inventory; do not download its full ZIP for this pilot.
curl --fail --max-time 30 -sS \
  'https://www.sciencebase.gov/catalog/item/5ff72f2ad34ea5387df03a0e?format=json' \
  -o "$VLM_SCRATCH/usgs.json"

# Detect JSON application errors even when HTTP reports success.
python3 - "$VLM_SCRATCH/commons.json" <<'PY'
import json, sys
response = json.load(open(sys.argv[1], encoding="utf-8"))
assert "error" not in response, response.get("error")
print("Commons file records:", len(response["query"]["pages"]))
PY

# Check the local retained sample inventory and checksums without network access.
python3 - "$VLM_DATA_DIR/inference_test/manifest.json" <<'PY'
import hashlib, json, pathlib, sys
manifest_path = pathlib.Path(sys.argv[1])
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
for item in manifest["images"]:
    relative = pathlib.PurePosixPath(item["path"])
    assert not relative.is_absolute() and ".." not in relative.parts
    data = (manifest_path.parent / relative).read_bytes()
    assert len(data) == item["bytes"]
    assert hashlib.sha256(data).hexdigest() == item["sha256"]
print(len(manifest["images"]), "verified local files")
PY

# Remove only the scratch directory just created by these commands.
rm -r -- "$VLM_SCRATCH"
```

For exact sample retrieval, `manifest.json` records all 18 download URLs and
Commons file-page revision URLs. The manifest is local and intentionally not in
Git: a fresh clone can repeat discovery using the commands and IDs above, but
does not include the sample inventory or images. Provider availability can change.

## Proposed next workflow and remaining blockers

1. After source-selection review, implement **one small PhenoCam collector** with
   configurable data root, camera ID, date range, image count and byte limit.
   Keep HTTP/image validation portable; no GPU is needed for collection.
2. Query exact camera metadata and midday paths, choose a few distinct dates,
   and fetch only missing image IDs. Cache metadata; begin with one request at a
   time and a conservative delay. Honor `Retry-After`, bounded retries and provider
   policies; unknown quotas do not mean unlimited access. Add no bulk crawler.
3. Validate actual image content/decoding, capture dates, license and provenance
   before writing images and the small manifest. Record date precision and clock
   disagreement. Keep upload/retrieval times separate from capture times.
4. Group by camera and visually reviewed stable viewpoint interval. Separate
   seasonal comparisons from comparisons across years; explicitly reject poor
   overlap and retain uncertainty. Use curated NPS pairs if archive access fails.
5. Run the selected VLM on reviewed pairs, retaining image-linked observations and
   user corrections. Decide training eligibility and location-based train/evaluation
   separation later; do not create those directories during source discovery.

Unresolved: PhenoCam numeric limits and reliability across additional sites;
cross-year camera movement; broad recurring street coverage; Mapillary token,
current full terms and live pair validation; KartaView storage/CDN recovery;
Commons missing GPS, unreliable license simplification and sparse matching views.
Sustained automated operation and all model-training behavior remain untested.

Retain public-domain/CC BY candidates preferentially for initial post-training
planning, with exact provenance. Changing storage to an external root or object
store later should preserve source IDs and relative object paths; no storage
abstraction or multi-source collection framework is introduced here.

## Episode 006 — final validation

Validated 2026-12-21. **Four sources finalized for the bounded pilot**, at the
specific locations/items below, not their entire catalogs. Source selection
permits collection under recorded terms; it does not approve a training corpus.
No accounts, credentials, paid services or bulk collection were used.

### Final selection and additional candidates

| Source / final status | Practical evidence and temporal value | Decision, access and rights |
| --- | --- | --- |
| **PhenoCam — verified, finalized; primary development source** | Existing six images preserved; one additional March 2024 frame decoded at 1296×960. March/June/December 2024 share ridge/instrument framing and show seasonal foliage. Midday API again returned 6,726 records; all 12 proposed quarterly dates exist in metadata. | Harvard only. Anonymous archive/API; no published numeric quota found. CC BY 4.0 imagery with network/site acknowledgement. Seven images actually validated; the other pilot downloads remain untested. |
| **USGS/NPS — verified, finalized; primary long-term product examples** | Six preserved, hash-checked glacier images and three reviewed 2015/2016→2025 pairs. Matching landforms and changed ice/water boundaries provide stronger evidence than most landmark views. | Swiftcurrent, Grinnell, Piegan only. Free anonymous captioned image URLs; no numeric quota found. Selected agency-authored works are public domain in the US; preserve agency/photographer credits. Not a recurring feed. |
| **Wikimedia Commons — verified, finalized; contemporary landmark supplement** | Six preserved images; 2010→2018→2019 Eiffel Tower sequence displayed. Same monument, different viewpoints/framing; no verified structural transformation. Four distinct-date images selected for pilot. | Anonymous Action API; use known page IDs to avoid the earlier busy search. Per-file CC BY / BY-SA obligations still apply. Preserve file revision, author and photo license; share-alike implications for downstream training/redistribution require review. |
| **Library of Congress (LOC), Harris & Ewing — verified, finalized; historical landmark product source** | Item JSON and 1024px JPEGs worked for Lincoln Memorial [1915](https://www.loc.gov/item/2016866919/) and [1917](https://www.loc.gov/item/2016867126/). Construction equipment, columns and roof are readable. Approximate overlap; different faces/distance. | Anonymous [JSON API](https://www.loc.gov/apis/json-and-yaml/); [limits](https://www.loc.gov/apis/json-and-yaml/working-within-limits/) 20 JSON requests/minute, 150 image requests/minute, possibly lower under load. [Collection rights](https://wwws.loc.gov/rr/print/res/140_harr.html) state copyrights/restrictions expired and publication permitted; privacy/publicity rights may apply. Scoped to these two items, no blanket LOC license or explicit AI-training grant claimed. |
| **Fintraffic Digitraffic — partially verified; NOT finalized** | Anonymous station/history APIs and three 1280×720 Helsinki frames succeeded. Buildings/roads align; traffic, lighting and rain/glare differ. Only `lastModified` timestamps; no EXIF exposure time or clock overlay. Capture chronology is unverified. | [Road API](https://www.digitraffic.fi/en/road-traffic/) offers about ten-minute updates and 24-hour history. [Terms](https://www.digitraffic.fi/en/terms-of-service/) license open data CC BY 4.0 with attribution/notices and modification disclosure. [Instructions](https://www.digitraffic.fi/en/support/instructions/) require gzip for API calls; 60 requests/minute/IP without identifying header for general API and camera images. Retain samples as provisional, exclude from pilot. |
| **Finna / Helsinki historical collections — blocked** | Anonymous search `https://api.finna.fi/v1/search?lookfor=Helsingin+tuomiokirkko&type=AllFields&limit=8` returned HTTP 403, HTML “Just a moment” challenge; no images or temporal pairs established. | [Official API](https://api.finna.fi/), [National Library explanation](https://blogs.helsinki.fi/natlibfi-bulletin/?page_id=790). Metadata openness does not clear every image. No challenge bypass or account creation; rejected for this pilot. |
| **SkyFinder temporal webcam dataset — partially verified, deferred** | [Maintainer deposit](https://zenodo.org/records/5884485) describes 53 AMOS cameras and per-camera ZIPs, with CC BY 4.0 record license. No archive/image download attempted; no location/timestamp/overlap validation. | Static dataset, not recurring acquisition. Camera-level provenance and source rights need review; archive downloads add little to the already verified PhenoCam development sequence. Not finalized or required for next phase. |
| **Mapillary — still blocked** | Repeated anonymous Graph request: HTTP 500, error 190, invalid OAuth access token; no records/images. | Requires developer/application access token and full current terms review; no account created. Prior quota/training-policy blockers remain. |
| **KartaView — still partially verified / image delivery blocked** | New two-record Times Square query succeeded. ID 295750463 processed image timed out after 40 seconds; API-supplied CDN URL returned HTTP 500/20 bytes. No readable image. | Anonymous metadata does not demonstrate usable collection. Prior CC BY-SA/access findings retained; no fallback mirror or restriction bypass. |

**Recommendation:** implement PhenoCam first, then the six curated NPS files,
the two LOC items and four Commons IDs. NPS supplies the strongest long-term
visual change; LOC adds historical architecture; Commons adds recognizable
contemporary landmarks. Four selected providers cover six physical locations.
There is still **no finalized recurring urban source**. Digitraffic is a concrete
future candidate, not grounds for another general survey or a pilot dependency.

### New actual tests and retained evidence

| Request / artifact | Observed result |
| --- | --- |
| LOC `/photos/?q=lincoln+memorial+construction&fo=json&c=15` | HTTP 500, 89,162-byte HTML error. Known-item access subsequently succeeded; broad search is unnecessary for the pilot. |
| LOC `/item/2016866919/?fo=json`, `/item/2016867126/?fo=json` | HTTP 200 JSON. `created_published` is `1915.` / `1917.`; `date` is normalized to January 1. **Do not record January 1 as capture day.** Catalog dates are source assertions with year precision, not independently calibrated timestamps. |
| LOC JPEG `.../hec/07000/07003v.jpg`, `.../hec/07300/07379v.jpg` | HTTP 200; 151,441 / 92,356 bytes; decoded 1024×758 / 1024×759. Retained with item/rights links, credits and checksums. |
| LOC `/resource/npcc.06385/?fo=json` and `.../npcc/06300/06385v.jpg` | HTTP 200; 223,172-byte 1024×829 photograph. Metadata dates the dedication to 1922-05-30, but the image shows seated attendees, not the building. **Rejected as a third landmark observation; removed with scratch files.** A matching event title is not sufficient overlap. |
| LOC rights pages | Legacy `www.loc.gov/rr/print/res/...` requests returned HTTP 200 but redirected to a general research guide. Specific [Harris & Ewing](https://wwws.loc.gov/rr/print/res/140_harr.html) and [National Photo Company](https://wwws.loc.gov/rr/print/res/275_npco.html) statements were readable at official `wwws.loc.gov` URLs. Only Harris & Ewing images retained. |
| Digitraffic discovery | First uncompressed request: HTTP 406. `curl --compressed` fixed it. Station catalog: 810 entries (not necessarily all operational); Inari `C14516` metadata/history and Helsinki `C01674` metadata/history returned HTTP 200. Only Helsinki images downloaded. |
| Digitraffic Helsinki | `https://tie.digitraffic.fi/api/weathercam/v1/stations/C0167400/history`: 144 versions spanning roughly 24 hours. Three API-supplied version URLs returned HTTP 200 at provider times 2026-12-21 09:08:00Z, 12:07:46Z, 15:07:49Z. Bytes: 264,128; 225,606; 237,718. All decode at 1280×720, no EXIF capture time. First image differed from API `sizeBytes=264588`; actual size/hash retained, mismatch flagged. |
| Harvard March 2024 | Exact midday-discovered archive URL returned HTTP 200, 233,545 bytes, 1296×960. Overlay confirms March 15; filename 11:59:05 versus overlay 11:59:38, so day precision retained. |

Local total is now **24 images, 8,459,681 bytes (8.07 MiB)**: original 18
unchanged, plus one PhenoCam, two LOC and three provisional Digitraffic frames.
The schema-v1 manifest preserves prior image/pair entries and adds provenance,
P10 (LOC), five sequence reviews and two contact-sheet artifact records.
No raw API dumps, unsuccessful bodies or exploratory scripts remain in the repo.

Open `data/inference_test/contact_sheet.html` for full-resolution image links,
attribution and source/license links, or `contact_sheet.png` for the 1800×2380
overview. Both are Git-ignored; PNG is approximately 2.1 MiB. These contain real
observations, resized/letterboxed only:

- **S1:** Harvard 2024-03-15 / 06-15 / 12-15 — strong alignment, seasonal cycle.
- **S2:** Eiffel Tower 2010 / 2018 / 2019 — approximate landmark overlap;
  viewpoint, monochrome/color and season differ, not demonstrated rebuilding.
- **S3:** Lincoln Memorial 1915 / 1917 — catalog years, approximate overlap,
  construction-to-later-exterior context; no third comparable photo validated.
- **S4:** Grinnell 2016 / 2025 — strong shared basin, changed ice/water boundary;
  seasonal snow and weather confound quantitative long-term interpretation.
- **S5:** Helsinki three intraday versions — strong spatial alignment, but clearly
  labeled **provider update times, not verified capture dates**; provisional only.

### Reproducing the additional checks

Use a system temporary directory and remove it after inspection. These are small
validation requests, not collector commands. Quotas are documented, not tested.
Versioned Digitraffic URLs expire; discover a current history rather than expect
the December samples to remain downloadable. Never use the mutable latest-image
URL as a permanent observation identity.

```sh
validation_tmp="$(mktemp -d)"
curl --compressed --fail --max-time 30 \
  'https://tie.digitraffic.fi/api/weathercam/v1/stations/C0167400/history' \
  -o "$validation_tmp/history.json"
curl --fail --max-time 30 \
  'https://www.loc.gov/item/2016866919/?fo=json' \
  -o "$validation_tmp/loc-item.json"
curl --fail --max-time 30 \
  'https://tile.loc.gov/storage-services/service/pnp/hec/07000/07003v.jpg' \
  -o "$validation_tmp/lincoln-1915.jpg"
# Inspect JSON semantics and decode the JPEG before retaining it.
rm -r "$validation_tmp"
```

The selected endpoints, exact allowlists, sampling and download ceilings are in
[collection_pilot.json](../configs/collection_pilot.json), which contains public
metadata only. Fresh-clone implementation and acceptance checks are specified in
[the collection plan](data_collection_plan.md). No source survey is required to
start implementation. Training eligibility, sustained uptime, model performance
and rendering implementation remain unverified; none is claimed here.
