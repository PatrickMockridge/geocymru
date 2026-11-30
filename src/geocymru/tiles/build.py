# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Build PMTiles with tippecanoe in Docker."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import orjson
import polars as pl
from shapely import wkt
from shapely.geometry import mapping

from geocymru.normalize.vocabulary import commodity_key
from geocymru.settings import (
    DATA_DIR,
    NORMALIZED_DIR,
    OHM_DIR,
    OSM_DIR,
    TILES_DIR,
    ensure_dirs,
)

# klokantech/tippecanoe is the public image that is actually pullable here.
# It is tippecanoe v1.24.1 (linux/amd64) and writes mbtiles; pmtiles is then
# converted in Python with the `pmtiles` package. Pin by digest so the tile
# toolchain is reproducible; arm64 hosts need Docker qemu emulation.
TIPPECANOE_IMAGE = (
    "klokantech/tippecanoe@sha256:"
    "60c92b9bacd80eeb1ee8c4491bf1ff02b9e857af12e49787b809dcd395358d16"
)


def _sites_geojson(source: Path, dest: Path) -> int:
    frame = pl.read_parquet(source).filter(pl.col("is_published"))
    inference = {
        row["site_id"]: row
        for row in pl.read_parquet(NORMALIZED_DIR / "site_inference.parquet").to_dicts()
    }
    terrain = {
        row["site_id"]: row
        for row in pl.read_parquet(NORMALIZED_DIR / "site_terrain.parquet").to_dicts()
    }
    commodity_rows: dict[str, list[str]] = {}
    for row in pl.read_parquet(NORMALIZED_DIR / "site_commodities.parquet").to_dicts():
        commodity_rows.setdefault(row["site_id"], []).append(row["commodity"])
    source_rows: dict[str, list[str]] = {}
    sources_path = NORMALIZED_DIR / "site_sources.parquet"
    if sources_path.exists():
        for row in pl.read_parquet(sources_path).to_dicts():
            source_rows.setdefault(row["site_id"], []).append(row["source_id"])
    features = []
    for row in frame.to_dicts():
        inferred = inference.get(row["site_id"], {})
        ground = terrain.get(row["site_id"], {})
        all_commodities = sorted(set(commodity_rows.get(row["site_id"], [])))
        geometry = None
        if row.get("geom_wkt"):
            geometry = mapping(wkt.loads(row["geom_wkt"]))
        elif row.get("lon") is not None and row.get("lat") is not None:
            geometry = {"type": "Point", "coordinates": [row["lon"], row["lat"]]}
        if geometry is None:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": geometry,
                "properties": {
                    "site_id": row["site_id"],
                    "name": row["canonical_name"],
                    "site_type": row["site_type"],
                    "status": row["status"],
                    "aliases": ";".join(row.get("aliases") or []),
                    "commodities": ",".join(row.get("commodities") or []),
                    "commodities_all": ",".join(all_commodities),
                    "commodities_key": commodity_key(all_commodities),
                    "region": row["region"],
                    "county": row["county"],
                    "geology": row["geology_raw"],
                    "geology_code": row["geology_code"],
                    "first_year": row["first_year"] or 0,
                    "last_year": row["last_year"] or 0,
                    "p_start": row["first_year"] or 0,
                    "p_end": row["last_year"] or 9999,
                    "n_sources": row["n_sources"],
                    "confidence": row["confidence"],
                    "district_id": inferred.get("district_id") or "",
                    "source_ids": "|" + "|".join(sorted(source_rows.get(row["site_id"], []))) + "|",
                    "access_type": inferred.get("access_type") or "",
                    "depth_class": inferred.get("depth_class") or "",
                    "style_id": inferred.get("style_id") or "",
                    "landform": inferred.get("landform") or "",
                    "surface_expression": inferred.get("surface_expression") or "",
                    "host_period": inferred.get("host_period") or "",
                    "commodities_inferred": ";".join(inferred.get("commodities_inferred") or []),
                    "elevation_m": ground.get("elevation_m"),
                    "slope_deg": ground.get("slope_deg"),
                },
            }
        )
    dest.write_bytes(orjson.dumps({"type": "FeatureCollection", "features": features}))
    return len(features)


