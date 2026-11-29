# Dataset portfolio

**Verdict.** No BGS candidate is a drop-in, licence-clear upgrade to the current
1:625k inference. The highest-value scientific candidate is the **500 m
stream-sediment geochemistry grid**, but its catalogue metadata conflicts with
the BGS product page, so it needs written confirmation before ingestion. The
only candidate that is open on two independent sources is the **1 km soil
geochemical atlas**, which is weaker and must not be combined with stream
sediment. The **50k geology** is the right scale to fix host attribution (about
one in ten sampled sites differs), but the vector product is commercial and the
owner has fixed `no_publication`. Airborne geophysics is not a Wales-wide layer:
HiRes1 covers 428 sites and 1,710 cells, with zero in Central Wales or the
Dolgellau gold belt.

Scores use `value × evidence_strength × min(technical_readiness,
licence_readiness) / risk`. Reject and control rows score zero.

| Rank | Dataset | Value | Evidence | Tech | Licence | Risk | Score | Disposition |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Stream-sediment geochemistry 500 m | 5 | 4 | 4 | 2 | 3 | 13.3 | `licence_required` |
| 2 | Soil geochemical atlas 1 km | 3 | 3 | 4 | 4 | 3 | 12.0 | `pilot` |
| 3 | BGS Geology 50k | 5 | 4 | 4 | 2 | 4 | 10.0 | `licence_required` |
| 4 | HiRes1 airborne | 3 | 3 | 3 | 2 | 4 | 4.5 | `display_only` |
| 5 | GeoIndex geophysics | 2 | 2 | 4 | 2 | 2 | 4.0 | `display_only` |
| 6 | GeoIndex geochemistry | 2 | 2 | 3 | 2 | 2 | 4.0 | `display_only` |
| 7 | GeoIndex minerals | 3 | 2 | 3 | 2 | 3 | 4.0 | `qa_only` |
| 8 | Radon atlas | 2 | 2 | 4 | 2 | 2 | 4.0 | `display_only` |
| 9 | GeoIndex boreholes | 2 | 2 | 3 | 2 | 3 | 2.7 | `qa_only` |
| 10 | National magnetics/gravity | 2 | 1 | 3 | 2 | 2 | 2.0 | `research` |
| 11 | Anglesey HiRES | 3 | 2 | 1 | 1 | 4 | 1.5 | `research` |

Controls (not scored): BGS 1:625k, Earthwise and the BritPits index remain
integrated; full BritPits/Mineral Resources remain `no_publication`.

## Why the ranking looks like this

### Stream sediment is the best science, not the easiest licence

Track D downloaded the open As/Cu/Pb/Zn/Ba 500 m grids and measured descriptive
discrimination:

- Polymetallic Ag–Au veins (n=87): Pb AUC 0.759, Zn 0.673, Cu 0.721, against a
  geology-only AUC of 0.456.
- Harlech orogenic gold (n=73): As 0.883, Cu 0.784, Ba 0.816, against 0.712.
- MVT Pb–Zn–Ag: Pb 0.720, Zn 0.746, but As 0.096 and Cu 0.328 — the same
  pathfinders are anti-indicators.

This is descriptive, not a validated model. It needs leave-one-unit-out
stability and a no-geochemistry control before publication. The product has 18
elements, not 52, and contains no gold, silver, molybdenum or fluorine. The
grid is interpolated; it is not a measurement at a site.

Track F found the BGS product page says the **gridded data** are OGL, while
data.gov.uk says "Licence Not set" and reproduces NERC's prior-permission
clause. The safe disposition is `licence_required`: obtain written confirmation
that the 18 grids, not the survey points, are OGL. Then run a pilot.

### Soil atlas is the only open dataset, but it is second-best science

The Advanced Soil Geochemical Atlas is 1 km, with 50 published Topsoil element
layers (the BGS text says 52 analysed), interpolated from about 5,700 topsoil
samples. BGS and UKSO both say OGL, so it is the only new candidate that is open
on two independent sources. It is weaker than stream sediment for
drainage-related mineralisation, has no gold, and must not be combined with
stream sediment in one score. It is a pilot/comparison, not a headline
criterion.

### 50k is the right scale, but the licence is commercial

Track D's 197-site display-only comparison found period agreement 173/195
(88.7%) and broad-lithology overlap 168/186 (90.3%). About one in ten sites has
a materially different host: 625k misses thin limestones (5) and small mafic
intrusions (6), and over-attributes igneous/tuff (6). That is enough to change
host gates for MVT, porphyry and volcanic-host models.

But the WMS is OGL/free while the vector product is £0.23/km² commercial and
data.gov.uk says prior permission is required. The owner has fixed
`no_publication`. The action is a **costed licence decision**, not an
integration: roughly £4,800 for the Wales land area plus user and preparation
fees, to be confirmed by BGS. Do not bulk-ingest the WMS or scrape
`GetFeatureInfo`.

### Airborne geophysics is not a Wales-wide layer

HiRes1 (1998, 400 m lines) covers the Central Midlands and Welsh Borderland:
428/2,795 sites (15.3%) and 1,710/20,789 cells (8.2%). 391 of the 428 sites are
Halkyn; there are zero sites in Central Wales (0/769) and Dolgellau (0/178).
The WMS `GetFeatureInfo` returns only rendered RGB values, not cps/nT/K/U/Th, so
WMS sampling cannot feed the 1 km model. The claimed free download link is a
404. Anglesey HiRES (200 m lines, 50 m grid) is scientifically relevant to
Parys Mountain but has no verified public endpoint or licence lane; the 118-site
bbox count overstates the island (only 80 sites are in the Anglesey district).
Disposition: display/context only, or research. Not a flagship gold layer.

### Radon and GeoIndex are context, not inference

Radon is an indicative 1 km housing-hazard model derived from geology,
permeability, uranium and building stock. It is not an independent mineral
measurement and must not enter any criterion; if displayed, credit BGS and
UKHSA. GeoIndex is a family of themes, not one dataset. The minerals theme has
empty service-level `AccessConstraints`, an ArcGIS REST "All rights reserved"
copyright and a data.gov.uk "Licence Not set" record; it is `qa_only` at most,
with no bulk copy. The geophysics and geochemistry themes are display-only;
national magnetic/gravity is 2–4 km line spacing and blank at site zoom.

## Coverage caveat

The coverage CSV uses the Wales bounding box for GB-wide services, so 2,781
sites and 20,789 cells is a Wales denominator, not measured service coverage.
HiRes1 and Anglesey use approximate survey extents; confirm the exact polygons
before citing precise counts. The Anglesey 118-site figure includes 30 slate-belt,
7 Snowdonia and 1 unassigned mainland site inside the rectangle.

## Licence caveat

This is an AI review, not legal advice. Every licence verdict is
`needs_human_signoff: true`. The repo currently applies an undocumented
precedence rule: BGS product/WMS pages override data.gov.uk "Licence Not set".
That rule is visible in the existing 625k, Earthwise and BritPits decisions and
should be documented and confirmed in writing, not left implicit.
