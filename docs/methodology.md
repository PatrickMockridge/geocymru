# Methodology

`geocymru` consolidates open data about the geology and mining history of Wales
into one register, one map and one machine-readable dataset. The design goal is
traceability: every published site can be traced back to the exact source
records and source snapshot behind it.

## Scope

- Bedrock and superficial geology at 1:625,000, plus mapped faults.
- Mine, quarry and working sites, current and historical.
- Geosites: Geological Conservation Review and Regionally Important
  Geodiversity Sites.
- Excluded: disused coal-tip locations (restricted by the publisher), Mindat
  localities (no bulk reuse), and BGS 1:50k / BritPits / BGS Mineral Resources
  (premium products).

## Pipeline

```
ingest -> normalize -> resolve -> infer -> precious -> history -> tenure -> corpus-index -> build -> tiles -> publish -> validate
```

- **ingest** fetches each source into `data/raw/<source>/` with a `.meta.json`
  sidecar recording URL, fetch time, byte count and SHA-256.
- **normalize** maps each source into a common record: name, aliases, type,
  status, commodities, dates, coordinates, region, geology and provenance.
- **railways** and **ohm** build separate railway line tables: OSM current,
  preserved and former lines under the ODbL `osm/` collection, and dated
  OpenHistoricalMap lines under the CC0 `ohm/` collection. Neither enters
  resolution or `sites.parquet`.
- **resolve** merges records that describe the same site.
- **infer** builds commodity, access, depth, district and surface inference.
- **precious** builds geology-only screening tracts, non-overlapping reporting units and Bayesian production estimates.
- **history** builds the curated history graph from `config/history/`.
- **tenure** builds cited mineral-rights and operating-status records from
  `config/tenure/`; see `docs/tenure.md`.
- **corpus-index** segments cached public-domain/open texts into page passages;
  fetching is a separate, network-only `geocymru corpus-fetch`; see
  `docs/corpus.md`.
- **build** writes the DuckDB warehouse.
- **tiles** writes PMTiles for the map.
- **publish** writes the static contract under `web/public/data/`.
- **validate** checks counts, geometry, provenance and licence lanes.

Every stage is idempotent. Re-running with a fresh cache is a no-op; `--force`
refetches.

## Entity resolution

Precision is preferred to recall: a false merge is worse than a duplicate.

- Only cross-source pairs are considered. Each site may contain at most one
  record per source. This blocks both direct and transitive same-source merges.
- Candidates are blocked by 1 km British National Grid cell.
- Names are compared with `token_sort_ratio` after removing only trailing
  generic words (`mine`, `quarry`, `level`, `workings`). An exact alias match is
  accepted as strong evidence; aliases are never fuzzy matched.
- A differing numeric or Roman suffix (`Quarry XIV` vs `Quarry XIII`) blocks a
  merge outright.
- Score = 0.55 name + 0.20 proximity + 0.15 type + 0.10 commodity.
- Auto-merge at 0.86 with a name score of at least 0.82. Pairs between 0.72 and
  0.86 are written to `reports/resolution_review.csv`, not merged.
- A cluster may not exceed 300 m across.
- Human decisions live in `reference/site_overrides.yaml` and always win.

Canonical records are chosen in the order Metal Mines, MINESCAN, Wikidata. The
canonical site type is the most specific member type (underground mine before
workings before unknown).

## Identifiers

Site IDs are `wls:<slug>-<hex6>`, where the hash covers the normalised name, the
1 km grid cell and the canonical source record. IDs are stable across refreshes
unless the canonical record changes. Overrides can pin or rename a site.

## Coordinates

Canonical coordinates are WGS84. The original British National Grid easting and
northing are retained on every record because Welsh source data and readers use
grid references. Geology polygons are clipped to the ONS Wales boundary.

## Status and confidence

`status` only records what a source states. There is no authoritative open list
of active quarries, so "active" is inferred from OSM tags and planning layers
where available and should be treated as indicative.

`n_sources` counts independent sources. `confidence` is 0.9 for a corroborated
site and 0.6 for a single-source site. A single-source record is a lead, not an
established fact.

