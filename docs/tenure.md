# Mineral tenure and site stewardship

This graph records **cited, dated assertions** about mineral rights, permits and
operating status. It is not a land or mineral ownership register.

There is no queryable mineral-ownership register in England and Wales. Rights
are a patchwork of registered titles (including severed mines and minerals),
unregistered deeds, statutory vesting and Crown rights. The graph therefore
stores who asserts what, on what basis, as of when — not an authoritative owner.

## What it contains

| Layer | What it means |
|---|---|
| Organisation | A company, public body, charity or Crown body. Individual proprietors are never named. |
| Asset | A mine, quarry or legal estate grouping one or more published `wls:` sites. |
| Right | Crown Mines Royal, MRA coal vesting, freehold minerals, lease, option or licence, with holder, minerals, instrument and validity. |
| Permit | A regulator record (environmental, mine water, planning, coal). Evidence of regulation, never of ownership or production on its own. |
| Status event | An operational, regulatory or after-use state with an evidence rank and date. |
| Filing | Company report, RNS, charge or technical report metadata and link. |

Status taxonomy:

- **Operational**: producing, development, care and maintenance, mothballed,
  dormant with ongoing support, closed, restoration, unknown.
- **Regulatory**: permit active/surrendered/expired, remediation, unknown.
- **Use**: heritage attraction, museum, power station, visitor attraction, none,
  unknown.

## Evidence and conflict rules

Rights and status rank as statutory > regulator > operator disclosure >
independent site list > press. A same-rank disagreement resolves to `unknown`
with a conflict row; it is never silently broken. An event that no longer covers
the as-of date is shown as “last recorded”, never in the present tense.
Producing needs statutory, regulator or operator evidence. Development is never
inferred from an exploration licence. Dormant-with-support needs explicit
monitoring or permit evidence.

Statutory vesting and a registered title outrank a company claim. A licence or
option is not ownership. A permit is not production. A company operating a site
is not the mineral owner. HMLR INSPIRE polygons never establish a proprietor.

## Display gate

`config/tenure/display.yaml` allows publication only when:

- rights, permits and status events are `stated` or `observed`, confidence at
  least 0.9, with a tier-1/2 citation;
- Crown Mines Royal and MRA coal vesting have a tier-1 citation;
- `as_of` is present and any cited snapshot verifies;
- no unresolved conflict exists;
- the holder is not an individual.

Assets and organisations may be `curated` at 0.8. A record that fails the gate is
a hard validation error; overrides may only hide more.

Current output (2026-11-28): 9 organisations, 13 assets, 3 rights, 1 permit,
13 displayed status events, 11 sites. Hidden records stay in configuration and
are counted in `tenure/coverage.json`.

## Sources

| Source | Lane | Use |
|---|---|---|
| Companies House | `derived_display` | Corporate identity, corporate PSC, charges, filing metadata. Never officers or individual PSCs. |
| Mining Remediation Authority | `open` | Coal vesting and coal licence areas. |
| HM Land Registry INSPIRE | `open` | Title extents only; no names, no minerals layer. |
| HM Land Registry title register | `citation` | Individual official copies; never bulk, never proprietor names. |
| Crown Estate Mines Royal | `citation` | Gold and silver rights; no land access. |
| NRW public register | `citation` | Individual permits; no API and no bulk scrape. |
| SEC EDGAR / SEDAR+ / RNS | `citation` | Filing metadata and links. NI 43-101, JORC and PERC are company claims, not independent verification. |
| BGS BritPits index | `derived_display` | Index level only; full fields remain `bgs_premium` and unpublished. |

## Commands and consumers

`geocymru tenure` builds `tenure_*` tables from `config/tenure/`. `make data`
runs it offline. Publication writes `web/public/data/tenure/` and flat
`tenure_*.csv`/`.parquet`.

`COMPANIES_HOUSE_API_KEY=... geocymru tenure-refresh` (or `make tenure-refresh`)
fetches corporate identity, corporate PSC, charges and filing metadata plus the
MRA coal-dataset metadata into content-addressed snapshots. It never rewrites
curated YAML; it writes `reports/tenure_refresh.json` and
`reports/tenure_conflicts.csv`. Without a key the source is reported as skipped,
not failed. The published `tenure/snapshots.json` carries hash and fetch time,
never raw register rows.

MCP: `tenure_for_site`, `tenure_asset`, `tenure_organisation`, `tenure_status`,
`tenure_rights`, `tenure_search`, `tenure_snapshot_info`; resources
`geocymru://tenure/{schema,display-policy,index}`.

The site panel shows a Stewardship section: operator, status with an as-of date,
regulatory and after-use state, and “Rights recorded”. Deep links are
`?asset=<slug>` and `?org=<slug>`.

## Never claimed

No ownership register, title service, conveyancing or investment advice. No
complete ownership map. Never “no rights exist” because no record was found.
Never “the Crown Estate owns the land” or “the MRA owns all coal”. Never
ownership from operation, surface ownership, a permit, a licence or a company
filing. Never a present-tense status from a stale record.
