"""Publication, provenance, geometry and drift checks."""

from __future__ import annotations

import json

import polars as pl
import yaml

from geocymru.settings import (
    CONFIG_DIR,
    NORMALIZED_DIR,
    WALES_BBOX,
    WEB_DATA_DIR,
)

FORBIDDEN = ("coal_tips", "mindat", "bgs_premium")


def _expected() -> dict:
    with (CONFIG_DIR / "expected_counts.yaml").open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["counts"]


def check_counts() -> list[str]:
    errors: list[str] = []
    for source_id, spec in _expected().items():
        path = NORMALIZED_DIR / f"src_{source_id}.parquet"
        if not path.exists():
            errors.append(f"{source_id}: normalised table missing")
            continue
        count = pl.read_parquet(path).height
        expected = spec["records"]
        if spec.get("exact"):
            if count != expected:
                errors.append(f"{source_id}: expected {expected} records, found {count}")
        else:
            tolerance = spec.get("tolerance", 0.05)
            if abs(count - expected) / expected > tolerance:
                errors.append(
                    f"{source_id}: expected ~{expected} (±{tolerance:.0%}), found {count}"
                )
    return errors


def check_provenance() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    links_path = NORMALIZED_DIR / "site_sources.parquet"
    if not sites_path.exists() or not links_path.exists():
        return ["resolved tables missing"]
    sites = pl.read_parquet(sites_path)
    links = pl.read_parquet(links_path)
    if sites["site_id"].n_unique() != sites.height:
        errors.append("site_id is not unique")
    linked = set(links["site_id"].to_list())
    for site_id in set(sites["site_id"].to_list()) - linked:
        errors.append(f"{site_id}: no source record")
    if set(links["site_id"].to_list()) - set(sites["site_id"].to_list()):
        errors.append("site_sources references unknown sites")
    return errors


def check_geometry() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "sites.parquet"
    if not path.exists():
        return ["sites table missing"]
    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    guard = 0.05
    frame = pl.read_parquet(path).filter(pl.col("is_published"))
    for row in frame.select("site_id", "lat", "lon").to_dicts():
        lat, lon = row["lat"], row["lon"]
        if lat is None or lon is None:
            errors.append(f"{row['site_id']}: missing coordinates")
            continue
        if not (min_lon - guard <= lon <= max_lon + guard):
            errors.append(f"{row['site_id']}: longitude {lon} outside Wales")
        if not (min_lat - guard <= lat <= max_lat + guard):
            errors.append(f"{row['site_id']}: latitude {lat} outside Wales")
    return errors[:50]


DATA_FILES = {
    "sites.csv",
    "sites.geojson",
    "sites.parquet",
    "site_sources.csv",
    "search-index.json",
}


def check_licences() -> list[str]:
    """Forbidden sources must not appear in data files.

    Documentation files are expected to name restricted sources so readers can
    see what was excluded; only the data outputs are scanned.
    """
    errors: list[str] = []
    if not WEB_DATA_DIR.exists():
        return ["published data directory missing"]
    for name in DATA_FILES:
        path = WEB_DATA_DIR / name
        if not path.exists():
            continue
        if path.suffix == ".parquet":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for token in FORBIDDEN:
            if token in text:
                errors.append(f"{name}: contains forbidden source {token}")
    licences = WEB_DATA_DIR / "licences.json"
    if not licences.exists():
        errors.append("licences.json missing")
    else:
        payload = json.loads(licences.read_text(encoding="utf-8"))
        for key in FORBIDDEN:
            meta = payload.get(key)
            if meta and meta.get("published"):
                errors.append(f"{key}: restricted source marked published")
    return errors


def check_inference_coverage() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    if not sites_path.exists():
        return ["sites table missing"]
    published = pl.read_parquet(sites_path).filter(pl.col("is_published"))
    total = published.height or 1

    terrain = NORMALIZED_DIR / "site_terrain.parquet"
    geology = NORMALIZED_DIR / "site_geology.parquet"
    districts = NORMALIZED_DIR / "site_districts.parquet"
    commodities = NORMALIZED_DIR / "site_commodities.parquet"

    if not terrain.exists():
        errors.append("site_terrain.parquet missing")
    else:
        coverage = pl.read_parquet(terrain).height / total
        if coverage < 0.97:
            errors.append(f"terrain coverage {coverage:.1%} < 97%")
    if not geology.exists():
        errors.append("site_geology.parquet missing")
    else:
        hosts = pl.read_parquet(geology).filter(pl.col("role") == "host")["site_id"].n_unique()
        coverage = hosts / total
        if coverage < 0.90:
            errors.append(f"host-rock coverage {coverage:.1%} < 90%")
    if not districts.exists():
        errors.append("site_districts.parquet missing")
    else:
        assigned = pl.read_parquet(districts).filter(
            pl.col("district_id") != "unassigned"
        ).height
        coverage = assigned / total
        if coverage < 0.85:
            errors.append(f"district coverage {coverage:.1%} < 85%")
    if not commodities.exists():
        errors.append("site_commodities.parquet missing")
    else:
        stated = pl.read_parquet(commodities).filter(
            pl.col("evidence_class") == "stated"
        )["site_id"].n_unique()
        if stated < 1084:
            errors.append(f"stated commodity sites fell to {stated} (was 1,084)")
    return errors


