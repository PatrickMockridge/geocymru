# Guide editorial review, 29 November 2026

## Purpose

An adversarial review of all sixteen guided tours, followed by a full rewrite.
The review tests whether each guide has a thesis, a causal argument, human
stakes, evidence discipline, map integration, GeoCymru-specific inference,
distinct material and a useful cross-link position.

The rewrite is not a copy-edit. Every guide was restructured around an argument,
given a record-critique section, and linked into a more symmetric guide graph.
All sixteen `review_status` values remain `draft`; this review recommends
`reviewed` only after the repository owner has read the result.

## Method

1. Read all sixteen `config/guides/*.yaml` files and the guide contract in
   `src/geocymru/guides/`.
2. Score each guide 0–4 on eight criteria.
3. Check claims against the history bibliography and the published models.
4. Rewrite the guides in four batches, republishing and validating after each.
5. Re-measure prose, sections, citations, inference blocks, overlays, cross-links
   and exact 20-word duplication.

The scorecard in `scorecard.csv` is an editorial judgement, not a statistical
measurement. The measured counts are in `metrics-before.json` and
`metrics-after.json`.

## Rubric

| Code | Criterion | 0 | 4 |
|---|---|---|---|
| T | Thesis and causal argument | No thesis; list of facts | Clear thesis; each act causes the next |
| H | Human stakes and voice | No people, no stakes | Concrete people, work, risk, loss; active voice |
| E | Evidence discipline | Overclaims; tier-3-only claims | Cited facts, explicit uncertainty, disagreement named |
| M | Map/state integration | "Click this state" sections | Every state does analytical work; focus/overlays explained |
| I | GeoCymru inference/model depth | No model or project inference | Model output and project inference separated, with basis, confidence, caveat |
| U | Uniqueness and duplication | Episode retold in three guides | One chronology home; other guides add a distinct angle |
| X | Cross-link architecture | Hub/spoke asymmetry; dead ends | At least two inbound and two outbound guide links |
| P | Prose quality and structure | Dry enumeration; boilerplate | Hook, acts, transitions, concrete detail, no formulaic hedging |

Bands: 0–15 rewrite from scratch; 16–23 major rewrite; 24–27 targeted revision;
28–32 polish.

## Headline result

- 16 guides rewritten; 135 sections; 17,039 prose words; 298 links.
- 37 `!>` GeoCymru inference blocks; every guide has at least one.
- Tier-3 citations are 12.6% of the set; no guide relies on Wikipedia alone.
- Every guide has at least two inbound and two outbound guide links.
- Zero exact 20-word spans are repeated across guides.
- All 16 score at least 26/32; `welsh-coal` and `welsh-valleys` score 31/32.

Three hub guides run longer than the 1,200-word editorial target:
`welsh-coal` (1,585), `welsh-valleys` (1,493) and `welsh-copper` (1,400). The
extra length carries the deindustrialisation and copper-regime arguments; trim
only if the reading pane feels long on mobile.

## What changed

- A new `!>` inference block renders Basis, Confidence and Caveat as a distinct
  panel. It is not a generic callout.
- The history graph gained `deindustrialisation-and-after`, three entities and
  six cited relations.
- The guides now cite ONS Census 2021, Welsh Government GVA and *Cymraeg 2050*,
  the 1921 Glamorgan census, Beatty/Fothergill/Gore, Morgan, Jones, Gooberman
  and Janet Davies, alongside existing tier-1/2 sources and Wikipedia tier-3
  context.
- Episodes have one chronology home. Aberfan, the 1984–85 strike and Tower are
  told fully in *Welsh Coal*; *Twentieth-Century Wales* takes the political and
  regulatory angle, and *The Welsh Valleys* takes the community angle.

## Signoff

The review recommends `review_status: reviewed` for all sixteen guides after the
owner reads the scorecard and the changed claims in `evidence-gaps.md`. The
status was deliberately not flipped in this pass.
