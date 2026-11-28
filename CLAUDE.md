@AGENTS.md

## Claude Code notes

- Work from `/home/patrick/geology`.
- Python: `uv run ...`. Web: `cd web && npm ...`.
- `web/public/data/` and `data/` are generated; never edit them by hand.
- Read `docs/methodology.md` and `config/sources.yaml` before changing a source,
  a licence lane or a resolved site.
- A change to entity-resolution thresholds needs a before/after count of merged
  sites and a note in `docs/methodology.md`.
- Do not add attribution trailers to commits in this repo.

## House style

- Verdict first, then counts, then cause with `file:line`, then remediation.
- Prefer a measured claim over an impression. Say what was tested.
