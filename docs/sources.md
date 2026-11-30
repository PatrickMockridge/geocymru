# Sources and licences

This page covers data only. Source code is licensed under AGPL-3.0-or-later;
see `LICENSE` and `NOTICE`. A data licence listed here is not a code licence and
does not relicense any other source's data.

All sources were checked live on 2026-11-29. Counts are the first-build values
recorded in `config/expected_counts.yaml`.

| Source | Dataset | Records | Licence | Lane |
|---|---|---|---|---|
| Natural Resources Wales | MINESCAN mine sites | 1,393 | OGL 3.0 | open |
| Natural Resources Wales | Metal Mines | 1,470 | OGL 3.0 | open |
| Wikidata | Welsh mines and quarries | 1,055 | CC0 1.0 | open |
| Wikidata | P1056/P186 products | 1,043 items | CC0 1.0 | open |
| RCAHMW / Coflein | NMRW mining and quarrying features | 10,607 | OGL 3.0 | open |
| Welsh Government | 1 m LiDAR DTM | 3.6 GB | OGL 3.0 | open |
| British Geological Survey | Geology 1:625k bedrock | 52 (Wales) | OGL 3.0 | open |
| British Geological Survey / Rothamsted Research | Advanced Soil Geochemical Atlas | 52 1 km grids; 20,637 Wales cells | OGL (archive text cites v2) | open |
| British Geological Survey | Geology 1:625k superficial | 8 (Wales) | OGL 3.0 | open |
| British Geological Survey | Mapped faults | 490 (Wales) | OGL 3.0 | open |
| Natural Resources Wales / JNCC | GCR site boundaries | 474 | OGL 3.0 | open |
| Natural Resources Wales | RIGS | 840 | OGL 3.0 | open |
| Natural Resources Wales | WFD river waterbody catchments, cycle 3 | 717 | OGL 3.0 | open |
| Office for National Statistics | Wales country boundary | 1 | OGL 3.0 | open |
| OpenStreetMap | Railway lines (current, preserved, former) | 8,879 mapped ways in Wales (2026-11-30) | ODbL 1.0 | open_sharealike |
| OpenHistoricalMap | Historical railway lines | 465 CC0 line ways in Wales (2026-11-30) | CC0 1.0 | open |
| OpenStreetMap | Quarries, shafts, adits | not yet ingested | ODbL 1.0 | open_sharealike |
| GeoCymru contributors | Curated history narratives, guides and precious-metal synthesis | `config/history/`, `config/guides/`, `config/precious/` | CC BY 4.0 | open |
| Wikimedia Commons | Allowlisted history images | per-file | per-file (PD/CC0/CC BY/CC BY-SA) | open |

## Endpoints

- DataMapWales WFS:
  `https://datamap.gov.wales/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&typename=<TYPE>&outputFormat=json`
- BGS 625k feature service:
  `https://services3.arcgis.com/7bJVHfju2RXdGZa4/arcgis/rest/services/BGS_625k_geology/FeatureServer`
- BGS soil atlas archive:
  `https://www.bgs.ac.uk/download/data-for-each-of-the-elements-in-the-advanced-geochemical-atlas-of-england-and-wales/?wpdmdl=48544`
- Wikidata SPARQL: `https://query.wikidata.org/sparql`
- Wikidata products: `https://www.wikidata.org/w/api.php?action=wbgetentities` (P1056/P186, batches of 50)
- NMRW heritage WFS: `https://datamap.gov.wales/geoserver/ows` with `CQL_FILTER` on `site_type`
- Welsh LiDAR DTM:
  `https://dmwproductionblob.blob.core.windows.net/cogs/lidar/wales_dtm_16bit_cog.tif` (3,601,904,014 bytes)
- ONS boundary:
  `https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Countries_December_2024_Boundaries_UK_BGC/FeatureServer/0`
- Overpass API (OSM railway lines): `https://overpass-api.de/api/interpreter`
- Overpass API (OpenHistoricalMap railway lines):
  `https://overpass-api.openhistoricalmap.org/api/interpreter`

## OpenStreetMap railway lines

