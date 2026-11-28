# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""DataMapWales GeoServer WFS adapters.

Every layer is a GeoJSON FeatureCollection. Mining and geoscience layers are in
British National Grid; they are reprojected to WGS84 on normalisation.
"""

from __future__ import annotations

import orjson

from geocymru.ingest.cache import fetch, read_meta
from geocymru.models import SourceRecord
from geocymru.normalize import vocabulary
from geocymru.settings import RAW_DIR

WFS_BASE = "https://datamap.gov.wales/geoserver/ows"

LAYERS: dict[str, dict[str, str]] = {
    "minescan": {
        "type_name": "geonode:nrw_minescan",
        "page": "https://datamap.gov.wales/layers/geonode:nrw_minescan",
    },
    "metal_mines": {
        "type_name": "geonode:nrw_metal_mines",
        "page": "https://datamap.gov.wales/layers/geonode:nrw_metal_mines",
    },
    "gcr": {
        "type_name": "inspire-nrw:NRW_GCR_SITES",
        "page": "https://datamap.gov.wales/layers/inspire-nrw:NRW_GCR_SITES",
    },
    "rigs": {
        "type_name": "inspire-nrw:NRW_RIG_SITES",
        "page": "https://datamap.gov.wales/layers/inspire-nrw:NRW_RIG_SITES",
    },
    "wfd_catchments": {
        "type_name": (
            "geonode:nrw_wfd_river_waterbody_catchments_c3_baseline_classification"
        ),
        "page": (
            "https://datamap.gov.wales/layers/geonode:"
            "nrw_wfd_river_waterbody_catchments_c3_baseline_classification"
        ),
    },
    "wfd_rivers": {
        "type_name": "geonode:nrw_wfd_c3_2024_interim_rivers",
        "page": "https://datamap.gov.wales/layers/geonode:nrw_wfd_c3_2024_interim_rivers",
    },
}

_RIVER_PROPERTIES = (
    "geom,wbid,wb_name,wb_type,hm_desig,rbd,man_catch,op_catch,nrw_area"
)


def layer_url(type_name: str, *, properties: str | None = None) -> str:
    if properties:
        return (
            f"{WFS_BASE}?service=WFS&version=2.0.0&request=GetFeature"
            f"&typeName={type_name}&outputFormat=application/json"
            f"&propertyName={properties}"
        )
    return (
        f"{WFS_BASE}?service=WFS&version=1.0.0&request=GetFeature"
        f"&typename={type_name}&outputFormat=json"
    )


def fetch_layer(source_id: str, *, force: bool = False):
    if source_id not in LAYERS:
        raise KeyError(f"unknown DataMapWales layer {source_id!r}")
    dest = RAW_DIR / "datamapwales" / f"{source_id}.geojson"
    properties = _RIVER_PROPERTIES if source_id == "wfd_rivers" else None
    return fetch(
        layer_url(LAYERS[source_id]["type_name"], properties=properties),
        dest,
        ttl_hours=168,
        force=force,
        expected_marker='"type":"FeatureCollection"',
        min_interval=1.0,
    )


def _record_id(source_id: str, props: dict[str, object], index: int) -> str:
    if source_id == "minescan":
        value = props.get("no_")
        # MINESCAN id M502 is reused for two distinct mines, so pair it with the
        # National Grid reference to keep record ids unique.
        ngr = props.get("ngr")
        if value not in (None, "") and ngr not in (None, ""):
            return f"minescan:{value}:{ngr}"
    elif source_id == "metal_mines":
        value = props.get("mineref") or props.get("identityno")
    else:
        value = props.get("objectid") or props.get("gcr_no")
    return f"{source_id}:{value}" if value not in (None, "") else f"{source_id}:row{index}"


def parse_layer(source_id: str, path) -> list[SourceRecord]:
    payload = orjson.loads(path.read_bytes())
    meta = read_meta(path)
    sha = str(meta.get("sha256", ""))
    page = LAYERS[source_id]["page"]
    records: list[SourceRecord] = []

    for index, feature in enumerate(payload.get("features", [])):
        props: dict[str, object] = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        rec_id = _record_id(source_id, props, index)

        if source_id == "minescan":
            name = str(props.get("minesite_n") or "").strip()
            alias = str(props.get("minesite_a") or "").strip()
            raw_type = str(props.get("type") or "")
            commodities_raw = str(props.get("metals_sol") or "")
            easting = _as_float(props.get("x_coord"))
            northing = _as_float(props.get("y_coord"))
            site_type = vocabulary.parse_minescan_type(raw_type)
            status = "disused"
            region = str(props.get("region") or "")
            county = ""
            geology = ""
            geology_code = str(props.get("geology") or "")
            period_raw = ""
            first_year = last_year = None
            source_url = page
        elif source_id == "metal_mines":
            name = str(props.get("minename") or "").strip()
            alias = str(props.get("minealias") or "").strip()
            raw_type = str(props.get("minesize") or "")
            commodities_raw = str(props.get("ore") or "")
            easting = _as_float(props.get("easting"))
            northing = _as_float(props.get("northing"))
            site_type = "mine_underground"
            status = "disused"
            region = str(props.get("district") or props.get("miningarea") or "")
            county = str(props.get("county") or "")
            geology = ""
            geology_code = ""
            period_raw = str(props.get("operated") or "")
            first_year, last_year = vocabulary.parse_years(period_raw)
            source_url = page
        else:
            name = str(props.get("gcr_site_n") or "").strip()
            alias = ""
            raw_type = str(props.get("full_block") or props.get("gcr_block") or "")
            commodities_raw = ""
            easting = _as_float(props.get("eastings"))
            northing = _as_float(props.get("northings"))
            site_type = "unknown"
            status = "unknown"
            region = str(props.get("unit_autho") or "")
            county = ""
            geology = raw_type
            geology_code = ""
            period_raw = ""
            first_year = last_year = None
            source_url = page

        lat = lon = None
        geom_wkt = ""
        if geom.get("type") == "Point":
            coords = geom.get("coordinates") or []
            if len(coords) >= 2:
                easting, northing = float(coords[0]), float(coords[1])
        if easting is not None and northing is not None:
            lon, lat = _to_lonlat(easting, northing)
            geom_wkt = f"POINT ({lon} {lat})"

        if not name:
            name = f"Unnamed {source_id} record {rec_id.split(':')[-1]}"

        records.append(
            SourceRecord(
                source_id=source_id,
                source_record_id=rec_id,
                name=name,
                aliases=[alias] if alias and alias.casefold() != name.casefold() else [],
                site_type=site_type,
                status=status,
                commodities_raw=commodities_raw,
                commodities=vocabulary.parse_commodities(commodities_raw),
                period_raw=period_raw,
                first_year=first_year,
                last_year=last_year,
                lat=lat,
                lon=lon,
                easting=easting,
                northing=northing,
                geom_wkt=geom_wkt,
                region=region,
                county=county,
                geology_raw=geology,
                geology_code=geology_code,
                source_url=source_url,
                licence_lane="open",
                payload_sha256=sha,
                raw={k: v for k, v in props.items() if v not in (None, "")},
            )
        )
    return records


def _as_float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _to_lonlat(easting: float, northing: float) -> tuple[float, float]:
    from geocymru.geo import to_lonlat

    return to_lonlat(easting, northing)
