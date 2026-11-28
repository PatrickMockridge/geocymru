# Agent notes

## Commands

- Python: `uv run ...` from the repo root.
- Web: `cd web && npm ...`.
- Gate: `make check` runs ruff, pyright, pytest and the data checks.
- Data chain: `ingest -> normalize -> geology -> designations -> nmrw -> resolve
  -> lidar -> terrain -> infer -> precious -> history -> build -> tiles ->
  publish -> validate`.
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
- Precious-metal estimates are modelled historical output with 80% intervals,
  never reserves or resources. Recorded output is a floor. Keep accounting units
  distinct so overlapping gold provinces are not double counted.
- Small mines and sparse clusters lower the reporting-probability prior; state
  the assumption and publish the sensitivity. Do not present a prior-only row as
  a measurement.
- Every history entity, relation, theme and stop needs a citation in
  `config/history/citations.yaml`; every theme needs at least two. `curated`
  history never enters the stated site tables. Documented site links must be
  explicit, source-resolved or a unique exact name + district; never fuzzy.
- No Wikipedia article text and no coal-tip geometry/attributes in history data.
  Commons images are allowlisted PD/CC0/CC BY/CC BY-SA only, hotlinked with
  per-file attribution.
- Do not present the 1:625k host rock or the district model as site-scale
  geology.
- When a source refresh changes a count, update `config/expected_counts.yaml`
  deliberately and say why in the commit message.
- Do not commit as an agent; the repo owner commits.
