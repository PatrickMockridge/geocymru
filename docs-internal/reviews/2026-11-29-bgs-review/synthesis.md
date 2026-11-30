# Synthesis — BGS dataset review 2026-11-29

**Verdict:** GeoCymru does not need "more maps". It needs one licence-clear,
joinable dataset and a truthful account of what each BGS product can support.
The strongest scientific upgrade is the **500 m stream-sediment geochemistry
grid**, but its catalogue metadata conflicts with the BGS product page, so it
cannot be ingested without written confirmation. The only new dataset open on
two independent sources is the **1 km soil geochemical atlas**, which is weaker
and must not be combined with stream sediment. **BGS Geology 50k** is the right
scale to fix host attribution — about one in ten sampled sites differs from the
625k host — but the vector product is commercial and the owner has fixed
`no_publication`. **HiRes1 airborne geophysics is not a Wales-wide layer**: it
covers 428 of 2,795 sites and 1,710 of 20,789 cells, with zero sites in Central
Wales or the Dolgellau gold belt. **Radon and GeoIndex are context/QA, not
mineral inference.**

The review is AI-only. No human expert signed off on geology, licences or
coverage. Licence determinations are evidence-based, not legal advice; every one
is `pending_owner` in `signoff.yaml`.

## Verified counts

The three tracks filed 55 findings. Synthesis merged them into **23 root
causes: 5 S1, 13 S2, 5 S3**. All 23 merged findings pass
`verify_datasets.py`; no filing was rejected as unsupported.

| Item | Verified value | Source |
|---|---|---|
| Sites resolved / published | 2,795 / 2,778 | answer key, T1 |
| 1 km precious grid cells | 20,789 | answer key |
| Mine clusters / structure rows / associations | 107 / 1,265 / 2,160 | answer key |
| Alluvial reaches | 707 (186 high / 377 moderate / 144 low) | answer key |
| Gold / silver targets | 93 / 92 | answer key |
| HiRes1 coverage | 428/2,795 sites (15.3%), 1,710/20,789 cells (8.2%) | `audits/coverage.csv` |
| HiRes1 blind districts | Central Wales 0/769; Dolgellau 0/178; Harlech, Coed y Brenin, Dolaucothi, Snowdonia, slate belt, South Wales coalfield all 0 | T3 |
| HiRes1 concentration | 391 of the 428 sites are Halkyn | T3 |
| Anglesey bbox vs district | 118 sites in the rectangle; 80 in the Anglesey district | T3 |
| 50k vs 625k host | period 173/195 (88.7%); broad lithology 168/186 (90.3%) | T4, 197 valid sites |
| Stream-sediment discrimination | polymetallic Pb 0.759 / Zn 0.673 / Cu 0.721 vs geology 0.456; Harlech As 0.883 vs 0.712 | T5, descriptive AUC |
| Stream-sediment elements | 18, no Au/Ag/Mo/F | T5 |
| Soil atlas | 1 km, 52 downloadable element grids (WMS exposes 50), no gold, ~5,700 samples | T5, WP-03 |
| GeoIndex minerals layers | 46 mixed layers; one site returns four commodity rows | T6 |

## What the panel agrees on

- **50k licence is contradictory.** The WMS `GetCapabilities` says OGL/free;
  the BGS product page says "Open / Premium" and £0.23/km² for commercial
  vector use; data.gov.uk says "Licence Not set" and requires prior permission.
  The current `bgs_premium`/`no_publication` decision is safe but is a policy
  choice, not a resolved licence fact. See `config/sources.yaml:578-591`.
- **50k would materially improve host attribution.** The 197-site comparison
  found bidirectional errors: 625k misses thin limestones (5) and small mafic
  intrusions (6), and over-attributes igneous/tuff (6). That is enough to move
  MVT, porphyry and volcanic-host gates. The same licence would refine
  superficial cover and alluvium fraction for the alluvial screen. The action is
  a costed licence decision, not an integration.
- **HiRes1 cannot support the flagship gold belt.** It is a 1998 north
  Midlands/Welsh Borderland survey. The WMS `GetFeatureInfo` returns only
  rendered RGB, not cps/nT/K/U/Th, and the claimed free-download link is a 404.
  Display/context only.
- **Anglesey is not a public dataset yet.** The 2009 survey is scientifically
  relevant to Parys Mountain, but there is no verified public endpoint or
  licence lane; the 118-site bbox overstates the island.
- **Radon is not a mineral predictor.** It is an indicative 1 km housing-hazard
  product derived from geology, permeability, uranium and building stock.
  Context only; credit BGS and UKHSA.
- **GeoIndex is a family, not a dataset.** The minerals theme has empty
  service-level `AccessConstraints`, an ArcGIS REST "All rights reserved"
  copyright and a data.gov.uk "Licence Not set" record. It is at most a
  read-only reconciliation, never a bulk copy.
