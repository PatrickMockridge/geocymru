# Track F — licensing and open-data governance

**Verdict.** On the evidence dated 2026-11-29, none of the new BGS candidates is
ready for bulk ingest or derived publication without written confirmation. The
only candidate whose downloadable product is supported by two agreeing sources
is the **soil atlas 1 km grid (open)**. The existing **BGS 1:625k**, **BGS
Earthwise** and **BritPits index** controls remain open/derived_display. **BGS
50k**, **GeoIndex minerals** and **Anglesey HiRES** must remain
`no_publication`. **HiRes1**, **radon**, **stream sediment** and the three
**GeoIndex themes** are `restricted_unclear` or `ogl_view_only`: display may be
possible, but sampling, bulk ingest and derived publication need BGS to confirm
in writing which statement controls. This is an AI review, not legal advice, and
every verdict is marked `needs_human_signoff: true`.

## Top 8 findings

| # | ID | Severity | Finding | Dataset | Disposition |
|---|---|---|---|---|---|
| 1 | REV-F-001 | S1 | GeoIndex minerals is not a single OGL dataset: empty service `AccessConstraints`/`Fees`, REST copyright "All rights reserved", ISO `otherRestrictions` plus a third-party clause, and data.gov.uk "Licence Not set" | geoidx_minerals | reject |
| 2 | REV-F-002 | S1 | BGS 50k has three conflicting statements: WMS OGL, product page "Open / Premium" at £0.23/km² commercial, data.gov.uk prior permission required; the owner's no_publication is safe but is a policy choice | bgs_50k | reject |
| 3 | REV-F-003 | S1 | Every BGS data.gov.uk record inspected says "Licence Not set" and NERC no-reproduction-without-permission, including the already-published 625k layer; the repo applies an undocumented "BGS product page controls" rule | cross-cutting | research |
| 4 | REV-F-006 | S2 | HiRes1 says OGL and "free download", but the download link returns 404 and data.gov.uk says Licence Not set | hires1 | licence_required |
| 5 | REV-F-005 | S2 | HiRes1 covers only the Central Midlands and Welsh Borderland: 428/2,795 sites (15.3%) and 1,710/20,789 cells (8.2%), not Wales | hires1 | pilot |
| 6 | REV-F-007 | S2 | The open stream-sediment grids cover 18 elements, not 52; Au, Ag, Mo and F are absent, so porphyry and MVT pathfinders are incomplete | stream_sediment | pilot |
| 7 | REV-F-012 | S2 | GeoIndex Mineral Occurrences returns four commodity rows at one coordinate (Aberduna/Denbighshire Consols); bulk ingest would double count | geoidx_minerals | qa_only |
| 8 | REV-F-009 | S2 | Radon is OGL on the BGS page but must credit BGS **and UKHSA**; data.gov.uk says Licence Not set and the current map credits BGS only | radon | licence_required |

Other findings: REV-F-004 (NERC/UKRI attribution drift), REV-F-008
(stream-sediment licence conflict), REV-F-010 (radon 1 km indicative class),
REV-F-011 (soil atlas 50 not 52 elements; UKSO download 404), REV-F-013
(GeoIndex minerals is 46 mixed layers), REV-F-014 (Anglesey HiRES has no
endpoint or licence source), REV-F-015 (current raster path cannot render a
WMS), REV-F-016 ("1:50k premium" claim is incomplete), REV-F-017 (validator does
not enforce licence evidence or per-layer attribution), REV-F-018 (docs do not
state OGL/AGPL compatibility).

## Per-dataset licence verdicts

`display` = WMS/view; `sample` = systematic point sampling; `ingest` = bulk
ingest; `derive` = derived publication; `cache` = local caching; `commercial` =
commercial use. A `false` is the default under the most-restrictive rule until
written confirmation.

