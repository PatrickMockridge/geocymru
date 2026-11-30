#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Read-only audit of BGS services for the 2026-11-29 BGS dataset review.

The script writes only under reports/review/2026-11-29-bgs/. It never writes to
data/, web/public/data/, src/, config/ or web/. Service responses are hashed so
the review can cite a pinned observation.

Subcommands are intentionally small and composable: manifest, capabilities,
getmap, coverage, licences, fields, pack, geochem, geoidx, host-50k, wms-smoke.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
RUN = "2026-11-29-bgs"
OUT = ROOT / "reports" / "review" / RUN
AUDITS = OUT / "audits"
PACK = OUT / "pack"
PAGES = AUDITS / "pages"
GETMAP = AUDITS / "getmap"
CAPS = AUDITS / "capabilities"

WMS_VERSION = "1.3.0"
USER_AGENT = "GeoCymru-BGS-review/1.0 (+https://github.com/PatrickMockridge/geocymru)"

SERVICES: list[dict[str, Any]] = [
    {
        "id": "bgs_50k",
        "name": "BGS Geology 50k",
        "url": "https://map.bgs.ac.uk/arcgis/services/BGS_Detailed_Geology/MapServer/WMSServer",
        "layers": [
            "BGS.50k.Bedrock",
            "BGS.50k.Superficial.deposits",
            "BGS.50k.Artificial.ground",
            "BGS.50k.Mass.movement",
            "BGS.50k.Linear.features",
        ],
        "product_pages": [
            "https://www.bgs.ac.uk/datasets/bgs-geology-50k/",
            "https://www.data.gov.uk/dataset/41bcc2fa-278a-4a1e-9b92-1e719fa9efa6/digital-geological-map-data-of-great-britain-50k-digmapgb-50-wms-version-6-20",
        ],
    },
    {
        "id": "hires1",
        "name": "HiRes1 airborne geophysics",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics_midlands_hires/MapServer/WmsServer",
        "layers": [
            "Midlands.HiRes1.Airborne.Radiometric.TOT",
            "Midlands.HiRes1.Airborne.Magnetic.AS",
        ],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/hires1-wms/",
            "https://www.data.gov.uk/dataset/fd4d6d4d-4c58-43db-9107-d0bedb7889a1/airborne-geophysical-data-from-hires1-project",
        ],
    },
    {
        "id": "radon",
        "name": "Indicative Atlas of Radon",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/radon/MapServer/WmsServer",
        "layers": ["Radon.1km"],
        "product_pages": [
            "https://www.bgs.ac.uk/datasets/radon-data-indicative-atlas-of-radon/",
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/radon-data-wms/",
        ],
    },
    {
        "id": "geoidx_minerals",
        "name": "GeoIndex minerals",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/minerals_wms/MapServer/WMSServer",
        "layers": ["Mineral.Occurrences"],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/geoindex-wms-services/",
            "https://metadata.bgs.ac.uk/geonetwork/srv/api/records/b05808f5-bd34-20f1-e044-0003ba9b0d98/formatters/xml",
        ],
    },
    {
        "id": "geoidx_geophysics",
        "name": "GeoIndex geophysics",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics/MapServer/WMSServer",
        "layers": ["Magnetic.anomalies.colour.shaded"],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/geoindex-wms-services/",
        ],
    },
    {
        "id": "geoidx_geochemistry",
        "name": "GeoIndex geochemistry",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geochemistry/MapServer/WMSServer",
        "layers": ["Stream.sediment"],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/geoindex-wms-services/",
        ],
    },
    {
        "id": "geoidx_boreholes",
        "name": "GeoIndex boreholes",
        "url": "https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/boreholes/MapServer/WmsServer",
        "layers": [],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/geoindex-wms-services/",
        ],
    },
    {
        "id": "soil_atlas",
        "name": "Advanced soil geochemical atlas",
        "url": "http://map.bgs.ac.uk/arcgis/services/UKSO/UKSO_BGS_NSI/MapServer/WmsServer",
        "layers": ["Topsoil.Aluminium"],
        "product_pages": [
            "https://www.bgs.ac.uk/technologies/web-map-services-wms/advanced-soil-geochemical-atlas-wms/",
            "https://www.ukso.org/static-maps/advanced-soil-geochemical-atlas-of-england-and-wales.html",
        ],
    },
]

