# Gold and silver

Gold and silver are modelled in three separate layers. They are never conflated:

| Layer | What it is | Carries production? |
|---|---|---|
| **Screening tract** | A geology-only favourability zone, plus a separate record-derived brownfield extension | No |
| **Reporting unit** | A non-overlapping spatial unit used for site assignment and shares | No independent total |
| **Accounting record** | A cited production total or mine output | Yes, once |

The v1 release failed because it used unclipped district circles as both the
screening geometry and the accounting unit. See
`docs-internal/audits/audit-precious-v1.md` for
the measured audit, including the 5,015 km² Central Wales circle, the 1.27
sum/union overlap ratio and the 522,441 oz reconciliation gap.

## Screening

`geocymru precious` samples a 1 km BNG grid clipped to the ONS Wales land
polygon. The grid is a sampling frame, not a claim of 1 km model resolution.
Each cell receives, per deposit model:

- host-rock membership from the 1:625k bedrock (a host gate, not just a vote);
- fault proximity and fault density from the mapped faults;
- igneous proximity where the model uses it;
- proximity to mapped surface indicators (GCR/RIG and curated quartz/gossan
  localities).

Missing criteria are renormalised over what is available; completeness is
published separately from favourability. The headline **geology** score uses no
known-site density. The **brownfield** score is built separately from Au/Ag
occurrence density, pathfinder density and NMRW workings, and is labelled as an
extension of the known record.

The cell score is Gaussian-smoothed at 1.5 cells before thresholding. Known
camps are smaller than the sampling frame; without smoothing they fragment into
components below the minimum tract area and are silently dropped.

Thresholds are searched from 0.30 to 0.80. The chosen threshold is the lowest
that keeps the published area within the 25% cap and every tract within
1,500 km². Tracts are four-connected components, at least 25 km², ranked by mean
score, and capped at eight per model. Metrics are recomputed on the **published**
tracts, not on the pre-filter selection. Naming requires at least 50% overlap
with a reporting unit of the same commodity; otherwise the tract is unnamed.

The **brownfield** score has a small `structure` criterion (weight 0.04–0.06),
read from the record-derived mine clusters in `infer/structure.py`. The
**support** term used by silver synthesis is `max(quarry_exposure,
structure_support)`, where `structure_support` is the stronger of the nearest
cluster-trend and quarry-probe evidence within 5 km, decayed at 2 km. Both are
record-derived and never enter `GEOLOGY_CRITERIA`; the geology-only tract table
and its capture/lift figures are unchanged. In the current grid, 7,980 of
20,789 cells have a non-zero structure support (mean 0.08, maximum 0.79).

A geological tract is published only when the model has at least five
documented target sites and its published capture beats both its area share and
the Pb/Zn/Cu control. Models that fail are concept-only and publish no tract.

Current output (2026-11-28):

| Model | Sites | Capture | Area | Lift | Status |
|---|---:|---:|---:|---:|---|
| MVT Pb–Zn–Ag | 112 | 84.8% | 10.1% | 8.4 | capture target met |
| Orogenic gold | 73 | 50.7% | 10.9% | 4.6 | area-capped, uncalibrated |
| Porphyry Au–Cu–Mo | 83 | 51.8% | 9.1% | 5.7 | area-capped, uncalibrated |
| Carbonate-hosted Cu–Ag | 241 | 36.1% | 7.3% | 4.9 | area-capped, uncalibrated |
| Polymetallic Ag–Au veins | 87 | 25.3% | 13.3% | 1.9 | area-capped, uncalibrated |
| Epithermal Au–Ag | 320 | 15.6% | 11.2% | 1.4 | area-capped, uncalibrated |

VMS (three documented sites), stratabound Au–As (two) and placer gold (lift below
1) publish no geological tract. VMS and stratabound still appear in the
brownfield layer, which is descriptive of the known record.

Validation targets are the sites assigned to reporting units with that deposit
model, not every silver site in Wales. Capture is therefore reported against the
documented population the model claims to screen. This is still a
knowledge-driven surface: 1:625k geology and 490 faults, with no geochemistry or
geophysics. Capture/area/lift are descriptive; grouped spatial cross-validation
is not yet implemented and the affected tracts say so.

## Alluvial gold reaches

`geocymru precious` also scores the named WFD waterbody network. A reach is a
single WFD river waterbody; elevations are sampled every 250 m from the 1 m
LiDAR DTM. The **geology/terrain** score uses host-rock fraction in the
catchment, alluvium fraction within 250 m, gradient, concavity, fault density,
catchment area and confluence. The **evidence** score uses Au occurrence
density in the same operational catchment, distance to the nearest Au
occurrence and NMRW workings within 1 km. The evidence score never changes the
geology class.

Before sampling, the WFD slivers for a reach are dissolved and line-merged into
connected lines, so the 250 m samples follow the waterbody rather than each
noded segment. That changes gradient and concavity, and therefore some reach
scores, classes and suppression outcomes, relative to builds made before the
merge; the documented 250 m spacing itself is unchanged.

On the map, reaches are a config layer (`alluvial_gold`) built from a tile
generalised to the ~200 m screening resolution. The layer is off by default and
revealed from the sidebar's alluvial estimate card. A reach panel shows the
component scores, model weights, rank, calibration status and caveats. The
estimate is uncalibrated and is never a resource estimate or a panning guide.

Reaches below 0.35, shorter than 0.5 km, with neither a catchment link nor Au
evidence, or with no host or alluvium support are suppressed. Classes are high
(≥0.62), moderate (0.48–0.62) and low (0.35–0.48). Confidence is capped at
0.85. Catchment area is a WFD management proxy, not DEM flow accumulation, and
the reach layer is not a resource estimate.

