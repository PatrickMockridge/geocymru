# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Integrative gold and silver target ranking.

The synthesis is a ranking surface, not a geology-only headline. Each 1 km
cell already carries a per-target synthesis score (``ag_synthesis`` /
``au_synthesis``) built in :mod:`geocymru.precious.screening`. Here those
cells are aggregated to reporting units and published tracts. The combined
score never joins the alluvial reach score and Au and Ag are kept in separate
tables.
"""

from __future__ import annotations

import collections
from typing import Any

import numpy as np
import polars as pl
import yaml
from shapely import intersects_xy, wkt

from geocymru.precious.models import PreciousConfig
from geocymru.settings import CONFIG_DIR, NORMALIZED_DIR

SYNTHESIS_THRESHOLD = 0.45
CONFIDENCE_CAP = 0.85
CAVEAT = (
    "Integrative ranking of model scores and record-derived evidence, not a "
    "geology-only result and not a resource estimate."
)
TARGET_COLUMNS = {
    "target_id": pl.Utf8,
    "synthesis": pl.Utf8,
    "target_kind": pl.Utf8,
    "source_id": pl.Utf8,
    "label": pl.Utf8,
    "area_km2": pl.Float64,
    "score": pl.Float64,
    "score_max": pl.Float64,
    "score_geology": pl.Float64,
    "score_evidence": pl.Float64,
    "score_support": pl.Float64,
    "dominant_model": pl.Utf8,
    "model_ids": pl.Utf8,
    "n_models": pl.Int64,
    "confidence": pl.Float64,
    "calibration_status": pl.Utf8,
    "analogue_ids": pl.Utf8,
    "why": pl.Utf8,
    "caveats": pl.Utf8,
    "threshold": pl.Float64,
    "basis": pl.Utf8,
    "citation_ids": pl.Utf8,
    "geom_wkt": pl.Utf8,
    "rank": pl.Int64,
}
ANALOGUE_COLUMNS = {
    "analogue_id": pl.Utf8,
    "name": pl.Utf8,
    "region": pl.Utf8,
    "country": pl.Utf8,
    "model_ids": pl.Utf8,
    "transfer_status": pl.Utf8,
    "transfer_weight": pl.Float64,
    "transfers": pl.Utf8,
    "does_not_transfer": pl.Utf8,
    "citation_ids": pl.Utf8,
}


def _load(name: str) -> pl.DataFrame:
    path = NORMALIZED_DIR / name
    return pl.read_parquet(path) if path.exists() else pl.DataFrame()


def load_analogues() -> list[dict[str, Any]]:
    path = CONFIG_DIR / "precious" / "analogues.yaml"
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text(encoding="utf-8")).get("analogues", [])


def _analogue_index(analogues: list[dict[str, Any]]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = collections.defaultdict(list)
    for entry in analogues:
        for model_id in entry.get("model_ids", []):
            index[model_id].append(entry["id"])
    return index


def target_models(config: PreciousConfig, commodity: str) -> list[str]:
    """Model ids that carry a commodity. Placer gold is a reach layer, not a cell model."""
    if commodity == "gold":
        return [
            model.id
            for model in config.models
            if "AU" in model.targets and model.id != "placer_gold"
        ]
    return [model.id for model in config.models if "AG" in model.targets]


def aggregate_cells(
    mask: np.ndarray,
    scores: np.ndarray,
    geology: np.ndarray,
    evidence: np.ndarray,
    support: np.ndarray,
    max_confidence: np.ndarray,
    model_ids: list[str],
    *,
    threshold: float = SYNTHESIS_THRESHOLD,
) -> dict[str, Any] | None:
    """Aggregate one geometry mask. Returns ``None`` when it is not a target.

    A target needs a mean synthesis score at or above the threshold, at least
    one supporting model above the threshold, and at least one cell.
    """
    if not bool(mask.any()):
        return None
    score = float(scores[mask].mean())
    score_max = float(scores[mask].max())
    mean_geology = geology[mask].mean(axis=0)
    supported = [
        model_id
        for index, model_id in enumerate(model_ids)
        if bool((geology[mask][:, index] >= threshold).any())
    ]
    if score < threshold or not supported:
        return None
    dominant = max(
        supported,
        key=lambda model_id: float(mean_geology[model_ids.index(model_id)]),
    )
    return {
        "score": score,
        "score_max": score_max,
        "score_geology": float(mean_geology[model_ids.index(dominant)]),
        "score_evidence": float(evidence[mask].mean()),
        "score_support": float(support[mask].mean()),
        "dominant_model": dominant,
        "model_ids": supported,
        "n_models": len(supported),
        # A target confidence is a screening score cap, not a calibrated
        # probability; use the strongest supporting model confidence.
        "confidence": min(CONFIDENCE_CAP, float(max_confidence[mask].max())),
    }


def _cell_arrays(config: PreciousConfig, grid: pl.DataFrame, commodity: str) -> dict[str, Any]:
    rows = grid.to_dicts()
    score_column = "ag_synthesis" if commodity == "silver" else "au_synthesis"
    model_ids = target_models(config, commodity)
    geology = np.array(
        [[float(row[f"geology_{model_id}"]) for model_id in model_ids] for row in rows]
    ).reshape(len(rows), len(model_ids))
    confidence = np.array(
        [[float(row[f"confidence_{model_id}"]) for model_id in model_ids] for row in rows]
    ).reshape(len(rows), len(model_ids))
    if commodity == "silver":
        evidence = np.array(
            [
                0.45 * float(row["ag_density"])
                + 0.25 * float(row["pb_zn_density"])
                + 0.15 * float(row["cu_density"])
                + 0.15 * float(row["workings_density"])
                for row in rows
            ]
        )
        support = np.array(
            [
                max(
                    float(row["quarry_exposure"]),
                    float(row.get("structure_support", 0.0)),
                )
                for row in rows
            ]
        )
    else:
        evidence = np.array(
            [
                0.60 * float(row["au_density"])
                + 0.20 * float(row["pathfinder_density"])
                + 0.20 * float(row["workings_density"])
                for row in rows
            ]
        )
        support = np.zeros(len(rows))
    return {
        "rows": rows,
        "lons": np.array([float(row["lon"]) for row in rows]),
        "lats": np.array([float(row["lat"]) for row in rows]),
        "scores": np.array([float(row[score_column]) for row in rows]),
        "geology": geology,
        "evidence": evidence,
        "support": support,
        "confidence": confidence.max(axis=1) if confidence.size else np.zeros(len(rows)),
        "model_ids": model_ids,
    }


def _target_rows(
    config: PreciousConfig,
    commodity: str,
    arrays: dict[str, Any],
    geometries: list[dict[str, Any]],
    analogue_index: dict[str, list[str]],
) -> list[dict[str, Any]]:
    citations = {model.id: model.citation_ids for model in config.models}
    output: list[dict[str, Any]] = []
    for entry in geometries:
        geometry = wkt.loads(entry["geom_wkt"])
        mask = intersects_xy(geometry, arrays["lons"], arrays["lats"])
        result = aggregate_cells(
            mask,
            arrays["scores"],
            arrays["geology"],
            arrays["evidence"],
            arrays["support"],
            arrays["confidence"],
            arrays["model_ids"],
        )
        if result is None:
            continue
        supporting = result["model_ids"]
        analogue_ids: list[str] = []
        for model_id in supporting:
            for analogue_id in analogue_index.get(model_id, []):
                if analogue_id not in analogue_ids:
                    analogue_ids.append(analogue_id)
        citation_ids: list[str] = []
        for model_id in supporting:
            for citation_id in citations.get(model_id, []):
                if citation_id not in citation_ids:
                    citation_ids.append(citation_id)
        source_id = entry["source_id"]
        slug = source_id.split(":", 1)[-1].replace(":", "-")
        output.append(
            {
                "target_id": f"target:{commodity}:{entry['target_kind']}:{slug}",
                "synthesis": commodity,
                "target_kind": entry["target_kind"],
                "source_id": source_id,
                "label": entry["label"],
                "area_km2": entry["area_km2"],
                "score": round(result["score"], 4),
                "score_max": round(result["score_max"], 4),
                "score_geology": round(result["score_geology"], 4),
                "score_evidence": round(result["score_evidence"], 4),
                "score_support": round(result["score_support"], 4),
                "dominant_model": result["dominant_model"],
                "model_ids": ";".join(supporting),
                "n_models": result["n_models"],
                "confidence": round(result["confidence"], 4),
                "calibration_status": "uncalibrated_ranking",
                "analogue_ids": ";".join(analogue_ids),
                "why": (
                    f"Dominant model {result['dominant_model']} with "
                    f"{result['n_models']} supporting model(s); mean synthesis "
                    f"{result['score']:.2f} (max {result['score_max']:.2f})."
                ),
                "caveats": CAVEAT,
                "threshold": SYNTHESIS_THRESHOLD,
                "basis": f"synthesis:{commodity}:threshold={SYNTHESIS_THRESHOLD}",
                "citation_ids": ";".join(citation_ids),
                "geom_wkt": entry["geom_wkt"],
            }
        )
    output.sort(key=lambda row: (-row["score"], row["target_id"]))
    for rank, row in enumerate(output, start=1):
        row["rank"] = rank
    return output


def build_synthesis(
    config: PreciousConfig,
    *,
    grid: pl.DataFrame | None = None,
    units: pl.DataFrame | None = None,
    tracts: pl.DataFrame | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build gold and silver target rows from the screening grid, units and tracts.

    Frames can be passed in so the build uses the grid it just computed rather
    than the previous parquet on disk.
    """
    grid = grid if grid is not None else _load("precious_grid.parquet")
    units = units if units is not None else _load("precious_reporting_units.parquet")
    tracts = tracts if tracts is not None else _load("precious_tracts.parquet")
    if grid.height == 0 or units.height == 0:
        return ([], [])

    geometries: list[dict[str, Any]] = []
    for row in units.to_dicts():
        geometries.append(
            {
                "target_kind": "unit",
                "source_id": row["unit_id"],
                "label": row["name"],
                "area_km2": row["area_km2"],
                "geom_wkt": row["geom_wkt"],
            }
        )
    for row in tracts.to_dicts():
        geometries.append(
            {
                "target_kind": "tract",
                "source_id": row["tract_id"],
                "label": row["label"],
                "area_km2": row["area_km2"],
                "geom_wkt": row["geom_wkt"],
            }
        )

    analogues = load_analogues()
    analogue_index = _analogue_index(analogues)
    gold = _target_rows(
        config, "gold", _cell_arrays(config, grid, "gold"), geometries, analogue_index
    )
    silver = _target_rows(
        config, "silver", _cell_arrays(config, grid, "silver"), geometries, analogue_index
    )
    return gold, silver


