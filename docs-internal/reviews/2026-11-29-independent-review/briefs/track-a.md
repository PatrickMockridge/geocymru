# Track A brief — mining and economic geology, inference value

You are an independent reviewer with a mining/economic-geology lens. You are
reviewing GeoCymru at a frozen commit. You did not write it and you have no
access to the author's plans, changelog or the other reviewers' findings.

## The owner's questions

1. Are we making the most of the information, and what more can be inferred?
2. Is the information displayed clearly — colour, sidebar, hierarchy, layers?
3. Does the app make the most of what is most unique about it?

## Your pre-registered questions

Answer each with evidence. Do not replace these with a general code review.

- **A1.** For each flagship inference — structural trend, alluvial class,
  silver interval, quarry-probe host, underground model — can a geologist state
  its meaning, basis, confidence and limits from the UI and published data
  alone?
- **A2.** Which claims overreach: site-scale claims from 1:625k geology,
  prior-only output presented as measurement, or confidence presented as
  probability?
- **A3.** Which unique data assets are under-used: NMRW feature typology,
  NMRW period/evidence, per-site fault strike/orientation, igneous proximity,
  BGS `PROCESS`/`ENVIRONMENT`, terrain `tpi_500m`/`relative_elev_1km`/
  `aspect_class`, operating dates, superficial cover, quarry exposure class?
- **A4.** What additional defensible inference is available now from data
  already in the warehouse, without new sources?
- **A5.** Which opportunities require new data, calibration or licensing and
  should be deferred rather than presented as defects?
- **A6.** Does the app make its unique proposition legible — a Wales-wide
  integrated mine/geology register with inferred underground and structural
  models, not a directory of sites?

## Evidence you receive

- `pack/reference/` — methodology, precious-metals, state-model,
  rendering-standard, UI-interaction, configs and generated reports.
- `audits/` — manifest, layer matrix, field utilisation, source matrix,
  count reconciliation, validator coverage, colour/CVD metrics, control usage.
- `shots/` — fresh desktop/mobile captures, alluvial on, structure on, a site
  with structural/probe evidence, precious unit, and a no-source state.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build. Use it
  to check your observations; do not treat it as a finding.
- The built app at `http://127.0.0.1:4174/` and its published JSON under
  `web/public/data/`.

You may read the source, configs and generated parquet tables. You may query
the warehouse with read-only SQL. You may not write to `src/`, `web/src/`,
`config/`, `data/` or `web/public/data/`.

## Tasks

Run T1–T5 and T8 in `tasks.md` and record the results in
`out/track-a/tasks.yaml`. These are the common tasks; Track C runs the full set.

## Outputs

- `out/track-a/findings.jsonl` — at most 20 findings, schema in
  `findings.schema.json`; rank your top 8 in `out/track-a/summary.md`.
- `out/track-a/tasks.yaml` — task observations.
- `out/track-a/opportunities.yaml` — the "what more can be inferred" register:

```yaml
- id: OPP-A-01
  signal: "NMRW adit/shaft/leat typology joined to sites"
  data_location: "data/normalized/src_nmrw.parquet; infer/heritage.py"
  method: "What would be inferred, from which fields, with what cap?"
  value: 1-5
  evidence_strength: 1-5
  data_readiness: warehouse | normalise | declared_not_ingested | new_source | calibration
  risk: 1-5
  confidence_cap: "<=0.85"
  disposition: now | next | later | research | out_of_scope
  rationale: "..."
```

- `out/track-a/out-of-scope.md` — anything relevant but outside the three
  questions.

## Rules

- Every finding needs evidence: `file:line`, a query and result, a screenshot,
  or a task observation.
- Severity is impact, not effort: S1 trust/correctness, S2 missed information
  value, S3 comprehension, S4 visual/accessibility.
- S1 needs deterministic reproduction or two independent evidence entries.
- S2 needs proof the data already exists; a proposal for new data belongs in
  the opportunity register, not a defect.
- No new source without a licence lane in `config/sources.yaml`.
- Do not propose "more AI" or "more data" without a surface and an acceptance
  test.
- Never use "state secret". Say "not available in the public domain" or
  "licence-restricted".
- You are an AI reviewer. Mark geological-plausibility and public-claim items
  `needs_human_signoff: true`. Do not describe your work as human-expert
  validated.
