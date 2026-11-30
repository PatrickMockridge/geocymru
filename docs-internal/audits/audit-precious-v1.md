# Adversarial audit — gold and silver v1

**Verdict:** v1 does not perform geological screening. It reuses the approximate
mining-district circles, scores them, and then publishes buffer zones around the
known sites. The province map should be withdrawn and rebuilt.

This audit covers commit `1d39be3` and the generated artifacts under
`data/normalized/precious_*` and `web/public/data/precious/`.

## P0 — the geometry is not geology

- `src/geocymru/precious/provinces.py:52-56` `province_geometry()` is a union of
  `districts.parquet`. `config/precious/provinces.yaml` maps each province 1:1 to
  a district in `reference/districts.yaml`; there is no subdivision or
  geological clip.
- `reference/districts.yaml` builds unclipped geodesic circles
  (`src/geocymru/infer/districts.py:18-24`). All 13 v1 provinces have an
  isoperimetric quotient of 0.9991 and 60 vertices. Several extend into the Irish
  Sea and England.
- `config/precious/provinces.yaml` claims the geometry is "clipped to Wales".
  No clipping is implemented.

| v1 province | Area km² | Geometry |
|---|---:|---|
| Central Wales Orefield | 5,015.3 | circle, r = 40 km |
| West Wales metal mines | 3,211.1 | circle, r = 32 km |
| Mid Wales metal mines | 2,820.9 | circle, r = 30 km |
| North-East Wales metal mines | 2,118.8 | circle, r = 26 km |
| Halkyn–Minera | 1,516.9 | circle, r = 22 km |
| Snowdonia | 1,517.3 | circle, r = 22 km |
| Welsh Borderland | 1,516.8 | circle, r = 22 km |
| Anglesey and Parys Mountain | 1,015.9 | circle, r = 18 km |
| Dolgellau Gold Belt | 1,015.7 | circle, r = 18 km |
| Harlech Dome | 705.3 | circle, r = 15 km |
| Coed y Brenin | 200.6 | circle, r = 8 km |
| Dolaucothi | 200.6 | circle, r = 8 km |
| Great Orme | 50.2 | circle, r = 4 km |

## P0 — crossovers

| Pair | Intersection km² | % of smaller | % of larger |
|---|---:|---:|---:|
| Coed y Brenin inside Dolgellau | 200.6 | **100.0** | 19.8 |
| Coed y Brenin inside Mid Wales | 200.6 | **100.0** | 7.1 |
| Coed y Brenin inside Harlech | 197.7 | 98.6 | 28.0 |
| Harlech inside Dolgellau | 471.8 | 66.9 | 46.4 |
| Dolgellau inside Mid Wales | 667.1 | 65.7 | 23.6 |
| Halkyn–Minera inside NE Wales | 852.4 | 56.2 | 40.2 |
| Central Wales × Mid Wales | 1,166.6 | 41.4 | 23.3 |
| Harlech inside Mid Wales | 338.0 | 47.9 | 12.0 |
| Harlech × Snowdonia | 203.4 | 28.8 | 13.4 |
| Dolaucothi inside Central Wales | 49.2 | 24.5 | 1.0 |

Sum of province areas / union area = **1.27**. The overlap is a circle artefact,
not a geological boundary. 53 of 1,669 candidate sites fall outside their own
province; one `wls:unworked-lodes-157cff` is at (-7.554, 49.739), 436 km from the
Mid Wales centre, admitted by a `meirionnydd` alias.

## P0 — fairways are the input sites re-drawn

- `provinces.py:136-149` buffers known sites by 750 m. When there are no known
  sites it buffers faults by 500 m.
- 30 of 53 fairways are ≤2 km²: single-site buffers, not corridors.
- `length_km = sqrt(area)*1.5` and `width_m = 1500` are hardcoded.
- Depth is `unknown` for 9 of 13 provinces because the modal `site_workings`
  class overrides the deposit model.

## P0 — published numbers do not reconcile

- Central Wales accounting unit recorded **2,500,000 oz Ag**; the province row is
  **1,977,559 oz**. The **522,441 oz (20.9%)** residual is dropped when the unit
  is split into provinces.
- Harlech: 131,000 oz unit vs 128,729 oz of site anchors.
- `estimates.py:369-373` computes a reconciliation term that
  `estimates.py:405-407` does not use.
- Province rows are arbitrary sub-allocations of one unit, not independent
  estimates.

## P1 — fabricated precision

- Grade-based totals are split across every candidate site using ad-hoc weights
  (`0.4 + 0.6*features/3`, known/pathfinder bonuses, lognormal noise), including
  sites with no precious-metal evidence.
- Non-anchored sites receive lognormal draws published as P10/P50/P90 in
  `precious/sites.geojson` and shown in `PreciousSection.tsx` as "modelled
  historical output".
- 1,629 of 1,652 site estimates have no production anchor.

## P1 — documented method is not implemented

- `q_prior_mean`, `pi_prior_mean`, `pi_concentration`, `size_bias`,
  `cluster_sparsity_weight`, `crown_bias_weight`, scenario multipliers and
  `max_distance_to_province_km` are declared in
  `config/precious/assumptions.yaml` but are not read by `estimates.py`.
- The "under-recording %" is an ad-hoc sparsity index; `recorded_fraction` is
  near zero because only ~23 ledger sites count as recorded.
- Confidence is a weighted average, not calibrated.

## P1 — attribution and historical errors

- Gwynfynydd's 45,000 oz is tagged to `prov:coed-y-brenin`, making the porphyry
  province look like an orogenic gold producer. The mine is in the
  Mawddach/Dolgellau belt; the mill location is not the deposit.
- Halkyn–Minera's 8.18 Moz Ag P50 has zero recorded support (`anchors=0`) but
  confidence 0.6, above prior-only provinces.
- Parys's silver is extrapolated from one 78 g/t intersection and is not flagged
  prior-only.
- Rheidol Valley is a recognised silver district (GCR: silver-rich workings
  clustered between Talybont and Goginan). The Aberystwyth mint is tied to
  Cardiganshire silver regionally, not to one mine.
- The Vale of Rheidol Railway (opened 1902) carried ore to Aberystwyth harbour.
  The Cambrian route reached Shrewsbury/Birmingham, but goods traffic was mainly
  agricultural; no source documents Welsh silver/lead flowing to Birmingham.
  The Van Railway carried lead concentrate to Caersws.
- Birmingham Mint (Heaton, 1850) has no documented Welsh silver supply; Soho
  (1788) and Birmingham Mint are distinct.

## What must change

1. Retire `precious_provinces` and `precious_fairways`.
2. Separate **accounting records**, **reporting units** and **screening tracts**.
3. Fix parent/child reconciliation at draw level; keep unallocated residual.
4. Remove per-site P50 unless the site has a cited anchor.
5. Build a geology-only screening surface; keep known-site density as a separate
   brownfield extension.
6. Use grouped spatial cross-validation by documented camp/valley.
7. Clip to Wales; remove alias-based membership.
8. Correct the Rheidol/mint/rail/Birmingham narrative.

The rebuild is specified in the plan and in `docs/precious-metals.md`.
