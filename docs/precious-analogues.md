# Gold and silver analogues

`config/precious/analogues.yaml` records the non-Welsh provinces used to
justify the screening heuristics. They are **conceptual comparisons**, not
fitted transfers: `transfer_weight` is the share of an analogue's reasoning
allowed to inform a Welsh target, and the numeric thresholds in
`config/precious/screening.yaml` remain heuristics. No analogue supplies a
grade, tonnage or resource number.

| Analogue | Region | Models | Transfer |
|---|---|---|---|
| Sierra Nevada Mother Lode | North America | orogenic gold, placer gold | partial (0.50) |
| Barberton Greenstone Belt | Southern Africa | orogenic gold | partial (0.45) |
| Zimbabwe Craton | Southern Africa | orogenic gold, placer gold | partial (0.45) |
| Witwatersrand Basin | Southern Africa | placer gold | **not transferable** |
| Butte Porphyry District | North America | porphyry Cu–Au–Mo | partial (0.40) |
| Andean Porphyry Belt | South America | porphyry, epithermal | partial (0.35) |
| Sierra Madre Occidental silver belt | Central America | epithermal, carbonate-hosted, volcanic-hosted Ag | partial (0.45) |
| Cerro de Pasco | South America | polymetallic Ag veins, epithermal | partial (0.35) |
| Coeur d'Alene | North America | MVT, polymetallic Ag veins | partial (0.30) |

## What transfers and what does not

- **Orogenic gold.** Structural control, slate–greenstone host association and
  the orogenic fluid model transfer. Archaean craton architecture, komatiite
  stratigraphy and the scale of the Sierra Nevada uplift do not.
- **Placer gold.** Downstream concentration in steep, incised valleys and
  gradient/trap-site reasoning transfer. Witwatersrand palaeoplacers are a
  different deposit class and are explicitly `not_transferable`; they are
  retained only to document why the comparison fails.
- **Silver.** Felsic-volcanic host affinity, epithermal Ag–Au zoning and
  carbonate-hosted Ag–Pb–Zn(Cu) mantos transfer as screening criteria. The
  Sierra Madre Occidental volcanic field, the Andean arc scale and the
  Belt-Purcell host sequence do not.
- **Porphyry.** Porphyry-epithermal transitions and felsic intrusive
  association transfer. Laramide or Andean arc geometry and the depth extent of
  a porphyry system are out of scope for a 1:625k surface screen.

## Publication

The analogue list is published as `precious_analogues.parquet` and
`reports/precious_analogues.csv`, and each synthesis target carries the
`analogue_ids` that apply through its supporting models. Citations resolve in
`config/history/citations.yaml`; the validator rejects an unknown model or
citation, and requires Witwatersrand to stay `not_transferable`.

These comparisons do not make the screening calibrated. Capture and lift stay
descriptive, and any tract or target built without grouped spatial
cross-validation says so.
