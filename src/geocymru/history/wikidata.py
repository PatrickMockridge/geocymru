# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Wikidata and Wikimedia Commons enrichment for curated history nodes.

Only labels, aliases, descriptions, selected dates, coordinates, sitelinks and
P18 image names are used. No article text is fetched or stored. Commons images
are hotlinked with per-file licence metadata; incompatible licences are dropped.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from geocymru.history.models import HistoryEntity
from geocymru.ingest.cache import fetch
from geocymru.settings import RAW_DIR

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
ALLOWED_LICENCES = (
    "public domain",
    "cc0",
    "cc by",
    "cc-by",
    "cc by-sa",
    "cc-by-sa",
    "pd",
)
_TAG_RE = re.compile(r"<[^>]+>")
_NC_ND_RE = re.compile(r"\b(nc|nd|non[- ]?commercial|no[- ]?deriv|fair use)\b", re.I)


def _cache_path(prefix: str, payload: str) -> Path:
    digest = hashlib.sha256(payload.encode()).hexdigest()[:12]
    # Keep the parent directory named ``wikidata`` so source_snapshots records
    # the registered source id, not a phantom ``history`` source.
    return RAW_DIR / "wikidata" / f"history_{prefix}_{digest}.json"


def _batches(values: list[str], size: int = 50) -> list[list[str]]:
    return [values[i : i + size] for i in range(0, len(values), size)]


def fetch_entities(qids: list[str], *, force: bool = False) -> dict[str, dict]:
    qids = sorted({qid for qid in qids if qid})
    result: dict[str, dict] = {}
    for batch in _batches(qids):
        ids = "|".join(batch)
        url = (
            f"{WIKIDATA_API}?action=wbgetentities&ids={quote(ids)}"
            "&props=labels|aliases|descriptions|claims|sitelinks"
            "&languages=en&format=json"
        )
        path = fetch(
            url,
            _cache_path("entities", ids),
            ttl_hours=720,
            force=force,
            expected_marker='"entities"',
            min_interval=1.0,
        )
        payload = json.loads(path.read_text(encoding="utf-8"))
        for qid, entity in (payload.get("entities") or {}).items():
            if "missing" not in entity:
                result[qid] = entity
    return result


def _time_value(claim: dict) -> tuple[int | None, str]:
    try:
        value = claim["mainsnak"]["datavalue"]["value"]
        time = value["time"]
        precision = int(value.get("precision", 9))
    except (KeyError, TypeError, ValueError):
        return None, "unknown"
    match = re.match(r"^([+-])(\d{4,})-", time)
    if not match:
        return None, "unknown"
    year = int(match.group(2))
    if match.group(1) == "-":
        year = -year
    if precision >= 11:
        return year, "day"
    if precision == 10:
        return year, "year"
    if precision == 9:
        return year, "year"
    if precision == 8:
        return year, "decade"
    if precision == 7:
        return year, "century"
    return year, "unknown"


def _first_year(entity: dict, properties: tuple[str, ...]) -> tuple[int | None, str]:
    for prop in properties:
        claims = entity.get("claims", {}).get(prop, [])
        for claim in claims:
            year, precision = _time_value(claim)
            if year is not None:
                return year, precision
    return None, "unknown"


def _coordinate(entity: dict) -> tuple[float | None, float | None]:
    claims = entity.get("claims", {}).get("P625", [])
    for claim in claims:
        try:
            value = claim["mainsnak"]["datavalue"]["value"]
            return float(value["latitude"]), float(value["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
    return None, None


def _p18(entity: dict) -> str | None:
    claims = entity.get("claims", {}).get("P18", [])
    for claim in claims:
        try:
            value = claim["mainsnak"]["datavalue"]["value"]
            if isinstance(value, str) and value:
                return value
        except (KeyError, TypeError):
            continue
    return None


def enrich_entities(
    entities: list[HistoryEntity], *, force: bool = False
) -> dict[str, dict]:
    qids = [entity.wikidata_qid for entity in entities if entity.wikidata_qid]
    raw = fetch_entities(qids, force=force)
    result: dict[str, dict] = {}
    for entity in entities:
        data = raw.get(entity.wikidata_qid or "")
        if not data:
            continue
        labels = data.get("labels", {})
        descriptions = data.get("descriptions", {})
        aliases = data.get("aliases", {})
        sitelinks = data.get("sitelinks", {})
        birth, birth_precision = _first_year(data, ("P569",))
        death, _death_precision = _first_year(data, ("P570",))
        inception, inception_precision = _first_year(data, ("P571",))
        abolition, _abolition_precision = _first_year(data, ("P576",))
        lat, lon = _coordinate(data)
        enwiki = sitelinks.get("enwiki", {})
        wikipedia_url = None
        if enwiki.get("title"):
            wikipedia_url = "https://en.wikipedia.org/wiki/" + quote(
                str(enwiki["title"]).replace(" ", "_")
            )
        result[entity.id] = {
            "label": labels.get("en", {}).get("value"),
            "description": descriptions.get("en", {}).get("value"),
            "aliases": [item.get("value") for item in aliases.get("en", []) if item.get("value")],
            "lat": lat,
            "lon": lon,
            "wikipedia_url": wikipedia_url,
            "image_file": _p18(data),
            "start_year": inception if inception is not None else birth,
            "end_year": abolition if abolition is not None else death,
            "date_precision": inception_precision if inception is not None else birth_precision,
        }
    return result


def _plain(value: str | None) -> str:
    if not value:
        return ""
    text = html.unescape(_TAG_RE.sub("", value))
    return re.sub(r"\s+", " ", text).strip()


def _clean_url(value: str) -> str:
    if not value:
        return ""
    parts = urlsplit(value)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def licence_allowed(name: str) -> bool:
    text = name.casefold().strip()
    if not text:
        return False
    if _NC_ND_RE.search(text):
        return False
    return any(token in text for token in ALLOWED_LICENCES)


def fetch_commons(files: list[str], *, force: bool = False) -> dict[str, dict]:
    files = sorted({filename for filename in files if filename})
    result: dict[str, dict] = {}
    for batch in _batches(files):
        titles = "|".join(f"File:{name}" for name in batch)
        url = (
            f"{COMMONS_API}?action=query&titles={quote(titles)}"
            "&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=800&format=json"
        )
        path = fetch(
            url,
            _cache_path("commons", titles),
            ttl_hours=720,
            force=force,
            expected_marker='"query"',
            min_interval=1.0,
        )
        payload = json.loads(path.read_text(encoding="utf-8"))
        for page in (payload.get("query", {}).get("pages") or {}).values():
            title = str(page.get("title", "")).removeprefix("File:")
            if not title:
                continue
            info = (page.get("imageinfo") or [{}])[0]
            metadata = info.get("extmetadata") or {}
            short = _plain(metadata.get("LicenseShortName", {}).get("value"))
            if not licence_allowed(short):
                continue
            licence_url = _plain(metadata.get("LicenseUrl", {}).get("value"))
            result[title] = {
                "image_title": title,
                "image_url": _clean_url(info.get("thumburl") or info.get("url") or ""),
                "image_page_url": info.get("descriptionurl")
                or f"https://commons.wikimedia.org/wiki/File:{quote(title)}",
                "image_licence": short,
                "image_licence_url": licence_url,
                "image_attribution": _plain(metadata.get("Artist", {}).get("value"))
                or "Wikimedia Commons contributor",
            }
    return result