def _frame_geojson(frame: pl.DataFrame, dest: Path, columns: list[str]) -> int:
    features = []
    for row in frame.to_dicts():
        geometry = row.get("geom_wkt")
        if not geometry:
            continue
        try:
            shape = wkt.loads(geometry)
        except Exception:
            continue
        if shape.is_empty:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": mapping(shape),
                "properties": {column: row.get(column) for column in columns},
            }
        )
    dest.write_bytes(orjson.dumps({"type": "FeatureCollection", "features": features}))
    return len(features)


def _wkt_geojson(source: Path, dest: Path, columns: list[str]) -> int:
    return _frame_geojson(pl.read_parquet(source), dest, columns)


def _alluvial_geojson(source: Path, dest: Path) -> int:
    """Generalise the alluvial screening reaches to their sampling resolution."""
    frame = pl.read_parquet(source)
    features = []
    for row in frame.to_dicts():
        value = row.get("geom_wkt")
        if not value:
            continue
        try:
            shape = wkt.loads(value)
        except Exception:
            continue
        if shape.is_empty:
            continue
        # ~200 m at Welsh latitudes, matching the 250 m DTM sampling.
        simplified = shape.simplify(0.002, preserve_topology=True)
        if simplified.is_empty:
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": mapping(simplified),
                "properties": {
                    "wbid": row.get("wbid") or "",
                    "wb_name": row.get("wb_name") or "",
                    "class": row.get("class") or "",
                    "length_km": row.get("length_km"),
                    "upstream_area_km2": row.get("upstream_area_km2"),
                    "concavity": row.get("concavity"),
                    "geology_score": row.get("geology_score"),
                    "evidence_score": row.get("evidence_score"),
                    "confidence": row.get("confidence"),
                    "rank_geology": row.get("rank_geology"),
                    "rank_evidence": row.get("rank_evidence"),
                    "op_catch": row.get("op_catch") or "",
                    "calibration_status": row.get("calibration_status") or "",
                    "basis": row.get("basis") or "",
                },
            }
        )
    dest.write_bytes(orjson.dumps({"type": "FeatureCollection", "features": features}))
    return len(features)


def _heritage_geojson(source: Path, dest: Path) -> int:
    from geocymru.geo import to_lonlat
    from geocymru.infer.heritage import _feature_types

    frame = pl.read_parquet(source)
    features = []
    for row in frame.to_dicts():
        east, north = row.get("easting"), row.get("northing")
        if east is None or north is None:
            continue
        lon, lat = to_lonlat(float(east), float(north))
        types = _feature_types(row.get("site_type") or "")
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "feature_type": types[0] if types else "other",
                    "name": row.get("name") or "",
                    "site_type": row.get("site_type") or "",
                    "period": row.get("period") or "",
                    "evidence": row.get("evidence") or "",
                    "url": row.get("url") or "",
                },
            }
        )
    dest.write_bytes(orjson.dumps({"type": "FeatureCollection", "features": features}))
    return len(features)


def _to_pmtiles(
    geojson: Path,
    layer: str,
    output: Path,
    *,
    min_zoom: int,
    max_zoom: int,
    polygon: bool = False,
    root: Path = TILES_DIR,
) -> Path:
    mbtiles = output.with_suffix(".mbtiles")
    mbtiles.unlink(missing_ok=True)
    output.unlink(missing_ok=True)
    mbtiles_relative = mbtiles.relative_to(root)
    geojson_relative = geojson.relative_to(root)
    command = [
        "docker", "run", "--rm",
        "-v", f"{root}:/data",
        TIPPECANOE_IMAGE,
        "tippecanoe",
        "-f",
        "-o", f"/data/{mbtiles_relative}",
        f"-Z{min_zoom}", f"-z{max_zoom}",
        "-l", layer,
        # Tippecanoe thins points below the base zoom by default; keep them all.
        "--drop-rate=0",
        "--no-feature-limit",
        "--no-tile-size-limit",
    ]
    if polygon:
        command.append("--simplification=4")
    command.append(f"/data/{geojson_relative}")
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"tippecanoe failed for {layer}: {result.stderr[-2000:]}")

    from pmtiles.convert import mbtiles_to_pmtiles

    mbtiles_to_pmtiles(str(mbtiles), str(output), max_zoom)
    mbtiles.unlink(missing_ok=True)
    return output


