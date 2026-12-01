# Changelog

All notable changes to this project are recorded here.

The format is based on [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Deeper Welsh railway coverage: the OSM normaliser now retains closed and
  industrial sidings, spurs and yards (recovering 758 in-Wales service-filtered
  ways), classifies mainline, industrial, incline and tramroad lines, and adds
  numeric dates and eras. The former OSM layer is coloured by class.
- OpenHistoricalMap is a new separate CC0 railway collection: 465 clipped,
  dated line ways, filtered to CC0/public-domain elements, published under
  `data/ohm/` and `web/public/data/ohm/` with its own notice. It is not merged
  with OSM or the site register.
- A fourth railway toggle, *Historical network (OpenHistoricalMap)*, and a
  dedicated *Welsh Railways* guide explaining the mineral network, preserved
  survivors and the two collections.
- The Rheidol silver guide is now *Welsh Silver*, covering the Central Wales
  orefield, Halkyn–Minera and Parys Mountain, with the original Rheidol and
  Ystwyth material retained as the Central Wales section. It anchors to the
  `precious-metals-and-the-crown` theme.
- The alluvial-gold control is now a subheading inside the Gold & silver
  sidebar section rather than a separate top-level section.
- Current, heritage and closed railway lines are separate map layers and
  sidebar toggles; the heritage layer has its own PMTiles source.
- Published GeoCymru documentation: a task-oriented user guide, the data and
  methodology notes, and a technical reference, built with mdBook and served at
  `/geocymru/docs/`. The map topbar now links to it in a new tab, and the
  documentation source is link-checked in `tests/test_docs.py`.
- Internal review and audit working papers moved to `docs-internal/` so they
  stay tracked but are not rendered or copied into the published book.
- Guided tours: cited, Wikipedia-style guide articles in a split reading pane,
  with typed inline links that apply complete canonical map states and select
  records. First guides: *Welsh Gold* and the silver guide that later became
  *Welsh Silver*.
- Three further guided tours: *Welsh Copper*, *Welsh Coal* and *Welsh Slate*,
  with named states for the Great Orme, Parys Mountain, Swansea, the South Wales
  coalfield, Aberfan, Penrhyn, Dinorwic and the UNESCO slate landscape.
- Three regional guided tours: *Anglesey*, *North East Wales* and *The Welsh
  Valleys*, reusing the existing `conder-tokens`, `halkyn-minera` and
  `iron-and-steel` themes and cross-linking the copper, coal and slate guides.
- Two further geographical guided tours: *Mid Wales* and *South Wales*. *Mid
  Wales* reads the Central Wales orefield as a dispersed
  lead–zinc–silver–barytes field, reuses the `rheidol-silver` theme and
  cross-links the silver and medieval guides. *South Wales* follows Swansea
  Copperopolis, the Cardiff and Barry coal ports, Llanharry iron ore and the
  misleading `south_wales_limestone` district, reuses `swansea-smelting` and
  cross-links the valleys, coal, copper and Victorian guides. The geographical
  group now has five tours.
- Eight chronological guided tours: *Neolithic Wales*, *Pre-Roman Celtic Wales*,
  *Roman Wales*, *Post-Roman Wales*, *Medieval Wales*, *Early Industrial Wales*,
  *Victorian Wales* and *Twentieth-Century Wales*. Four new cited history themes
  (`neolithic-wales`, `iron-age-wales`, `post-roman-wales`, `medieval-wales`)
  anchor the earliest periods; the catalogue now lists the chronology first.
- Welsh railway overlay: current, heritage and historic closed lines from
  OpenStreetMap, with narrow gauge emphasised, click popovers for gauge, status
  and dates, and a gauge legend. Current, heritage and closed lines are separate
  toggles. Published as a separate ODbL collection under `data/osm/` and
  `web/public/data/osm/` with `osm/NOTICE.txt`; never merged into the site
  register. The Victorian, Welsh Slate, Early Industrial, Welsh
  Coal and Welsh Valleys guides use the new layers.
- Full editorial rewrite of all sixteen guided tours as argued, causal stories,
  with a new `!>` "GeoCymru inference" block that separates cited fact, model
  output and interpretation. The rewrite adds the
  `deindustrialisation-and-after` history theme and cited ONS/Welsh Government
  demographic and economic sources for the coal, population, language and
  service-economy story.
- `config/guides/*.yaml`, the `src/geocymru/guides/` parser/validator/publisher,
  `/data/guides/index.json` and `/data/guides/<slug>.json`, and
  `?guide=<slug>&section=<id>` deep links. Guide links use one
  `applyGuideState` transition through the existing `applyUrlModel`; there is no
  second filter path.
- `docs/guides.md` and the guide content contract in `config/guides/README.md`.
- Pure `Scene` value in `web/src/map/scene.ts` and the `applyScene`
  interpreter in `web/src/map/map.ts`.
- Data-free CI for Python lint/types/tests, the web gate, the production build,
  the documentation book and packaging.
- Per-file SPDX headers on first-party code and scripts, with a pytest check.
- `CHANGELOG.md` and `AUTHORS.md`.
- `geocymru precious --workers` and the `GEOCYMRU_WORKERS` override, with a
  bounded GDAL cache budget (four threads by default).
- Alluvial gold estimate map layer, featured sidebar card and per-reach panel,
  with `?reach=<wbid>` deep links, a generalised screening tile and
  `precious/alluvial.json`. The layer is off by default and explicitly
  uncalibrated.
- Site-structure inference: stated/observed metal sites are clustered at 1 km
  with a 4 km span cap, fitted with a principal-axis trend and mapped-fault
  alignment, and linked to quarry/stoneworking probes. New `mine_clusters`,
  `site_structure` and `site_associations` tables, a `mine_structure` map layer,
  a structural-setting section in the site panel, and MCP `mine_clusters` /
  `mine_cluster` tools.
- A quarry-exposure host fallback and trend-weighted neighbour support in
  `infer`, with `host_source`, `host_probe_id` and `host_basis` on
  `site_inference`.
- Gold/silver screening gains a record-derived `structure` brownfield criterion
  and extends silver support to `max(quarry_exposure, structure_support)`; the
  geology-only headline and tract table are unchanged.
- Independent review artefacts under
  `docs-internal/reviews/2026-11-29-independent-review/`
  with a verified findings set, owner sign-off queue and improvement plan.
- Evidence-class contract for commodities (`commodities_stated`,
  `commodities_observed`, `commodities_inferred`, `commodities_all` and
  per-commodity `commodity_evidence`), with observed/inferred chips in the site
  panel.
- Real gold/silver target synthesis: 93 gold and 92 silver targets render from
  `precious/targets.geojson` through `state.synthesis`, with score, calibration
  and caveat popovers.
- Per-unit model-evidence table for the 10 deposit models, and BGS
  process/environment plus terrain aspect/TPI-500/relative-elevation in the
  site panel.
- District, source, year-range and confidence filters with URL parameters and
  an active-filter summary.

### Changed

- The Guides dropdown groups tours as Mineral, Geographical and Historical.
  Every guide now declares a required `group` in `config/guides/*.yaml`, and the
  published index carries it.
- Guides now use one narrative architecture: a thesis, causal acts, map states
  that do analytical work, labelled inference, a single record-critique section
  and cross-links. Aberfan, the 1984–85 strike and Tower have one chronology
  home in *Welsh Coal*; other guides take a distinct angle and link to it.
- The history graph has 22 themes with the new `deindustrialisation-and-after`
  theme, three new entities and six cited relations.
- `geocymru infer` now refreshes `site_geology`, `site_districts` and
  `quarry_exposure` before inference; the quarry-exposure builder moved from
  `precious/exposure.py` to `infer/exposure.py`. A clean `infer` no longer
  depends on a hand-built join.
- The site panel labels a probe-supplied host as "Host rock (quarry exposure)"
  and names the association.
- Pinned the tippecanoe Docker image by digest (`v1.24.1`).
- Terrain pitch is a `terrainPitch` effect; `applyPaint` no longer moves the
  camera.
- Layer visibility uses the total chain
  `visibility -> defaults -> config.default -> false`, shared by the renderer
  and the sidebar.
- `selection-site-halo` is a derived layer, not part of the `sites` config
  family.
- The NMRW heritage join is wired into `build_inference`; a clean `infer`
  rebuilds `site_features` and observed commodities.
- Precious estimates now publish only the reachable flat-uplift model; the
  withdrawn v1 province/fairway/cluster/indicator builders, criteria config and
  specialist lenses are retired, and the stale artefacts and MCP aliases are
  removed.
- The sidebar puts Layers and the map legend first, collapses the history and
  precious catalogues by default, and names the integrated inference register in
  the lede.
- Site-type, access and alluvial palettes are CVD-separated and meet a 3:1
  graphics-contrast floor.

### Fixed

- History images were audited against their Commons records. Two images that
  showed people rather than the named railway or quarry were replaced, the
  missing Parys penny token was restored, the Llechwedd image now shows the
  caverns, and several captions now label engravings and illustrations honestly.
- Inferred and observed commodities no longer render as stated; precious unit
  panels show only the selected unit plus parent/unallocated rows; intervals are
  labelled 80% P10–P90 with a not-reserves caveat.
- Source records distinguish loading, empty and error states; the closed mobile
  sidebar is hidden from the tab order; search supports Arrow keys and Enter.
- Missing `/data/*` paths return 404 in preview instead of the app HTML with
  HTTP 200.
- Alluvial reach scoring no longer references the removed `catchment` local,
  which raised `NameError` after the per-catchment feature hoist.
- Reaches are dissolved and line-merged before sampling, so the documented
  250 m spacing is applied to the connected waterbody rather than every noded
  WFD sliver. This changes some reach gradients, concavities, scores and
  classes relative to earlier builds.

## [0.1.0] - 2026-11-28

First public source snapshot. This version is declared in `pyproject.toml` and
`web/package.json`; no Git tag or package release was published for it.

### Added

- Consolidation of MINESCAN, NRW Metal Mines and Wikidata into a source-
  attributed register of 2,778 published mine, quarry and working sites, with
  entity resolution, stated/observed commodities and every site linked to its
  source records.
- BGS 1:625,000 bedrock, superficial and fault layers, GCR and RIGS geosites,
  NMRW heritage features, named WFD rivers and mining districts.
- Per-site terrain from the Welsh 1 m LiDAR DTM: elevation, slope, aspect,
  relief, TPI, roughness and landform class, plus hillshade, hypsometric and
  terrain-RGB tiles and contours.
- Inferred access, depth class, mineralisation style and surface-expression
  model with rule basis and confidence, kept separate from stated evidence.
- Gold and silver prospectivity: screening tracts, reporting units, Bayesian
  production estimates with 80% intervals and recorded-output floors.
- Curated Welsh mining history graph with cited entities, relations, themes and
  stops, and documented or thematic site links.
- Mineral tenure records and a public-domain/OGL/CC source corpus.
- Static open data contract: GeoJSON, CSV, Parquet, SQLite, PMTiles,
  Frictionless `datapackage.json` and `llms.txt`.
- Local MCP server over the same warehouse.
- MapLibre map with positive-selection filters, shareable URLs, search,
  detail panels, legends and a typed interaction algebra.
- Normative rendering standard (`docs/rendering-standard.md`), AGPL-3.0-or-later
  licence and notices, code of conduct, contribution and security policies.

### Changed

- Standardised UI interactions and updated terrain and precious-metal sources.
- Migrated history to reporting units and tiered history sources.
- Hardened the CDP theme smoke test.
- Skipped oversized CSV exports for GitHub Pages.