## Licensing lanes

Each source is assigned a lane in `config/sources.yaml`:

- `open` — may be published, with attribution. OpenHistoricalMap railway lines
  use this lane and are published only under `data/ohm/` and
  `web/public/data/ohm/`.
- `open_sharealike` — may be published only in a separate collection. OSM is
  never merged into the register. The OSM railway layers are clipped to Wales,
  written to `railways.parquet`, and published only as `data/osm/` PMTiles;
  they never enter resolution or `sites.parquet`.
- `derived_display` — only our derived display may be published; never raw.
- `citation` — individual facts with attribution; no bulk extract.
- `per_item` — rights vary by item; publish only when the item rights register
  allows it (corpus works).
- `no_publication` — not ingested.

`geocymru validate` fails if a restricted source appears in a data file, if a
permitted source is missing attribution, or if counts drift without a deliberate
update to `config/expected_counts.yaml`.

### Dataset registry and licence precedence

`config/datasets.yaml` records each reviewed external dataset, its licence
verdict, what the licence permits (ingest, publication, display, derivation,
caching), two dated evidence items and a disposition. It does not replace
`config/sources.yaml`: a dataset becomes a source only when a work package
starts using it.

When BGS sources disagree, use this precedence:

1. a specific BGS product or WMS page that names the product and the permitted
   use;
2. the service `GetCapabilities` `AccessConstraints` and `Fees`;
3. data.gov.uk catalogue metadata.

The specific product page controls only when it is specific and the owner has
signed off; otherwise default to the most restrictive lane. The 2026-11-29
review found data.gov.uk "Licence Not set" on the 1:625k, 50k, HiRes1, radon,
stream-sediment and GeoIndex records while the BGS pages said OGL. BGS written
confirmation is required before any new lane change. The 50k vector product
remains `no_publication`; the 50k WMS is display-only and is not approved.


## Resources, underground model and surface expression

Commodities are collected as evidence rows in `site_commodities`, not as a flat
list. Each row has a commodity, a role, an `evidence_class` (`stated`,
`observed` or `inferred`), a source, a `basis` and a confidence. The site
register's `commodities` field is the stated set only; inferred commodities are
never promoted into it.

The history graph adds a fourth class, `curated`, for project-authored synthesis
with citations. Curated rows are kept in the history tables and are never
promoted into `sites.commodities`, `sites.first_year` or any stated table.

- **Stated** commodities come from MINESCAN `metals_sol`, Metal Mines `ore`,
  Wikidata `P1056` products and NMRW mine types.
- **Observed** commodities come from mapped NMRW records within 100 m of a site
  (for example `LEAD MINE` or `SLATE QUARRY`).
- **Inferred** commodities are added only where no stated or observed commodity
  exists, using the district mineral system and host rock, then a neighbour rule:
  sites with stated/observed commodities within 2 km (3 km if needed), weighted
  by host match and district, with at least three candidates and support ≥ 2.0.
  The neighbour rule is capped at 0.55 confidence, restricted for quarries, and
  never fed back into its own candidate index. Current coverage is 836 unresolved
  before inference, 34 after, and 23 published sites in the `NONE` group.

**Host rock** is a point-in-polygon join to BGS 1:625k bedrock, with superficial
cover recorded separately and the nearest fault distance. It is regional, not a
site investigation; nearest-neighbour matches are capped at 0.6 confidence.

**Underground model.** Access type is taken from NMRW adit/shaft/incline records
within 100 m, then site names, then site type, then terrain and district models.
Depth is a *class*: surface 0–30 m, shallow 0–100 m, moderate 30–300 m, deep
100–500 m. It is never a point depth. Mineralisation style is matched from the
district, host rock and commodities using `reference/mineral_systems.yaml`,
seeded from GCR Volume 36 (Wales chapter).

**Surface expression.** Per-site terrain from the Welsh 1 m LiDAR DTM gives
elevation, slope, aspect, relief, TPI, roughness and landform. Combining that
with NMRW features gives surface-expression classes such as valley-side adit,
ridge shaft field, quarry terrace, opencast bench or spoil mound. A feature that
is not recorded is reported as "not recorded", not as absent. The map also
publishes 50 m hillshade raster tiles (z6–11) clipped to Wales; they are a
regional backdrop, not a survey product.

