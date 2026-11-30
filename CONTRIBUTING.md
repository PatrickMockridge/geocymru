# Contributing to GeoCymru

Contributions to the data pipeline, the map, the docs and the MCP server are
welcome. Open an issue before a large change so the approach can be agreed
first.

By contributing you agree that your contribution is licensed under
AGPL-3.0-or-later for code and under the relevant source licence for data.
There is no CLA and no DCO.

## Before you start

Read these before changing the relevant area:

- Rendering and interaction: [docs/rendering-standard.md](docs/rendering-standard.md),
  [docs/state-model.md](docs/state-model.md),
  [docs/ui-interaction.md](docs/ui-interaction.md).
- Data, sources and licences: [docs/methodology.md](docs/methodology.md),
  [DATA_LICENSE.md](DATA_LICENSE.md), [config/sources.yaml](config/sources.yaml).
- Documentation: [docs/index.md](docs/index.md) and
  [docs/SUMMARY.md](docs/SUMMARY.md).
- Agent contributors: [AGENTS.md](AGENTS.md).

## Development setup

Python 3.12 and [uv](https://docs.astral.sh/uv/); Node 22+ and npm for the web
client. Optional: mdbook, Docker and the 3.6 GB Welsh LiDAR download for the
full data chain.

```bash
uv sync --all-groups
cd web && npm ci && cd ..
```

## Checks

| Command | What it runs | Needs data |
|---|---|---|
| `make check` | ruff, pyright, pytest, `geocymru validate` | yes |
| `make web-check` | `tsc -b`, Vitest, `web/scripts/ui-gate.mjs` | no |
| `make web-e2e` | production build + headless Chromium | yes |
| `make web` | production Vite build | no |
| `make docs` | `mdbook clean && mdbook build` into `web/public/docs/` | no |
| `make site` | docs plus the production Vite build | no |
| `make package` | `uv build` (sdist + wheel) | no |
| `make ci` | lint, typecheck, test, web-check, docs, package | no |

CI runs the data-free subset (`make ci`): Python lint/types/tests, the web
gate and build, the docs book and packaging. It does not run `geocymru
validate` or `web-e2e`, because the full pipeline needs the 3.6 GB LiDAR
download, Docker and Chromium. Run those locally before a data or map change;
see [docs/deploy.md](docs/deploy.md).

## Generated data

Never hand-edit `data/`, `web/public/data/`, `web/public/docs/` or `book/`.
Regenerate the data through the CLI and the handbook through `make docs`:

```bash
uv run geocymru publish
uv run geocymru validate
```

A full `make data` run needs network access, Docker and the LiDAR download. If a
source refresh changes a count, update `config/expected_counts.yaml`
deliberately and explain why in the commit message.

## Documentation

The published handbook is an mdBook built from `docs/` and served at
`/geocymru/docs/`. `docs/` is the book source: anything placed there can be
rendered or copied into the published site.

- Task-oriented user chapters live in `docs/user/`; add them to
  `docs/SUMMARY.md` in the same change.
- Deep technical and methodology pages stay at the top level of `docs/` and
  `docs/technical/`. User chapters link to them instead of duplicating them.
- Internal review and audit working papers live in `docs-internal/`. Never move
  them under `docs/` and never add them to `SUMMARY.md`.
- Do not hard-code site counts, date-sensitive totals, full tool lists or
  download tables in user pages. Link to the live map, `datapackage.json`,
  `licences.json`, `llms.txt` or the server instead.
- Run `make docs` and `uv run pytest tests/test_docs.py` when docs change.

## Data and licence rules

- Never add a source that is not in `config/sources.yaml` with a licence lane.
- Never merge OSM records into the open `sites` table; ODbL contamination is a
  release blocker.
- Never republish coal-tip geometry or attributes, Mindat records, or BGS
  premium products; link out only.
- Never relicense data. Published data keeps the licence of its source.
- Every published site needs a `site_sources` row.
- Curated history and precious-metal synthesis are CC BY 4.0, not AGPL.
- Wikimedia Commons images must be PD, CC0, CC BY or CC BY-SA and hotlinked
  with per-file attribution.
- Every first-party source file under `src/`, `tests/`, `web/src/`,
  `web/scripts/`, `scripts/` and the `Makefile` starts with
  `SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge` and
  `SPDX-License-Identifier: AGPL-3.0-or-later`. `tests/test_spdx.py` enforces
  this. Do not add headers to docs, config, generated data, lockfiles or
  vendored code.

The full rules are in [AGENTS.md](AGENTS.md) and
[DATA_LICENSE.md](DATA_LICENSE.md).

## Rendering changes

Rendering has one normative standard: [docs/rendering-standard.md](docs/rendering-standard.md).
In short:

- Rendering is a pure, total, deterministic function of state:
  `web/src/map/scene.ts:buildScene`.
- Effects are values interpreted once by `web/src/interaction/effects.ts`.
  Terrain pitch is an effect; paint never moves the camera.
- `web/src/map/map.ts:applyScene` is the only MapLibre mutation boundary.
- Every new layer id must be registered (see `web/src/map/layerPlan.ts` and
  `web/src/interaction/registry.ts`), and new actions must update
  `contracts.ts`, labels, legend and conformance tests.
- `make web-check` must pass; run `make web-e2e` when click, camera or URL
  behaviour changes.

## Commits and pull requests

- Use plain imperative commit subjects, for example `Add AGPL licence and
  notices`.
- Do not add attribution trailers. This is a repository house rule.
- The repository owner commits to `main`; external contributions arrive as pull
  requests. Automated agents must not commit.
- Keep generated files out of commits.
- State licence or data impact in the pull request.

The pull request template lists the full checklist.

## Community and security

- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md)