The OSM railway layers are fetched from Overpass with `out tags geom` in the
Wales bounding box, then clipped to the ONS Wales boundary. The clean table
keeps current, preserved and closed ways and publishes three PMTiles:

- `osm/railways_current.pmtiles` — current and current industrial lines;
- `osm/railways_heritage.pmtiles` — preserved and tourist lines;
- `osm/railways_historic.pmtiles` — former lines, including industrial spurs,
  sidings, inclines and tramroads where OSM records them.

Closed and industrial sidings, spurs and yards are retained; passenger and
preserved station sidings remain excluded, as do crossovers and loops. Each
line carries `railway_class` (`mainline`, `industrial`, `incline`, `tramroad`,
`preserved` or `unknown`) and an era derived from its start/end dates where
present. The three layers are a separate ODbL collection under `data/osm/` and
`web/public/data/osm/`, with `osm/NOTICE.txt`. They are never merged into the
`sites` register or `site_sources`. Gauge is often absent or multi-valued and
only a minority of closed ways carry start/end dates; the layers are not a
complete railway history.

## OpenHistoricalMap railway lines

OHM is a separate CC0 historical source, not a mirror of OSM. The fetch uses
`way["railway"]` with `out tags geom`, clips to Wales and keeps line-like ways
only. Elements with an explicit non-CC0 licence, including NLS-derived tracing,
are excluded and listed in `reports/ohm_licence_exclusions.csv`. The current
clean table has 465 line ways, 261 named, 312 with a start or end date and 142
with a gauge; its PMTiles are `ohm/railways.pmtiles`.

The OHM layer is published under `data/ohm/` and `web/public/data/ohm/` with
`ohm/NOTICE.txt`. It is never merged with OSM or the site register. OHM is
strongest on dated main and branch lines; OSM carries most surviving trackbed
and industrial detail. Neither source is a complete historical reconstruction.

## Excluded sources

| Source | Reason |
|---|---|
| Disused Coal Tips in Wales | Publisher restricts to personal viewing; no research or commercial use. Link out to GOV.WALES. |
| Mindat | Terms forbid bulk extraction or copying into another product. Link out per site. |
| BGS Geology 1:50k | Vector product is premium. The WMS view is free but is not approved for display or inference; see `docs-internal/reviews/2026-11-29-bgs-review/`. |
| BGS BritPits | Premium; the open index is WMS-only and does not expose attributes. |
| BGS Mineral Resources 1:50k | Premium, about £0.14/km². |
| Coal Authority vector mine entries | Vector data is priced; only raster WMS is free. |

### BGS licence evidence

The 2026-11-29 BGS dataset review found that data.gov.uk records for the 625k,
50k, HiRes1, radon, stream-sediment and GeoIndex themes say "Licence Not set"
and reproduce NERC's prior-permission clause, while the BGS product or WMS pages
say Open Government Licence. `config/datasets.yaml` records the evidence and the
precedence rule; `docs/methodology.md` states how conflicts are handled. No new
BGS lane change should be made without written confirmation. The 50k vector
product remains `no_publication`, and the 50k WMS view is not approved for
display or inference.

## Tenure and corpus sources

Added for the tenure graph and source corpus; all checked 2026-11-28.

| Source | What is used | Licence / terms | Lane |
|---|---|---|---|
| HM Land Registry title register | Individual title facts and title numbers | Not OGL; personal data; £7 digital/£11 paper; no bulk | citation |
| HM Land Registry INSPIRE | Title extents only | OGL 3.0 since 1 July 2020 | open |
| Mining Remediation Authority | Coal vesting, coal licence areas, mine water | OGL 3.0; paid vector data excluded | open |
| The Crown Estate — Mines Royal | Gold and silver rights in Wales | No OGL; cite only; no land access | citation |
| Companies House | Corporate identity, corporate PSC, charges, filing metadata | Public-register reuse terms; not OGL; no officers or individual PSCs | derived_display |
| Natural Resources Wales public register | Individual environmental permits | NRW documents OGL; third-party documents not; no API | citation |
| SEC EDGAR / SEDAR+ / RNS | Filing metadata and links; NI 43-101, JORC, PERC | Public records / restricted feeds; no bulk text | citation |
| BGS BritPits index | Active/former site index | Index-level OGL; full fields remain premium | derived_display |
| Internet Archive | Public-domain OCR texts | Per item; PD Mark / NOT_IN_COPYRIGHT | per_item |
| HathiTrust | Bibliographic rights metadata | Per item; full text only after a verified open path | per_item |
| BGS Earthwise | Regional geology text | OGL 3.0 with UKRI attribution | open |
| Cadw | Historic-environment PDFs | OGL 3.0; per-file third-party images | open |
| Wikisource | Public-domain transcriptions | Underlying text PD; transcription CC BY-SA | per_item |
| BHL / Google Books | Metadata and PD items only | Per item; no previews | per_item / citation |