def check_basis() -> list[str]:
    errors: list[str] = []
    for name in ("site_inference", "site_workings", "site_surface", "site_commodities"):
        path = NORMALIZED_DIR / f"{name}.parquet"
        if not path.exists():
            errors.append(f"{name}.parquet missing")
            continue
        frame = pl.read_parquet(path)
        if "basis" not in frame.columns:
            continue
        inferred = frame.filter(pl.col("is_inferred")) if "is_inferred" in frame.columns else frame
        if inferred.height == 0:
            continue
        if inferred.filter(pl.col("basis").is_null() | (pl.col("basis") == "")).height:
            errors.append(f"{name}: inferred row without basis")
        if inferred.filter(pl.col("confidence") > 0.85).height:
            errors.append(f"{name}: inferred confidence above 0.85")
        needs_model = inferred.filter(pl.col("basis").str.contains("model:"))
        if "model_ref" in inferred.columns and needs_model.filter(
            pl.col("model_ref").is_null() | (pl.col("model_ref") == "")
        ).height:
            errors.append(f"{name}: model basis without model_ref")
    return errors


def check_separation() -> list[str]:
    errors: list[str] = []
    sites_path = NORMALIZED_DIR / "sites.parquet"
    commodities_path = NORMALIZED_DIR / "site_commodities.parquet"
    if not sites_path.exists() or not commodities_path.exists():
        return ["separation tables missing"]
    sites = pl.read_parquet(sites_path)
    commodities = pl.read_parquet(commodities_path)
    stated: dict[str, set[str]] = {}
    inferred: dict[str, set[str]] = {}
    for row in commodities.to_dicts():
        if row["evidence_class"] == "inferred":
            inferred.setdefault(row["site_id"], set()).add(row["commodity"])
        elif row["evidence_class"] == "stated":
            stated.setdefault(row["site_id"], set()).add(row["commodity"])
        # observed rows come from mapped heritage features and are deliberately
        # not promoted into the measured site register.
    for site in sites.to_dicts():
        actual = set(site.get("commodities") or [])
        expected = stated.get(site["site_id"], set())
        if actual != expected:
            errors.append(
                f"{site['site_id']}: sites.commodities differs from stated evidence"
            )
        leaked = actual & inferred.get(site["site_id"], set())
        if leaked:
            errors.append(f"{site['site_id']}: inferred commodity in sites.commodities")
    return errors[:50]


def check_terrain_sanity() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "site_terrain.parquet"
    if not path.exists():
        return ["site_terrain.parquet missing"]
    frame = pl.read_parquet(path)
    bad = frame.filter(
        (pl.col("elevation_m") < -10)
        | (pl.col("elevation_m") > 1200)
        | (pl.col("slope_deg") < 0)
        | (pl.col("slope_deg") > 90)
        | (pl.col("tpi_100m").abs() > 500)
    )
    if bad.height:
        errors.append(f"terrain: {bad.height} sites outside plausible ranges")
    workings = NORMALIZED_DIR / "site_workings.parquet"
    if workings.exists():
        depths = pl.read_parquet(workings)
        inverted = depths.filter(
            pl.col("depth_min_m").is_not_null()
            & pl.col("depth_max_m").is_not_null()
            & (pl.col("depth_min_m") > pl.col("depth_max_m"))
        )
        if inverted.height:
            errors.append(f"workings: {inverted.height} rows with depth_min > depth_max")
    return errors


def check_districts() -> list[str]:
    errors: list[str] = []
    path = NORMALIZED_DIR / "site_districts.parquet"
    districts_path = NORMALIZED_DIR / "districts.parquet"
    if not path.exists() or not districts_path.exists():
        return ["district tables missing"]
    assignments = pl.read_parquet(path)
    if assignments["site_id"].n_unique() != assignments.height:
        errors.append("a site is assigned to more than one district")
    districts = pl.read_parquet(districts_path)
    if districts["district_id"].n_unique() != districts.height:
        errors.append("duplicate district ids")
    from shapely import wkt

    min_lon, min_lat, max_lon, max_lat = WALES_BBOX
    guard = 0.2
    for row in districts.to_dicts():
        geometry = wkt.loads(row["geom_wkt"])
        if not geometry.is_valid:
            errors.append(f"{row['district_id']}: invalid district geometry")
        cx, cy = geometry.centroid.x, geometry.centroid.y
        inside = (
            min_lon - guard <= cx <= max_lon + guard
            and min_lat - guard <= cy <= max_lat + guard
        )
        if not inside:
            errors.append(f"{row['district_id']}: district centroid outside Wales")
    return errors


def run_all() -> list[str]:
    errors: list[str] = []
    errors.extend(check_counts())
    errors.extend(check_provenance())
    errors.extend(check_geometry())
    errors.extend(check_licences())
    errors.extend(check_inference_coverage())
    errors.extend(check_basis())
    errors.extend(check_separation())
    errors.extend(check_terrain_sanity())
    errors.extend(check_districts())
    return errors
