# Track D — mineral systems and economic geology

**Verdict.** Of the eleven candidates, only one open dataset carries a
measured, material inference gain: BGS stream-sediment geochemistry. It lifts
discrimination for polymetallic silver-gold veins from chance (geology-only
AUC 0.456) to AUC 0.67-0.76, and for Harlech orogenic gold from 0.712 to 0.883.
The owner's two headline geophysics assumptions do not survive contact with the
footprints: HiRes1 covers 7-8% of Wales and 15% of sites, almost all in Halkyn,
and contains no gold-belt sites; the national magnetic/gravity baseline is 2 km
data that cannot resolve the 1 km grid. BGS 1:50k is the right scale to fix the
625k host layer, but the vector product is licence-blocked for bulk use even
though the WMS view is free. Three sources (1:50k, GeoIndex minerals, Anglesey) have unresolved or
unconfirmed terms. Nothing should be integrated until the licence lanes and the
WMS rendering path are resolved.

This is an AI review. Geological-plausibility, public-claim and
licence-sensitive items are marked `needs_human_signoff: true`; they are not
human-expert validated.

## Top 8 findings

| # | ID | Sev | Finding | Dataset |
|---|---|---|---|---|
| 1 | REV-D-001 | S1 | GeoIndex minerals WMS has empty `AccessConstraints`/`Fees`; its catalogue pairs OGL with `otherRestrictions` and a NERC no-reproduction notice. Treat as `restricted_unclear`. | BGS-GEOINDEX-MIN |
| 2 | REV-D-002 | S1 | 1:50k is free to view as WMS under OGL but costs GBP 0.23/km2 for commercial use; data.gov.uk says "Licence Not set". The repo's blanket "premium/excluded" conflates display with derivation. | BGS-G50K |
| 3 | REV-D-005 | S2 | Stream-sediment Pb/Zn/Cu discriminates polymetallic Ag-Au targets where the current geology model is at chance: Pb 0.759, Zn 0.673, Cu 0.721 vs 0.456. Harlech As 0.883 vs geology 0.712. As/Cu are anti-indicators for MVT. | BGS-STREAMSED |
| 4 | REV-D-003 | S2 | HiRes1 intersects 1,498.8-1,716.0 km2 of Wales (7.2-8.3%) and 428/2,778 sites (15.4%); 391 are Halkyn. Zero sites in Central Wales, Dolgellau, Harlech, Coed y Brenin or Dolaucothi. | BGS-HIRES1 |
| 5 | REV-D-008 | S2 | 1:50k disagrees with the 625k host at ~10% of 197 sampled sites (broad lithology 168/186, 90.3%; period 173/195, 88.7%). Direction is bidirectional: misses thin limestones (5) and small mafic intrusions (6), over-attributes igneous/tuff (6). | BGS-G50K |
| 6 | REV-D-004 | S2 | The free stream-sediment product is 18 element grids, not 52, and contains no gold. Gold can only be approached through As/Fe/Cu pathfinders; point data is premium. | BGS-STREAMSED |
| 7 | REV-D-007 | S2 | The screening criterion named `pathfinder` is a density of Cu/Pb/Zn/As/Ba *site records*, not measured chemistry (`screening.py:354-367`). Adding geochemistry under that name would double count known sites. | cross-cutting |
| 8 | REV-D-006 | S2 | The soil atlas 1 km grid is interpolated from 5,700 samples (~26 km2/sample, ~5 km effective), has 50 elements not 52, and no gold. It cannot defend 1 km anomalies and must not be combined with stream sediment in one score. | BGS-SOILATLAS |

Also recorded: 1:50k/Superficial WMS cannot render through the current raster
path (`map.ts:257-267`, REV-D-009); the persistent attribution is hardcoded and
does not carry the WMS acknowledgement (`legal.ts:18-29`, REV-D-010); radon is a
housing-hazard product derived from geology, not a mineral predictor (REV-D-011);
the GeoIndex geochemistry WMS is point symbols with a blank overview
(REV-D-012); Anglesey HiRES has no service or licence lane and only three VMS
targets (REV-D-013); GeoIndex occurrences overlap the register (REV-D-014); the
boreholes GetMap test requests a group layer and fails (REV-D-015); national
magnetic/gravity cannot support 1 km criteria (REV-D-016); GeoIndex geophysics
is a footprint/context theme (REV-D-017).

## Counts behind the verdict

- Baseline reproduced exactly (T1): 2,795 resolved / 2,778 published / 2,781 in
  the Wales bbox; 20,789 grid cells; 107 clusters; 1,265 structure rows; 2,160
  associations; 707 alluvial reaches (186/377/144); 93 gold and 92 silver
  targets.
- T4 sample: 198 sites, 197 valid 1:50k responses.
- Wales land area: 20,782.8 km2.
- Stream-sediment grids: 110,794 samples, 18 free element grids at 500 m.
- Soil atlas: 5,700 samples, 50 elements at 1 km (England and Wales).
- HiRes1 survey: 400 m lines, 1,200 m ties, 14,000 km2, 1998.
- Anglesey HiRES: 200 m lines, 50 m grid, 1,198 km2, 2009.
- National magnetic: 2 km lines; gravity: ~155,000 stations (~1 per 1.35 km2).

## Cause with file:line