**Districts.** `reference/districts.yaml` holds approximate orefield and
coalfield polygons and circles, hand-curated and labelled
`basis=curated_approximate`. Sites are assigned by polygon containment, then
nearest boundary within 2 km, then region alias, then `unassigned`. District
profiles combine measured aggregates with the inferred model and name a citation.
A profile built on three sites is weak and the confidence reflects that.

**Confidence.** Inferred confidence never exceeds 0.85. `basis` is
machine-checkable: `source:<id>:<field>`, `spatial:<id>:<feature>`,
`rule:<rule_id>`, `model:<system_id>` or `dem:lidar_dtm_1m`. The validator checks
that every inferred row has a basis and that model-based rows name a model.

## Site structure and associations

`geocymru infer` also builds a record-derived structural model. It is not a
geological survey and it never changes a stated or observed commodity.

**Anchors and clusters.** An anchor is a site with a stated or observed metal
commodity. Inferred commodities never seed a cluster, a probe or a trend. Anchors
are linked at 1 km with a 4 km maximum span (local union-find with a diameter
guard), and a cluster needs at least three anchors. The 1 km link was chosen
after the sensitivity run: at 1 km there are 107 clusters over 778 anchored
sites, with a median of 5 anchors and a maximum of 36. A 2 km link with an 8 km
span (the first setting tried) chained 1,058 sites into 95 much larger groups,
which is a district, not a vein-scale pattern. The full 0.5/1/1.5 km sensitivity
is written to `reports/structure_sensitivity.csv`, including a descriptive
Poisson null (1.4 expected 3+ sites at 1 km, versus 778 observed). The null is a
diagnostic, not a significance test.

**Trend.** A principal-axis fit on the anchor eastings/northings gives strike
(clockwise from north, 0–180°), linearity (λ1/(λ1+λ2)), length and width. A
trend line is published only with at least four anchors and linearity ≥ 0.60;
smaller or diffuse groups are published as clusters without a line. Mapped
faults within 2 km are scored by `max(0, cos(2Δ))`, weighted by distance, so a
parallel fault supports the trend and a perpendicular one does not. The line is
clipped to Wales and is an alignment of recorded workings, not a mapped vein.

**Access bias.** Recorded workings follow valleys and access routes as well as
lodes. The share of anchors on `valley_floor` is published as `valley_share`; at
0.60 or above, cluster and trend confidence are multiplied by 0.85. Site
coordinates are register coordinates, not survey control, so a trend inherits
their positional noise.

**Confidence.** Cluster and trend confidence are
`min(0.85, base + per_anchor × min(n, 6) + 0.20 × linearity + fault_weight ×
fault_alignment + 0.10 × probe_fraction)`, with `base=0.15`, `per_anchor=0.03`
and `fault_weight=0.20` (`0.15` for trends), then the valley penalty. Every row
carries `basis=rule:structure.cluster;...` and confidence ≤ 0.85.

**Quarry and stoneworking probes.** `reference/associations.yaml` defines six
rules, all record-derived:

| Rule | Condition | Confidence |
|---|---|---:|
| `quarry_on_mine` | quarry/opencast within 150 m, same BGS unit | 0.85 |
| `quarry_same_host` | quarry/opencast within 1.5 km, same BGS unit | 0.80 |
| `quarry_adjacent_mine` | quarry/opencast/processing within 300 m | 0.60 |
| `volcanic_probe_base_metal` | volcanic-host quarry within 2 km of Pb/Zn/Cu/Ag | 0.60 |
| `volcanic_probe_quartz_base_metal` | as above plus a curated quartz/gossan/igneous indicator within 2 km | 0.70 |
| `slate_probe_gold` | slate quarry/working within 2 km of a stated/observed Au site | 0.60 |

