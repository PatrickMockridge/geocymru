# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build gold/silver reporting units, accounting records and estimates."""

from __future__ import annotations

import collections
from datetime import UTC, datetime

import orjson
import polars as pl

from geocymru.precious.accounting import build_estimates
from geocymru.precious.config import (
    PreciousConfigError,
    load_precious_config,
    require_valid,
)
from geocymru.precious.exposure import build_quarry_exposure
from geocymru.precious.igneous import build_igneous
from geocymru.precious.screening import build_screening
from geocymru.precious.synthesis import (
    ANALOGUE_COLUMNS,
    TARGET_COLUMNS,
    analogue_rows,
    build_synthesis,
    frame_or_empty,
    load_analogues,
    validate_analogues,
)
from geocymru.precious.units import build_units
from geocymru.precious.watercourses import build_watercourses
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def _write(frame: pl.DataFrame, name: str) -> int:
    frame.write_parquet(NORMALIZED_DIR / f"{name}.parquet")
    return frame.height


def _production_rows(config) -> list[dict]:
    return [
        {
            "record_id": entry.id,
            "scope": entry.scope,
            "site_id": entry.site_id or "",
            "parent_key": entry.accounting_unit,
            "province_id": entry.province_id,
            "commodity": entry.commodity,
            "ounces": entry.ounces,
            "period_start": entry.period_start,
            "period_end": entry.period_end,
            "quality": entry.quality,
            "estimate_kind": entry.estimate_kind,
            "tonnes_low": entry.tonnes_low,
            "tonnes_high": entry.tonnes_high,
            "grade_low_g_t": entry.grade_low_g_t,
            "grade_mid_g_t": entry.grade_mid_g_t,
            "grade_high_g_t": entry.grade_high_g_t,
            "grade_max_g_t": entry.grade_max_g_t,
            "source_variants": entry.source_variants,
            "citation_ids": ";".join(entry.citation_ids),
            "note": entry.note,
        }
        for entry in config.production
    ]


def build_precious(
    force: bool = False, *, workers: int | None = None
) -> dict[str, int]:
    """Build reporting units and reconciled production estimates."""
    del force
    config = load_precious_config()
    sites = _load("sites.parquet")
    districts = _load("districts.parquet")
    if sites.height == 0 or districts.height == 0:
        raise FileNotFoundError("run `geocymru resolve` and `geocymru infer` first")
    require_valid(
        config,
        known_sites=set(sites["site_id"].to_list()),
        known_districts=set(districts["district_id"].to_list()),
    )
    analogues = load_analogues()
    analogue_errors = validate_analogues(config, analogues)
    if analogue_errors:
        raise PreciousConfigError(analogue_errors)

    unit_rows, site_unit_rows, region_rows = build_units(config)
    site_units = pl.DataFrame(site_unit_rows)
    estimates, validation, anchor_rows = build_estimates(config, site_units)
    production_rows = _production_rows(config)
    build_igneous()
    build_quarry_exposure()
    grid, tracts = build_screening(config)
    watercourses, watercourse_validation = build_watercourses(workers=workers)
    gold_targets, silver_targets = build_synthesis(
        config,
        grid=grid,
        units=pl.DataFrame(unit_rows),
        tracts=pl.DataFrame(tracts),
    )

    counts = {
        "units": _write(pl.DataFrame(unit_rows), "precious_reporting_units"),
        "regions": _write(pl.DataFrame(region_rows), "precious_regions"),
        "site_units": _write(site_units, "precious_site_units"),
        "estimates": _write(pl.DataFrame(estimates), "precious_estimates"),
        "anchors": _write(pl.DataFrame(anchor_rows), "precious_site_anchors"),
        "production": _write(pl.DataFrame(production_rows), "precious_production"),
        "validation": _write(pl.DataFrame(validation), "precious_validation"),
        "grid": _write(grid, "precious_grid"),
        "tracts": _write(pl.DataFrame(tracts), "precious_tracts"),
        "watercourses": watercourses,
        "watercourse_validation": watercourse_validation,
        "gold_targets": _write(
            frame_or_empty(gold_targets, TARGET_COLUMNS), "precious_gold_targets"
        ),
        "silver_targets": _write(
            frame_or_empty(silver_targets, TARGET_COLUMNS), "precious_silver_targets"
        ),
        "analogues": _write(
            frame_or_empty(analogue_rows(analogues), ANALOGUE_COLUMNS),
            "precious_analogues",
        ),
    }

    assigned = sum(1 for row in site_unit_rows if row["unit_id"] != "unit:unassigned")
    coverage = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "method": "reporting units + reconciled Bayesian production records",
        "regions": len(region_rows),
        "units": len(unit_rows),
        "sites_assigned": assigned,
        "sites_unassigned": len(site_unit_rows) - assigned,
        "estimates": len(estimates),
        "anchors": len(anchor_rows),
        "screening_cells": grid.height,
        "tracts": len(tracts),
        "watercourses": watercourses,
        "watercourse_validation": watercourse_validation,
        "gold_targets": len(gold_targets),
        "silver_targets": len(silver_targets),
        "analogues": len(analogues),
        "unallocated_estimates": sum(1 for row in estimates if row["unallocated"]),
        "by_commodity": dict(collections.Counter(row["commodity"] for row in estimates)),
        "notes": [
            "Reporting units are spatial only; they do not carry independent totals.",
            "Parent records are never summed with their children.",
            "Recorded output is a floor; unallocated residual is explicit.",
            "Screening tracts are built separately and carry no production estimate.",
            "Alluvial reaches are a separate rank; they are never added to a cell or unit score.",
            "Gold and silver synthesis targets are rankings, not geology-only tracts or resources.",
        ],
    }
    (NORMALIZED_DIR / "precious_coverage.json").write_bytes(
        orjson.dumps(coverage, option=orjson.OPT_INDENT_2)
    )

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(unit_rows).write_csv(REPORTS_DIR / "precious_units.csv")
    pl.DataFrame(estimates).write_csv(REPORTS_DIR / "precious_estimates.csv")
    pl.DataFrame(site_unit_rows).write_csv(REPORTS_DIR / "precious_site_units.csv")
    pl.DataFrame(tracts).write_csv(REPORTS_DIR / "precious_tracts.csv")
    frame_or_empty(gold_targets, TARGET_COLUMNS).write_csv(
        REPORTS_DIR / "precious_gold_targets.csv"
    )
    frame_or_empty(silver_targets, TARGET_COLUMNS).write_csv(
        REPORTS_DIR / "precious_silver_targets.csv"
    )
    frame_or_empty(analogue_rows(analogues), ANALOGUE_COLUMNS).write_csv(
        REPORTS_DIR / "precious_analogues.csv"
    )
    return counts
