# Soil atlas pilot — WP-03

**Status:** pilot complete. The atlas is open and reproducible, but it does not
show a strong, model-specific signal at the published sites. It should not
become a production precious criterion yet, and it must never be combined with
stream sediment in one score.

## What was run

```bash
uv run geocymru soil-atlas
```

The command downloads `NSI_GRIDS.zip` (21,025,831 bytes; SHA-256
`0f42674faf617a0afd759ecb4d61686c6a8b75b9a5838867bb5c560658aa91e0`), parses 52
ESRI ASCII grids, clips cell centres to the ONS Wales boundary, writes
`data/normalized/soil_atlas_wales.parquet` and generates
`reports/soil_atlas_pilot.md` plus `.json` (gitignored).

## Verified facts

| Item | Value |
|---|---|
| Archive | `https://www.bgs.ac.uk/download/data-for-each-of-the-elements-in-the-advanced-geochemical-atlas-of-england-and-wales/?wpdmdl=48544` |
| Grid | 515 × 640 cells, 1,000 m, EPSG:27700, nodata −1 |
| Elements | 52 downloadable grids; the WMS exposes 50 Topsoil layers |
| Samples | 5,700 surface soil samples (0–15 cm), England and Wales |
| Licence | Open Government Licence; archive text cites OGL v2, BGS/UKSO pages cite OGL |
| Attribution | Contains British Geological Survey materials © UKRI; soil atlas © BGS/Rothamsted Research |
| Wales cells | 20,637 |
| Published sites sampled | 2,778 |
| Parquet | `data/normalized/soil_atlas_wales.parquet` (3.3 MB, 20,637 × 57) |

All 20,637 Wales cells carry an interpolated value for every element. That is
**not** 20,637 measurements: the 1 km grid is interpolated from about 5,700
samples, so the effective resolution is about 5 km. The pilot reports the
interpolation, not a sample count, as coverage.

## Site comparison

Published sites with a Pb/Zn/Cu/Ag commodity (1,671) versus other published
sites (1,056), median interpolated topsoil value:

| Element | Metal sites | Other sites | Direction |
|---|---:|---:|---|
| Pb | 91.45 | 76.12 | metal sites higher |
| Zn | 76.25 | 75.35 | flat |
| Cu | 18.41 | 24.10 | metal sites lower |
| As | 20.81 | 26.70 | metal sites lower |
| Ag | 0.211 | 0.246 | metal sites lower |

This is a weak, mixed signal. It does not justify a production criterion. The
Pb difference is the only material separation, and it could reflect the known
Pb–Zn districts rather than an independent pathfinder.

## Decision

- **Do not integrate** the soil atlas into `precious/screening.py` or
  `precious/watercourses.py` yet.
- Keep the table and the command as a pilot/reproducible input.
- If a later pilot is wanted, compare it with the stream-sediment grid on a
  held-out, grouped spatial split and require it to add signal beyond Pb alone.
- Never combine soil and stream sediment in one score; they are different
  sample media over the same land surface.
- No gold grid exists. Silver, Pb, Zn, Cu, As, Sb, Mo and U are present.

## Code and tests

- `src/geocymru/ingest/soil_atlas.py` — download the archive.
- `src/geocymru/normalize/soil_atlas.py` — parse, clip, report.
- `src/geocymru/cli.py` — `geocymru soil-atlas`.
- `tests/test_soil_atlas.py` — grid parser, element order and statistics.

`make check` (164 tests), `make web-check` (110), `make ci`, `make docs` and
`geocymru validate` pass.

## Limits

- This is an AI-run pilot, not a geological validation.
- The 1 km grid is interpolated; do not publish absolute concentrations as site
  measurements.
- The site comparison is descriptive, not a held-out test.
- The archive licence text cites OGL v2; the BGS/UKSO pages cite OGL. Record the
  exact wording if the data are ever published.