Validation uses `config/precious/alluvial_localities.yaml`. Localities are
never score inputs; each must be documented as alluvial (not lode) and is
snapped to the nearest reach. With fewer than five documented localities the
output is `uncalibrated_insufficient_validation` and no capture or lift claim
is made.

## Synthesis targets

The screening grid carries `ag_synthesis` and `au_synthesis` per 1 km cell.
They are **integrative rankings**, not the geology-only headline: the
geology-only tract layers remain the headline, and every target publishes
`score_geology`, `score_evidence` and `score_support` separately.

Silver synthesis is `0.68*ag_geology + 0.20*ag_evidence + 0.12*support`, where
`ag_geology` is the maximum over Ag-bearing models and support is
`max(quarry_exposure, structure_support)`. Gold synthesis is
`0.78*au_geology + 0.22*au_evidence`; placer gold is the separate reach layer
above and is excluded from the cell model. Models are combined by `max`, never
by summing, and Au and Ag are separate tables. The 0.68/0.20/0.12 weights are
unchanged; only the meaning of support is widened.

Targets are aggregated to reporting units and published tracts. A target needs
a mean synthesis score of at least 0.45 and at least one supporting model above
that threshold. Each row carries its dominant model, the list and count of
supporting models, both rank orders, confidence (≤0.85), components, analogue
ids, `why`, caveats and citations. `precious_gold_targets` and
`precious_silver_targets` are rankings and carry no ounces; they never add a
primary score to an alluvial reach score.

## Reporting units

`config/precious/reporting_units.yaml` defines 13 non-overlapping units in eight
parent regions. Boundaries are WFD operational or waterbody catchments (NRW,
OGL), site envelopes, or curated polygons; the boundary basis is published with
each unit. Priority resolves overlaps. Units include Rheidol Valley and Ystwyth
Valley separately, Goginan/Melindwr, Dylife, Van/Llanidloes, Nantymwyn, Harlech
gold, North-East Wales, Parys, Great Orme, Dolaucothi, Llangynog and Llanrwst.

A site gets at most one primary unit: point-in-polygon first, then nearest unit
within 2 km with a review flag, otherwise `unit:unassigned`. Only Au/Ag/Pb/Zn/Cu
sites are linked, so a slate or coal site cannot display a precious estimate.

Units are management and display partitions. They are not geological boundaries
and carry no independent production total.

## Accounting

`config/precious/production.yaml` supplies documented anchors. Parent records
(`rec:harlech-gold`, `rec:central-wales-silver`, `rec:ne-wales-silver`,
`rec:parys-silver`, `rec:dolaucothi-gold`) hold totals. Child unit shares are
computed from their cited anchors relative to the parent record; a single child
takes the whole record. Any residual is published as `unallocated`. Draws are
reconciled at the parent level, never by summing quantiles.

Each estimate carries an 80% P10–P90 interval, `n_draws`, method, assumptions,
citations and a confidence. `recorded_oz` is a floor. A unit with no anchor is
`prior_only` and is labelled as such in the API and UI; it is not a measurement.
The reachable model applies a flat lognormal under-reporting uplift and hardcoded
P10/P50/P90 quantiles; size-class, cluster-sparsity and Crown-bias priors are not
applied and are a research track. Au and Ag are separate ledgers and are never
added together.

Current output: 19 estimates from 23 anchors. The old Central Wales gap is now a
parent-record reconciliation plus an explicit unallocated row.

## Publication and consumers

- `precious/index.json`, `units.geojson`, `tracts.geojson`, `sites.geojson`,
  `targets.geojson`
- `precious/units/<slug>.json`, `citations.json`, `assumptions.json`,
  `validation.json`, `coverage.json`. Unit detail also carries `model_evidence`:
  mean geology, brownfield, support and confidence scores for every deposit
  model over the unit's screening-grid cells.
- Flat `precious_reporting_units`, `precious_regions`, `precious_site_units`,
  `precious_estimates`, `precious_site_anchors`, `precious_production`,
  `precious_validation`, `precious_grid`, `precious_tracts`,
  `precious_watercourses`, `precious_watercourse_validation`,
  `precious_gold_targets`, `precious_silver_targets`, `precious_analogues`

MCP tools: `precious_overview`, `precious_units`, `precious_unit`,
`precious_tracts`, `precious_tract`, `precious_for_site`, `precious_estimates`,
`precious_validation`. Resources: `geocymru://precious/schema`, `/units`,
`/assumptions`.

Tenure records link precious assets to cited rights and operating status; see
[tenure.md](tenure.md). The web map draws unit outlines and both tract layers. Deep links use
`?unit=<slug>`; `?province=` remains an alias for the legacy IDs that have a
unit successor. Tracts are informational popovers on the map; `?tract=` is not
yet a focus deep link.

## Limits

- Screening, not a resource assessment. No grades, tonnages or 3D vein model.
- Alluvial reaches cover named WFD waterbodies only; unnamed headwaters and DEM
  flow accumulation are out of scope, and catchment area is a management proxy.
- Gold and silver synthesis targets are rankings, not geology-only tracts; they
  are never added to accounting records or to each other.
- The geology layer is 1:625k; it is not site-scale mapping.
- Tract overlap between models is real and is not forced into a partition.
- WFD catchments and GCR polygons are management/conservation units, not
  orefield extents; their use as reporting boundaries is recorded.
- Confidence is a screening score cap, not a calibrated probability.
- Grouped spatial CV and 1/2/5 km sensitivity remain outstanding; tracts built
  without them are marked `area_capped_uncalibrated`.