- **Stream sediment is the best science.** Track D measured real, model-specific
  discrimination. The 18-element product has no gold and the grid is
  interpolated; it needs a separate criterion id, grouped spatial validation and
  a written OGL confirmation.
- **Soil atlas is the best licence.** BGS and UKSO both say OGL for the 1 km
  grid. The archive has 52 element grids; the WMS exposes 50 layers. It is
  weaker, has no gold, and must not be combined with stream sediment.
- **WMS display is technically feasible but not a drop-in layer.**
  `addRasterLayer` only builds local `{z}/{x}/{y}.png` tiles
  (`web/src/map/map.ts:257-278`); the declared `image` kind is never rendered;
  `Scene` has no coverage-mask or unavailable state; `legal.ts:18-27` hardcodes
  attribution instead of reading per-layer values already in `layers.json`.
- **The current evidence model is sound.** Stated/observed/inferred separation,
  the 0.85 cap, the 1:625k caveat and the "not a resource" language should not
  be disturbed. New data must enter as a separately named evidence layer, never
  as a promotion into `sites.commodities`.

## What the panel disputes

- **Stream-sediment licence.** D and E called it open; F called it
  restricted_unclear because data.gov.uk says "Licence Not set". Synthesis
  chooses **restricted_unclear** and `licence_required`: the BGS product page
  says the grids are OGL, but the catalogue conflict is material and the safe
  default is written confirmation. The measured lift remains a pilot case.
- **HiRes1 disposition.** D called it a pilot; E/F called it display-only or
  licence-required. Synthesis chooses **display_only**: display works, WMS
  sampling cannot feed the model, and the numerical download is not cleared.
- **Radon disposition.** D/E called it open/display-only; F called it
  restricted/licence-required. Synthesis chooses **restricted_unclear;
  display_only**, because the BGS page and data.gov.uk conflict and the product
  is not a mineral measurement.
- **GeoIndex minerals.** D/E said qa_only; F said reject. Synthesis chooses
  **qa_only for a read-only reconciliation, reject for ingestion/publication**.
- **HiRes1 coverage severity.** E filed S1; D/F filed S2. Synthesis keeps
  **S2**: it is a missed-value/overclaim risk, not current data corruption.

## What is strong and should not be disturbed

- The 1:625k host/fault model and its explicit "not site-scale" caveat.
- The evidence classes and 0.85 inferred cap.
- The recorded-floor precious accounting and separate Au/Ag ledgers.
- The alluvial screening caveats ("uncalibrated", "not a panning guide").
- The current BGS 625k/Earthwise/BritPits lanes, subject to documenting the
  precedence rule below.
- The AGPL source offer and data-licence separation.

## Limits

- **AI-only.** Three AI reviewers with independent contexts plus an AI synthesis
  editor. No human expert panel. Do not describe this as "expert-validated".
- **No legal advice.** Every licence verdict needs BGS/owner confirmation. The
  repo currently applies an undocumented precedence rule: BGS product/WMS pages
  override data.gov.uk "Licence Not set". That rule is visible in the existing
  625k/Earthwise/BritPits decisions and should be written down and confirmed.
- **Coverage is approximate.** The CSV uses the Wales bounding box for GB-wide
  services and bboxes for HiRes1/Anglesey. Confirm the exact survey polygons
  before citing precise counts.
- **The 1:50k comparison is review evidence, not a dataset.** Track D used 197
  `GetFeatureInfo` point queries. If the WMS terms are display-only, even that
  systematic sample needs confirmation; it was not stored in `data/`.
- **Service metadata can change.** Quotes and hashes are dated 2026-11-29.
- **No product data or app/inference code changed.** The review is evidence and
  a plan; only the review harness and docs were added.

## What would change our mind

- **Written BGS confirmation that the 18 500 m ASCII grids (not the survey
  points) are OGL** → run the stream-sediment pilot with grouped spatial CV.
- **Written BGS confirmation of WMS display/point-query terms, or a paid 50k
  vector licence** → run the 50k host-attribution pilot and publish the
  agreement rate.
- **A public Anglesey HiRES endpoint and licence** → pilot the Parys Mountain
  magnetic/radiometric context.
- **Numeric HiRes1 grids rather than rendered RGB** → pilot in Halkyn/NE Wales
  only, with a coverage mask.
- **Evidence that the soil atlas adds independent signal beyond stream
  sediment** → integrate one, not both.
- **Evidence that radon is independent of geology** → reconsider; the current
  evidence says it is not.

## Remediation in one line

Confirm the licence, then pilot; do not integrate first. The implementation
plan orders the work as: governance/evidence, stream-sediment licence + pilot,
soil atlas comparison, 50k licence decision, HiRes1 display-only context,
radon/GeoIndex QA/context, then WMS display support only if the owner approves.
