# Task results

All scripted tasks completed successfully. The answer key reproduced exactly.

| Track | Task | Result | Key observation |
|---|---|---|---|
| D | T1 | success | 2,795 resolved / 2,778 published sites; 20,789 grid cells; 107 clusters; 1,265 structure rows; 2,160 associations; 707 reaches; 93/92 targets. |
| D | T3 | success | 50k covers 100% of Wales; HiRes1 428 sites/1,710 cells; Anglesey 118/963 bbox; other GB services use the Wales bbox. |
| D | T4 | success | 197 valid 1:50k point queries; period 173/195 (88.7%), broad lithology 168/186 (90.3%); 18 mismatches. |
| D | T5 | success | Stream sediment: 18 downloadable 500 m grids; soil atlas: 50 published Topsoil layers (BGS text says 52 analysed), 1 km. |
| D | T9 | success | 11 candidate assessments and 9 opportunities; dispositions written. |
| E | T1 | success | All 8 `GetCapabilities` endpoints resolve; 7 say OGL, GeoIndex minerals is empty. |
| E | T2 | success | 50k overview blank at 854 B, detail 31,252 B; HiRes1/radon/soil render; boreholes group layer `LayerNotDefined`. |
| E | T3 | success | Coverage recomputed from sites/grid/districts; HiRes1 zero in Central Wales/Dolgellau. |
| E | T7 | success | Scratch MapLibre page renders HiRes1 at z10 and 50k at z13; CORS works; `{bbox-epsg-3857}` token must stay literal. |
| E | T8 | success | Nine-row licence matrix with two independent quotes per row. |
| E | T10 | success | Repeated GetMap byte-identical; latency 0.16–0.72 s; `Cache-Control: private`, no ETag. |
| F | T1 | success | Baseline identical; 8/8 endpoints resolve; 7 OGL, minerals empty. |
| F | T5 | success | Stream sediment 18 grids; soil atlas 50 layers; UKSO download link 404, BGS page 200. |
| F | T6 | success | GeoIndex minerals 46 layers; Aberduna sample returns four commodity rows at one coordinate. |
| F | T8 | success | Dataset × source licence matrix with dated quotes and explicit conflicts. |

No task was blocked. The only failures are findings (licence conflicts, coverage
gaps, missing endpoints), not task execution failures.
