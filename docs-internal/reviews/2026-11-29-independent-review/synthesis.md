# Synthesis — independent review 2026-11-29

**Verdict:** The pinned build (`74f07d5`) is a substantial open mining register
with genuinely distinctive inference layers, but it is **not releasable as an
"integrated inference register"** without fixes. Four trust-critical defects
reproduce deterministically: a clean checkout cannot rebuild the NMRW heritage
join; evidence classes are flattened so inferred and observed commodities render
as stated; precious unit panels attribute sibling units' production to the
selected unit; and the flagship Gold/Silver target-synthesis control changes only
the URL. A fifth, the published uncertainty method not being the method actually
run, repeats a prior audit. The prose caveats are often excellent — better than
the UI that carries them — but the data contract and several display paths
contradict the project's own rules.

This is an AI-only review. No human expert signed off on geology, estimates,
tenure, licences or accessibility conformance. The findings are reproducible
against source and generated data; their *geological and accessibility
conclusions* still need owner or expert confirmation where flagged.

## Verified counts

Every S1/S2 was re-read against code/data at `74f07d5`; the counts below were
recomputed by the synthesis editor.

| Item | Verified value | Note |
|---|---|---|
| Published / resolved sites | 2,778 / 2,795 | matches claims C-01 |
| Sites with a stated commodity | 1,944 | matches C-02 |
| Published sites with any commodity | 2,755 | matches C-02; 23 unresolved |
| Inferred-only sites | 802 | 1,182 inferred rows |
| Observed NMRW commodity sites | 42 (15 observed-only) | 43 rows |
| NMRW records vs joined features | 10,607 vs 1,767 rows / 1,024 sites / 1,717 NPRNs | README says all 10,607 are "joined" |
| Mine clusters / anchors / trends | 107 / 778 / 73 | 1,265 structure rows, 2,160 associations |
| Precious grid / tracts / units / regions | 20,789 / 80 / 13 / 8 | 19 estimates, 23 anchors |
| Gold / silver targets | 93 / 92 | published, not rendered |
| Alluvial reaches | 707 (186 high / 377 moderate / 144 low) | uncalibrated, 1 documented locality |
| History | 17 themes, 79 stops, 213 citations | claims register says 80 stops |
| Config layers / MapLibre ids | 14 / 40 | rendering standard says 36 in one sentence |

Finding counts after dedupe: **6 S1, 14 S2, 8 S3, 7 S4** (35 root causes from 51
filings). Twelve root causes absorbed 28 duplicate filings; no finding was
rejected as unsupported; one was downgraded (S3 -> S4, a documentation-only
count).

## What the panel agrees on

- **The caveat prose is strong.** The alluvial reach panel and the quarry-probe
  host panel are completable and correctly framed: screening estimate, not a
  resource; uncalibrated; absence is not evidence of absence; 1:625k outcrop
  proxy, not site-scale geology. All three tracks reached this independently.
- **The target-synthesis control is dead.** Three independent methods (pixel
  diff, canvas SHA-256, static call graph) show the pills change only the URL.
- **Evidence classes leak.** Inferred-only and observed-only commodities reach
  the panel through the stated route; 802 inferred-only and 15 observed-only
  sites are affected.
- **Precious unit attribution is wrong.** The same sibling rows and parent total
  appear under every unit in a parent record.
- **The NMRW heritage claim is a denominator error.** 10,607 records screened,
  1,767 joined.
- **The history graph is the best-served differentiator.** It is first-load,
  cited, and labels documented vs thematic links.

## What the panel disputes

- **T1 trend severity.** A calls the missing anchor count and trend confidence a
  task failure; B calls the popover a success with a minor gap; C calls the
  faint line and missing caveat a likely misreading. The synthesis keeps the
  data gap at S2 (REV-M-005) and the legibility gap at S3 (REV-M-011), because
  they have different fixes.
- **T9 MCP/downloads.** B recorded success (documented paths return 200, the
  placeholder is documented); C recorded failure (missing paths return HTML 200;
  `precious_clusters` returns `[]` while a served `clusters.geojson` holds 31
  stale v1 features). The synthesis accepts C: a 200 HTML body for a missing CSV
  is a soft 404, and the agent contract is wrong; the stale cluster file is not
  evidence of 31 current clusters.
- **Secondary-commodity inference.** B scores it warehouse-ready and `next`; A
  scores it calibration-dependent and `research`. The synthesis chooses
  `research`: running inference on 1,959 stated sites without a held-out
  precision test would breach the evidence rule.
- **Severity of the NMRW count claim.** A S1, B S3. The synthesis keeps S1
  because the overstatement is the README's main heritage proposition.

## What is strong and should not be disturbed

- The pure `Scene` boundary and the interaction registry/legend machinery.
- The recorded-floor accounting and separate Au/Ag units in the precious model.
- The tenure panel's "not an ownership register" framing.
- The history citation discipline (every theme/entity/relation/stop cited).
- The 1:625k host-rock caveat and the quarry-probe proxy caveat.
- The alluvial and district caveats.

## Limits

- **AI-only.** Three AI reviewers with independent contexts plus an AI synthesis
  editor. No human expert panel was commissioned. Do not describe this as
  "expert-validated".
- **No geological sign-off.** Findings that change public geological claims,
  modelled production, prior-only status, heritage attribution or tenure wording
  are marked `needs_human_signoff` and remain `pending_owner`.
- **No accessibility conformance claim.** Colour/CVD and keyboard findings are
  measured barriers against WCAG 1.4.11 and the audit's deltaE threshold, not a
  conformance audit. A human accessibility reviewer should confirm the palette
  and focus-order remediation.
- **No licence re-determination.** The review checked that data stays in its
  source lanes; it did not re-clear any source.
- **Runtime evidence is pinned to one build.** The browser captures were taken
  against `74f07d5` on 2026-11-29. A later commit may change the reproduction.
- **The province model is unresolved.** Whether to wire or retire
  `precious_provinces`/`fairways`/`clusters`/`indicators` is an owner decision;
  the review only establishes that the current contract is inconsistent.
- **Absent information stays absent.** Where information is not available,
  the review says "not available in the public domain" or "licence-restricted".
