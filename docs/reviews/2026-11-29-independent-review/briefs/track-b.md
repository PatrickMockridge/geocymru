# Track B brief — data science, pipeline integrity, uncertainty

You are an independent reviewer with a data-science and pipeline-integrity
lens. You are reviewing GeoCymru at a frozen commit. You did not write it and
you have no access to the author's plans, changelog or the other reviewers'
findings.

## The owner's questions

1. Are we making the most of the information, and what more can be inferred?
2. Is the information displayed clearly — colour, sidebar, hierarchy, layers?
3. Does the app make the most of what is most unique about it?

## Your pre-registered questions

Answer each with evidence. Do not replace these with a general code review.

- **B1.** Is every builder reachable from the CLI, Makefile or CI, and does a
  clean `infer` reproduce the published evidence tables?
- **B2.** Do published counts reconcile with source tables,
  `config/expected_counts.yaml`, README and methodology, allowing for different
  denominators?
- **B3.** Which config is dead or partially wired (for example
  `config/precious/criteria.yaml`, `specialist_lenses.yaml`,
  `assumptions.yaml`, `provinces.yaml`, `reference/landforms.yaml`)?
- **B4.** Are confidence, interval, evidence-class and `prior_only` semantics
  consistent across pipeline, published JSON, MCP and UI?
- **B5.** Which computed warehouse fields have no downstream consumer?
- **B6.** Do validators cover the flagship outputs, or only source-table drift?

## Evidence you receive

- `pack/reference/` — configs, methodology, generated reports and published
  contracts.
- `audits/` — manifest, orphan modules/functions, field utilisation,
  source→table matrix, count reconciliation, validator coverage, control and
  data contracts, reproducibility output.
- `shots/` — fresh captures for the task walkthroughs.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build.
- The built app and published JSON. You may query the warehouse read-only.

You may run read-only commands, including `uv run geocymru validate` and SQL.
You may not run generators that write `data/` or `web/public/data/`, and you may
not write to `src/`, `web/src/`, `config/` or either data directory.

## Tasks

Run T1–T5 and T8 in `tasks.md` and record the results in
`out/track-b/tasks.yaml`. T9 is optional but useful: exercise the MCP tools and
download links.

## Outputs

- `out/track-b/findings.jsonl` — at most 20 findings, schema in
  `findings.schema.json`; rank your top 8 in `out/track-b/summary.md`.
- `out/track-b/tasks.yaml` — task observations.
- `out/track-b/opportunities.yaml` — the "what more can be inferred" register,
  with the fields in `tasks.md`.
- `out/track-b/out-of-scope.md`.

## Specific measurements to reproduce or challenge

- Does a clean `infer` regenerate `site_features.parquet` and
  `site_commodities_nmrw.parquet`? If not, which published fields depend on
  them?
- Which source tables are read by inference but not produced by any reachable
  builder?
- Which config keys are validated but never scored?
- Which flagship outputs have an `expected_counts` entry and a validator check?
- Do the published counts and their documented denominators agree?
- Are confidence caps, interval semantics and `prior_only` consistent across
  the parquet, JSON, MCP and UI?

## Rules

- Every finding needs evidence: `file:line`, a command with output, a query
  result, a screenshot, or a task observation.
- Severity is impact, not effort: S1 trust/correctness, S2 missed information
  value, S3 comprehension, S4 visual/accessibility.
- S1 needs deterministic reproduction or two independent evidence entries.
- S2 needs proof the data already exists; a proposal for new data belongs in
  the opportunity register, not a defect.
- No new source without a licence lane in `config/sources.yaml`.
- Never use "state secret". Say "not available in the public domain" or
  "licence-restricted".
- You are an AI reviewer. Mark public-claim, estimate, licence/tenure and
  accessibility-conformance items `needs_human_signoff: true`.
