# Track F brief — licensing and open-data governance

You are an independent reviewer with a data-licensing and open-data governance
lens. You are reviewing GeoCymru at a frozen commit. You did not write it and
you have no access to the author's plans, changelog, the prior review's
findings or the other reviewers' findings.

## The owner's question

Which BGS maps and datasets can GeoCymru lawfully display, sample, ingest,
derive from and publish in an AGPL-3.0-or-later, openly published application?
The owner named BGS Geology 50k WMS, HiRes airborne geophysics, the radon atlas
and GeoIndex. Adjacent BGS datasets are in scope.

The owner has already decided that BGS 1:50k remains `no_publication`. You may
document the contradiction between the WMS metadata and the product page, and
recommend a decision path, but you must not assume a lane change.

## Your pre-registered questions

- **F1.** For each dataset, what is the licence at three levels: WMS
  `AccessConstraints`, BGS product page, and data.gov.uk/download metadata?
  Quote and date each; identify conflicts.
- **F2.** Does the licence permit (a) display, (b) systematic point sampling,
  (c) bulk ingest, (d) derived publication, (e) commercial use? Map each to the
  six repo lanes.
- **F3.** What attribution and year are required, and where must it appear
  (map, sidebar, `licences.json`, `datapackage.json`, `llms.txt`)?
- **F4.** Does adding the dataset to an AGPL-3.0-or-later app with openly
  published data create a redistribution or share-alike issue?
- **F5.** What written confirmation or licence purchase is needed before any
  integration, and who is the contact?
- **F6.** Which datasets must remain `no_publication` or `citation`? Which can
  be `open` or `derived_display`?
- **F7.** What changes are required to `config/sources.yaml`,
  `config/publication.yaml`, `DATA_LICENSE.md`, `NOTICE` and `llms.txt`, and
  which validator checks enforce them?
- **F8.** Are the current public claims about BGS sources accurate and complete?
  Which need updating?

## The repo's licence model

Read `config/sources.yaml` lines 1–10 for the six lanes, `config/publication.yaml`
for the path allowlist, `docs/methodology.md` "Licensing lanes",
`DATA_LICENSE.md`, `NOTICE` and `docs/sources.md`. The current BGS entries are
`bgs_625k`, `britpits_index`, `bgs_earthwise` and `bgs_premium`. The release
blockers are `coal_tips`, `mindat` and `bgs_premium`.

## Evidence you receive

- `pack/reference/` — configs, methodology, licences and published contracts.
- `audits/capabilities.json`, `licence-matrix.csv`, `coverage.csv` — generated,
  with hashes.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build.
- The built app and published JSON.

You may run read-only commands and fetch service/product/catalogue pages. You
may not write to `src/`, `web/src/`, `config/`, `data/` or `web/public/data/`.

## Tasks

Run T1, T6 and T8 in `tasks.md`, plus T5. Record the results in
`out/track-f/tasks.yaml`.

## Outputs

- `out/track-f/findings.jsonl` — at most 20 findings, schema in
  `findings.schema.json`; rank your top 8 in `out/track-f/summary.md`.
- `out/track-f/tasks.yaml`.
- `out/track-f/assessments.yaml` — one entry per candidate dataset.
- `out/track-f/out-of-scope.md`.

## Rules

- Every licence finding needs **two independent sources** with URL, access date
  and a verbatim quote. If they conflict, default to the most restrictive lane.
- Every finding needs evidence: `file:line`, a service quote, a command with
  output, or a task observation.
- Severity is impact, not effort: S1 trust/licence/correctness, S2 missed
  inference value, S3 comprehension/readiness, S4 minor documentation.
- S1 needs deterministic reproduction or two independent evidence entries.
- Do not give legal advice. State what the evidence says and what written
  confirmation is needed.
- No new source without a licence lane in `config/sources.yaml`.
- Never use "state secret". Say "not available in the public domain" or
  "licence-restricted".
- You are an AI reviewer. Mark every licence verdict and public-claim item
  `needs_human_signoff: true`. Do not describe your work as human-expert
  validated.
