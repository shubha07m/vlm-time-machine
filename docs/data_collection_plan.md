# Initial collection plan

Episode 007, 2026-12-21. **Collector implemented; user-run pilot complete:
24 images, six locations, four sources and eight sequences. Full-pilot rerun
skipped all 24 with zero downloads.** This is the existing simplified plan
updated to reflect implementation and verification.
The December 24 night deadline prioritizes VLM inference, multimodal post-training,
evaluation and checkpoint integration; collection supplies a small input to that work.

## One manual command

After one-time installation, the user runs:

```sh
python scripts/collect_data.py --config configs/collection_pilot.json
```

This performs discovery, reuse/download, validation, storage, manifest updates and
temporal grouping automatically. Run the **same command** to retry missing items;
no import, conversion or resume step. Config controls sources, locations, dates
and limits. No scheduler, background service or recurring collection until the
end-to-end product is functional. The user launches the complete campaign.

The [pilot config](../configs/collection_pilot.json) contains all public seeds;
[source validation](data_source_validation.md#episode-006--final-validation) remains
the access/rights evidence. No source survey or existing local samples are needed.

## Approved data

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

## Implemented files and setup

The collector uses these files:

```text
configs/collection_pilot.json          # Existing approved targets and limits
scripts/collect_data.py               # One CLI and four small source functions
environment-collection.yml           # Dedicated Conda: pinned Python and Pillow
tests/test_collect_data.py            # Focused offline tests/small fixtures
data/                                # Git-ignored; configurable root
  inference_test/                     # Existing validation evidence, untouched
  collected/
    manifest.json                    # Inference-ready index, schema_version=2
    source_name/location_id/image_id.ext
```

CPU-only macOS/Linux; prerequisites: Conda, internet access and space for the
environment/small campaign. Python 3.12.12 and Pillow 12.0.0 are pinned in the
dedicated environment; other imports are standard library. macOS Apple Silicon
installation/execution verified; Linux execution untested. No GPU framework,
model, database, storage abstraction or services. One-time setup:

```sh
conda env create -f environment-collection.yml
conda activate vlm-time-machine-data
```

Root precedence: `--data-root`, `VLM_DATA_DIR`, then configured default `data/`.
Paths in the collected manifest are relative to its directory. If the root contains
`inference_test/manifest.json`, use it as a read-only reuse index: match source
ID/rendition, verify metadata, decode/hash, then reference `../inference_test/file.ext`.
Otherwise download under `collected/source/location/`. No copies, moving or edits
to validation samples. Resolve paths within the configured root; reject traversal
and symlink escapes. A fresh root must work without that optional reuse index.

## Minimal manifest and inference interface

One JSON file: `schema_version:2`, `campaign_id`, `updated_at`, `locations`, `images`,
`sequences`, `image_limits` (configured decoding limits for the loader). Reuse
existing image/provenance field names where practical; leave
the schema-v1 validation manifest unchanged on disk.

| Record | Required information |
| --- | --- |
| Location | `id`, `name`; optional verified coordinates with source and camera/site/subject role. Unknown coordinates remain null. |
| Image | `id`, `source`, `source_id`, `rendition`, `location_id`, relative `path`, `bytes`, `sha256`, `width`, `height`, `retrieved_at`. Include only fully decoded, validated files. |
| Capture, inside image | `capture: {value, precision, timezone, raw, evidence_url, uncertainty}`. Partial ISO value with `day|month|year|unknown` precision is enough for this pilot. Unknown fields stay null. Upload/update/retrieval times never substitute for capture. |
| Provenance/rights, inside image | `source_page`, `metadata_url`, `download_url`, optional `source_revision_url` and source `title`, `creator`, `credit`, `license`, `license_url`, `license_evidence_url`, `rights_notes`, `training_status` (default `hold`). Rendition records resizing; preserve restrictions and attribution. |
| Sequence | `id`, `location_id`, ordered `image_ids`, `alignment` (`strong|approximate|poor|unknown`), `review_status` (`pending|accepted|limited|rejected`), `notes`; add reviewer/time when reviewed. A pair is a two-image sequence; derive adjacent pairs without another registry. |

Canonical image IDs derive from `(source, source_id, rendition)`, independent of
machine, retrieval time or reuse. Use safe source-prefixed names: PhenoCam archive
filename stem, NPS asset UUID, Commons page ID, LOC item ID, plus rendition suffix.
Normalize sources to `phenocam|nps|commons|loc`. Validation IDs remain unchanged
in their own manifest; reused records map to the same collected IDs as fresh
retrieval. If upstream identity/bytes conflict with a valid observation, report it
for review instead of overwriting it or introducing version-management machinery.
Each image also records `target_key` and `selection_signature` for config-compatible
reuse. Alignment includes `alignment_basis: provisional_source_assessment`.
Image counts, locations, dates and storage limits are configurable; the test suite
exercises 25 synthetic observations, another site/date range and different limits.

Group Harvard by year, NPS by published pair, LOC/Commons by landmark: **eight
sequences** when all targets are usable. Order disjoint capture dates/years;
`1915` remains a year, not an invented January 1. Omit ambiguous/unknown-date
observations from ordered sequences and explain why. Require at least two distinct
images. Initial alignment is source-based, not automatic registration; new
sequences start `pending`. Reruns preserve human review if membership/relevant
metadata are unchanged, otherwise reset it.

The implemented `load_observations(manifest_path, sequence_id=...)` or
`load_observations(manifest_path, location_id=...)` selects a location or sequence,
resolves its IDs through `images`,
opens JPEG/WebP paths relative to the manifest, and returns pixels plus trusted
capture/location/rights metadata for future Qwen3-VL inference. No manual
organization or additional format conversion. Pending sequences may be inspected for development while
retaining that label; model output cannot mark them human-reviewed.

The [VLM output contract](../ARCHITECTURE.md#structured-vlm-output-contract) remains
image-linked observations, evidence, uncertainties, suitability and transition
captions, precomputed offline as temporal JSON. Playback consumes real images
and stored JSON without live VLM inference: before/after slider, scrubbable
timeline, contextual captions and deterministic slideshow. Dates, locations, paths and credits
come from the manifest rather than model prose.

## Future training preparation

The private prototype will primarily use teacher-generated multimodal supervision
for smaller-model SFT, not depend on real-user feedback. Exact teacher/student
checkpoints await practical testing. Later supervision records
reference `id`, `sequence_id`, ordered `image_ids`,
`contextual_query`, teacher/model/checkpoint and prompt version, `original_response`,
`reviewed_response`, and review status/reviewer/time. Preference records may add
`chosen_response` and `rejected_response`.

A small future converter resolves these references into images + query + accepted
response for multimodal SFT. **Images alone are not supervised examples.** Training
requires separate rights approval and independent evaluation separation, at least
by physical location across sources. No image duplication across collection,
inference, training or visualization; no converter, interaction store or training
directories in the collector phase.

## Essential reliability

One foreground process, manually run **one invocation at a time**:

1. Validate config/paths and index compatible local images. Verify identity,
   metadata, decoding and hash before reuse. Discover only missing configured
   targets; no catalog crawl. Check capture/rights evidence: PhenoCam site identity,
   NPS caption/agency association, LOC capture precision, Commons photograph license
   and reviewed revision. Changed/ambiguous evidence is held for review.
2. Timeout 30 seconds; at most three attempts for timeout/408/5xx, delays 2 then
   8 seconds, ≥7 seconds between provider requests, configured User-Agent. On 429,
   stop that provider and report Retry-After for a later manual rerun. Do not loop
   on permission errors, challenges or 404s; continue other configured sources.
3. Enforce response/image/total limits, fully decode, measure and checksum. Reuse
   an existing physical file for identical hashes; repeated bytes are not distinct
   change observations. Ignore incomplete `.part` files; never delete or overwrite
   unrelated/pre-existing files.
4. Save validated images using temporary file then rename. Save manifest via
   same-directory temporary JSON and `os.replace` after each success, rebuilding
   sequences so all references exist. Rerun the same command after interruption:
   skip valid records and retry missing items. A file left before its manifest
   entry can be revalidated at its deterministic path against discovered metadata;
   uncertain identity is reported, not silently adopted. No locks, transaction
   receipts or recovery framework; concurrent runs are explicitly unsupported.
5. Print downloaded, reused/skipped and failed counts/reasons, available sequences
   and manifest path. Nonzero exit for invalid config or missing/failed targets;
   preserve successful records. No raw API dumps or accumulating debug logs.

## Verification and handoff

Implemented `--config` and optional `--data-root`, with no review utility, import
workflow, special resume command or scheduled mode. Run offline tests with:

```sh
python -m unittest discover -s tests -v
```

All eleven tests pass across four groups: source/config/date/rights parsing;
bounded failures and safety limits; reuse/atomic storage; sequences/direct loading.
Tests include a changed 25-image configuration and whole-data-root relocation.

Live demonstration: Harvard 2024-03-15, 06-15, 12-15 in an empty temporary root;
three successful image requests, 777,414 image bytes, one chronological sequence.
Direct location/sequence loading, decoding and hashes passed. A second invocation
skipped all three with zero requests/transferred bytes. Existing validation evidence
remains unchanged; demonstration-owned temporary files are removed after checks.
The user-run pilot completed with seven new downloads, 17 reused validation
images and zero failures/warnings. All 24 image references, dimensions, byte counts
and SHA-256 checks passed, as did direct loading of all six locations and eight
chronological sequences (16 adjacent transitions). A full-pilot rerun skipped all
24 with zero image requests/transferred bytes and zero failures/warnings. Image
IDs, metadata and sequences were preserved. Keep both inference_test/ and collected/.
NPS/LOC/Commons parsers passed metadata-only checks, but fresh live collector image
downloads for those sources remain unverified because the pilot reused samples.
Inference, supervision preparation, training and visualization remain unimplemented.

## Deferred elastic collection

Preserve the fixed pilot configuration for reproducibility. Current discovery
resolves explicitly supplied targets; raising a cap alone selects no new images.
After validating the first actual VLM-generated temporal JSON, before the larger
training-data campaign, extend the existing collector with automatic discovery
controlled by image counts, locations, date ranges and storage limits. Start with
PhenoCam camera discovery and deterministic temporal sampling; preserve the
manifest interface and report shortfalls. This validates product usefulness before
scaling data collection, without a redesign, scheduler or another source survey.
