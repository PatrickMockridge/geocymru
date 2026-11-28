@AGENTS.md

## Claude Code notes

- Work from `/home/patrick/geology`.
- Python: `uv run ...`. Web: `cd web && npm ...`.
- `web/public/data/` and `data/` are generated; never edit them by hand.
- Read `docs/rendering-standard.md` before changing rendering, layers or
  interaction, and run `make web-check`; run `make web-e2e` when click, camera
  or URL behaviour changes.
- Code is AGPL-3.0-or-later; data is not. See `LICENSE`, `NOTICE` and
  `DATA_LICENSE.md`. Never relicense data or copy incompatible code into
  `src/` or `web/src/`.
- Community policies: `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`.
- Read `docs/methodology.md` and `config/sources.yaml` before changing a source,
  a licence lane or a resolved site.
- A change to entity-resolution thresholds needs a before/after count of merged
  sites and a note in `docs/methodology.md`.
- Do not add attribution trailers to commits in this repo.

## House style

- Verdict first, then counts, then cause with `file:line`, then remediation.
- Prefer a measured claim over an impression. Say what was tested.
