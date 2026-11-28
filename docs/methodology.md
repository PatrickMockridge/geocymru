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

- `open` — may be published, with attribution.
- `open_sharealike` — may be published only in a separate collection. OSM is
  never merged into the register.
- `derived_display` — only our derived display may be published; never raw.
- `citation` — individual facts with attribution; no bulk extract.
- `per_item` — rights vary by item; publish only when the item rights register
  allows it (corpus works).
- `no_publication` — not ingested.

`geocymru validate` fails if a restricted source appears in a data file, if a
permitted source is missing attribution, or if counts drift without a deliberate
update to `config/expected_counts.yaml`.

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

## Adding a source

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