# Approximate survey extents for coverage; the review must confirm the exact
# footprint from the service or report before relying on a count.
WALES_BBOX = (-5.5, 51.3, -2.6, 53.5)
COVERAGE_BBOX: dict[str, tuple[float, float, float, float]] = {
    "bgs_50k": WALES_BBOX,
    "radon": WALES_BBOX,
    "soil_atlas": WALES_BBOX,
    "geoidx_minerals": WALES_BBOX,
    "geoidx_geophysics": WALES_BBOX,
    "geoidx_geochemistry": WALES_BBOX,
    "geoidx_boreholes": WALES_BBOX,
    "hires1": (-3.364403, 52.699041, -0.309824, 53.382349),
    "anglesey": (-4.75, 53.10, -4.00, 53.45),
}

PAGE_URLS = {
    "stream_sediment": [
        "https://www.bgs.ac.uk/datasets/uk-stream-sediment-geochemistry/",
    ],
    "soil_atlas": [
        "https://www.bgs.ac.uk/technologies/web-map-services-wms/advanced-soil-geochemical-atlas-wms/",
        "https://www.ukso.org/static-maps/advanced-soil-geochemical-atlas-of-england-and-wales.html",
    ],
    "bgs_50k": [
        "https://www.bgs.ac.uk/datasets/bgs-geology-50k/",
    ],
    "hires1": [
        "https://www.bgs.ac.uk/technologies/web-map-services-wms/hires1-wms/",
    ],
    "radon": [
        "https://www.bgs.ac.uk/datasets/radon-data-indicative-atlas-of-radon/",
    ],
    "geoidx": [
        "https://www.bgs.ac.uk/technologies/web-map-services-wms/geoindex-wms-services/",
    ],
}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def ensure() -> None:
    for path in (OUT, AUDITS, PACK, PAGES, GETMAP, CAPS):
        path.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def run(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command, cwd=ROOT, check=False, capture_output=True, text=True, timeout=60
        )
        return (result.stdout + result.stderr).strip()
    except (OSError, subprocess.SubprocessError) as error:
        return f"unavailable: {error}"


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def text(element: ET.Element | None) -> str:
    return " ".join((element.text or "").split()) if element is not None else ""


def first(element: ET.Element, name: str) -> ET.Element | None:
    for child in element.iter():
        if local(child.tag) == name:
            return child
    return None


def direct_first(element: ET.Element, name: str) -> ET.Element | None:
    for child in element:
        if local(child.tag) == name:
            return child
    return None


def filter_bbox(
    frame: pl.DataFrame, bbox: tuple[float, float, float, float]
) -> pl.DataFrame:
    west, south, east, north = bbox
    return frame.filter(
        (pl.col("lon") >= west)
        & (pl.col("lon") <= east)
        & (pl.col("lat") >= south)
        & (pl.col("lat") <= north)
    )


def fetch(url: str, params: dict[str, str] | None = None) -> httpx.Response:
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60
    ) as client:
        return client.get(url, params=params)


def parse_capabilities(xml_bytes: bytes) -> dict[str, Any]:
    root = ET.fromstring(xml_bytes)
    service = direct_first(root, "Service")
    capability = direct_first(root, "Capability")
    access = (
        text(direct_first(service, "AccessConstraints")) if service is not None else ""
    )
    fees = text(direct_first(service, "Fees")) if service is not None else ""
    title = text(direct_first(service, "Title")) if service is not None else ""

    formats: list[str] = []
    feature_formats: list[str] = []
    if capability is not None:
        request = direct_first(capability, "Request")
        if request is not None:
            get_map = direct_first(request, "GetMap")
            if get_map is not None:
                formats = [text(item) for item in get_map if local(item.tag) == "Format"]
            get_info = direct_first(request, "GetFeatureInfo")
            if get_info is not None:
                feature_formats = [
                    text(item) for item in get_info if local(item.tag) == "Format"
                ]

    layers: list[dict[str, Any]] = []
    for element in root.iter():
        if local(element.tag) != "Layer":
            continue
        name = text(direct_first(element, "Name"))
        if not name:
            continue
        bbox = None
        for candidate in element:
            if local(candidate.tag) != "BoundingBox":
                continue
            crs = candidate.attrib.get("CRS") or candidate.attrib.get("SRS") or ""
            if crs in {"CRS:84", "EPSG:4326"}:
                bbox = {
                    "crs": crs,
                    "west": float(candidate.attrib.get("minx", 0)),
                    "south": float(candidate.attrib.get("miny", 0)),
                    "east": float(candidate.attrib.get("maxx", 0)),
                    "north": float(candidate.attrib.get("maxy", 0)),
                }
                break
        layers.append(
            {
                "name": name,
                "title": text(direct_first(element, "Title")),
                "abstract": text(direct_first(element, "Abstract"))[:600],
                "bbox": bbox,
            }
        )

    return {
        "title": title,
        "access_constraints": access,
        "fees": fees,
        "getmap_formats": formats,
        "getfeatureinfo_formats": feature_formats,
        "layers": layers,
    }


