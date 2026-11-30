# Validation, tests and gates

There are two boundaries: the data contract and the rendering contract. Each
has its own gates.

## Data and code

| Command | Covers | Needs generated data |
|---|---|---|
| `make check` | ruff, pyright, pytest and `geocymru validate` | yes |
| `make test` | the data-free Python tests | no |
| `geocymru validate` | publication, provenance, geometry, licence and drift checks | yes |
| `make package` | sdist and wheel build | no |

`geocymru validate` includes, among others:

- every published site has at least one `site_sources` row;
- expected counts in `config/expected_counts.yaml` are within tolerance;
- each layer has a licence and attribution; share-alike layers publish under
  `osm/` and have a notice; CC0 OHM layers publish under `ohm/` with their own
  notice;
- the dataset registry's licence verdicts match their lanes;
- OSM and OHM records never enter the site register;
- geometries and required columns are present.

When a source refresh changes a count, update
`config/expected_counts.yaml` deliberately and explain why in the commit
message. Do not edit the number to silence a failure without checking the
cause.

## Web and rendering

| Command | Covers |
|---|---|
| `make web-check` | `tsc -b`, Vitest and `web/scripts/ui-gate.mjs` |
| `make web-e2e` | production build plus a headless Chromium click/URL/camera smoke test |
| `make web` | the production Vite build |

`ui-gate.mjs` enforces static boundaries: every `data-control` is registered,
the AGPL source offer is visible, and the rendering/action tables stay
complete. The e2e gate drives the built app and checks map clicks, popovers,
camera actions and URLs.

Rendering changes require `make web-check`; click, camera or URL changes also
require `make web-e2e`. The normative rules are in the
[rendering standard](../rendering-standard.md).

## Documentation

- `make docs` builds the book after cleaning the output directory.
- `tests/test_docs.py` checks `SUMMARY.md`, orphan chapters, the
  `docs-internal/` separation and relative chapter links.
- `make test` and `make ci` run it.

## SPDX and licensing

Every first-party source file under `src/`, `tests/`, `web/src/`,
`web/scripts/`, `scripts/` and the `Makefile` carries the SPDX header.
`tests/test_spdx.py` enforces it. Do not add headers to docs, config,
generated data, lockfiles or vendored code.

CI runs the data-free subset only. `geocymru validate` and `web-e2e` are local
gates because the full pipeline needs network access, Docker and the 3.6 GB
LiDAR download.
