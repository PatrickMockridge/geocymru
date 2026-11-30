# Track F — out of scope and limits

This is an AI licensing and open-data-governance review of the frozen commit
`6fb48824e52d96da8f80f8adb98239c3eee60a0a`. It is not legal advice. Every
licence verdict and public-claim item is marked `needs_human_signoff: true` and
needs a human owner and, where appropriate, legal review.

## Not attempted

- **T2 (`GetMap` smoke tests)** — not run by this track. `audits/getmap.json`
  was read for display-path context only.
- **T3 (coverage matrix)** — not run by this track. `audits/coverage.csv` and
  the answer key were used; the counts are not an independent recomputation.
- **T4 (1:625k vs 1:50k host comparison)** — not run. It would require written
  permission for systematic point queries, which the licence evidence does not
  establish.
- **T7 (scratch MapLibre WMS overlay)** — not run. REV-F-015 is a static reading
  of `map.ts`, not a rendered prototype.
- **T9 (portfolio scoring and strongest case against each dataset)** — not run;
  the opportunity register is not a full portfolio.
- **T10 (reproducibility, caching and latency)** — not run. Caching permission
  is treated as a licence question, not measured against response headers.

## Not assessed

- BGS licensed 3D models, 3D geological models, property-scale products, the
  National Geoscience Data Centre, the National Geological Repository, BGS
  offshore services, BGS maps portal scans, borehole scan images, and BGS
  digital data reseller terms.
- TellusNI / Geological Survey of Northern Ireland datasets, except where the
  stream-sediment page mentions TellusNI.
- UKSO layers other than the Advanced Soil Geochemical Atlas.
- Non-BGS licence interactions beyond the OGL/AGPL question: ODbL, CC BY-SA,
  Companies House terms, HMLR, Crown Estate and Coal Tips were not reopened.
- Personal data in borehole, site-investigation or GeoIndex records beyond the
  general note that third-party and personal data may be present.
- Actual download file contents, checksums, grid values or element
  concentrations. Only landing pages and links were checked.
- Code-licence compatibility of any new dependency; no dependency is proposed.
- Written confirmation from BGS, UKHSA, Rothamsted Research or any other
  rights holder. None was requested or obtained.
- The author's plans, `CHANGELOG.md`, the prior independent review, and other
  tracks' outputs. They were not read.

## Evidence limits

- Live pages were fetched on 2026-11-29 and hashed in `audits/capabilities/`
  and `audits/pages/`. Pages change; a later reader must re-fetch and re-date.
- `audits/capabilities.json` omits CRS and bbox; those were read from the raw
  XML under `audits/capabilities/`.
- `data.gov.uk` search results and dataset pages can change independently of
  the BGS product pages. The "Licence Not set" and NERC boilerplate were
  observed on every BGS record inspected, but the catalogue was not exhaustively
  crawled.
- The GeoIndex minerals service disables the query capability, so a total
  occurrence count could not be obtained. The four-row duplication is a sample
  at one coordinate, not a population count.
- Anglesey HiRES has no endpoint or licence source in the snapshot; its
  coverage row is explicitly approximate.
- The soil atlas UKSO download link returned 404 on 2026-11-29; the BGS
  download page returned 200. The actual archive was not downloaded.
- The HiRes1 free-download link returned 404 on 2026-11-29; the actual grids
  were not obtained.
- The 50k WMS can return a GetMap image (see `audits/getmap.json`), but the
  licence does not permit ingestion or derived publication on the current
  evidence.
- Restricted or unavailable material is described as "not available in the public
  domain" or "licence-restricted".

## What a human must decide

1. Whether the BGS product/WMS OGL statement or the data.gov.uk "Licence Not
   set / NERC all rights reserved" text controls each dataset.
2. Whether the existing 625k open lane is the precedent for all BGS sources, or
   whether each source needs its own written confirmation.
3. Whether to seek a paid 50k licence or keep it at `no_publication`.
4. Whether the soil atlas 1 km grid is published as `open` and under which path.
5. Whether any HiRes1, radon, stream-sediment or GeoIndex display is worth the
   new WMS rendering path and the attribution work.
6. The exact attribution strings and years (NERC or UKRI; BGS and UKHSA; BGS and
   Rothamsted Research).