Probe commodities are stated/observed, or slate/stone lithology; inferred quarry
commodities are not used. The shared BGS 1:625k unit is a regional statement,
not proof of the same lode. `site_associations` records the rule, distance,
shared-unit flag, indicator ids and confidence; confidence is
`rule × (1 − 0.15 × distance/max_distance)`, capped at 0.85, and a nearest-host
anchor in a same-unit rule is capped at 0.75.

**Host fallback.** If a site's own BGS host is missing or only a nearest match
(confidence ≤ 0.6), a same-unit quarry probe supplies the host period and
lithology. The fallback is capped at 0.8, recorded as `host_source=probe` with
the association id, and never writes a commodity. In the current data the BGS
host covers 2,771 of 2,795 sites, 5 use a same-unit quarry probe and 19 have no
host; the fallback path has its own regression test.

**Trend-weighted neighbours.** The existing neighbour rule adds at most 25% to a
candidate's weight when the target is in a cluster with a published trend and
the candidate lies along it (`alignment = max(0, cos(2Δ))`, confidence ≥ 0.5).
The 2/3 km radius, host weights, district factor, stated/observed-only
candidates and 0.55 confidence cap are unchanged.

**Convergence.** `site_structure` combines cluster confidence (0.35), trend
confidence (0.25), best probe confidence (0.25) and commodity coherence (0.15),
capped at 0.85. Commodity coherence is the share of cluster anchors with the
site's primary stated/observed commodity. Current output: 107 clusters, 1,286
anchors, 778 anchors in clusters, 73 clusters with a trend, 2,160 associations
(1,796 same-host, 169 adjacent, 74 on-mine, 119 volcanic, 2 slate) and 1,265
sites with a structure row.

**Limits.** The model is record-derived and brownfield-only. It uses 1:625k
bedrock and mapped faults, not geochemistry, geophysics or a 3D vein model. It
does not identify a vein, a lode continuation or a resource; it flags where
independent evidence converges. Absence of a cluster is not evidence of absence.

## History graph

`geocymru history` builds a curated graph from `config/history/*.yaml`. Every
published site becomes a node with one structural district edge and one
`has_resource` edge per stated commodity. Documented site, person, organisation,
event, artefact and place links are cited; thematic site→theme links are
generated from stated/observed commodities and districts, labelled inferred and
capped at 0.85. World Heritage and mining-history themes are listed in
`docs/history.md`; the predicate vocabulary is in
`docs/history-vocabulary.md`.

Site links use explicit IDs first, then Wikidata/Metal Mines/MINESCAN source
records, then a unique exact name within a district. There is no fuzzy matching.
The graph does not republish Wikipedia article text; Wikipedia is a citation and
link-out. Commons images are hotlinked with per-file licence and attribution.

Citations are tiered: tier 1 foundational (national surveys, statutory/inquiry
records, scholarly syntheses, official heritage records), tier 2 specialist
(peer-reviewed/technical studies, catalogues), tier 3 general reference
(encyclopedia/news/tourism; supporting only). Every curated theme, entity,
relation, stop, site link and rule must cite a tier-1/2 source; every theme
needs a national or regional tier-1 anchor. Structural district context,
generated commodity provenance and image metadata are exempt. The validator
enforces this and writes `reports/history_source_quality.csv`. See
`docs/history-sources.md` for the evaluation and foundational corpus.

History navigation is knowledge-first. Selecting a theme, stop, entity, site or
precious unit changes the panel but does not move the map or select a region.
**Show theme extent** highlights every documented and thematic site and fits
their combined bounds; **Show stop on map**, **Show site on map** and **Show
precious unit on map** are the explicit camera actions. The same typed action
algebra drives the sidebar, panels and map clicks; see
`docs/ui-interaction.md`. The render law that turns that state into layers and
URL state, and the single MapLibre boundary, are normative in
`docs/rendering-standard.md`.

## Guided tours

`config/guides/*.yaml` holds cited long-form guides. Each guide links to an
existing history theme, which supplies its image and citation set; every
section cites at least one source and every guide has a tier-1/2 anchor. Prose
is original GeoCymru synthesis, CC BY 4.0, and no Wikipedia article text is
copied.

