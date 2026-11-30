# Independent review — 2026-11-29

**Status:** complete (AI-only). The three tracks produced 51 filings; synthesis
verified 35 root causes (6 S1, 14 S2, 8 S3, 7 S4). The deliverable is
[`improvement-plan.md`](improvement-plan.md), with the verified findings in
[`findings/merged.jsonl`](findings/merged.jsonl) and the panel's agreement and
limits in [`synthesis.md`](synthesis.md).

## Why this review exists

GeoCymru now carries a large interpretive layer: host-rock fallback, access,
depth, mineral style, structural clusters and trends, quarry probes, gold and
silver screening and production estimates, alluvial screening, history, tenure
and an MCP/data contract. The gates verify determinism, schemas, counts and
licences. They do not verify geological plausibility, information value or
usability, and no independent review has been commissioned.

The owner asked three questions:

1. Are we making the most of the information, and what more can be inferred?
2. Is the information displayed clearly — colour, sidebar, panel hierarchy,
   layering?
3. Does the app make the most of what is most unique about it?

## Method

Three reviewer tracks run against one pinned commit and one evidence pack:

| Track | Lens | Tasks |
|---|---|---|
| A | Mining and economic geology, inference value | T1–T5, T8 |
| B | Data science, pipeline integrity, uncertainty | T1–T5, T8 |
| C | Information design, cartography, UX | T1–T10 |

Reviewers are AI agents with independent contexts. They may read the code,
generated data and documentation in their snapshot, but not another track's
findings, the author's plan, `CHANGELOG.md` or the two prior adversarial audits
(`docs/ui-audit.md`, `docs-internal/audits/audit-precious-v1.md`). Synthesis cross-checks those
audits afterwards.

Every finding must cite evidence. The synthesis pass re-verifies S1/S2 findings
and records conflicts. The improvement plan groups verified findings into work
packages with files, gates, acceptance criteria and sequence.

## Independence limits

This is independent of the implementation context, not independent human
expertise. It is **not** "expert-validated". Findings about geological
plausibility, estimates, tenure/licence and accessibility conformance are
flagged `needs_human_signoff` and must be confirmed by the owner before a
public claim or model changes. No external human panel was commissioned.

The review does not use "state secret". Where public-domain information is
absent, it says "not available in the public domain" or "licence-restricted".

## Run metadata

- Review commit: `74f07d5bbab3ec1ac2f1c993249f6f45ddaac2e6`
- Gates at freeze: `make check` (140 tests), `make web-check` (106 tests and
  the UI gate), `uv run geocymru validate` — all passed.
- Generated evidence: `reports/review/2026-11-29/` (gitignored).
- Authored artefacts: this directory (tracked).
- The review harness is `scripts/review/audit.py`,
  `scripts/review/verify.py` and `web/scripts/review-capture.mjs`.

## Result in one paragraph

The register, history graph and caveat prose are strong. The build is not yet
an "integrated inference register": a clean checkout cannot rebuild the NMRW
heritage join, the public contract flattens stated/observed/inferred, precious
unit panels attribute sibling production to the selected unit, the Gold/Silver
target-synthesis control is dead, and the published uncertainty priors are not
the ones the reachable estimator runs. The unique model layers are computed but
poorly discoverable at first load. All six S1s are `pending_owner` in
`signoff.yaml`; no human expert has signed off.

## What is tracked

- `briefs/track-{a,b,c}.md` — frozen, pre-registered briefs.
- `claims-register.md` — user-facing claims and the code/data that should
  satisfy them.
- `tasks.md` — scripted task walkthroughs and recording format.
- `tasks/answer-key.yaml` — data-derived answers for the pinned build.
- `findings.schema.json` — the findings contract.
- `findings/` — per-track, merged and rejected findings.
- `tasks/results-*.yaml` and `tasks/summary.md` — task observations.
- `evidence-index.json` — every evidence reference and its hash.
- `adjudication.yaml` — conflicts and severity decisions.
- `synthesis.md` — what the panel agrees on, what it disputes, and limits.
- `improvement-plan.md` and `improvement-plan.yaml` — the deliverable.
- `signoff.yaml` — owner decisions on every S1.

Generated screenshots and audit CSVs stay under `reports/review/2026-11-29/`
and are not committed.