def capabilities(_: argparse.Namespace) -> None:
    ensure()
    records: list[dict[str, Any]] = []
    for service in SERVICES:
        params = {
            "service": "WMS",
            "version": WMS_VERSION,
            "request": "GetCapabilities",
        }
        try:
            response = fetch(service["url"], params)
            body = response.content
            parsed = parse_capabilities(body) if response.status_code == 200 else {}
            path = CAPS / f"{service['id']}.xml"
            path.write_bytes(body)
            records.append(
                {
                    "id": service["id"],
                    "name": service["name"],
                    "url": service["url"],
                    "fetched_at": now(),
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", ""),
                    "sha256": sha256_bytes(body),
                    "bytes": len(body),
                    **parsed,
                }
            )
        except (httpx.HTTPError, ET.ParseError, OSError) as error:
            records.append(
                {
                    "id": service["id"],
                    "name": service["name"],
                    "url": service["url"],
                    "fetched_at": now(),
                    "error": f"{type(error).__name__}: {error}",
                }
            )
        time.sleep(0.2)
    write_json(AUDITS / "capabilities.json", {"run_id": RUN, "services": records})
    print(f"capabilities -> {AUDITS / 'capabilities.json'} ({len(records)} services)")


def bboxes_for(service_id: str) -> list[tuple[str, tuple[float, float, float, float]]]:
    wales = (-5.5, 51.3, -2.6, 53.5)
    # The detailed view must be inside the services' 1:100k-1:25k visibility
    # window; a one-degree bbox returns a blank image by design.
    detail = (-3.90, 52.70, -3.87, 52.73)
    if service_id == "hires1":
        return [("overview", wales), ("detail", (-2.60, 52.95, -2.52, 53.02))]
    if service_id == "geoidx_minerals":
        return [("overview", wales), ("detail", (-4.37, 53.40, -4.34, 53.43))]
    return [("overview", wales), ("detail", detail)]


def getmap(_: argparse.Namespace) -> None:
    ensure()
    rows: list[dict[str, Any]] = []
    parsed = load_json(AUDITS / "capabilities.json", {"services": []})
    first_layer = {
        item.get("id"): (item.get("layers") or [{}])[0].get("name", "")
        for item in parsed.get("services", [])
        if item.get("layers")
    }
    for service in SERVICES:
        layer = (service.get("layers") or [first_layer.get(service["id"], "")])[0]
        if not layer:
            continue
        for label, bbox in bboxes_for(service["id"]):
            params = {
                "service": "WMS",
                "version": WMS_VERSION,
                "request": "GetMap",
                "CRS": "CRS:84",
                "BBOX": ",".join(f"{value:.6f}" for value in bbox),
                "WIDTH": "256",
                "HEIGHT": "256",
                "FORMAT": "image/png",
                "TRANSPARENT": "TRUE",
                "LAYERS": layer,
                "STYLES": "",
            }
            try:
                response = fetch(service["url"], params)
                body = response.content
                suffix = "png" if "image" in response.headers.get("content-type", "") else "txt"
                path = GETMAP / f"{service['id']}-{label}.{suffix}"
                path.write_bytes(body)
                rows.append(
                    {
                        "id": service["id"],
                        "layer": layer,
                        "view": label,
                        "bbox": bbox,
                        "url": str(response.url),
                        "fetched_at": now(),
                        "status_code": response.status_code,
                        "content_type": response.headers.get("content-type", ""),
                        "bytes": len(body),
                        "sha256": sha256_bytes(body),
                        "ref": str(path.relative_to(ROOT)),
                    }
                )
            except (httpx.HTTPError, OSError) as error:
                rows.append(
                    {
                        "id": service["id"],
                        "layer": layer,
                        "view": label,
                        "bbox": bbox,
                        "fetched_at": now(),
                        "error": f"{type(error).__name__}: {error}",
                    }
                )
            time.sleep(0.2)
    write_json(AUDITS / "getmap.json", {"run_id": RUN, "requests": rows})
    print(f"getmap -> {AUDITS / 'getmap.json'} ({len(rows)} requests)")


