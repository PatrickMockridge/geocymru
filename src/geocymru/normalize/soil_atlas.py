# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pilot the open BGS/Rothamsted soil geochemical atlas.

The archive contains 52 one-kilometre ESRI ASCII grids in EPSG:27700. This
module parses them, clips the cells to Wales, writes a wide parquet table and a
pilot report. It deliberately does not create a production precious criterion:
the atlas is interpolated topsoil, not a stream-sediment measurement, and must
not be combined with the stream-sediment grid in one score.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import shapely
from pyproj import Transformer

from geocymru.ingest import boundary, soil_atlas
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR, ensure_dirs

ELEMENTS = (
    "Ag",
    "Al",
    "As",
    "Ba",
    "Bi",
    "Br",
    "Ca",
    "Cd",
    "Ce",
    "Cl",
    "Co",
    "Cr",
    "Cs",
    "Cu",
    "Fe",
    "Ga",
    "Ge",
    "Hf",
    "In",
    "I",
    "K",
    "La",
    "Mg",
    "Mn",
    "Mo",
    "Na",
    "Nb",
    "Nd",
    "Ni",
    "Pb",
    "Pd",
    "P",
    "Rb",
    "Sb",
    "Sc",
    "Se",
    "Si",
    "Sm",
    "Sn",
    "Sr",
    "S",
    "Ta",
    "Th",
    "Ti",
    "Tl",
    "U",
    "V",
    "W",
    "Yb",
    "Y",
    "Zn",
    "Zr",
)

HEADER_KEYS = {
    "ncols",
    "nrows",
    "xllcorner",
    "yllcorner",
    "xllcenter",
    "yllcenter",
    "cellsize",
    "nodata_value",
}


def read_ascii_grid(data: bytes) -> tuple[dict[str, float], np.ndarray]:
    """Read an ESRI ASCII grid into a header and a 2-D float array."""
    lines = data.decode("utf-8", errors="ignore").splitlines()
    header: dict[str, float] = {}
    index = 0
    while index < len(lines):
        parts = lines[index].split()
        if len(parts) < 2 or parts[0].lower() not in HEADER_KEYS:
            break
        header[parts[0].lower()] = float(parts[1])
        index += 1
    if "ncols" not in header or "nrows" not in header or "cellsize" not in header:
        raise ValueError("ASCII grid is missing ncols/nrows/cellsize")
    values = np.fromstring(" ".join(lines[index:]), sep=" ", dtype=np.float64)
    ncols, nrows = int(header["ncols"]), int(header["nrows"])
    if values.size != ncols * nrows:
        raise ValueError(
            f"ASCII grid has {values.size} values, expected {ncols * nrows}"
        )
    return header, values.reshape(nrows, ncols)


def grid_origin(header: dict[str, float]) -> tuple[float, float]:
    """Return the lower-left corner, accepting corner or centre headers."""
    cell = header["cellsize"]
    x = header.get("xllcorner", header.get("xllcenter", 0.0) - cell / 2)
    y = header.get("yllcorner", header.get("yllcenter", 0.0) - cell / 2)
    return x, y


def _member(names: list[str], element: str) -> str:
    wanted = f"{element.lower()}_grid.txt"
    for name in names:
        if Path(name).name.lower() == wanted:
            return name
    raise KeyError(f"archive is missing {wanted}")


def _stats(values: np.ndarray) -> dict[str, float | int]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return {"count": 0}
    return {
        "count": int(finite.size),
        "median": float(np.median(finite)),
        "p90": float(np.percentile(finite, 90)),
        "max": float(np.max(finite)),
    }


def _site_values(
    full: np.ndarray,
    header: dict[str, float],
) -> tuple[pl.DataFrame, dict[str, dict[str, float | int]]]:
    sites_path = NORMALIZED_DIR / "sites.parquet"
    if not sites_path.exists():
        return pl.DataFrame(), {}
    sites = pl.read_parquet(sites_path).filter(
        pl.col("is_published")
        & pl.col("easting").is_not_null()
        & pl.col("northing").is_not_null()
    )
    x0, y0 = grid_origin(header)
    cell = header["cellsize"]
    nrows = int(header["nrows"])
    cols = np.rint((sites["easting"].to_numpy() - x0) / cell - 0.5).astype(int)
    rows = np.rint(
        nrows - 0.5 - (sites["northing"].to_numpy() - y0) / cell
    ).astype(int)
    inside = (
        (cols >= 0)
        & (cols < int(header["ncols"]))
        & (rows >= 0)
        & (rows < nrows)
    )
    samples: dict[str, np.ndarray] = {
        "site_id": sites["site_id"].to_numpy()[inside],
    }
    for index, element in enumerate(ELEMENTS):
        samples[element.lower()] = full[rows[inside], cols[inside], index]
    sampled = pl.DataFrame(samples)
    commodity_path = NORMALIZED_DIR / "site_commodities.parquet"
    comparison: dict[str, dict[str, float | int]] = {}
    if commodity_path.exists() and sampled.height:
        commodities = pl.read_parquet(commodity_path).select(
            ["site_id", "commodity"]
        )
        metal = set(
            commodities.filter(pl.col("commodity").is_in(["PB", "ZN", "CU", "AG"]))[
                "site_id"
            ].to_list()
        )
        mask = sampled["site_id"].is_in(list(metal))
        for element in ("pb", "zn", "cu", "as", "ag"):
            if element not in sampled.columns:
                continue
            target = sampled.filter(mask)[element].to_numpy()
            other = sampled.filter(~mask)[element].to_numpy()
            target = target[np.isfinite(target)]
            other = other[np.isfinite(other)]
            if target.size and other.size:
                comparison[element] = {
                    "metal_sites": int(target.size),
                    "metal_median": float(np.median(target)),
                    "other_sites": int(other.size),
                    "other_median": float(np.median(other)),
                }
    return sampled, comparison


