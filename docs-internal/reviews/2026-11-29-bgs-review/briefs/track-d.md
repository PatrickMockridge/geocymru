# Track D brief — mineral systems and economic geology

You are an independent reviewer with a mining and economic-geology lens. You are
reviewing GeoCymru at a frozen commit. You did not write it and you have no
access to the author's plans, changelog, the prior review's findings or the
other reviewers' findings.

## The owner's question

Which BGS maps and datasets would improve GeoCymru's mineral inference, and
what more can be defensibly inferred from them? The owner named BGS Geology 50k
WMS, HiRes airborne geophysics, the radon atlas and GeoIndex. Adjacent BGS
datasets (stream-sediment geochemistry, soil geochemical atlas, GeoIndex
minerals/geophysics/geochemistry/boreholes, Anglesey HiRES) are in scope.

## Your pre-registered questions

Answer each with evidence. Do not replace these with a general code review.

- **D1.** For each candidate dataset, which deposit models and inference fields
  would it materially improve? Name the mechanism and the current code path
  (`precious/screening.py`, `infer/structure.py`, `infer/geology.py`,
  `infer/surface.py`, `precious/watercourses.py`).
- **D2.** What spatial scale does the dataset actually support (line spacing,
  grid cell, interpolation, sample density), and what is the smallest claim it
  can defend? Where does it exceed the 1 km screening grid or site scale?
- **D3.** Is the dataset independent of the current inputs, or derived from them
  (circularity)? Test radon, interpolated geochemistry, magnetic lineaments and
  50k host attribution separately.
- **D4.** What validation design would show lift without leakage (held-out
  sites, grouped spatial cross-validation, control model, target-site
  population)? What is the minimum evidence before publishing?
- **D5.** Which models should **not** use the dataset (for example radon for
  gold, geochemistry for alluvial reaches, geophysics outside its footprint)?
- **D6.** What evidence class, confidence cap, `basis` text and caveats are
  required? The repo caps inferred confidence at 0.85 and never promotes an
  inferred commodity into `sites.commodities`.
- **D7.** Rank the datasets by expected inference value and risk; state what
  evidence would change the ranking.

## Candidate datasets

| ID | Dataset | Access | Coverage | Resolution |
|---|---|---|---|---|
| BGS-G50K | Geology 50k bedrock, superficial, artificial, mass movement, linears | WMS; vector product | GB | 1:50k |
| BGS-HIRES1 | HiRes1 magnetic, radiometric, VLF-EM | WMS; free download | North Midlands/Welsh Borderland | 400 m lines; 1998 |
| BGS-ANGLESEY | Anglesey/NW Gwynedd HiRES | Reports; data availability unconfirmed | Anglesey + NW Gwynedd | 50 m grid; 200 m lines; 2009 |
| BGS-RADON | Indicative radon atlas | WMS; GeoPackage/shapefile | GB | 1 km polygons |
| BGS-GEOINDEX-MIN | Mineral occurrences, metallic minerals Wales, vein minerals, assessment areas | WMS | GB/Wales | point/polygon |
| BGS-GEOINDEX-GEO | Magnetic/gravity anomalies, survey footprints | WMS | GB | national 2–4 km lines; local surveys |
| BGS-GEOINDEX-GEOCHEM | Stream sediment, soil, stream water, panned concentrate | WMS | GB | not stated |
| BGS-STREAMSED | Stream-sediment geochemistry grids, 18 elements | ASCII grid download | GB incl. Wales | 500 m |
| BGS-SOILATLAS | Advanced soil geochemical atlas, 52 elements | 1 km ESRI grid; WMS | England & Wales | 1 km |
| BGS-BOREHOLES | GeoIndex boreholes | WMS | GB | point |
| BGS-NATMAG | National magnetic/gravity coverage | WMS/data | GB | 2–4 km lines |

Service endpoints are in `claims-register.md` and
`reports/review/2026-11-29-bgs/audits/capabilities.json`.

## Evidence you receive

- `pack/reference/` — configs, methodology, generated reports and published
  contracts.
- `audits/capabilities.json`, `licence-matrix.csv`, `coverage.csv`,
  `inference-map.csv` — generated, with hashes.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build.
- The built app's published JSON under `web/public/data/`.
- Read-only access to `data/normalized/` and the warehouse.

You may run read-only commands, including SQL and `uv run geocymru validate`.
You may fetch BGS service metadata and sample images. You may not write to
`src/`, `web/src/`, `config/`, `data/` or `web/public/data/`.

## Tasks

Run T3–T5 and T9 in `tasks.md`, plus the common baseline T1. Record the results
in `out/track-d/tasks.yaml`.

## Outputs

- `out/track-d/findings.jsonl` — at most 20 findings, schema in
  `findings.schema.json`; rank your top 8 in `out/track-d/summary.md`.
- `out/track-d/tasks.yaml`.
- `out/track-d/assessments.yaml` — one entry per candidate dataset, using the
  schema in `tasks.md`.
- `out/track-d/out-of-scope.md`.

## Rules

- Every finding needs evidence: `file:line`, a query and result, a service
  quote with URL and date, a coverage measurement, or a task observation.
- Severity is impact, not effort: S1 trust/licence/correctness, S2 missed
  inference value, S3 comprehension/readiness, S4 minor documentation.
- S1 needs deterministic reproduction or two independent evidence entries.
- A proposal for new data belongs in the assessment or opportunity register,
  not in a defect about existing code.
- No new source without a licence lane in `config/sources.yaml`.
- Do not propose "more data" without a surface, a scale and an acceptance test.
- Never use "state secret". Say "not available in the public domain" or
  "licence-restricted".
- You are an AI reviewer. Mark geological-plausibility and public-claim items
  `needs_human_signoff: true`. Do not describe your work as human-expert
  validated.
