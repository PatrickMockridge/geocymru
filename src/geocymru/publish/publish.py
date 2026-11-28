"""Publish the static data contract consumed by the map, downloads and agents."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import orjson
import polars as pl
import yaml
from shapely import wkt
from shapely.geometry import mapping

from geocymru.normalize.vocabulary import commodity_key
from geocymru.settings import (
    CONFIG_DIR,
    DATA_DIR,
    NORMALIZED_DIR,
    WAREHOUSE_DIR,
    WEB_DATA_DIR,
    ensure_dirs,
)

SITE_FIELDS = [
    "site_id",
    "canonical_name",
    "name_norm",
    "aliases",
    "site_type",
    "status",
    "commodities",
    "lat",
    "lon",
    "easting",
    "northing",
    "first_year",
    "last_year",
    "region",
    "county",
    "geology_raw",
    "geology_code",
    "confidence",
    "n_sources",
    "licence_lane",
    "in_wales",
    "is_published",
]


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    columns = [item[0] for item in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _feature(row: dict, commodities_all: list[str]) -> dict:
    geometry = None
    if row.get("geom_wkt"):
        geometry = mapping(wkt.loads(row["geom_wkt"]))
    elif row.get("lon") is not None and row.get("lat") is not None:
        geometry = {"type": "Point", "coordinates": [row["lon"], row["lat"]]}
    properties = {key: row.get(key) for key in SITE_FIELDS if key != "geom_wkt"}
    properties["commodities_all"] = ",".join(commodities_all)
    properties["commodities_key"] = commodity_key(commodities_all)
    return {"type": "Feature", "id": row["site_id"], "geometry": geometry, "properties": properties}


def _write_json(path: Path, payload: object) -> None:
    path.write_bytes(orjson.dumps(payload, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS))


def _load_sources() -> dict:
    with (CONFIG_DIR / "sources.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["sources"]


def _write_sqlite(dest: Path, sites: list[dict], links: list[dict]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    con = sqlite3.connect(dest)
    con.execute(
        """CREATE TABLE sites (
            site_id TEXT PRIMARY KEY, canonical_name TEXT, name_norm TEXT,
            site_type TEXT, status TEXT, commodities TEXT, lat REAL, lon REAL,
            easting REAL, northing REAL, first_year INTEGER, last_year INTEGER,
            region TEXT, county TEXT, geology_raw TEXT, geology_code TEXT,
            confidence REAL, n_sources INTEGER, licence_lane TEXT)"""
    )
    con.execute(
        """CREATE TABLE site_sources (
            site_id TEXT, source_id TEXT, source_record_id TEXT,
            match_method TEXT, match_score REAL, is_primary INTEGER,
            licence_lane TEXT)"""
    )
    for row in sites:
        con.execute(
            "INSERT INTO sites VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["site_id"], row["canonical_name"], row["name_norm"], row["site_type"],
                row["status"], ",".join(row.get("commodities") or []), row["lat"], row["lon"],
                row["easting"], row["northing"], row["first_year"], row["last_year"],
                row["region"], row["county"], row["geology_raw"], row["geology_code"],
                row["confidence"], row["n_sources"], row["licence_lane"],
            ),
        )
    for row in links:
        con.execute(
            "INSERT INTO site_sources VALUES (?,?,?,?,?,?,?)",
            (
                row["site_id"], row["source_id"], row["source_record_id"],
                row["match_method"], row["match_score"], int(row["is_primary"]),
                row["licence_lane"],
            ),
        )
    con.commit()
    con.close()


def _export_table(name: str, files: list[str]) -> None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    if not path.exists():
        return
    frame = pl.read_parquet(path)
    csv_frame = frame
    for column, dtype in frame.schema.items():
        if dtype == pl.List(pl.String):
            csv_frame = csv_frame.with_columns(pl.col(column).list.join(";"))
    csv_frame.write_csv(WEB_DATA_DIR / f"{name}.csv")
    shutil.copy2(path, WEB_DATA_DIR / f"{name}.parquet")
    files.extend([f"{name}.csv", f"{name}.parquet"])


def _site_inference_json() -> dict:
    inference = pl.read_parquet(NORMALIZED_DIR / "site_inference.parquet")
    workings = pl.read_parquet(NORMALIZED_DIR / "site_workings.parquet")
    terrain = pl.read_parquet(NORMALIZED_DIR / "site_terrain.parquet")
    geology = pl.read_parquet(NORMALIZED_DIR / "site_geology.parquet")
    districts = pl.read_parquet(NORMALIZED_DIR / "districts.parquet")
    work_by_site = {row["site_id"]: row for row in workings.to_dicts()}
    ground_by_site = {row["site_id"]: row for row in terrain.to_dicts()}
    district_names = {row["district_id"]: row["name"] for row in districts.to_dicts()}
    host_by_site = {}
    cover_by_site = {}
    for row in geology.to_dicts():
        if row["role"] == "host":
            current = host_by_site.get(row["site_id"])
            if current is None or row["confidence"] > current["confidence"]:
                host_by_site[row["site_id"]] = row
        elif row["role"] == "cover":
            cover_by_site[row["site_id"]] = row
    payload = {}
    for row in inference.to_dicts():
        site_id = row["site_id"]
        work = work_by_site.get(site_id, {})
        ground = ground_by_site.get(site_id, {})
        host = host_by_site.get(site_id, {})
        cover = cover_by_site.get(site_id, {})
        payload[site_id] = {
            "district_id": row["district_id"],
            "district_name": district_names.get(row["district_id"], ""),
            "access_type": row["access_type"],
            "depth_class": row["depth_class"],
            "depth_min_m": work.get("depth_min_m"),
            "depth_max_m": work.get("depth_max_m"),
            "style_id": row["style_id"],
            "landform": row["landform"],
            "surface_expression": row["surface_expression"],
            "host_period": row["host_period"],
            "host_lithology": row["host_lithology"],
            "host_unit": host.get("unit_name") or "",
            "host_code": host.get("unit_code") or "",
            "host_distance_m": host.get("distance_m"),
            "host_confidence": host.get("confidence"),
            "host_system_match": row["host_system_match"],
            "cover": bool(cover),
            "cover_description": cover.get("unit_name") or "",
            "commodities_stated": row["commodities_stated"],
            "commodities_inferred": row["commodities_inferred"],
            "elevation_m": ground.get("elevation_m"),
            "slope_deg": ground.get("slope_deg"),
            "confidence": row["confidence"],
            "basis": row["basis"],
        }
    return payload


def _llms_txt(count: int, sources: dict) -> str:
    return f"""# GeoCymru — consolidated open geology and mining data for Wales