- The host layer is 625k by construction: `src/geocymru/infer/geology.py:4-9`
  and `:98-100`; the 625k polygon lookup is `:82-102`. The screening grid repeats
  it at `src/geocymru/precious/screening.py:384-421`.
- The `pathfinder` name is record density:
  `src/geocymru/precious/screening.py:354-367` and `:609-615`.
- Fault/probe structure is driven by 625k faults and record-derived quarries:
  `src/geocymru/infer/structure.py:198-234` and `:904-924`.
- Alluvial reaches use catchment Au density and geology, not reach chemistry:
  `src/geocymru/precious/watercourses.py:257-284` and `:390-404`.
- WMS is not renderable: `web/src/map/map.ts:257-267` only builds local
  `{z}/{x}/{y}.png` tiles.
- Attribution is hardcoded: `web/src/lib/legal.ts:18-29`.
- The repo excludes 1:50k wholesale: `config/sources.yaml:578-591`;
  `web/public/data/llms.txt:79-80`.

## Dataset ranking (D7)

Ranked by expected inference value and risk, with the actionable disposition.
The priority column is the assessment score
`value x evidence x mean(technical, licence) / risk`.

| Rank | Dataset | Value | Evidence | Licence | Risk | Priority | Disposition |
|---|---|---:|---:|---:|---:|---:|---|
| 1 | BGS-STREAMSED | 5 | 4 | 4 | 3 | 26.7 | pilot |
| 2 | BGS-G50K | 4 | 4 | 2 | 3 | 16.0 | licence_required |
| 3 | BGS-HIRES1 | 3 | 3 | 4 | 3 | 10.5 | pilot (Halkyn only) |
| 4 | BGS-SOILATLAS | 3 | 3 | 4 | 3 | 10.5 | pilot (secondary) |
| 5 | BGS-GEOINDEX-GEO | 2 | 2 | 4 | 3 | 4.7 | display_only |
| 6 | BGS-GEOINDEX-GEOCHEM | 2 | 2 | 4 | 3 | 4.7 | display_only |
| 7 | BGS-ANGLESEY | 3 | 2 | 2 | 3 | 4.0 | research |
| 8 | BGS-BOREHOLES | 2 | 2 | 3 | 3 | 4.0 | qa_only |
| 9 | BGS-GEOINDEX-MIN | 2 | 3 | 2 | 4 | 3.8 | qa_only |
| 10 | BGS-NATMAG | 1 | 2 | 4 | 3 | 2.3 | display_only |
| 11 | BGS-RADON | 1 | 1 | 5 | 3 | 1.5 | display_only |

**Actionable now (open licence):** STREAMSED > SOILATLAS > HIRES1 (Halkyn) >
BOREHOLES/GEOINDEX-MIN (QA) > GEOINDEX-GEO/GEOCHEM/NATMAG/RADON (display).
**Inference value if licensed:** G50K would rank second because it is the only
dataset that fixes the host layer at the scale the screening grid claims.

What would change the ranking: (1) a BGS licence confirmation for the 1:50k
vector product would move G50K to a `pilot`/`integrate` path; (2) a second
documented gold camp would let stream-sediment As/Cu be spatially validated
rather than being a single-cluster result; (3) a HiRes1 coverage extension over
Central Wales would materially raise its value, but no such survey is in the
public service list; (4) a gridded, licence-confirmed GeoIndex geochemistry
download would compete with STREAMSED, but the current WMS is point symbols;
(5) a BGS confirmation that the minerals theme is OGL would move
BGS-GEOINDEX-MIN from `qa_only` to a reconciliation pilot, not an inference
source.

## Recommendation

1. Pilot stream-sediment pathfinders as a **new** criterion with its own
   `basis`, not as an extension of the record-density `pathfinder`. Start with
   Pb/Zn/Cu for polymetallic Ag-Au and As/Cu for orogenic gold; explicitly
   exclude As/Cu from MVT. Do not use stream-sediment values as reach
   measurements in `precious/watercourses.py`; at most they are a
   catchment-scale source proxy. Acceptance: leave-one-unit-out CV, +5
   percentage points capture at <=10% area, Pb/Zn/Cu control unchanged
   (REV-D-005, OPP-D-01/02/03).
2. Treat 1:50k as two products: a free OGL WMS view and a licensed vector/bulk
   product. Use point queries for QA only; do not write 50k attributes to
   `data/` (REV-D-002, REV-D-008, OPP-D-06).
3. Keep HiRes1 to a Halkyn-only MVT/carbonate pilot; do not put it on gold
   models or outside its polygon (REV-D-003, OPP-D-05).
4. Keep radon, national magnetic/gravity and GeoIndex geophysics as display
   context; do not add them to `GEOLOGY_CRITERIA` or `RECORD_CRITERIA`
   (REV-D-011, REV-D-016, REV-D-017).
5. Do not use GeoIndex mineral occurrences for inference density; reconcile
   them for QA only after the licence is clarified (REV-D-001, REV-D-014).
6. Before any WMS display, implement a typed WMS source and per-layer
   attribution, and test a leaf borehole layer (REV-D-009, REV-D-010,
   REV-D-015).

## Limits

The stream-sediment lift test is descriptive: the grids are kriged
interpolations, the 73 Harlech targets are one cluster, and grouped spatial CV
was not implemented. The soil-atlas grids were not downloaded; its element list
comes from the product page and the 50-layer WMS. Anglesey data availability is
unconfirmed. The licence determinations are evidence-based, not legal advice.
