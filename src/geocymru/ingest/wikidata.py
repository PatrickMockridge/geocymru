# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Wikidata SPARQL adapter for notable Welsh mines and quarries (CC0)."""

from __future__ import annotations

import re
from urllib.parse import urlencode

import orjson

from geocymru.geo import parse_wkt_point, point_wkt, to_bng
from geocymru.ingest.cache import fetch, read_meta
from geocymru.models import SourceRecord
from geocymru.normalize import vocabulary
from geocymru.settings import RAW_DIR

SPARQL_URL = "https://query.wikidata.org/sparql"
API_URL = "https://www.wikidata.org/w/api.php"
PRODUCT_PROPERTIES = ("P1056", "P186")

QUERY = """SELECT ?item ?itemLabel ?typeLabel ?coord ?article ?inception ?abolition WHERE {
  ?item wdt:P131* wd:Q25 .
  ?item wdt:P31 ?type .
  VALUES ?type { wd:Q820477 wd:Q188040 wd:Q959309 wd:Q16764598 }
  ?item wdt:P625 ?coord .
  OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
  OPTIONAL { ?item wdt:P571 ?inception . }
  OPTIONAL { ?item wdt:P576 ?abolition . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}"""

_QID_RE = re.compile(r"(Q\d+)$")
_YEAR_RE = re.compile(r"^(-?\d{3,4})-")


def fetch_wikidata(*, force: bool = False):
    dest = RAW_DIR / "wikidata" / "welsh_mines_quarries.json"
    return fetch(
        SPARQL_URL,
        dest,
        ttl_hours=168,
        force=force,
        method="POST",
        data={"query": QUERY, "format": "json"},
        headers={"Accept": "application/sparql-results+json"},
        expected_marker="results",
        min_interval=1.0,
    )


def parse_wikidata(path) -> list[SourceRecord]:
    payload = orjson.loads(path.read_bytes())
    meta = read_meta(path)
    sha = str(meta.get("sha256", ""))
    by_qid: dict[str, SourceRecord] = {}

    for binding in payload.get("results", {}).get("bindings", []):
        item_uri = binding.get("item", {}).get("value", "")
        match = _QID_RE.search(item_uri)
        if not match:
            continue
        qid = match.group(1)
        name = binding.get("itemLabel", {}).get("value", "").strip()
        if not name or name == qid:
            continue
        coord = parse_wkt_point(binding.get("coord", {}).get("value", ""))
        if coord is None:
            continue
        lon, lat = coord
        easting, northing = to_bng(lon, lat)
        type_label = binding.get("typeLabel", {}).get("value", "")
        site_type = vocabulary.parse_wikidata_type(type_label)
        first_year = _year(binding.get("inception", {}).get("value", ""))
        last_year = _year(binding.get("abolition", {}).get("value", ""))
        article = binding.get("article", {}).get("value", "")
        commodities = ["COAL"] if "coal" in type_label.casefold() else []
        if "slate" in type_label.casefold() and "SLATE" not in commodities:
            commodities.append("SLATE")

        if qid in by_qid:
            existing = by_qid[qid]
            if first_year is not None:
                existing.first_year = min(existing.first_year or first_year, first_year)
            if last_year is not None:
                existing.last_year = max(existing.last_year or last_year, last_year)
            continue

        by_qid[qid] = SourceRecord(
                source_id="wikidata",
                source_record_id=f"wikidata:{qid}",
                name=name,
                aliases=[],
                site_type=site_type,
                status="unknown",
                commodities_raw=type_label,
                commodities=commodities,
                period_raw=" ".join(
                    part for part in (binding.get("inception", {}).get("value", ""),
                                      binding.get("abolition", {}).get("value", "")) if part
                ),
                first_year=first_year,
                last_year=last_year,
                lat=lat,
                lon=lon,
                easting=easting,
                northing=northing,
                geom_wkt=point_wkt(lon, lat),
                region="",
                geology_raw="",
                source_url=article or f"https://www.wikidata.org/wiki/{qid}",
                licence_lane="open",
                payload_sha256=sha,
                raw={"qid": qid, "type": type_label, "article": article},
            )
    return list(by_qid.values())


def _batches(items: list[str], size: int = 50):
    for index in range(0, len(items), size):
        yield index // size, items[index : index + size]


def _entity_products(payload: dict, qid: str) -> list[str]:
    entity = payload.get("entities", {}).get(qid, {})
    found: list[str] = []
    for prop in PRODUCT_PROPERTIES:
        for claim in entity.get("claims", {}).get(prop, []):
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            if isinstance(value, dict) and value.get("id") and value["id"] not in found:
                found.append(value["id"])
    return found


def _product_labels(ids: list[str], *, force: bool) -> dict[str, str]:
    labels: dict[str, str] = {}
    for index, batch in _batches(ids):
        url = API_URL + "?" + urlencode(
            {
                "action": "wbgetentities",
                "ids": "|".join(batch),
                "props": "labels",
                "languages": "en",
                "format": "json",
            }
        )
        dest = RAW_DIR / "wikidata" / "entities" / f"labels_{index:03d}.json"
        fetch(url, dest, ttl_hours=720, force=force, expected_marker='"entities"', min_interval=1.0)
        payload = orjson.loads(dest.read_bytes())
        for qid, entity in payload.get("entities", {}).items():
            label = entity.get("labels", {}).get("en", {}).get("value")
            if label:
                labels[qid] = label
    return labels


def fetch_products(qids: list[str], *, force: bool = False) -> dict[str, list[str]]:
    """Return product/material labels for each Wikidata item (P1056/P186)."""
    cache = RAW_DIR / "wikidata" / "products.json"
    if cache.exists() and not force:
        return orjson.loads(cache.read_bytes())

    item_products: dict[str, list[str]] = {}
    for index, batch in _batches(sorted(set(qids))):
        url = API_URL + "?" + urlencode(
            {
                "action": "wbgetentities",
                "ids": "|".join(batch),
                "props": "claims",
                "format": "json",
            }
        )
        dest = RAW_DIR / "wikidata" / "entities" / f"claims_{index:03d}.json"
        fetch(url, dest, ttl_hours=720, force=force, expected_marker='"entities"', min_interval=1.0)
        payload = orjson.loads(dest.read_bytes())
        for qid in batch:
            item_products[qid] = _entity_products(payload, qid)

    product_ids = sorted({pid for ids in item_products.values() for pid in ids})
    labels = _product_labels(product_ids, force=force)
    mapping = {
        qid: [labels[pid] for pid in ids if pid in labels]
        for qid, ids in item_products.items()
    }
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(orjson.dumps(mapping, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS))
    return mapping


def attach_products(records: list[SourceRecord], *, force: bool = False) -> list[SourceRecord]:
    qids = [record.source_record_id.split(":")[-1] for record in records]
    mapping = fetch_products(qids, force=force)
    for record in records:
        qid = record.source_record_id.split(":")[-1]
        labels = mapping.get(qid, [])
        record.products = labels
        record.products_raw = ", ".join(labels)
    return records


def _year(value: str) -> int | None:
    match = _YEAR_RE.match(value)
    if not match:
        return None
    year = int(match.group(1))
    return year if 1000 <= year <= 2100 else None