{count} deduplicated mine, quarry and working sites, assembled from open sources.
Canonical coordinates are WGS84. British National Grid eastings/northings are
retained on every record.

## Data files
- /data/sites.geojson — all published sites
- /data/sites.csv — flat register
- /data/sites.parquet — typed register
- /data/site_sources.csv — one row per source record behind each site
- /data/search-index.json — compact client search index
- /data/sqlite/geocymru.sqlite — queryable SQLite export
- /data/datapackage.json — Frictionless metadata and checksums
- /data/layers.json — map layers with licences
- /data/site_commodities.csv — commodity evidence with basis and confidence
- /data/site_geology.csv — host rock, cover and fault distance
- /data/site_workings.csv — access type, depth class and mineralisation style
- /data/site_terrain.csv — elevation, slope, relief, TPI and landform
- /data/site_surface.csv — surface-expression class and feature flags
- /data/site_inference.json — full inferred profile per site
- /data/districts.geojson — approximate mining districts
- /data/district_profiles.json — measured profile and inferred model per district

## Rules
- Coal-tip locations are NOT included. The publisher restricts them to personal
  viewing, so the map links out to the official GOV.WALES viewer instead.
- OpenStreetMap features are never merged into this register; they are published
  separately under ODbL 1.0 with attribution.
- BGS 1:50k geology, BritPits and BGS Mineral Resources are premium products and
  are excluded. The geology layer is BGS 1:625k under the Open Government Licence.
