# Track E summary

**Verdict.** BGS WMS services are technically displayable, but none is a drop-in
1 km inference input today. The strongest open inference candidate is the
stream-sediment geochemistry 500 m grid (a download, not a WMS). HiRes1 is a
north Midlands / Welsh Borderland survey, not Wales-wide: it intersects
428/2,795 sites and 1,710/20,789 cells, with zero sites in Central Wales or the
Dolgellau gold belt. The BGS Geology 50k WMS is displayable and point-queryable,
but its licence lane is unresolved. GeoIndex is a family of layers with
per-theme licence differences, not one dataset. No app code was changed.

## Top findings

| ID | Sev | Finding |
|---|---|---|
| REV-E-001 | S1 | BGS 50k WMS is OGL/free, but the product page prices commercial use at £0.23/km² and data.gov says "Licence Not set" with NERC copyright. Display/GFI use needs written signoff. |
| REV-E-002 | S1 | GeoIndex minerals WMS has empty `AccessConstraints` and `Fees`; its metadata mixes OGL with `otherRestrictions` and NERC copyright. No bulk copy. |
| REV-E-003 | S1 | HiRes1 service/page say OGL and "free download", but the catalogue says Licence Not set/NERC copyright and the free-download link is a 404. Grid ingest/derived publication are not cleared. |
| REV-E-004 | S1 | HiRes1 covers 428/2,795 sites and 1,710/20,789 cells, but 0/769 Central Wales and 0/178 Dolgellau. It cannot improve the main gold districts. |
| REV-E-005 | S2 | Anglesey's 118-site count is a bbox count; only 80 sites are in the Anglesey district. Thirty slate-belt, seven Snowdonia and one unassigned site are mainland sites inside the rectangle. |
| REV-E-006 | S2 | `audits/coverage.csv` uses the Wales bbox as the denominator for seven GB-wide services, so 2,781/20,789 is a Wales count, not measured service coverage. |
| REV-E-007 | S2 | HiRes1 GetFeatureInfo returns only `RGB.Red/Green/Blue`, not cps/nT/K/U/Th. WMS sampling cannot feed the 1 km model. |
| REV-E-008 | S2 | GeoIndex magnetic/gravity anomaly layers have `MinScaleDenominator 590,588`; the site-scale GetMap is fully transparent. Regional context only. |

## Per-dataset technical dispositions

| Candidate | Technical readiness | Licence readiness | Disposition |
|---|---:|---:|---|
| BGS-STREAMSED | 4 | 4 | pilot — 500 m ASCII grids, OGL, 18 elements; best open inference surface, not yet ingested |
| BGS-SOILATLAS | 4 | 5 | pilot — 1 km grid/WMS work; second interpolated surface, double-counting risk |
| BGS-RADON | 4 | 5 | display_only — WMS/GFI works, OGL; context/QA only, circular as a mineral predictor |
| BGS-GEOINDEX-GEOCHEM | 3 | 5 | display_only — point-sample WMS; blank at overview; use grids for inference |
| BGS-GEOINDEX-GEO | 4 | 5 | display_only — regional anomaly images; site zoom blank by design |
| BGS-BOREHOLES | 3 | 5 | qa_only — child layers work; theme group returns `LayerNotDefined`; depth stays a class |
| BGS-G50K | 4 | 2 | licence_required — WMS + GFI work, blank below z12; OGL/premium conflict blocks derived use |
| BGS-GEOINDEX-MIN | 3 | 2 | qa_only — GFI works; 46 layers, empty service constraints; no bulk copy |
| BGS-HIRES1 | 3 | 2 | display_only — display works; GFI is RGB only; coverage misses gold districts; download 404 |
| BGS-NATMAG | 3 | 5 | research — no separate endpoint; regional magnetic context only |
| BGS-ANGLESEY | 1 | 1 | research — no dedicated endpoint/licence verified; 118-site bbox overstates the island |

## Key evidence

- All 8 GetCapabilities endpoints resolved. Seven returned HTTP 200 with SHA-256 identical to `audits/capabilities.json`; the soil atlas `http://` URL returned 302 to `https://` and then the audited bytes.
- GetMap smoke tests: 50k overview 854 B fully transparent, detail 31,252 B; HiRes1 10,814 B / 42,816 B; radon 35,617 B / 1,282 B; minerals 13,059 B / 888 B; geophysics 111,478 B / 888 B; geochemistry 854 B / 1,620 B; boreholes both 445 B `LayerNotDefined`; soil 13,182 B / 939 B.
- Scratch MapLibre page rendered HiRes1 at z10, 50k at z13, radon at z9, and a 390x844 mobile viewport. CORS works when the browser sends `Origin` (BGS echoes it with `Vary: Origin`). EPSG:4326 lon,lat returns a blank tile; lat,lon renders. The `{bbox-epsg-3857}` token must stay literal.
- T10: three repeats per sample returned byte-identical images; latency 0.16–0.72 s; `Cache-Control: private`, no ETag/Last-Modified/Expires.
- WMS/raster integration gap: `addRasterLayer` only builds local `{z}/{x}/{y}.png` tiles (`web/src/map/map.ts:257-278`); the declared `image` kind is never rendered (`web/src/map/layerPlan.ts:18`, `map.ts:813-828`). `legal.ts:18-27` hardcodes attribution, ignoring per-layer values already in `layers.json` (`src/geocymru/publish/publish.py:1988-2001`). `Scene` has no coverage-mask or unavailable state (`web/src/map/scene.ts:62-68`).