def coverage(_: argparse.Namespace) -> None:
    ensure()
    sites = pl.read_parquet(ROOT / "data/normalized/sites.parquet").select(
        ["site_id", "lon", "lat"]
    )
    grid = pl.read_parquet(ROOT / "data/normalized/precious_grid.parquet").select(
        ["cell_id", "lon", "lat"]
    )
    districts = pl.read_parquet(ROOT / "data/normalized/site_districts.parquet").select(
        ["site_id", "district_id"]
    )
    sites = sites.join(districts, on="site_id", how="left")
    rows: list[dict[str, Any]] = []
    extents = [
        *SERVICES,
        {"id": "anglesey", "name": "Anglesey HiRES (approx.)", "url": ""},
        {"id": "wales", "name": "Wales bbox reference", "url": ""},
    ]
    for service in extents:
        if service["id"] == "wales":
            bbox = WALES_BBOX
            note = "Wales bounding box, not land area"
        else:
            bbox = COVERAGE_BBOX.get(service["id"])
            if bbox is None:
                caps = load_json(AUDITS / "capabilities.json", {"services": []})
                record = next(
                    (item for item in caps.get("services", []) if item.get("id") == service["id"]),
                    {},
                )
                layer_bbox = next(
                    (layer.get("bbox") for layer in record.get("layers", []) if layer.get("bbox")),
                    None,
                )
                if layer_bbox:
                    bbox = (
                        layer_bbox["west"],
                        layer_bbox["south"],
                        layer_bbox["east"],
                        layer_bbox["north"],
                    )
                else:
                    bbox = WALES_BBOX
            if service["id"] in {"hires1", "anglesey"}:
                note = "approximate survey footprint; confirm polygon"
            else:
                note = "Wales bbox reference; service extent may be wider"
        west, south, east, north = bbox
        inside_sites = filter_bbox(sites, bbox)
        inside_cells = filter_bbox(grid, bbox)
        by_district = (
            inside_sites.group_by("district_id")
            .agg(pl.len().alias("sites"))
            .sort("sites", descending=True)
            .rows()
        )
        rows.append(
            {
                "id": service["id"],
                "name": service["name"],
                "west": west,
                "south": south,
                "east": east,
                "north": north,
                "sites_inside": inside_sites.height,
                "sites_total": sites.height,
                "cells_inside": inside_cells.height,
                "cells_total": grid.height,
                "districts": json.dumps(dict(by_district), sort_keys=True),
                "note": note,
            }
        )
    pl.DataFrame(rows).write_csv(AUDITS / "coverage.csv")
    features = []
    for row in rows:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": row["id"],
                    "sites_inside": row["sites_inside"],
                    "cells_inside": row["cells_inside"],
                    "note": row["note"],
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [row["west"], row["south"]],
                            [row["east"], row["south"]],
                            [row["east"], row["north"]],
                            [row["west"], row["north"]],
                            [row["west"], row["south"]],
                        ]
                    ],
                },
            }
        )
    write_json(
        AUDITS / "coverage.geojson",
        {"type": "FeatureCollection", "features": features},
    )
    print(f"coverage -> {AUDITS / 'coverage.csv'} ({len(rows)} extents)")


def fetch_pages(urls: list[str], prefix: str) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    for index, url in enumerate(urls):
        try:
            response = fetch(url)
            body = response.content
            path = PAGES / f"{prefix}-{index}.html"
            path.write_bytes(body)
            pages.append(
                {
                    "url": url,
                    "fetched_at": now(),
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", ""),
                    "sha256": sha256_bytes(body),
                    "bytes": len(body),
                    "ref": str(path.relative_to(ROOT)),
                    "text": html.unescape(
                        re.sub(r"<[^>]+>", " ", body.decode("utf-8", errors="ignore"))
                    )[:20000],
                }
            )
        except (httpx.HTTPError, OSError) as error:
            pages.append({"url": url, "fetched_at": now(), "error": str(error)})
        time.sleep(0.2)
    return pages


