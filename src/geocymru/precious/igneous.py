# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Classify BGS 1:625k igneous polygons for volcanic-host screening."""

from __future__ import annotations

from typing import Any

import polars as pl
import yaml

from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR


def _composition(base_term: str, lithology: str) -> str:
    text = f"{base_term} {lithology}".casefold()
    if "ultramafic" in text:
        return "ultramafic"
    if "mafic" in text:
        return "mafic"
    if "felsic" in text or "rhyolite" in text:
        return "felsic"
    if "intermediate" in text or "andesite" in text or "diorite" in text:
        return "intermediate"
    return "felsic"


def _emplacement(process: str, lithology: str) -> tuple[str, bool]:
    text = f"{process} {lithology}".casefold()
    tuff = "tuff" in text
    if tuff:
        return "volcaniclastic", True
    if "extrusive" in text:
        return "extrusive", False
    return "intrusive", False


def build_igneous() -> int:
    path = NORMALIZED_DIR / "geology_bedrock.parquet"
    if not path.exists():
        raise FileNotFoundError("run `geocymru geology` before `geocymru precious`")
    config = yaml.safe_load(
        (CONFIG_DIR / "precious" / "igneous_classes.yaml").read_text(encoding="utf-8")
    )
    periods = config["periods"]
    compositions = config["compositions"]
    emplacements = config["emplacement"]

    frame = pl.read_parquet(path).filter(pl.col("TYPE").str.to_lowercase() == "igneous")
    rows: list[dict[str, Any]] = []
    for row in frame.to_dicts():
        base_term = str(row.get("BASE_TERM") or "")
        lithology = str(row.get("LITHOLOGY") or "")
        process = str(row.get("PROCESS") or "")
        period = str(row.get("PERIOD") or "")
        composition = _composition(base_term, lithology)
        emplacement, tuff_override = _emplacement(process, lithology)
        period_cfg = periods.get(period, {"group": period or "unknown", "volcanic_weight": 0.6})
        composition_cfg = compositions[composition]
        host_weight = float(emplacements[emplacement]["host_weight"])
        volcanic_affinity = max(
            0.1,
            min(1.0, host_weight * float(period_cfg["volcanic_weight"])),
        )
        rows.append(
            {
                "unit_code": str(row.get("LEX_RCS") or ""),
                "unit_name": str(row.get("PERIOD_TYPE") or ""),
                "period": period,
                "age_group": period_cfg["group"],
                "composition": composition,
                "emplacement": emplacement,
                "is_volcanic": emplacement in {"extrusive", "volcaniclastic"},
                "is_extrusive": emplacement == "extrusive",
                "is_felsic": composition == "felsic",
                "tuff_override": tuff_override,
                "volcanic_affinity": round(volcanic_affinity, 4),
                "ag_affinity": round(
                    volcanic_affinity * float(composition_cfg["ag_affinity"]), 4
                ),
                "au_affinity": round(
                    volcanic_affinity * float(composition_cfg["au_affinity"]), 4
                ),
                "geom_wkt": row.get("wkt"),
                "basis": "derived:bgs625k:igneous",
                "confidence": 0.70 if tuff_override else 0.75,
            }
        )
    out = pl.DataFrame(rows)
    out.write_parquet(NORMALIZED_DIR / "geology_igneous.parquet")
    return out.height
