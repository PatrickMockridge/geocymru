# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Turn raw source payloads into typed, parquet-backed source tables."""

from __future__ import annotations

from functools import partial
from pathlib import Path

import orjson
import polars as pl

from geocymru.ingest import datamapwales, wikidata
from geocymru.models import SourceRecord
from geocymru.settings import NORMALIZED_DIR, ensure_dirs

COLUMNS = [
    "source_id",
    "source_record_id",
    "name",
    "aliases",
    "site_type",
    "status",
    "commodities_raw",
    "commodities",
    "products",
    "products_raw",
    "period_raw",
    "first_year",
    "last_year",
    "lat",
    "lon",
    "easting",
    "northing",
    "geom_wkt",
    "region",
    "county",
    "geology_raw",
    "geology_code",
    "source_url",
    "licence_lane",
    "payload_sha256",
    "raw_json",
]

SCHEMA = {
    "source_id": pl.String,
    "source_record_id": pl.String,
    "name": pl.String,
    "aliases": pl.List(pl.String),
    "site_type": pl.String,
    "status": pl.String,
    "commodities_raw": pl.String,
    "commodities": pl.List(pl.String),
    "products": pl.List(pl.String),
    "products_raw": pl.String,
    "period_raw": pl.String,
    "first_year": pl.Int64,
    "last_year": pl.Int64,
    "lat": pl.Float64,
    "lon": pl.Float64,
    "easting": pl.Float64,
    "northing": pl.Float64,
    "geom_wkt": pl.String,
    "region": pl.String,
    "county": pl.String,
    "geology_raw": pl.String,
    "geology_code": pl.String,
    "source_url": pl.String,
    "licence_lane": pl.String,
    "payload_sha256": pl.String,
    "raw_json": pl.String,
}

ADAPTERS = {
    "minescan": partial(datamapwales.fetch_layer, "minescan"),
    "metal_mines": partial(datamapwales.fetch_layer, "metal_mines"),
    "wikidata": wikidata.fetch_wikidata,
}


def to_frame(records: list[SourceRecord]) -> pl.DataFrame:
    rows = []
    for record in records:
        row = record.model_dump()
        row["raw_json"] = orjson.dumps(row.pop("raw")).decode()
        rows.append(row)
    frame = pl.DataFrame(rows, schema=SCHEMA, strict=False).select(COLUMNS)
    return frame.unique(subset=["source_id", "source_record_id"], keep="first")


def parse_source(source_id: str, path: Path) -> list[SourceRecord]:
    if source_id == "wikidata":
        return wikidata.parse_wikidata(path)
    return datamapwales.parse_layer(source_id, path)


def normalize_source(source_id: str, *, force: bool = False) -> Path:
    ensure_dirs()
    fetch = ADAPTERS[source_id]
    path = fetch(force=force)
    records = parse_source(source_id, path)
    if source_id == "wikidata":
        wikidata.attach_products(records, force=force)
    frame = to_frame(records)
    dest = NORMALIZED_DIR / f"src_{source_id}.parquet"
    frame.write_parquet(dest)
    return dest


def normalize_all(*, force: bool = False) -> dict[str, int]:
    counts: dict[str, int] = {}
    for source_id in ADAPTERS:
        dest = normalize_source(source_id, force=force)
        counts[source_id] = pl.read_parquet(dest).height
    return counts
