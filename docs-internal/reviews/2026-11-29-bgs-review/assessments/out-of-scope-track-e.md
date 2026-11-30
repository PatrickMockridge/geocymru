# Track E — out of scope and limitations

## Tasks not run

The brief assigned T1, T2, T3, T7, T8 and T10. These were not run:

- **T4** — display-only 1:625k versus 1:50k host comparison at 100–200 sites.
  The 50k GetFeatureInfo path was smoke-tested once (it returns rich
  LEX/RCS/lithology attributes), but no stratified sample was drawn and no
  1:50k attributes were stored. This remains an acceptance test, not a result.
- **T5** — stream-sediment element list, grid version and soil-atlas licence
  verification. The 18-element/oxide list and the OGL gridded-data statement
  were read from the BGS product page and metadata record, but the actual
  download was not opened, checksummed or ingested.
- **T6** — GeoIndex layer metadata count and reconciliation against repo sites.
  Layer counts (46/17/10/12) and one GetFeatureInfo occurrence were observed,
  but no reconciliation sample was run.
- **T9** — portfolio YAML, criterion/weight/join/cap proposals and the strongest
  case against each dataset. The assessment and opportunity files stop short of
  a scored portfolio.

## Not attempted

- No bulk download of any BGS grid or vector product.
- No ingestion into `data/`, `src/`, `config/` or `web/`.
- No app code change. The scratch page and CDP harness live only under
  `out/track-e/`.
- No exact survey-polygon extraction for HiRes1 or Anglesey. Coverage counts
  are bbox-based upper bounds.
- No legal advice. Every licence, coverage and public-claim item is marked
  `needs_human_signoff: true`; this review is AI work, not human-expert
  validation.
- No claim that any BGS layer is classified or withheld for security reasons.
  Where data is not publicly available, the wording is "not available in the
  public domain" or "licence-restricted".

## Evidence limits

- GetMap and GetCapabilities were fetched live on 2026-11-29. Service metadata
  can change; the audited SHA-256 values are the pinned references.
- The HiRes1 "free download" link on the WMS page resolves to a 404. No
  alternative grid endpoint was verified, so the grid-download assessment is
  based on the advertised page text only.
- The soil atlas and HiRes1 product pages were read as HTML; quotes are
  extracted text, not images. The licence conflict with data.gov.uk is recorded
  verbatim in `out/track-e/licence-matrix.csv`.
- The MapLibre scratch test used a local server and headless Chromium
  (SwiftShader). It tested a raster source, CORS, axis order, zoom thresholds
  and a 390x844 viewport; it did not test a production build, a service worker
  or offline mode.