def build_soil_atlas(*, force: bool = False) -> dict[str, Any]:
    """Download, parse, clip and report the atlas. Pilot only."""
    ensure_dirs()
    archive = soil_atlas.fetch_archive(force=force)
    with zipfile.ZipFile(archive) as handle:
        names = handle.namelist()
        header, first = read_ascii_grid(handle.read(_member(names, ELEMENTS[0])))
        nrows, ncols = first.shape
        nodata = header.get("nodata_value", -1.0)
        full = np.full((nrows, ncols, len(ELEMENTS)), np.nan, dtype=np.float32)
        for index, element in enumerate(ELEMENTS):
            _, grid = read_ascii_grid(handle.read(_member(names, element)))
            if grid.shape != (nrows, ncols):
                raise ValueError(f"{element} grid shape {grid.shape} != {(nrows, ncols)}")
            full[:, :, index] = np.where(grid == nodata, np.nan, grid)

    x0, y0 = grid_origin(header)
    cell = header["cellsize"]
    xs = x0 + (np.arange(ncols) + 0.5) * cell
    ys = y0 + (nrows - np.arange(nrows) - 0.5) * cell
    xx, yy = np.meshgrid(xs, ys)
    transformer = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    lon, lat = transformer.transform(xx.ravel(), yy.ravel())
    wales = boundary.wales_shape()
    inside = shapely.intersects_xy(wales, lon, lat)
    valid = np.isfinite(full.reshape(-1, len(ELEMENTS))).any(axis=1)
    keep = inside & valid

    flat = full.reshape(-1, len(ELEMENTS))[keep]
    frame = pl.DataFrame(
        {
            "cell_id": [f"soil:{index}" for index in np.flatnonzero(keep)],
            "easting": xx.ravel()[keep],
            "northing": yy.ravel()[keep],
            "lon": lon[keep],
            "lat": lat[keep],
            **{
                element.lower(): flat[:, index]
                for index, element in enumerate(ELEMENTS)
            },
        }
    )
    out = NORMALIZED_DIR / "soil_atlas_wales.parquet"
    frame.write_parquet(out)

    sampled, comparison = _site_values(full, header)
    stats = {
        element: _stats(frame[element.lower()].to_numpy())
        for element in ELEMENTS
    }
    summary = {
        "source": "bgs_soil_atlas",
        "licence": "OGL-3.0 (archive text cites OGL v2)",
        "archive": str(archive.relative_to(archive.parents[2])),
        "grid": {
            "ncols": ncols,
            "nrows": nrows,
            "cellsize_m": cell,
            "nodata": nodata,
            "crs": "EPSG:27700",
        },
        "elements": list(ELEMENTS),
        "wales_cells": frame.height,
        "wales_cells_with_any_value": int((inside & valid).sum()),
        "sampled_sites": sampled.height,
        "element_stats": stats,
        "site_comparison": comparison,
        "caveats": [
            (
                "1 km grid interpolated from about 5,700 topsoil samples; "
                "effective resolution is about 5 km, not 1 km."
            ),
            "52 element grids, but no gold; silver is present.",
            (
                "Topsoil is not stream sediment; do not combine with the "
                "stream-sediment pilot in one score."
            ),
            (
                "Pilot only; no production precious criterion until it shows "
                "independent signal."
            ),
        ],
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_json = REPORTS_DIR / "soil_atlas_pilot.json"
    report_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    report_md = REPORTS_DIR / "soil_atlas_pilot.md"
    lines = [
        "# Soil geochemical atlas pilot",
        "",
        f"- Archive: `{summary['archive']}`",
        f"- Grid: {ncols} x {nrows} cells at {cell:g} m, EPSG:27700",
        f"- Elements: {len(ELEMENTS)}",
        f"- Wales cells with data: {frame.height}",
        f"- Published sites sampled: {sampled.height}",
        f"- Parquet: `{out.relative_to(out.parents[2])}`",
        "",
        "## Elements",
        "",
        "| Element | Cells | Median | P90 | Max |",
        "|---|---:|---:|---:|---:|",
    ]
    for element in ELEMENTS:
        stat = stats[element]
        if not stat.get("count"):
            lines.append(f"| {element} | 0 | — | — | — |")
            continue
        lines.append(
            f"| {element} | {stat['count']} | {stat['median']:.4g} | "
            f"{stat['p90']:.4g} | {stat['max']:.4g} |"
        )
    lines += ["", "## Site comparison (metal sites vs other sites)", ""]
    if comparison:
        lines += [
            "| Element | Metal sites | Metal median | Other sites | Other median |",
            "|---|---:|---:|---:|---:|",
        ]
        for element, row in comparison.items():
            lines.append(
                f"| {element.upper()} | {row['metal_sites']} | "
                f"{row['metal_median']:.4g} | {row['other_sites']} | "
                f"{row['other_median']:.4g} |"
            )
    else:
        lines.append("No site comparison available.")
    lines += ["", "## Caveats", ""]
    lines += [f"- {caveat}" for caveat in summary["caveats"]]
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "archive": str(archive),
        "parquet": str(out),
        "report_json": str(report_json),
        "report_md": str(report_md),
        "wales_cells": frame.height,
        "elements": len(ELEMENTS),
        "sampled_sites": sampled.height,
    }
