# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Join NMRW heritage features to sites and derive working/surface evidence."""

from __future__ import annotations

import polars as pl
from shapely.geometry import Point
from shapely.strtree import STRtree

from geocymru.geo import to_bng
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR

FEATURE_RULES = [
    ("ADIT", "adit"),
    ("LEVEL", "adit"),
    ("SHAFT", "shaft"),
    ("INCLIN", "incline"),
    ("LEAT", "leat"),
    ("SPOIL", "spoil"),
    ("HEAP", "spoil"),
    ("HUSH", "hushing"),
    ("TRAM", "tramway"),
    ("ENGINE", "engine_house"),
    ("WATER WHEEL", "water_wheel"),
    ("QUARRY", "quarry"),
    ("COLLIERY", "mine"),
    ("MINE", "mine"),
    ("PIT", "pit"),
]

COMMODITY_RULES = [
    ("LEAD", "PB"), ("COPPER", "CU"), ("MANGANESE", "MN"), ("GOLD", "AU"),
    ("IRON", "FE"), ("COAL", "COAL"), ("SLATE", "SLATE"), ("LIMESTONE", "STONE"),
    ("BARYTES", "BA"), ("ZINC", "ZN"), ("SILVER", "AG"),
]

SITE_FEATURE_COLUMNS = [
    "site_id", "feature_type", "source_id", "source_record_id", "name", "url",
    "distance_m", "match_method", "confidence", "feature_period",
    "feature_period_precision", "evidence_class",
]

COMMODITY_COLUMNS = [
    "site_id", "commodity", "role", "evidence_class", "source_id",
    "source_record_id", "raw_value", "basis", "confidence", "model_ref",
    "is_inferred",
]


def _feature_types(site_type: str) -> list[str]:
    text = site_type.upper()
    found: list[str] = []
    for token, feature in FEATURE_RULES:
        if token in text and feature not in found:
            found.append(feature)
    return found


def _commodities(site_type: str) -> list[str]:
    text = site_type.upper()
    found: list[str] = []
    for token, commodity in COMMODITY_RULES:
        if token in text and commodity not in found:
            found.append(commodity)
    return found


def _evidence_weight(evidence: str) -> float:
    value = evidence.strip().casefold()
    if value == "earthwork":
        return 1.0
    if value in {"other structure", "ruin", "building", "excavated feature"}:
        return 0.95
    if value in {"documents", "documentary"}:
        return 0.78
    if value in {"cropmark", "buried", "cropmark/buried"}:
        return 0.6
    if value == "complex":
        return 0.85
    return 0.8


def _period_precision(period: str) -> str:
    value = period.strip()
    if not value:
        return "unknown"
    if ";" in value:
        return "broad"
    if "century" in value.casefold():
        return "century"
    return "period"


def _confidence(distance: float, evidence: str) -> float:
    if distance <= 25:
        value = 0.9
    elif distance <= 60:
        value = 0.8
    elif distance <= 100:
        value = 0.65
    else:
        value = 0.45
    value *= _evidence_weight(evidence)
    return min(value, 0.85)


def _site_points(sites: pl.DataFrame) -> tuple[STRtree, list[Point], list[str]]:
    points: list[Point] = []
    ids: list[str] = []
    for site in sites.to_dicts():
        east, north = site.get("easting"), site.get("northing")
        if east is None or north is None:
            if site.get("lon") is None or site.get("lat") is None:
                continue
            east, north = to_bng(site["lon"], site["lat"])
        points.append(Point(float(east), float(north)))
        ids.append(site["site_id"])
    return STRtree(points), points, ids


def build_heritage(sites: pl.DataFrame | None = None) -> tuple[pl.DataFrame, pl.DataFrame]:
    if sites is None:
        sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")
    heritage = pl.read_parquet(NORMALIZED_DIR / "src_nmrw.parquet")
    tree, points, site_ids = _site_points(sites)

    feature_rows: list[dict] = []
    commodity_rows: list[dict] = []
    unmatched: list[dict] = []

    for record in heritage.to_dicts():
        east, north = record.get("easting"), record.get("northing")
        if east is None or north is None:
            continue
        point = Point(float(east), float(north))
        candidates = []
        # query() uses bounding boxes; buffer the search so nearby sites are
        # returned, then filter to the real radius.
        for index in tree.query(point.buffer(150)):
            distance = points[int(index)].distance(point)
            if distance <= 150:
                candidates.append((distance, int(index)))
        if not candidates:
            if any(
                token in record["site_type"].upper()
                for token in ("MINE", "QUARRY", "COAL", "SLATE", "COLLIERY")
            ):
                unmatched.append(record)
            continue
        candidates.sort()
        nearest_distance, nearest_index = candidates[0]
        close = [item for item in candidates if item[0] <= 60]
        if len(close) > 1:
            continue
        site_id = site_ids[nearest_index]
        confidence = _confidence(nearest_distance, record.get("evidence") or "")
        for feature in _feature_types(record["site_type"]):
            feature_rows.append(
                {
                    "site_id": site_id,
                    "feature_type": feature,
                    "source_id": "nmrw",
                    "source_record_id": record["nprn"],
                    "name": record["name"],
                    "url": record["url"],
                    "distance_m": round(nearest_distance, 1),
                    "match_method": "nearest_within_150m",
                    "confidence": confidence,
                    "feature_period": record.get("period") or "",
                    "feature_period_precision": _period_precision(
                        record.get("period") or ""
                    ),
                    "evidence_class": record.get("evidence") or "",
                }
            )
        if nearest_distance <= 100:
            for commodity in _commodities(record["site_type"]):
                commodity_rows.append(
                    {
                        "site_id": site_id,
                        "commodity": commodity,
                        "role": "associated",
                        "evidence_class": "observed",
                        "source_id": "nmrw",
                        "source_record_id": record["nprn"],
                        "raw_value": record["site_type"],
                        "basis": f"spatial:nmrw:{record['site_type']}",
                        "confidence": min(confidence, 0.8),
                        "model_ref": "",
                        "is_inferred": False,
                    }
                )

    features = pl.DataFrame(feature_rows, schema={
        "site_id": pl.String, "feature_type": pl.String, "source_id": pl.String,
        "source_record_id": pl.String, "name": pl.String, "url": pl.String,
        "distance_m": pl.Float64, "match_method": pl.String, "confidence": pl.Float64,
        "feature_period": pl.String, "feature_period_precision": pl.String,
        "evidence_class": pl.String,
    }).select(SITE_FEATURE_COLUMNS)
    commodities = pl.DataFrame(commodity_rows, schema={
        "site_id": pl.String, "commodity": pl.String, "role": pl.String,
        "evidence_class": pl.String, "source_id": pl.String,
        "source_record_id": pl.String, "raw_value": pl.String, "basis": pl.String,
        "confidence": pl.Float64, "model_ref": pl.String, "is_inferred": pl.Boolean,
    }).select(COMMODITY_COLUMNS)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(unmatched).write_csv(REPORTS_DIR / "nmrw_unmatched.csv")
    features.write_parquet(NORMALIZED_DIR / "site_features.parquet")
    commodities.write_parquet(NORMALIZED_DIR / "site_commodities_nmrw.parquet")
    return features, commodities
