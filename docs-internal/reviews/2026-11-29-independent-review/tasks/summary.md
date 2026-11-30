# Task results — synthesis

Review commit `74f07d5`. Task verdicts are the reviewers' recorded results; the
synthesis cross-checked them against the same build. `failure_control` means a
control did not do what its label promises. `failure_data` means the rendered
record was wrong or incomplete. `misinterpretation` means the task was
completable but the display made a wrong reading likely.

## Results by track

| Task | A (geology) | B (data science) | C (information design) |
|---|---|---|---|
| T1 mine trend | failure_data — anchors/trend confidence hidden; line faint | success — clickable trend with quantitative popover | misinterpretation — line faint at z8-10; no caveat on popover |
| T2 alluvial | success | success | success |
| T3 precious interval | failure_data — sibling rows and unlabelled interval | failure_data — unlabelled 80%; prior-only mislabel | misinterpretation — parent total attributed to selected unit |
| T4 commodity classes | failure_data — inferred shown as stated | failure_data — observed shown as stated; no basis | misinterpretation — inferred-only site shows active chips |
| T5 quarry-probe host | success | success | success |
| T6 filters | — | — | success — type/commodity/min-sources work; district/period absent |
| T7 district profiles | — | — | success — stated/inferred separated in district view |
| T8 target synthesis | failure_control — URL changes, map does not | failure_control — identical canvas hashes | failure_control — 0/1,296,000 pixels differ |
| T9 MCP/downloads | — | success — queries return; placeholder and stale artefacts recorded | failure_control — soft 404; `precious_clusters` returns `[]` |
| T10 mobile empty state | — | — | failure_control — perpetual "Loading source records…"; focus-order/layout defects |

## Agreement

- **T2, T5**: all tracks agree the alluvial reach panel and quarry-probe host
  panel are completable and well caveated. Residual gaps are the class
  thresholds (REV-M-017) and confidence semantics (REV-M-009), not task failure.
- **T3, T4, T8**: all tracks independently reach the same conclusion. T3 fails
  on sibling attribution and interval labels; T4 fails on evidence-class
  conflation; T8 is a deterministic URL-only control with zero map difference.
- **T1**: all three see the same trend data and popover; they differ on whether
  the missing anchor count and the faint line are a task failure (A), a success
  with a minor gap (B), or a likely misreading (C). The synthesis records both
  the data gap (REV-M-005) and the legibility gap (REV-M-011); they are
  different root causes and are not merged.

## Disagreement

- **T1 severity**: A filed S2, B filed no separate finding, C filed S3 and a
  separate popover finding. Synthesis keeps S2 for the missing trend evidence
  (REV-M-005) because the flagship inference cannot be judged from the displayed
  number, and S3 for legibility (REV-M-011).
- **T9**: B recorded the MCP/download contract as a success because every
  documented path returned 200 and the placeholder was documented; C recorded a
  failure because missing paths return the SPA HTML with 200 and
  `precious_clusters` returns `[]` while 31 clusters are published. Synthesis
  accepts C's reading: a 200 HTML response for a missing CSV is a soft 404
  (REV-M-035), and the placeholder/contract drift is a real defect (REV-M-012).
- **NMRW count**: A filed S1 and B filed S3 for the same false claim. Synthesis
  keeps S1 (REV-M-004) because the overstatement is roughly sixfold and is the
  README's main heritage proposition; B's lower rating addressed presentation.

## Tasks that could not be completed as specified

- **T6** district/period/source/confidence sub-tests could not be run because
  those filters do not exist. This is recorded as REV-M-032, not a blocked task.
- **T7** district profiles were completable, but the period/source dimensions
  requested by the task do not exist; district confidence is district-level, not
  site-level.
- **T10** the no-source state is not reachable through the published data (the
  fixture site has one source), so the reviewers blocked `site_sources.csv` to
  force the empty state. The observed perpetual loading is therefore a
  network-failure result; it is a real error/empty-state defect (REV-M-028) but
  not proof that a site with zero returned sources exists in the pinned build.
- **T9** the province/fairway/cluster/indicator artefacts could not be confirmed
  as regenerated; they are stale files outside the integrity manifest
  (REV-M-021, REV-M-012). Whether the province model should be retained is an
  owner decision, recorded as a human-signoff item.

## Cross-track note

Track B ran the clean-room infer that found the orphaned `build_heritage` join
(REV-M-020). Track A independently found the NMRW joined-count error
(REV-M-004). Together they show the same artefact is both wrong in the README
and unreproducible from a clean checkout. The synthesis sequences the join fix
and the count/validator guard first.
