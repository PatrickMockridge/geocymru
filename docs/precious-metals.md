# Gold and silver prospectivity

GeoCymru's precious-metals layer is a screening synthesis, not a resource
estimate. It combines the existing 1:625k geology, mapped faults, LiDAR terrain,
heritage features, geosites and stated/observed gold and silver occurrences into
deposit provinces and confidence fairways, then models historical production with
explicit uncertainty.

## What it is not

- Not a reserve, resource, grade or tonnage estimate.
- Not a 3D vein model. Depth is a class, not a measurement.
- Not based on geochemistry, geophysics, boreholes or mine plans that are not in
  the open record.
- Not legal, planning, safety or investment advice.

## Provinces

| Province | Model | Targets | Anchor |
|---|---|---|---|
| `prov:dolgellau-gold-belt` | orogenic gold | Au | Harlech/Dolgellau 131,000 oz Au |
| `prov:coed-y-brenin` | porphyry Cu–Mo–Au + epithermal Au–Ag | Au, Ag | shared Harlech accounting unit |
| `prov:harlech-dome` | orogenic / polymetallic | Au, Ag | shared Harlech accounting unit |
| `prov:dolaucothi` | stratabound Au–As | Au | Roman scenarios, 26,700–1,000,000 oz |
| `prov:central-wales` | polymetallic Ag–Pb–Zn veins | Ag, Au | 2.5 Moz recorded Ag |
| `prov:halkyn-minera` | MVT Pb–Zn–Ag | Ag | grade-based from 1.9 Mt Pb concentrate |
| `prov:anglesey-parys` | VMS Cu–Pb–Zn–Ag | Ag, Au | grade-based prior only |
| `prov:snowdonia` | polymetallic / VMS | Ag | prior only |
| `prov:great-orme` | carbonate-hosted Cu–Ag | Ag | prior only; silver is a trace |
| `prov:west-wales` | polymetallic veins | Ag, Au | prior only |
| `prov:north-east-wales` | polymetallic / MVT | Ag | prior only |
| `prov:mid-wales` | polymetallic veins | Ag, Au | prior only |
| `prov:welsh-borderland` | polymetallic veins | Ag | prior only |

`dolgellau-gold-belt`, `harlech-dome` and `coed-y-brenin` share the
`au-harlech-dome` accounting unit because their historical gold populations
overlap. Their totals must not be summed.

## Evidence

Reused inputs:

- Stated/observed Au, Ag, Cu, Pb, Zn, As and Ba in `site_commodities`.
- BGS 1:625k bedrock host period/lithology, igneous units and 490 mapped faults.
- 1 m LiDAR DTM metrics: slope, relief, TPI, roughness and landform.
- NMRW adits, shafts, spoil, leats and inclines.
- GCR and RIG geosites.
- Curated quartz, gossan and igneous-host localities.

Inferred Au/Ag rows are never used as known anchors. A feature that is not
recorded is "not recorded", not absent.

## Surface indicators

- **Basalt / mafic lava** and **rhyolite / tuff**: BGS igneous units.
- **Volcanic plugs / stocks**: felsic and intermediate intrusions. The 1:625k
  layer cannot distinguish a plug from a larger intrusion; the label says
  "possible plug/stock".
- **Faults**: mapped traces and density; orientation is a trend statistic, not a
  kinematic claim.
- **Quartz veins**: not mapped at 1:625k. Recorded only where documented.
- **Gossan**: curated documented localities, notably Parys Mountain.
- **Geosites and workings**: GCR/RIG and NMRW records.

## Expert lenses

The panel is a set of published screening models encoded in
`config/precious/specialist_lenses.yaml`: orogenic gold, stratabound Au–As, VMS,
MVT, polymetallic veins, porphyry, epithermal, carbonate-hosted, placer,
structural geologist, mining historian and records sceptic. It is not a claim to
have consulted named individuals.

Each lens votes on each province. The output records the vote, spread and
dissent.

## Production model

### Recorded anchors