| Dataset | WMS `AccessConstraints` | BGS product page | data.gov.uk / download | Verdict | Lane | display / sample / ingest / derive / cache / commercial |
|---|---|---|---|---|---|---|
| bgs_50k | OGL, Fees none | Open/Premium; free WMS; £0.23/km² commercial vector | Licence Not set; prior permission | commercial | no_publication | true / false / false / false / false / false |
| hires1 | OGL (NERC attribution) | OGL; free download (404) | Licence Not set; prior permission | restricted_unclear | citation | true / false / false / false / false / false |
| anglesey_hires | no service found | none found | no record found | restricted_unclear | no_publication | false / false / false / false / false / false |
| radon | OGL (NERC attribution) | OGL; BGS + UKHSA acknowledgement | Licence Not set; prior permission | restricted_unclear | citation | true / false / false / false / false / false |
| geoidx_minerals | empty | generic GeoIndex page says OGL | Licence Not set; prior permission | restricted_unclear | no_publication | false / false / false / false / false / false |
| geoidx_geophysics | OGL (NERC attribution) | generic GeoIndex page says OGL | Licence Not set; prior permission | ogl_view_only | citation | true / false / false / false / false / false |
| geoidx_geochemistry | OGL (UKRI attribution) | generic GeoIndex page says OGL | Licence Not set; prior permission | ogl_view_only | citation | true / false / false / false / false / false |
| geoidx_boreholes | OGL (NERC attribution) | generic GeoIndex page says OGL | Licence Not set; prior permission | ogl_view_only | citation | true / false / false / false / false / false |
| stream_sediment | OGL (UKRI attribution) | OGL for 500 m grids; points on licence | Licence Not set; prior permission | restricted_unclear | citation | true / false / false / false / false / false |
| soil_atlas | OGL (UKRI attribution) | OGL; 50 elements; 1 km grid | UKSO says OGL; download link 404, BGS download page 200 | open | open | true / true / true / true / true / true |
| bgs_625k (control) | product page OGL | OGL | Licence Not set; prior permission | open | open | true / true / true / true / true / true |
| bgs_earthwise (control) | n/a | OGL; per-page CC BY-SA | n/a | open | open | true / true / true / true / true / true |
| britpits_index (control) | n/a | index-level OGL | n/a | open | derived_display | true / true / false / true / true / true |
| bgs_premium (control) | n/a | commercial | n/a | commercial | no_publication | false / false / false / false / false / false |

## What the evidence actually says

1. **The WMS text is not a dataset licence by itself.** Seven of eight services
   quote OGL in `AccessConstraints`; the minerals service has an empty
   `AccessConstraints` and `Fees`, and its REST metadata says "Geological
   Materials Copyright NERC. All rights reserved." (`audits/capabilities/geoidx_minerals.xml`;
   `https://map.bgs.ac.uk/arcgis/rest/services/GeoIndex_Onshore/minerals_wms/MapServer?f=json`).
2. **The product page is more specific but not always consistent.** BGS 50k is
   "Open / Premium" and charges £0.23/km² for commercial vector; the radon page
   is "Open" and OGL for commercial, research and public use; the stream-sediment
   page is OGL for the grids but licensed for the points
   (`https://www.bgs.ac.uk/datasets/bgs-geology-50k/`,
   `https://www.bgs.ac.uk/datasets/radon-data-indicative-atlas-of-radon/`,
   `https://www.bgs.ac.uk/datasets/uk-stream-sediment-geochemistry/`).
3. **data.gov.uk is systematically stale or generic.** The 625k, 50k, HiRes1,
   radon, stream-sediment and GeoIndex records all carry "Licence Not set" and
   the same NERC "no part may be reproduced ... without prior permission" clause.
   The portal's own OGL footer applies to the portal, not to a dataset with
   "Licence Not set". The repo already publishes 625k as open on the BGS product
   page, so the precedence rule needs to be written down (`config/sources.yaml:144-159`,
   `DATA_LICENSE.md:12`).
4. **The owner's 50k decision is correct under the most-restrictive rule but the
   public wording is incomplete.** The Sidebar and `llms.txt` say "premium"
   without the free WMS view (`pack/reference/web/src/components/Sidebar.tsx:711-712`,
   `web/public/data/llms.txt:79-80`).
5. **Coverage, not just licence, limits HiRes1.** The service bbox is
   -3.364 to -0.310 lon and 52.699 to 53.382 lat; 391 of the 428 overlapping
   sites are in Halkyn-Minera (`audits/coverage.csv#hires1`). Anglesey is a
   separate survey with no endpoint or licence source in the snapshot.
6. **Element lists must be quoted, not remembered.** Stream sediment: 18
   downloadable 500 m grids, not 52. Soil atlas: 50 Topsoil layers, not 52.
   The soil UKSO download link `start.cfm?id=2898` is 404; the BGS download page
   is 200.

## Written confirmation needed before any integration