- Every site carries `n_sources` and `confidence`. Treat `confidence < 0.7` as a
  single-source record, not an established fact.
- Map filters are positive selections: a checked set is the set of allowed
  values. `commodities_key` is a delimited token such as `|AU|PB|`; `|NONE|`
  means no commodity evidence after inference. The full model is in the
  repository's `docs/state-model.md`.

## Measured vs inferred

Source fields are measured or stated. The underground model is inferred:
- `evidence_class` is `stated`, `observed` or `inferred`.
- `basis` records why: `source:<id>:<field>`, `spatial:<id>:<feature>`,
  `rule:<rule_id>`, `model:<system_id>`, `dem:lidar_dtm_1m`.
- Inferred confidence never exceeds 0.85.
- `depth_class` is a band, not a measurement. There is no open 3D void geometry.
- Host rock comes from BGS 1:625k point-in-polygon; it is regional, not site-scale.
- A heritage feature that is not recorded is "not recorded", not necessarily absent.

## Sources
""" + "\n".join(
        f"- {key}: {meta['name']} — {meta['licence']} (lane: {meta['lane']})"
        for key, meta in sorted(sources.items())
    ) + """

## Example queries
- "Which sites produced gold?" → filter commodities contains AU
- "What was mined near Dolgellau between 1850 and 1900?" → bbox + first_year/last_year
- "Which GCR sites are within 5 km of a metal mine?" → designations + site proximity
"""


def publish() -> dict[str, int]:
    ensure_dirs()
    db_path = WAREHOUSE_DIR / "geocymru.duckdb"
    if not db_path.exists():
        raise FileNotFoundError("run `geocymru build` before `geocymru publish`")

    con = duckdb.connect(str(db_path), read_only=True)
    sites = _rows(con, "SELECT * FROM sites WHERE is_published ORDER BY site_id")
    links = _rows(
        con,
        """SELECT l.* FROM site_sources l
           JOIN sites s USING (site_id)
           WHERE s.is_published
           ORDER BY l.site_id, l.source_id""",
    )
    snapshots = _rows(con, "SELECT * FROM source_snapshots ORDER BY source_id")
    commodity_rows = _rows(
        con,
        """SELECT c.site_id, c.commodity FROM site_commodities c
           JOIN sites s USING (site_id)
           WHERE s.is_published ORDER BY c.site_id, c.commodity""",
    )
    commodities_by_site: dict[str, list[str]] = {}
    for row in commodity_rows:
        commodities_by_site.setdefault(row["site_id"], []).append(row["commodity"])
    con.close()

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    sites_geojson = {
        "type": "FeatureCollection",
        "name": "geocymru_sites",
        "features": [
            _feature(row, commodities_by_site.get(row["site_id"], [])) for row in sites
        ],
    }
    _write_json(WEB_DATA_DIR / "sites.geojson", sites_geojson)
    _write_json(WEB_DATA_DIR / "search-index.json", [
        {
            "i": row["site_id"],
            "n": row["canonical_name"],
            "a": row.get("aliases") or [],
            "t": row["site_type"],
            "c": commodities_by_site.get(row["site_id"], []),
            "r": row["region"],
            "y": row["first_year"],
            "lat": row["lat"],
            "lon": row["lon"],
            "s": row["n_sources"],
            "st": row["status"],
        }
        for row in sites
    ])

    sites_frame = pl.DataFrame(sites)
    csv_frame = sites_frame.with_columns(
        pl.col("commodities").list.join(";"),
        pl.col("aliases").list.join(";"),
    )
    csv_frame.write_csv(WEB_DATA_DIR / "sites.csv")
    sites_frame.write_parquet(WEB_DATA_DIR / "sites.parquet")
    pl.DataFrame(links).write_csv(WEB_DATA_DIR / "site_sources.csv")

    sources = _load_sources()
    _write_json(
        WEB_DATA_DIR / "licences.json",
        {
            key: {
                "name": meta["name"],
                "publisher": meta["publisher"],
                "licence": meta["licence"],
                "licence_url": meta["licence_url"],
                "attribution": meta["attribution"],
                "lane": meta["lane"],
                "published": meta["lane"] in {"open", "open_sharealike", "derived_display"},
            }
            for key, meta in sources.items()
        },
    )

    _write_sqlite(WEB_DATA_DIR / "sqlite" / "geocymru.sqlite", sites, links)

    with (CONFIG_DIR / "layers.yaml").open(encoding="utf-8") as handle:
        layers = yaml.safe_load(handle)["layers"]
    for layer in layers:
        relative = layer.get("pmtiles")
        if not relative:
            continue
        source = DATA_DIR / relative
        destination = WEB_DATA_DIR / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.exists():
            shutil.copy2(source, destination)
        else:
            layer["available"] = False
    _write_json(WEB_DATA_DIR / "layers.json", {"layers": layers})

    files = [
        "sites.geojson",
        "sites.csv",
        "sites.parquet",
        "site_sources.csv",
        "search-index.json",
        "licences.json",
        "layers.json",
        "sqlite/geocymru.sqlite",
    ]
    for name in (
        "geology_bedrock.geojson",
        "geology_superficial.geojson",
        "geology_faults.geojson",
        "geology_legend.json",
        "designations.geojson",
        "hillshade_tiles.json",
    ):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)
    for name in (
        "site_commodities",
        "site_geology",
        "site_workings",
        "site_surface",
        "site_terrain",
        "site_features",
        "site_inference",
    ):
        _export_table(name, files)

    for name in ("districts.geojson", "district_profiles.json"):
        source = NORMALIZED_DIR / name
        if source.exists():
            shutil.copy2(source, WEB_DATA_DIR / name)
            files.append(name)
    _write_json(WEB_DATA_DIR / "site_inference.json", _site_inference_json())

    for stale in ("hillshade.png", "hillshade.json"):
        (WEB_DATA_DIR / stale).unlink(missing_ok=True)
    tile_source = NORMALIZED_DIR / "hillshade_tiles"
    tile_dest = WEB_DATA_DIR / "hillshade_tiles"
    hillshade_stats = {"count": 0, "bytes": 0}
    if tile_source.exists():
        shutil.copytree(tile_source, tile_dest, dirs_exist_ok=True)
        for tile in tile_dest.glob("*/*/*.png"):
            hillshade_stats["count"] += 1
            hillshade_stats["bytes"] += tile.stat().st_size

    files.extend(
        layer["pmtiles"]
        for layer in layers
        if layer.get("pmtiles") and (WEB_DATA_DIR / layer["pmtiles"]).exists()
    )
    manifest = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "site_count": len(sites),
        "source_records": len(links),
        "files": {
            name: {
                "bytes": (WEB_DATA_DIR / name).stat().st_size,
                "sha256": _sha256(WEB_DATA_DIR / name),
            }
            for name in files
        },
        "source_snapshots": snapshots,
        "hillshade_tiles": hillshade_stats,
    }
    _write_json(WEB_DATA_DIR / "manifest.json", manifest)

    resources = []
    for name in files:
        entry = manifest["files"][name]
        resources.append(
            {
                "name": name.replace("/", "_").replace(".", "_"),
                "path": name,
                "bytes": entry["bytes"],
                "hash": f"sha256:{entry['sha256']}",
            }
        )
    _write_json(
        WEB_DATA_DIR / "datapackage.json",
        {
            "name": "geocymru",
            "title": "Consolidated open geology and mining data for Wales",
            "version": "0.1.0",
            "licenses": [
                {
                    "name": "OGL-3.0",
                    "path": (
                        "https://www.nationalarchives.gov.uk/doc/"
                        "open-government-licence/version/3/"
                    ),
                }
            ],
            "resources": resources,
            "sources": [
                {"title": meta["name"], "path": meta["url"]} for meta in sources.values()
            ],
        },
    )
    (WEB_DATA_DIR / "llms.txt").write_text(_llms_txt(len(sites), sources), encoding="utf-8")
    return {"sites": len(sites), "source_records": len(links)}
