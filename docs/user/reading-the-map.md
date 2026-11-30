# Reading the map honestly

GeoCymru mixes records with models. The interface labels the difference, but a
map can still look more certain than its evidence. This page is the short
version of what not to over-read.

## Evidence classes

- **Stated** — written in a source record.
- **Observed** — visible in a source layer or feature.
- **Inferred** — produced by a GeoCymru rule or model. Inferred rows carry a
  `basis` and a `confidence`, and confidence is capped at 0.85.

A source record is not automatically correct. Duplicate and mislabelled
Wikidata items are kept separate rather than guessed away. Placeholder names
such as "Mine 102" are retained because the coordinates and commodity may
still be useful, not because the name is reliable.

## What is regional

- The bedrock, superficial and fault layers are **BGS 1:625,000**. They are a
  regional overview, not a site-scale geological map.
- The district boundaries and district model are approximate.
- Host rock and nearest fault in a site panel are derived from the regional
  layer. Do not read them as a site-scale exposure map.
- The structural convergence score is an alignment of recorded workings, not a
  mapped vein and not a resource estimate.

## What is modelled

- The underground model (access, depth class, mineralisation style) is inferred
  from rules and cited references. **Depth is a class, never a point
  measurement.**
- Alluvial gold reaches are screening output, not measured concentrations.
- Gold and silver production figures are Bayesian historical models with 80%
  credible intervals. Recorded output is a floor. They are not reserves or
  resources.
- Target synthesis is an interpretation of the screening evidence.

## What is incomplete

- Coal coverage is improved but not a complete colliery register. The
  authoritative Coal Authority vector mine-entry data is paid; the free service
  is raster-only.
- Disused coal-tip locations are deliberately absent.
- OpenStreetMap railway coverage reflects OSM mapping. Current, preserved and
  former lines are shown, including industrial spurs and inclines where OSM
  records them; dates are recorded only where tagged. It is not a complete
  historical reconstruction.
- OpenHistoricalMap is a separate CC0 historical layer. It is strongest on
  dated main and branch lines and does not contain every quarry tramway. Its
  era colours are derived from source dates, not a live time filter.
- Some sources are excluded for licence reasons; see
  [Sources and licences](../sources.md).

## What is cited, not owned

Tenure records are cited, dated assertions about rights, permits and status.
They are not an ownership register and do not publish individual proprietors or
beneficial owners. Curated history is cited narrative, not a primary archive.

The full method, including the exclusion rules and the known limits, is in
[Methodology](../methodology.md). The per-source licences are in
[Sources and licences](../sources.md) and
[Licensing](../licence.md).