A guide's named map states are published as complete `UrlStateModel` values:
`view`, `filters`, `layers`, `query`, `colourBy`, `precious`, `terrain3d`,
`synthesis` and `focus`. `geocymru publish` expands every authored state against
the warehouse and rejects unknown sites, districts, units, reaches, themes,
stops, citations, layers and cross-guide links. `geocymru validate` checks that
the published JSON is current. At runtime a guide link is one
`applyGuideState` action through the same reducer and `applyUrlModel` helper as
`hydrate`; there is no second filter path. See `docs/guides.md`.

## Gold and silver prospectivity

`geocymru precious` builds three separate things from the same 1:625k geology,
faults, geosites and stated/observed occurrences: a geology-only screening grid
with thresholded tracts, a separate record-derived brownfield extension, and
non-overlapping reporting units used only for site assignment and production
shares. It also scores named WFD waterbodies for alluvial gold and publishes a
separate, non-additive gold/silver synthesis ranking over units and tracts. No
district circle or known-site density is used to draw the headline tracts. Deposit models and expert lenses are encoded in `config/precious/`;
`confidence` is capped at 0.85 and `basis` names the model and threshold.

Production is a Bayesian Monte Carlo estimate, not a resource estimate. Recorded
figures are floors; unrecorded mines add a modelled component. Parent accounting
records hold the total; child units receive explicit shares and any residual is
published as `unallocated`. Parent and child rows are never summed together, and
Au and Ag are separate ledgers. Intervals are 80% credible intervals. A model
with fewer than five documented target sites, or with capture no better than its
area share or base-metal control, publishes no geological tract. See
`docs/precious-metals.md`.

## Known limits

- The geology layer is 1:625,000; it is a regional overview, not a site-scale
  geological map.
- The BGS/Rothamsted soil geochemical atlas is a pilot: 52 one-kilometre grids
  interpolated from about 5,700 topsoil samples (effective resolution about
  5 km), with no gold. It is not a production precious criterion and is never
  combined with the stream-sediment grid in one score.
- Wikidata contains duplicate and sometimes mislabelled items. The resolver
  keeps them separate rather than guessing.
- Some source names are placeholders such as "Mine 102" or "no data in original
  database". They are retained because the coordinates and commodity are still
  useful, but they should not be treated as names.
- Coal-tip locations are deliberately absent. The map links to the official
  GOV.WALES viewer instead.
- Coal mines are under-represented. The authoritative Coal Authority vector
  mine-entry data is paid; the free service is raster-only. Open coverage comes
  from Wikidata and incidental MINESCAN records, not a complete colliery
  register. OSM `historic=mine` and the NMRW heritage-asset layer are the next
  enrichment.
- Records outside Wales are retained in the warehouse with `is_published=false`
  and listed in `reports/out_of_bounds.csv`; they are not published.
- The railway overlays are not a complete historical reconstruction. OSM
  carries mapped current, preserved and former lines, including industrial
  spurs and inclines; OpenHistoricalMap carries dated historical routes,
  strongest on main and branch lines. Only a minority of lines carry dates, and
  non-CC0 OHM features are excluded.

## Adding a source

The dataset registry in `config/datasets.yaml` is the first gate: record the
licence verdict, the permitted ingest/publication/display/derive/cache flags,
two dated evidence items and a disposition before adding a source.

1. Add an entry to `config/sources.yaml` with a lane, licence, attribution and
   access URL.
2. Write an adapter under `src/geocymru/ingest/`.
3. Map it into `SourceRecord` and add it to `ADAPTERS`.
4. If it describes sites, add it to `RESOLVE_SOURCES` and decide its canonical
   priority.
5. Add a count to `config/expected_counts.yaml` if the source is stable.
6. For history citations, add the work to `config/history/citations.yaml` and
   reference it from entities, relations, themes or stops. Curated history data
   does not need a `SourceRecord`.
7. For tenure facts, add the record to `config/tenure/` and a citation; see
   `config/tenure/README.md`.
8. For corpus text, add the work to `config/corpus/works.yaml` with a verified
   rights determination and citation; only PD/OGL/CC works may be indexed.
9. Run `make check` and inspect `reports/resolution_review.csv`.