def analogue_rows(analogues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "analogue_id": entry["id"],
            "name": entry.get("name", ""),
            "region": entry.get("region", ""),
            "country": entry.get("country", ""),
            "model_ids": ";".join(entry.get("model_ids", [])),
            "transfer_status": entry.get("transfer_status", ""),
            "transfer_weight": float(entry.get("transfer_weight", 0.0)),
            "transfers": "; ".join(entry.get("transfers", [])),
            "does_not_transfer": "; ".join(entry.get("does_not_transfer", [])),
            "citation_ids": ";".join(entry.get("citation_ids", [])),
        }
        for entry in analogues
    ]


def frame_or_empty(rows: list[dict[str, Any]], columns: dict[str, pl.DataType]) -> pl.DataFrame:
    """Build a typed frame so an empty build still writes a valid parquet schema."""
    if rows:
        return pl.DataFrame(rows)
    return pl.DataFrame(schema=columns)


def validate_analogues(config: PreciousConfig, analogues: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    models = {model.id for model in config.models}
    citations = {citation.id for citation in config.citations}
    seen: set[str] = set()
    for entry in analogues:
        analogue_id = entry.get("id", "")
        if not analogue_id.startswith("analogue:"):
            errors.append(f"{analogue_id!r}: analogue id must start with 'analogue:'")
        if analogue_id in seen:
            errors.append(f"{analogue_id}: duplicate analogue id")
        seen.add(analogue_id)
        for model_id in entry.get("model_ids", []):
            if model_id not in models:
                errors.append(f"{analogue_id}: unknown model {model_id!r}")
        for citation_id in entry.get("citation_ids", []):
            if citation_id not in citations:
                errors.append(f"{analogue_id}: unknown citation {citation_id!r}")
        if entry.get("transfer_status") not in {
            "transferable",
            "partial",
            "not_transferable",
        }:
            errors.append(f"{analogue_id}: invalid transfer_status")
        if (
            "witwatersrand" in analogue_id.lower()
            and entry.get("transfer_status") != "not_transferable"
        ):
            errors.append(f"{analogue_id}: Witwatersrand must be not_transferable")
    return errors