def licences(_: argparse.Namespace) -> None:
    ensure()
    caps = load_json(AUDITS / "capabilities.json", {"services": []})
    rows: list[dict[str, Any]] = []
    for service in SERVICES:
        record = next(
            (item for item in caps.get("services", []) if item.get("id") == service["id"]),
            {},
        )
        rows.append(
            {
                "id": service["id"],
                "name": service["name"],
                "service_url": service["url"],
                "service_access_constraints": record.get("access_constraints", ""),
                "service_fees": record.get("fees", ""),
                "product_page_1": service.get("product_pages", [""])[0],
                "product_page_1_quote": "",
                "product_page_2": (
                    service.get("product_pages", ["", ""])[1]
                    if len(service.get("product_pages", [])) > 1
                    else ""
                ),
                "product_page_2_quote": "",
                "determination": "",
                "display": "",
                "sample": "",
                "bulk_ingest": "",
                "derive": "",
                "cache": "",
                "notes": (
                    "Reviewer fills product-page and catalogue quotes; default is "
                    "the most restrictive lane."
                ),
            }
        )
    pl.DataFrame(rows).write_csv(AUDITS / "licence-matrix.csv")
    for service in SERVICES:
        pages = fetch_pages(service.get("product_pages", []), service["id"])
        write_json(AUDITS / f"pages-{service['id']}.json", {"pages": pages})
    print(f"licences -> {AUDITS / 'licence-matrix.csv'}")


def fields(_: argparse.Namespace) -> None:
    ensure()
    rows = [
        {
            "id": "BGS-G50K",
            "current_code_path": (
                "src/geocymru/infer/geology.py; src/geocymru/infer/rules.py; "
                "src/geocymru/precious/screening.py"
            ),
            "candidate_use": (
                "host unit/lithology/fault refinement; review required"
            ),
        },
        {
            "id": "BGS-HIRES1",
            "current_code_path": (
                "src/geocymru/precious/screening.py; "
                "src/geocymru/infer/structure.py"
            ),
            "candidate_use": (
                "magnetic lineament/fault density; radiometric alteration; "
                "review required"
            ),
        },
        {
            "id": "BGS-ANGLESEY",
            "current_code_path": (
                "src/geocymru/precious/screening.py; "
                "src/geocymru/infer/structure.py"
            ),
            "candidate_use": (
                "magnetic/radiometric context for Parys Mountain; review required"
            ),
        },
        {
            "id": "BGS-RADON",
            "current_code_path": (
                "src/geocymru/infer/structure.py; "
                "src/geocymru/precious/screening.py"
            ),
            "candidate_use": "context/QA only unless validated; circularity risk",
        },
        {
            "id": "BGS-GEOINDEX-MIN",
            "current_code_path": "src/geocymru/infer/build.py; src/geocymru/precious/screening.py",
            "candidate_use": "register reconciliation; no bulk copy",
        },
        {
            "id": "BGS-GEOINDEX-GEO",
            "current_code_path": "none",
            "candidate_use": "survey footprint and regional context; review required",
        },
        {
            "id": "BGS-GEOINDEX-GEOCHEM",
            "current_code_path": "none",
            "candidate_use": "display/QA only; use gridded downloads for inference",
        },
        {
            "id": "BGS-STREAMSED",
            "current_code_path": (
                "src/geocymru/precious/screening.py; "
                "src/geocymru/precious/watercourses.py"
            ),
            "candidate_use": "pathfinder evidence criterion; review required",
        },
        {
            "id": "BGS-SOILATLAS",
            "current_code_path": "src/geocymru/precious/screening.py",
            "candidate_use": "pathfinder/comparison; review required",
        },
        {
            "id": "BGS-BOREHOLES",
            "current_code_path": "src/geocymru/infer/geology.py",
            "candidate_use": (
                "depth/stratigraphy context; depth is a class, never a point "
                "measurement"
            ),
        },
        {
            "id": "BGS-NATMAG",
            "current_code_path": "none",
            "candidate_use": "regional structure context; not site-scale",
        },
    ]
    pl.DataFrame(rows).write_csv(AUDITS / "inference-map.csv")
    print(f"fields -> {AUDITS / 'inference-map.csv'}")


