# Tenure and stewardship

Cited, dated assertions about mineral rights, permits and operating status. This
is not an ownership register.

- Organisations are `tenure:org:<slug>`; assets are `tenure:asset:<slug>` and
  group one or more published `wls:` sites. Use an existing
  `hist:organisation:<slug>` where one exists; never create a duplicate.
- Rights are `tenure:right:<slug>` and carry a right kind, holder, minerals,
  instrument, validity, tenure basis and registration status. A licence or
  option is not ownership. Crown Mines Royal is gold/silver only and grants no
  land access. MRA vesting is unworked coal only.
- Status events are `tenure:event:<asset>:<date>:<seq>` and are one of
  operational, regulatory or use. Resolution ranks statutory > regulator >
  operator disclosure > independent site list > press. Same-rank conflicts
  become `unknown` and are reported.
- Permits are regulatory evidence only. Filings are metadata and links only.
- Display requires `stated`/`observed` evidence, confidence >= 0.9, a tier-1/2
  citation, an as-of date and no conflict; Crown and MRA rights require tier 1.
  A failing `display: true` is a validation error.
- Individual proprietors, officers and PSCs are never published. Use
  `kind: individual`, label `Individual proprietor`, `personal_data: true` and
  `display: false` if such a right must be recorded at all.
- `unverified.yaml` holds leads that must not be published.
