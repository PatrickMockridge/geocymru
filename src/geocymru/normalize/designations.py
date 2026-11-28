# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Geosite designations: Geological Conservation Review and RIGS."""

from __future__ import annotations

import orjson

from geocymru.geo import transform_geometry
from geocymru.ingest import datamapwales
from geocymru.settings import NORMALIZED_DIR, ensure_dirs

KINDS = {
    "gcr": {
        "type_name": "inspire-nrw:NRW_GCR_SITES",
        "title": "Geological Conservation Review site",
    },
    "rigs": {
        "type_name": "inspire-nrw:NRW_RIG_SITES",
        "title": "Regionally Important Geodiversity Site",
    },
}


def _feature(kind: str, feature: dict) -> dict | None:
    geometry = feature.get("geometry")
    if not geometry:
        return None
    properties = feature.get("properties") or {}
    if kind == "gcr":
        name = properties.get("gcr_site_n") or ""
        ref = properties.get("gcr_no") or ""
        block = properties.get("full_block") or properties.get("gcr_block") or ""
        authority = properties.get("unit_autho") or ""
        area = properties.get("area_ha")
    else:
        name = properties.get("sitename") or ""
        ref = properties.get("rigs_id") or ""
        block = properties.get("network") or ""
        authority = properties.get("local_authority") or ""
        area = None
    if not name:
        return None
    return {
        "type": "Feature",
        "geometry": transform_geometry(geometry, 27700),
        "properties": {
            "kind": kind,
            "name": name,
            "ref": ref,
            "block": block,
            "authority": authority,
            "area_ha": area,
        },
    }


def normalize_designations(*, force: bool = False) -> dict[str, int]:
    ensure_dirs()
    counts: dict[str, int] = {}
    combined: list[dict] = []
    for kind in KINDS:
        path = datamapwales.fetch_layer(kind, force=force)
        payload = orjson.loads(path.read_bytes())
        features = [
            parsed
            for feature in payload.get("features", [])
            if (parsed := _feature(kind, feature)) is not None
        ]
        (NORMALIZED_DIR / f"designations_{kind}.geojson").write_bytes(
            orjson.dumps({"type": "FeatureCollection", "name": kind, "features": features})
        )
        combined.extend(features)
        counts[kind] = len(features)
    (NORMALIZED_DIR / "designations.geojson").write_bytes(
        orjson.dumps({"type": "FeatureCollection", "name": "designations", "features": combined})
    )
    return counts