Ask BGS Digital Data (`digitaldata@bgs.ac.uk`) and BGS IPR (`ipr@bgs.ac.uk`),
copying BGS Enquiries (`enquiries@bgs.ac.uk`) and the WMS contact
(`usebgsdata@bgs.ac.uk`), to confirm in writing:

- whether the BGS product/WMS OGL statement or the data.gov.uk "Licence Not set /
  NERC all rights reserved" text is the operative licence for each dataset;
- the exact attribution string and year (NERC or UKRI) for each service;
- whether systematic point sampling, bulk ingest, derived publication and
  caching are permitted, and any limits;
- for 50k: the paid licence and redistribution terms if the owner ever reopens
  the decision; for minerals: per-layer rights and third-party IPR; for
  HiRes1: the current download location and OGL status; for Anglesey: the
  service URL and licence; for radon: the joint BGS/UKHSA attribution; for
  soil: the BGS/Rothamsted acknowledgement.

## AGPL and data (F4)

OGL v3 has no share-alike term. Publishing OGL data inside an AGPL-3.0-or-later
application does not relicense the data and does not trigger the AGPL for data;
the code remains AGPL and each dataset keeps its source licence
(`DATA_LICENSE.md:3-8`, `NOTICE:20-26`). The constraint is attribution and any
third-party rights, not copyleft. The docs should say this explicitly
(REV-F-018). An all-rights-reserved BGS dataset cannot be published even if the
code is AGPL.

## Config and validator changes required (F7)

- `config/sources.yaml`: add a `bgs_geochem` / `bgs_soil` / `bgs_radon` /
  `bgs_hires1` entry only after confirmation, with `lane`, `ingest_allowed`,
  `publication_allowed`, `attribution`, `licence`, `licence_url` and
  `last_verified`; keep `bgs_premium`, `geoidx_minerals` and Anglesey out.
- `config/publication.yaml`: if gridded geochemistry is published, add a
  path (for example `geochem/`) under `open`; do not add a WMS-only path.
- `DATA_LICENSE.md`, `NOTICE`, `llms.txt`: add the per-source rows and
  attribution strings once confirmed; update the 50k wording to "premium vector;
  free WMS view; not ingested".
- Validators: add a licence register with two dated sources per dataset and a
  test that every published layer's attribution appears in `layers.json`,
  `DATA_LICENSE.md` and `llms.txt`; the current `check_licences`
  (`src/geocymru/validate/checks.py:780-840`) only scans forbidden tokens and
  datapackage licences (REV-F-017).

## Public claims (F8)

| Claim | Status | Note |
|---|---|---|
| C-BGS-01: 1:50k is premium and excluded | supported as a policy, incomplete as a licence statement | BGS says Open/Premium; free WMS view |
| C-BGS-02: geology is 625k, not site-scale | supported | unchanged |
| C-BGS-03: no geochemistry/geophysics in inference | supported | `docs/methodology.md:238-241` |
| C-BGS-04: BGS WMS services are OGL | stale / different denominator | true for seven services, false for minerals |
| C-BGS-05: HiRes airborne geophysics covers Wales | unsupported | 15.3% of sites, 8.2% of cells; Anglesey separate |
| C-BGS-06: radon is OGL and downloadable | supported with caveat | data.gov.uk conflict; BGS+UKHSA attribution |
| C-BGS-07: GeoIndex is free and OGL | unsupported for minerals; qualified for other themes | empty constraints, all rights reserved, 46 layers |
| C-BGS-08: stream-sediment 500 m grids OGL and cover Wales | supported with qualification | 18 elements, not 52 |
| C-BGS-09: soil atlas 1 km OGL and covers England and Wales | supported | 50 elements, not 52; UKSO link 404 |
| C-BGS-10: app surfaces per-layer BGS attribution | supported for current layers only | `legal.ts` is hardcoded; new layers need per-source attribution |
| C-BGS-11: a WMS can use the current raster path | unsupported | `map.ts:257-267` only builds local z/x/y PNG tiles |
| C-BGS-12: GeoIndex occurrences can reconcile the register | unsupported without dedup | four rows at one coordinate |

## Output files

- `out/track-f/findings.jsonl` — 18 findings, schema-valid.
- `out/track-f/tasks.yaml` — T1, T5, T6, T8.
- `out/track-f/assessments.yaml` — 14 candidate/control assessments.
- `out/track-f/opportunities.yaml` — 7 inference opportunities.
- `out/track-f/summary.md` — this file.
- `out/track-f/out-of-scope.md` — exclusions and limits.
