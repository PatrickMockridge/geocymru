# BGS dataset review — 2026-11-29

**Status:** complete (AI-only). Three tracks filed 55 findings; synthesis
merged them into **23 root causes (5 S1, 13 S2, 5 S3)**. All 23 pass
`scripts/review/verify_datasets.py`. The deliverables are
[`synthesis.md`](synthesis.md), [`report.md`](report.md),
[`dataset-portfolio.yaml`](dataset-portfolio.yaml) and
[`implementation-plan.md`](implementation-plan.md). No product data, inference
code or app code changed; only the review harness and docs were added.

This review asks which BGS maps and datasets could improve GeoCymru's mineral
inference, under what licence, at what scale, and with what evidence. It is a
BGS-focused review; it does not re-run the 2026-11-29 application/UI review.

## Why this review exists

GeoCymru's inference currently uses BGS 1:625k bedrock, superficial deposits and
mapped faults, Welsh LiDAR terrain and the site record. `docs/methodology.md`
says the structural model uses "not geochemistry, geophysics or a 3D vein
model". The owner asked whether BGS Geology 50k, HiRes airborne geophysics, the
radon atlas and GeoIndex could improve the inference, and which adjacent BGS
datasets should be considered.

The question is not "which maps look useful". A WMS map is a display product;
inference needs vector, grid or point data that can be joined to a site or a
1 km cell under a compatible licence. The review tests that distinction for
each candidate.

## Owner decisions

- BGS 1:50k stays `no_publication`. The review may document the WMS/OGL
  contradiction and cost a paid licence, but it assumes no integration or
  display and cannot reopen the lane without the owner.
- Assess the four named datasets plus stream-sediment geochemistry, the soil
  geochemical atlas, GeoIndex minerals/geophysics/geochemistry/boreholes and the
  Anglesey HiRES survey.
- Deliver a review report, a per-dataset portfolio and a phased implementation
  plan. No data or code changes during the review.

## Method

Three AI reviewer tracks run against one pinned commit and one evidence pack:

| Track | Lens | Lead tasks |
|---|---|---|
| D | Mineral systems and economic geology | T3–T5, T9 |
| E | Exploration geophysics and geospatial engineering | T1, T2, T7, T10 |
| F | Licensing and open-data governance | T1, T6, T8 |

Reviewers have separate contexts. They may read code, config, generated parquet
and published JSON; run read-only queries; fetch BGS `GetCapabilities` and
sample `GetMap`/`GetFeatureInfo`; and write only to their own `out/track-x/`.
They may not see another track's findings, the author's plan, `CHANGELOG.md` or
the prior review's improvement plan. The evidence pack contains candidate names,
service URLs and neutral questions, not the owner's licence research or
provisional dispositions.

Every licence finding needs two independent sources. Where sources conflict,
the review defaults to the most restrictive lane until the owner decides. Every
S1 and every licence verdict is `needs_human_signoff: true`.

## Independence limits

This is independent of the implementation context, not independent human
expertise. It is **not** "expert-validated". Licence determinations are
evidence-based, not legal advice; BGS written confirmation is required before
any lane change. Geological and economic conclusions need owner or independent
geologist sign-off. Coverage calculations are bounding-box or footprint
approximations until the survey polygons are confirmed.

The review does not use "state secret". Where public-domain information is
absent, it says "not available in the public domain" or "licence-restricted".

## Run metadata

- Review commit: `6fb48824e52d96da8f80f8adb98239c3eee60a0a`
- Run id: `2026-11-29-bgs`
- Generated evidence: `reports/review/2026-11-29-bgs/` (gitignored)
- Authored artefacts: this directory (tracked)
- Harness: `scripts/review/bgs_audit.py`,
  `scripts/review/verify_datasets.py`, `scripts/review/portfolio_score.py`,
  `tests/test_review_bgs.py`
- Gates at freeze: recorded in `reports/review/2026-11-29-bgs/audits/manifest.json`

## What is tracked

- `briefs/track-{d,e,f}.md` — frozen pre-registered briefs.
- `claims-register.md` — public claims about BGS sources and the evidence that
  should satisfy them.
- `tasks.md`, `tasks/answer-key.yaml` — scripted tasks and data-derived answers.
- `findings.schema.json` — the findings contract.
- `findings/` — per-track, merged and rejected findings.
- `assessments/` — per-track dataset assessments.
- `dataset-portfolio.yaml`/`.md` — merged, scored, dispositioned.
- `adjudication.yaml` — conflicts and severity decisions.
- `synthesis.md`, `report.md` — what the panel agrees on, disputes and limits.
- `signoff.yaml` — owner decisions on every S1, licence verdict and integration
  disposition.
- `licence/` — draft BGS confirmation request and the 50k decision note.
- `pilots/soil-atlas.md` — WP-03 pilot result (open licence; no production
  criterion).
- `implementation-plan.md`/`.yaml` — the deliverable.
- `evidence-index.json` — hashes of authored and generated evidence.

## Result

The app is not short of maps; it is short of a licence-clear, joinable dataset.
The strongest scientific upgrade is the 500 m stream-sediment geochemistry grid,
but its catalogue metadata conflicts with the BGS product page, so it needs
written confirmation before ingestion. The only new dataset open on two
independent sources is the 1 km soil geochemical atlas, which is weaker and must
not be combined with stream sediment. BGS Geology 50k is the right scale to fix
host attribution — about one in ten sampled sites differs — but the vector
product is commercial and the owner has fixed `no_publication`. HiRes1 airborne
geophysics covers 428/2,795 sites and 0 sites in Central Wales or Dolgellau.
Radon and GeoIndex are context/QA, not mineral inference. The implementation
plan is licence-gated: confirm in writing, then pilot; do not integrate first.
