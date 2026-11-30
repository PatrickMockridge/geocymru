# Track D — out of scope and limits

## Not attempted

- **T2 (GetMap smoke tests) and T10 (caching/latency)** were not run as lead
  tasks. The hashed GetMap audit was used for status, content type, dimensions
  and SHA-256; a fresh timing/cache test was not made.
- **T6 (GeoIndex layer reconciliation)** was not run as a scripted task. The
  layer set was counted from `audits/geoidx_layers.json` (46 minerals, 17
  geophysics, 10 geochemistry, 12 boreholes) and the double-count risk was
  assessed, but no record-level match against the register was performed.
- **T7 (scratch MapLibre WMS overlay)** was not built. The raster path was
  inspected statically (`web/src/map/map.ts:257-267`); CORS, axis order and
  mobile behaviour are untested.
- **T8 (full licence matrix with two dated sources per row)** was not run as a
  lead task. The licence evidence in `assessments.yaml` uses the stored
  GetCapabilities and product/catalogue pages; the audit's `licence-matrix.csv`
  determination columns were left blank by the harness and are not treated as
  findings.
- **No source change, no data rebuild, no writes** to `src/`, `config/`,
  `data/`, `web/`, `web/public/data/` or `pack/`. Grids and GetFeatureInfo
  responses were written only under `out/track-d/evidence/`.

## Not resolved

- **1:50k and GeoIndex-minerals legal determination.** The evidence is
  conflicting (OGL service metadata vs a priced commercial product vs a
  catalogue `otherRestrictions`). The review records `restricted_unclear` and
  flags both for BGS/legal signoff; it is not legal advice.
- **Anglesey HiRES data availability.** Only the logistics and processing
  reports were found; no WMS endpoint, download product or licence lane was
  identified. The 200 m/50 m/1,198 km2 specifications are from the published
  survey paper.
- **National magnetic/gravity grid resolution.** The 2 km line spacing and
  ~155,000 gravity stations are quoted from the BGS/GSGB pages; the full grids
  were not downloaded or re-gridded.
- **Soil-atlas 52 vs 50 elements.** The BGS WMS page says 52, the UKSO page and
  the 50-layer service say 50. The discrepancy is recorded but not resolved
  with BGS; the soil grids were not downloaded.
- **Stream-sediment grouped spatial cross-validation.** The lift test is
  descriptive. A leave-one-unit-out / 5 km block CV, a nested threshold search
  and a no-geochemistry control are the next step; the repo's own
  `screening.yaml` still has `spatial_cv: false`.
- **Human-expert validation.** This is an AI review. Deposit-model mapping,
  anomaly interpretation, host-rock correctness and licence determinations are
  flagged `needs_human_signoff: true`.

## Observed but handed to another track

- **`docs/precious-metals.md` "Current output" table differs from the pinned
  build.** The documented porphyry capture is 51.8% at 9.1% area / lift 5.7;
  the pinned `precious_tracts.parquet` gives 30.1% at 7.8% area / lift 3.88.
  The documented polymetallic (87 sites, 25.3%) and epithermal (320 sites,
  15.6%) rows have no geology tract in the pinned build; only four models
  publish geology tracts (MVT, orogenic, porphyry, carbonate). This is a
  documentation/reproducibility issue, not a BGS-dataset finding, so it is not
  in `findings.jsonl`; it belongs to a docs/reproducibility track.
- **`audits/licence-matrix.csv` determination columns are blank.** The audit is
  a harness input; the review filled determinations in `assessments.yaml` from
  the stored pages rather than treating the blanks as a repo defect.
- **Coal-tip, OSM and premium-product questions** are outside this track: no
  coal-tip geometry was fetched or assessed, OSM was not considered for the
  register, and BritPits/Mineral Resources were not assessed beyond the shared
  `bgs_premium` entry.

## Independence

The review did not read `CHANGELOG.md`, `docs-internal/reviews/2026-11-29-independent-review/`,
any other track's output, or the author's plans. It read only the frozen brief,
tasks, schema, claims register, answer key, `pack/reference/`, `audits/`, the
source code, and the published data.
