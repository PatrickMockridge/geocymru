# Claims register

Every user-facing claim the reviewers should test. `Status` starts
`unverified`; synthesis changes it to `supported`, `stale`,
`different_denominator`, `ambiguous` or `false`.

| ID | Claim | Source | Verification pointer | Status |
|---|---|---|---|---|
| C-01 | 2,778 published sites; 2,795 resolved in total | README:29; methodology:220 | `sites.parquet` `is_published`; `published_sites()` in the audit | supported |
| C-02 | 1,944 sites have a stated commodity; 2,755 have any commodity; 23 are unresolved | README:31-35 | `site_commodities.parquet`; `site_inference.json` | supported |
| C-03 | 10,607 NMRW heritage features joined to sites | README:43 | `infer/heritage.py:build_heritage`; `site_features.parquet`; clean-room infer | false: 10,607 screened, 1,717 joined to 1,024 sites |
| C-04 | BGS host covers 2,771 of 2,795 sites; 5 use a quarry probe; 19 have none | methodology:220 | `site_geology.parquet`; `site_inference.json` `host_source` | unverified |
| C-05 | 107 clusters, 1,286 anchors, 778 anchored sites, 73 trends, 2,160 associations, 1,265 structure rows | methodology:233-235 | structure parquet tables; `reports/structure_sensitivity.csv` | unverified |
| C-06 | A trend is an alignment of recorded workings, not a mapped vein or resource | methodology:182-184; layers.yaml:219-223 | UI/panel copy; confidence and basis fields | unverified |
| C-07 | Inferred commodities never seed a cluster, probe or trend | methodology:166-168 | `infer/structure.py`; `site_commodities.parquet` | unverified |
| C-08 | Inferred confidence never exceeds 0.85 | methodology:157 | validators; each inferred table | unverified |
| C-09 | 20,789 screening grid cells; 80 tracts; 13 units; 8 regions; 19 estimates from 23 anchors | precious-metals:51-52, 168; precious/index.json | precious parquet tables and index | unverified |
| C-10 | Production intervals are 80% P10–P90, 20,000 draws, seed 20261128 | precious-metals:154-169; assumptions.yaml | `precious_estimates.csv`; UI bar | unverified |
| C-11 | Recorded output is a floor; gold and silver ledgers are never summed | precious-metals:154-169 | `precious_estimates.csv`; synthesis | unverified |
| C-12 | Tracts are not resources; confidence is a screening cap, not a probability | precious-metals:194-208 | tract rows and UI caveats | unverified |
| C-13 | Grouped spatial CV and 1/2/5 km sensitivity are outstanding | precious-metals:206; screening.yaml:34-41 | `spatial_cv`; validation output | unverified |
| C-14 | 707 alluvial reaches: 186 high, 377 moderate, 144 low | precious/alluvial.json | reach counts | unverified |
| C-15 | Alluvial screening is uncalibrated; one documented locality | precious-metals:109-112; alluvial_localities.yaml | `calibration_status`; locality count | unverified |
| C-16 | 17 history themes, 106 entities, 127 relations, 53 site links, 213 citations, 80 stops | history.md; reports/history_coverage.csv | history tables | stale: 79 stops |
| C-17 | Every history theme, entity, relation and stop has a tier-1/2 citation | history-sources:15-25 | validator checks | unverified |
| C-18 | Tenure records are cited assertions, not an ownership register; 13 assets, 3 rights, 1 permit | tenure.md:44-60 | `tenure_*` tables; display gate | unverified |
| C-19 | 14 config layers and 42 MapLibre layer ids (40 at review; 2 target layers added) | rendering-standard:80-81 | `config/layers.yaml`; `registry.ts` | fixed |
| C-20 | "36 MapLibre ids" | rendering-standard:245 | actual `MAP_LAYER_IDS` count | fixed: 42 after WP-04 |
| C-21 | The pipeline is idempotent and every stage is reachable | methodology:36-41; Makefile:23-42 | static call graph; clean-room infer | fixed: `build_heritage` wired into `build_inference` |
| C-22 | Every published site has at least one `site_sources` row | AGENTS.md | `site_sources.parquet`; validator | unverified |
| C-23 | The target-synthesis Gold/Silver pills show a target synthesis | Sidebar.tsx:287-309; contracts.ts:102-103 | URL state; `Scene` consumer; `synthesis_consumers.csv` | fixed: targets render in the Scene |
| C-24 | Alluvial gold is "not available as a public layer" and is inferred from open data | layers.yaml:192-197 | app copy; alluvial input tables | unverified |
| C-25 | The site register preserves source records and evidence classes | README:19-25; data contract | `site_sources`; `site_commodities`; MCP | unverified |
| C-26 | Coal tips, Mindat and premium BGS products are not included | methodology scope; sources.yaml | licence validation; data files | unverified |
| C-27 | The 1:625k host rock is not site-scale geology | methodology:130-132; UI copy | layers.yaml; DetailPanel copy | unverified |
| C-28 | A quarry probe is an outcrop proxy, not a site investigation | associations.yaml; methodology:198-214 | `site_associations`; UI copy | unverified |
| C-29 | The app is one map, one open dataset and one MCP server | README:19-25 | published data; MCP tools | unverified |
| C-30 | Corrections to previous claims: phantom BNJ record, Swansea "90% world copper", Sedgwick/Murchison credit, royal-ring tier | history-sources:89-113 | current history config and citations | unverified |