def geochem(_: argparse.Namespace) -> None:
    ensure()
    pages = []
    for key, urls in PAGE_URLS.items():
        pages.extend(fetch_pages(urls, key))
    elements = []
    for page in pages:
        text_value = page.get("text", "")
        for element in re.findall(
            r"\b(arsenic|barium|calcium|chromium|cobalt|copper|iron|lanthanum|lead|magnesium|manganese|nickel|potassium|rubidium|uranium|vanadium|zinc|zirconium)\b",
            text_value,
            flags=re.IGNORECASE,
        ):
            elements.append(element.lower())
    write_json(
        AUDITS / "geochem.json",
        {
            "run_id": RUN,
            "pages": pages,
            "elements_seen": sorted(set(elements)),
            "note": (
                "Element list and licence must be quoted from the download page; "
                "this is a text scan, not a determination."
            ),
        },
    )
    print(f"geochem -> {AUDITS / 'geochem.json'}")


def geoidx(_: argparse.Namespace) -> None:
    ensure()
    caps = load_json(AUDITS / "capabilities.json", {"services": []})
    rows = []
    for record in caps.get("services", []):
        if not record.get("id", "").startswith("geoidx"):
            continue
        rows.append(
            {
                "id": record["id"],
                "layers": len(record.get("layers", [])),
                "names": [layer["name"] for layer in record.get("layers", [])],
                "access_constraints": record.get("access_constraints", ""),
                "fees": record.get("fees", ""),
            }
        )
    write_json(AUDITS / "geoidx_layers.json", {"run_id": RUN, "themes": rows})
    print(f"geoidx -> {AUDITS / 'geoidx_layers.json'}")


def host_50k(args: argparse.Namespace) -> None:
    ensure()
    sites = (
        pl.read_parquet(ROOT / "data/normalized/sites.parquet")
        .filter(pl.col("lat").is_not_null() & pl.col("lon").is_not_null())
        .head(args.limit)
    )
    rows = []
    for row in sites.iter_rows(named=True):
        lon, lat = float(row["lon"]), float(row["lat"])
        delta = 0.006
        params = {
            "service": "WMS",
            "version": WMS_VERSION,
            "request": "GetFeatureInfo",
            "CRS": "CRS:84",
            "BBOX": f"{lon - delta:.6f},{lat - delta:.6f},{lon + delta:.6f},{lat + delta:.6f}",
            "WIDTH": "101",
            "HEIGHT": "101",
            "I": "50",
            "J": "50",
            "INFO_FORMAT": "text/plain",
            "QUERY_LAYERS": "BGS.50k.Bedrock",
            "LAYERS": "BGS.50k.Bedrock",
            "STYLES": "",
        }
        try:
            response = fetch(SERVICES[0]["url"], params)
            rows.append(
                {
                    "site_id": row["site_id"],
                    "lon": lon,
                    "lat": lat,
                    "status_code": response.status_code,
                    "content_type": response.headers.get("content-type", ""),
                    "body": response.text[:1000],
                    "sha256": sha256_bytes(response.content),
                }
            )
        except (httpx.HTTPError, OSError) as error:
            rows.append({"site_id": row["site_id"], "error": str(error)})
        time.sleep(0.2)
    write_json(AUDITS / "host_50k_sample.json", {"run_id": RUN, "rows": rows})
    print(f"host-50k -> {AUDITS / 'host_50k_sample.json'} ({len(rows)} rows)")


def wms_smoke(_: argparse.Namespace) -> None:
    ensure()
    prototype = OUT / "prototypes" / "wms-test.html"
    prototype.parent.mkdir(parents=True, exist_ok=True)
    html_text = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>BGS WMS smoke test</title>
<link href="https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.css" rel="stylesheet" />
<style>html,body,#map{height:100%;margin:0}</style>
</head>
<body>
<div id="map"></div>
<script src="https://unpkg.com/maplibre-gl@5/dist/maplibre-gl.js"></script>
<script>
const map = new maplibregl.Map({
  container: 'map',
  style: 'https://tiles.openfreemap.org/styles/positron',
  center: [-3.88, 52.71],
  zoom: 13
});
const wms = (layer) => 'https://map.bgs.ac.uk/arcgis/services/BGS_Detailed_Geology/MapServer/WMSServer'
  + '?service=WMS&version=1.3.0&request=GetMap&CRS=EPSG:3857'
  + '&BBOX={bbox-epsg-3857}&WIDTH=256&HEIGHT=256&FORMAT=image/png&TRANSPARENT=TRUE'
  + '&LAYERS=' + layer + '&STYLES=';