The `per_item` lane means a repository is not blanket-published: each work's own
rights determination in `config/corpus/works.yaml` controls whether text is
published. Individual proprietors, officers and PSCs are never published.

## History citations

The history graph has two provenance layers:

1. **Data sources** in `config/sources.yaml` (Wikidata, Wikipedia link-out,
   NRW/MINESCAN, RCAHMW/Coflein, BGS, Commons).
2. **Bibliography** in `config/history/citations.yaml`. These are citation
   records, not bulk-ingested datasets, and may point to Cadw, UNESCO, the
   British Numismatic Journal, NERC, the National Trust, local HERs, newspapers,
   books, ONS census releases, Welsh Government statistics or Wikipedia.

Every entity, relation, theme and stop cites at least one bibliography record;
every theme cites at least two. Each record has an authority `tier` (1
foundational, 2 specialist, 3 general reference) and a `scope` (national,
regional, site). Tier 3 is supporting only; every curated theme, entity,
relation, stop, site link and rule needs a tier-1/2 source, and every theme
needs a national or regional tier-1 anchor. The `lane` in `config/sources.yaml`
remains a licence/permission axis and is not the authority tier.

Wikipedia is cited and linked, never copied. ONS and Welsh Government pages are
cited under OGL-3.0; Wikipedia citations are CC-BY-SA-4.0 and remain tier 3.
Wikidata QIDs are verified at build time; mismatches go to
`reports/history_wikidata_suggestions.csv`. The full evaluation and foundational
corpus are in [history-sources.md](history-sources.md).

## Guides

`config/guides/` is project-authored prose under CC BY 4.0. It is not a new
external source: every guide links to a history theme and cites the bibliography
in `config/history/citations.yaml`. Guide images reuse the theme's allowlisted
Commons file and keep its per-file licence and attribution. The published JSON
is `/data/guides/index.json` and `/data/guides/<slug>.json`.

## Precious-metals citations

The gold/silver layer uses the same bibliography in
`config/history/citations.yaml`. Key additions:

- BGS Open Report OR/10/14 (Palumbo-Roe & Colman, 2010) for Central Wales and
  Halkyn–Minera production and geology.
- BGS Mineral Reconnaissance Programme Report 29 for the Harlech Dome.
- GCR Volume 36 site descriptions for Dolgellau, Dolaucothi, Parys and
  Halkyn–Minera.
- Competent Person's Report (2016) for the 131,000 oz Dolgellau total.
- Hansard (1889, 1891, 1901), *Attorney-General v Morgan* (1891), Royal Mines
  Acts 1688 and 1693, and the Crown Estate Mines Royal pages for the legal and
  record-loss context.
- BNJ 1911 for the Aberystwyth mint account.
- USGS Bulletin 1693 and Bonham-Carter (1994) for deposit models and
  prospectivity screening.

Production figures are individual cited facts, not bulk extracts. Halkyn's
silver is a grade-based model, not a recorded total.

## Attribution

- BGS: `Contains British Geological Survey materials © UKRI 2026`
- Natural Resources Wales: `Contains Natural Resources Wales data © Crown copyright and database right 2026`
- Cadw (if used): `Designated Historic Asset GIS Data, Cadw, 2026, OGL`
- ONS: `Contains OS data © Crown copyright and database right 2026`
- Wikidata: `Wikidata contributors, CC0 1.0`
- OSM: `© OpenStreetMap contributors, ODbL 1.0`
