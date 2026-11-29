# Precious-metals curation

This directory holds the interpretive, project-authored material behind
`geocymru precious`.

- `deposit_models.yaml` — published deposit-model lenses: targets, host rocks,
  criteria weights and output priors.
- `provinces.yaml` — production-entry and surface-indicator mapping to accounting
  units. The withdrawn v1 province geometry/fairway builder is retired; this is
  not a published province map.
- `surface_indicators.yaml` — documented quartz, gossan and host-rock localities
  that cannot be derived at 1:625k.
- `production.yaml` — cited recorded output and grade-based inputs. Individual
  facts only; no bulk extract.
- `assumptions.yaml` — draws and seed only. The 80% P10–P90 quantiles and the
  flat under-reporting uplift are constants in `precious/accounting.py`; the
  size-class, cluster-sparsity and Crown-bias priors are a research track.

Rules:

- Every province and production entry cites at least one external source.
- `recorded_total` means the figure is a floor or total; do not divide it by a
  reporting probability again.
- `grade_based` requires tonnes and a grade distribution. Halkyn's 1.9 Mt figure
  is orefield-wide.
- `scenario` rows are separate from Wales totals.
- Overlapping gold provinces share `au-harlech-dome`; their totals must not be
  summed.
- Prior-only rows are not measurements.
- No reserves, resources, grades or investment advice.
