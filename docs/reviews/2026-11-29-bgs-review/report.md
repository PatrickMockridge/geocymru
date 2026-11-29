# BGS dataset review — report

**Verdict.** The app is not short of maps; it is short of a licence-clear,
joinable dataset. The best scientific upgrade is the 500 m stream-sediment
geochemistry grid, but it needs written BGS confirmation before ingestion. The
only new dataset open on two independent sources is the 1 km soil geochemical
atlas, which is weaker. BGS Geology 50k would fix host attribution at about one
in ten sites, but the vector product is commercial. HiRes1 airborne geophysics
covers 428/2,795 sites and 0 sites in Central Wales or Dolgellau. Radon and
GeoIndex are context/QA, not mineral inference.

## What was reviewed

Three independent AI tracks reviewed the pinned commit `6fb4882`:

- Track D — mineral systems and economic geology.
- Track E — exploration geophysics and geospatial engineering.
- Track F — licensing and open-data governance.

They filed 55 findings; synthesis merged them into 23 root causes (5 S1, 13 S2,
5 S3). All 23 pass the evidence verifier. No product data or app/inference code
changed; only the review harness and docs were added.

## The five S1 findings

1. **BGS 50k licence is contradictory.** WMS says OGL/free; the product page
   says Open/Premium, £0.23/km² for commercial vector; data.gov.uk says Licence
   Not set and requires prior permission. Keep `no_publication`.
2. **GeoIndex minerals is not one OGL dataset.** Empty service-level
   `AccessConstraints`, ArcGIS REST "All rights reserved", ISO
   `otherRestrictions`, data.gov.uk "Licence Not set". No bulk copy.
3. **data.gov.uk "Licence Not set" conflicts with the repo's OGL basis.** The
   same NERC boilerplate appears on the 625k, 50k, HiRes1, radon,
   stream-sediment and GeoIndex records. The repo currently lets BGS product
   pages override the catalogue without documenting that rule.
4. **Stream-sediment grids have conflicting OGL and catalogue metadata.** The
   BGS page says the grids are OGL; data.gov.uk says Licence Not set. Confirm
   the grids, not the points, in writing.
5. **HiRes1 says OGL/free download, but the catalogue conflicts and the
   download is a 404.** Display only; no numerical ingest.

## What each candidate could do

| Candidate | What it could add | Verdict |
|---|---|---|
| Stream-sediment 500 m | Pb/Zn/Cu/As pathfinder discrimination; measured AUC 0.67–0.88 vs geology 0.456–0.71 | Confirm licence, then pilot |
| Soil atlas 1 km | Secondary pathfinder/comparison; 50 published Topsoil layers (BGS text says 52 analysed), no gold | Pilot; do not combine with stream sediment |
| BGS 50k | Host/lithology/fault refinement; 10% host disagreement with 625k | Costed licence decision; no integration |
| HiRes1 | Magnetic/radiometric context in Halkyn/NE Wales only | Display only; no inference |
| Anglesey HiRES | Parys Mountain context | Research; no endpoint/licence |
| Radon | Housing-hazard context | Display only; never a criterion |
| GeoIndex minerals | Register reconciliation | QA only; no bulk copy |
| GeoIndex geophysics/geochemistry/boreholes | Regional/display context | Display/QA only |
| National magnetics/gravity | Regional context | Research; too coarse |

## What to do next

1. **Ask BGS in writing** (digitaldata@bgs.ac.uk, ipr@bgs.ac.uk) for:
   - the controlling licence for the 18 stream-sediment 500 m grids, separately
     from the survey points;
   - the controlling licence for 50k WMS display/point query and the paid vector
     terms;
   - HiRes1 numeric grids and the download path;
   - Anglesey HiRES endpoint/licence;
   - radon BGS+UKHSA attribution;
   - per-layer GeoIndex rights, especially minerals.
2. **Document the licence precedence rule** in `docs/methodology.md` and
   `docs/sources.md`, and seek a written BGS statement covering existing
   sources.
3. **If stream-sediment OGL is confirmed**, pilot a separate
   `stream_sediment_pathfinder` criterion with grouped spatial CV, a
   no-geochemistry control, and no absolute concentration published as a site
   measurement.
4. **If the 50k licence is purchased**, re-run host attribution at site and cell
   level, publish the 625k/50k agreement rate, and keep the 1:625k caveat for
   the regional layer.
5. **Do not** add radon to any criterion, bulk-copy GeoIndex minerals, scrape
   WMS tiles, or extrapolate HiRes1 outside its footprint.

## Limits

This is an AI-only review, not human-expert validated and not legal advice.
Coverage is bbox-based; confirm survey polygons. The 197-site 1:50k comparison
is review evidence, not a published dataset. Service metadata is dated
2026-11-29.