map.on('load', () => {
  map.addSource('bgs-50k', {type: 'raster', tiles: [wms('BGS.50k.Bedrock')], tileSize: 256});
  map.addLayer({id: 'bgs-50k', type: 'raster', source: 'bgs-50k', paint: {'raster-opacity': 0.65}});
});
map.addControl(new maplibregl.NavigationControl());
</script>
</body>
</html>
"""
    prototype.write_text(html_text, encoding="utf-8")
    print(f"wms-smoke -> {prototype}")


def manifest(args: argparse.Namespace) -> None:
    ensure()
    head = run(["git", "rev-parse", "HEAD"])
    status = run(["git", "status", "--porcelain"])
    data = {
        "run_id": RUN,
        "generated_at": now(),
        "git_head": head,
        "git_status": status.splitlines(),
        "dirty_is_harness_only": all(
            line.split(maxsplit=1)[-1].startswith(
                (
                    "scripts/review/",
                    "tests/test_review_bgs.py",
                    "docs-internal/reviews/2026-11-29-bgs-review/",
                )
            )
            for line in status.splitlines()
            if line.strip()
        ),
        "requested_sha": args.sha,
        "sha_matches": head.startswith(args.sha) if args.sha else None,
        "versions": {
            "python": run([sys.executable, "--version"]),
            "uv": run(["uv", "--version"]),
            "node": run(["node", "--version"]),
            "git": run(["git", "--version"]),
        },
        "commands": [
            "make check",
            "make web-check",
            "make ci",
            "make docs",
            "uv run geocymru validate",
        ],
    }
    write_json(AUDITS / "manifest.json", data)
    print(f"manifest -> {AUDITS / 'manifest.json'}")


def pack(_: argparse.Namespace) -> None:
    ensure()
    files = [
        "config/sources.yaml",
        "config/publication.yaml",
        "config/layers.yaml",
        "config/precious/deposit_models.yaml",
        "config/precious/screening.yaml",
        "config/precious/assumptions.yaml",
        "docs/methodology.md",
        "docs/sources.md",
        "docs/precious-metals.md",
        "docs/rendering-standard.md",
        "DATA_LICENSE.md",
        "NOTICE",
        "src/geocymru/ingest/bgs.py",
        "src/geocymru/infer/geology.py",
        "src/geocymru/infer/structure.py",
        "src/geocymru/infer/surface.py",
        "src/geocymru/precious/screening.py",
        "src/geocymru/precious/synthesis.py",
        "src/geocymru/precious/watercourses.py",
        "src/geocymru/publish/publish.py",
        "src/geocymru/validate/checks.py",
        "web/src/map/map.ts",
        "web/src/map/layerPlan.ts",
        "web/src/map/scene.ts",
        "web/src/interaction/registry.ts",
        "web/src/lib/legal.ts",
        "web/src/components/Sidebar.tsx",
    ]
    data_files = [
        "data/normalized/sites.parquet",
        "data/normalized/precious_grid.parquet",
        "data/normalized/precious_watercourses.parquet",
        "data/normalized/site_geology.parquet",
        "data/normalized/site_structure.parquet",
        "web/public/data/layers.json",
        "web/public/data/licences.json",
        "web/public/data/llms.txt",
    ]
    entries = []
    for relative in files:
        source = ROOT / relative
        if not source.exists():
            entries.append({"path": relative, "status": "missing"})
            continue
        destination = PACK / "reference" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        entries.append(
            {
                "path": relative,
                "kind": "reference",
                "bytes": source.stat().st_size,
                "sha256": sha256_file(source),
            }
        )
    for relative in data_files:
        source = ROOT / relative
        if not source.exists():
            entries.append({"path": relative, "status": "missing"})
            continue
        entries.append(
            {
                "path": relative,
                "kind": "data",
                "bytes": source.stat().st_size,
                "sha256": sha256_file(source),
            }
        )
    write_json(
        OUT / "evidence-index.json",
        {"run_id": RUN, "generated_at": now(), "entries": entries},
    )
    print(f"pack -> {OUT / 'evidence-index.json'} ({len(entries)} entries)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, function in [
        ("manifest", manifest),
        ("capabilities", capabilities),
        ("getmap", getmap),
        ("coverage", coverage),
        ("licences", licences),
        ("fields", fields),
        ("geochem", geochem),
        ("geoidx", geoidx),
        ("host-50k", host_50k),
        ("wms-smoke", wms_smoke),
        ("pack", pack),
    ]:
        command = sub.add_parser(name)
        command.set_defaults(function=function)
        if name == "manifest":
            command.add_argument("--sha", default="")
        if name == "host-50k":
            command.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    args.function(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
