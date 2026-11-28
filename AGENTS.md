# Agent notes

## Commands

- Python: `uv run ...` from the repo root.
- Web: `cd web && npm ...`.
- Gate: `make check` runs ruff, pyright, pytest and the data checks.
- Data chain: `ingest -> normalize -> geology -> designations -> nmrw -> resolve
  -> lidar -> terrain -> infer -> build -> tiles -> publish -> validate`.
- `geocymru lidar` downloads 3.6 GB into `data/raw/lidar/`; never commit it.

## Rules

- Never hand-edit `web/public/data/` or `data/`. Regenerate through the CLI.
- Never add a source that is not in `config/sources.yaml` with a licence lane.
- Never merge OSM records into the open `sites` table. ODbL contamination is a
  release blocker.
- Never republish coal-tip geometry or attributes. Link out only.
- Every published site must have at least one row in `site_sources`.
- Never promote an inferred commodity into `sites.commodities`. Stated and
  observed evidence goes in `site_commodities`; inferred rows stay flagged.
- Every inferred row needs `basis` and `confidence`; inferred confidence is
  capped at 0.85. Depth is a class, never a point measurement.
- Do not present the 1:625k host rock or the district model as site-scale
  geology.
- When a source refresh changes a count, update `config/expected_counts.yaml`
  deliberately and say why in the commit message.
- Do not commit as an agent; the repo owner commits.