def build_tiles() -> dict[str, Path]:
    ensure_dirs()
    if shutil.which("docker") is None:
        raise RuntimeError("docker is required to build PMTiles")

    outputs: dict[str, Path] = {}

    sites_source = NORMALIZED_DIR / "sites.parquet"
    if not sites_source.exists():
        raise FileNotFoundError("run `geocymru resolve` before `geocymru tiles`")
    sites_geojson = TILES_DIR / "sites.geojson"
    _sites_geojson(sites_source, sites_geojson)
    outputs["sites"] = _to_pmtiles(
        sites_geojson, "sites", TILES_DIR / "sites.pmtiles", min_zoom=0, max_zoom=14
    )

    geology_layers = {
        "bedrock": (4, 12, True),
        "superficial": (4, 12, True),
        "faults": (4, 12, False),
    }
    for name, (min_zoom, max_zoom, polygon) in geology_layers.items():
        source = NORMALIZED_DIR / f"geology_{name}.geojson"
        if not source.exists():
            continue
        local = TILES_DIR / f"{name}.geojson"
        shutil.copy2(source, local)
        outputs[name] = _to_pmtiles(
            local,
            name,
            TILES_DIR / f"geology_{name}.pmtiles",
            min_zoom=min_zoom,
            max_zoom=max_zoom,
            polygon=polygon,
        )

    for kind in ("gcr", "rigs"):
        source = NORMALIZED_DIR / f"designations_{kind}.geojson"
        if not source.exists():
            continue
        local = TILES_DIR / f"designations_{kind}.geojson"
        shutil.copy2(source, local)
        outputs[kind] = _to_pmtiles(
            local,
            kind,
            TILES_DIR / f"designations_{kind}.pmtiles",
            min_zoom=5,
            max_zoom=12,
            polygon=True,
        )

    heritage_source = NORMALIZED_DIR / "src_nmrw.parquet"
    if heritage_source.exists():
        heritage = TILES_DIR / "heritage.geojson"
        _heritage_geojson(heritage_source, heritage)
        outputs["heritage"] = _to_pmtiles(
            heritage, "heritage", TILES_DIR / "heritage.pmtiles", min_zoom=6, max_zoom=14
        )

    district_source = NORMALIZED_DIR / "districts.geojson"
    if district_source.exists():
        local = TILES_DIR / "districts.geojson"
        shutil.copy2(district_source, local)
        outputs["districts"] = _to_pmtiles(
            local, "districts", TILES_DIR / "districts.pmtiles",
            min_zoom=4, max_zoom=11, polygon=True,
        )

    contour_source = NORMALIZED_DIR / "terrain_contours.parquet"
    if contour_source.exists():
        local = TILES_DIR / "contours.geojson"
        _wkt_geojson(
            contour_source,
            local,
            ["contour_id", "level_m", "index_contour", "length_km"],
        )
        outputs["contours"] = _to_pmtiles(
            local, "contours", TILES_DIR / "contours.pmtiles", min_zoom=9, max_zoom=13
        )

    river_source = NORMALIZED_DIR / "wfd_rivers.parquet"
    if river_source.exists():
        local = TILES_DIR / "wfd_rivers.geojson"
        _wkt_geojson(
            river_source,
            local,
            [
                "river_id",
                "wb_name",
                "wb_type",
                "hm_desig",
                "length_km",
                "upstream_area_km2",
                "area_source",
                "op_catch",
                "man_catch",
                "rbd",
            ],
        )
        outputs["wfd_rivers"] = _to_pmtiles(
            local, "wfd_rivers", TILES_DIR / "wfd_rivers.pmtiles", min_zoom=6, max_zoom=13
        )

    alluvial_source = NORMALIZED_DIR / "precious_watercourses.parquet"
    if alluvial_source.exists():
        local = TILES_DIR / "alluvial_gold.geojson"
        _alluvial_geojson(alluvial_source, local)
        outputs["alluvial_gold"] = _to_pmtiles(
            local,
            "alluvial_gold",
            TILES_DIR / "alluvial_gold.pmtiles",
            min_zoom=7,
            max_zoom=13,
        )

    structure_source = NORMALIZED_DIR / "mine_clusters.parquet"
    if structure_source.exists():
        local = TILES_DIR / "mine_structure.geojson"
        _wkt_geojson(
            structure_source,
            local,
            [
                "cluster_id",
                "name",
                "dominant_commodity",
                "n_anchors",
                "n_sites",
                "strike_deg",
                "length_km",
                "width_km",
                "linearity",
                "fault_alignment",
                "valley_share",
                "confidence",
                "trend_confidence",
                "basis",
            ],
        )
        outputs["mine_structure"] = _to_pmtiles(
            local,
            "mine_structure",
            TILES_DIR / "mine_structure.pmtiles",
            min_zoom=8,
            max_zoom=13,
        )

    rail_source = NORMALIZED_DIR / "railways.parquet"
    if rail_source.exists():
        rail_columns = [
            "source_record_id",
            "railway_id",
            "name",
            "label",
            "railway",
            "railway_class",
            "render_class",
            "status",
            "status_label",
            "heritage",
            "gauge_class",
            "gauge_label",
            "gauge_mm",
            "gauge_raw",
            "usage",
            "service",
            "service_recovered",
            "operator",
            "owner",
            "start_date",
            "end_date",
            "start_year",
            "end_year",
            "era",
            "era_label",
            "date_basis",
            "electrified",
            "length_km",
            "osm_type",
            "osm_id",
            "osm_url",
            "licence",
            "attribution",
        ]
        rail_frame = pl.read_parquet(rail_source)
        for name, source_layer, predicate, min_zoom in (
            (
                "railways_current",
                "railways_current",
                (pl.col("layer") == "current") & (pl.col("status") == "current"),
                6,
            ),
            (
                "railways_heritage",
                "railways_heritage",
                (pl.col("layer") == "current") & (pl.col("status") == "heritage"),
                7,
            ),
            (
                "railways_historic",
                "railways_historic",
                pl.col("layer") == "historic",
                7,
            ),
        ):
            local = OSM_DIR / f"{name}.geojson"
            _frame_geojson(rail_frame.filter(predicate), local, rail_columns)
            outputs[name] = _to_pmtiles(
                local,
                source_layer,
                OSM_DIR / f"{name}.pmtiles",
                min_zoom=min_zoom,
                max_zoom=13,
                root=DATA_DIR,
            )

    ohm_source = NORMALIZED_DIR / "ohm_railways.parquet"
    if ohm_source.exists():
        ohm_columns = [
            "source_record_id",
            "ohm_type",
            "ohm_id",
            "name",
            "label",
            "railway",
            "railway_class",
            "usage",
            "service",
            "operator",
            "gauge_class",
            "gauge_label",
            "gauge_mm",
            "gauge_raw",
            "status",
            "status_label",
            "start_date",
            "end_date",
            "start_year",
            "end_year",
            "era",
            "era_label",
            "date_basis",
            "length_km",
            "ohm_url",
            "source_note",
            "licence",
            "attribution",
        ]
        local = OHM_DIR / "railways.geojson"
        _frame_geojson(pl.read_parquet(ohm_source), local, ohm_columns)
        outputs["railways_historical"] = _to_pmtiles(
            local,
            "railways_historical",
            OHM_DIR / "railways.pmtiles",
            min_zoom=5,
            max_zoom=13,
            root=DATA_DIR,
        )

    return outputs