| Anchor | Figure | Source |
|---|---:|---|
| Dolgellau/Harlech gold | 131,000 oz Au | 2016 Competent Person's Report |
| Clogau | ~81,000 oz Au | CPR |
| Gwynfynydd | ~45,000 oz Au | CPR / BGS Harlech report |
| Harlech Dome | ~130,000 oz Au from 1850; 70 named mines, 26 with records | BGS MRP 29 |
| Central Wales silver | ~2.5 Moz recorded; 486,296 t Pb concentrate; 153,193 t Zn concentrate | BGS OR/10/14 |
| Cwmystwyth | 33,509 oz Ag; 32,912 t Pb; 19,913 t Zn | BGS OR/10/14 |
| Halkyn–Minera | 1,900,000 t Pb concentrate; 346,500 t Zn concentrate; galena up to 550 mg/kg Ag | BGS OR/10/14 |
| Parys Mountain | >130,000 t Cu from 2.6–3.7 Mt ore; silver not recorded | GCR v36 |
| Dolaucothi | 830 kg (~26,700 oz) conservative; 1M oz high scenario | GCR v36 |
| Aberystwyth mint | 4,052 lb silver, £13,069, 1638–42 | BNJ 1911 |

### Bayesian Monte Carlo

For each accounting unit and size class, the model draws:

- `q`: probability a candidate site was a producer (Beta prior).
- `π`: probability a producer has a surviving record (Beta prior), lowered by
  small size, low data completeness, cluster sparsity and documented Crown
  reporting bias.
- `m`: output per producer (lognormal prior by size class).
- `κ`: size-bias correction.

The `q` prior mean is calibrated so `n_candidates × q × π` is consistent with the
number of recorded producers. Recorded output is a floor. Unrecorded producers
add a modelled component; the result is split across candidate mines.

Kinds:

- `recorded_total`: recorded floor plus unrecorded component.
- `recorded_sample`: partial return divided by reporting probability.
- `grade_based`: tonnes × grade distribution. Halkyn and Parys use this.
- `prior_only`: no cited anchor.
- `scenario`: explicit low/high values (Dolaucothi).

Intervals are 80% credible intervals (P10–P90). Wales totals are reported in
three tiers: anchored, grade-based and prior-only. They are never combined into
one headline without the tier breakdown.

## Record loss and Crown rights

The legal framework is cited, not paraphrased as a simple threshold:

- *Case of Mines* (1568) 1 Plowden 310; 75 ER 472.
- Royal Mines Act 1688 (1 Will. & Mar. c. 30), s.3.
- Royal Mines Act 1693 (5 & 6 Will. & Mar. c. 6).
- *Attorney-General v Morgan* (1891) on Gwynfynydd as a royal gold mine.
- The Crown Estate's Mines Royal role today.

The documented under-recording evidence:

- Hansard, 5 February 1891: 447 Crown leases/licences for gold and silver in
  Wales since 1885; royalties paid on five, totalling £1,578; the Crown had not
  insisted on pre-emption, so it could not state the exact royalty.
- Mineral Statistics: silver returns were not exact; silver at 3 oz/ton of ore
  or less was not recorded.
- BGS OR/10/14: recorded Central Wales outputs may not be the true total.

This is presented as structural under-recording, not deliberate concealment.

## History graph

The history theme `hist:theme:precious-metals-and-the-crown` links the legal
framework, the Aberystwyth mint, the Conder copper-token revolution, the Soho and
Birmingham mints, the 1891 royalty return and the present Crown Estate position.
Province nodes use `prov:<slug>` and connect to districts, commodities, themes,
Crown Estate entities and sites.

## Publication

Frontend artifacts under `web/public/data/precious/`:

- `index.json`, `provinces.geojson`, `fairways.geojson`, `clusters.geojson`,
  `indicators.geojson`, `sites.geojson`.
- `provinces/<slug>.json`, `citations.json`, `assumptions.json`,
  `validation.json`, `coverage.json`.

Flat exports: `precious_provinces`, `precious_fairways`, `precious_clusters`,
`precious_indicators`, `precious_evidence`, `precious_panel`,
`precious_site_links`, `precious_estimates`, `precious_production`,
`precious_validation` as CSV and Parquet. SQLite mirrors the tables.

MCP tools: `precious_overview`, `precious_provinces`, `precious_province`,
`precious_for_site`, `precious_estimates`, `precious_evidence`,
`precious_clusters`, `precious_validation`. Resources:
`geocymru://precious/schema`, `geocymru://precious/provinces`,
`geocymru://precious/assumptions`.

## Rebuild

```bash
uv run geocymru precious
uv run geocymru history
uv run geocymru build
uv run geocymru publish
uv run geocymru validate
```

## Limits

- 1:625k host and fault data are regional, not site-scale.
- No geochemistry, geophysics or boreholes.
- The model is prior-dominated where there is no anchor; those rows are flagged
  `prior_only`.
- Producer and reporting probabilities are not separately identifiable; the
  priors and scenarios are published so the assumption can be challenged.
- Halkyn's 1.9 Mt concentrate figure is orefield-wide, not Halkyn alone.
- The Crown/legal material is historical context, not legal advice.
