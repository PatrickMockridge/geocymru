"""Build the curated history graph from config and the site warehouse."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import orjson
import polars as pl

from geocymru.history.config import load_history_config, require_valid
from geocymru.history.dates import date_fields
from geocymru.history.link import SiteIndex, build_index, resolve_link, rule_matches
from geocymru.history.models import HistoryEntity, ThemeSpec
from geocymru.history.quality import (
    audit_rows,
    citation_sort_key,
    citation_summary,
    sort_citation_ids,
)
from geocymru.history.wikidata import enrich_entities, fetch_commons
from geocymru.settings import NORMALIZED_DIR, REPORTS_DIR, ensure_dirs

SOURCE_CITATIONS = {
    "minescan": "cite-source-minescan",
    "metal_mines": "cite-source-metal-mines",
    "wikidata": "cite-source-wikidata",
    "nmrw": "cite-source-nmrw",
    "bgs_625k": "cite-source-bgs625k",
    "wikipedia": "cite-source-wikipedia",
    "wikimedia_commons": "cite-source-commons",
    "geocymru_curated": "cite-geocymru-districts",
}

NODE_SCHEMA = {
    "node_id": pl.String,
    "kind": pl.String,
    "label": pl.String,
    "subtitle": pl.String,
    "description": pl.String,
    "aliases": pl.List(pl.String),
    "wikidata_qid": pl.String,
    "wikipedia_url": pl.String,
    "lat": pl.Float64,
    "lon": pl.Float64,
    "date_start": pl.Int64,
    "date_end": pl.Int64,
    "date_precision": pl.String,
    "date_display": pl.String,
    "district_id": pl.String,
    "site_type": pl.String,
    "commodities": pl.List(pl.String),
    "n_sources": pl.Int64,
    "first_year": pl.Int64,
    "last_year": pl.Int64,
    "theme_subject": pl.String,
    "theme_lenses": pl.List(pl.String),
    "parent_theme_id": pl.String,
    "region": pl.String,
    "image_url": pl.String,
    "image_page_url": pl.String,
    "image_title": pl.String,
    "image_licence": pl.String,
    "image_licence_url": pl.String,
    "image_attribution": pl.String,
    "evidence_class": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "citation_ids": pl.List(pl.String),
    "source_id": pl.String,
    "licence_lane": pl.String,
    "review_status": pl.String,
}

EDGE_SCHEMA = {
    "edge_id": pl.String,
    "subject_id": pl.String,
    "predicate": pl.String,
    "object_id": pl.String,
    "label": pl.String,
    "evidence_class": pl.String,
    "link_basis": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "commodity": pl.String,
    "date_start": pl.Int64,
    "date_end": pl.Int64,
    "date_precision": pl.String,
    "date_display": pl.String,
    "citation_ids": pl.List(pl.String),
    "source_id": pl.String,
    "licence_lane": pl.String,
    "review_status": pl.String,
}

CITATION_SCHEMA = {
    "citation_id": pl.String,
    "tier": pl.Int64,
    "scope": pl.String,
    "title": pl.String,
    "authors": pl.String,
    "year": pl.Int64,
    "publisher": pl.String,
    "url": pl.String,
    "doi": pl.String,
    "isbn": pl.String,
    "licence": pl.String,
    "licence_url": pl.String,
    "source_id": pl.String,
    "accessed": pl.String,
    "quote": pl.String,
    "note": pl.String,
}

STOP_SCHEMA = {
    "theme_id": pl.String,
    "stop_index": pl.Int64,
    "node_id": pl.String,
    "title": pl.String,
    "text": pl.String,
    "lat": pl.Float64,
    "lon": pl.Float64,
    "zoom": pl.Float64,
    "site_ids": pl.List(pl.String),
    "entity_ids": pl.List(pl.String),
    "citation_ids": pl.List(pl.String),
}

SITE_HISTORY_SCHEMA = {
    "site_id": pl.String,
    "theme_id": pl.String,
    "entity_id": pl.String,
    "relation": pl.String,
    "evidence_class": pl.String,
    "link_basis": pl.String,
    "confidence": pl.Float64,
    "basis": pl.String,
    "citation_ids": pl.List(pl.String),
    "source_id": pl.String,
    "note": pl.String,
}


class HistoryBuildError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _slug(value: str) -> str:
    return value.split(":", 2)[-1]


def _text(value: str | None) -> str:
    return (value or "").strip()


def _edge_id(subject: str, predicate: str, obj: str, source_id: str) -> str:
    digest = hashlib.sha256(f"{subject}|{predicate}|{obj}|{source_id}".encode()).hexdigest()[:12]
    return f"edge:{digest}"


def _citation_for(source_id: str, fallback: str = "cite-geocymru-districts") -> str:
    return SOURCE_CITATIONS.get(source_id, fallback)


def _source_of(row: dict) -> str:
    source_id = str(row.get("source_id") or "")
    return source_id if source_id in SOURCE_CITATIONS else "metal_mines"


def _primary_sources(site_sources: pl.DataFrame) -> dict[str, dict]:
    primary: dict[str, dict] = {}
    for row in site_sources.to_dicts():
        current = primary.get(row["site_id"])
        if current is None or row.get("is_primary"):
            primary[row["site_id"]] = row
    return primary


def _wikidata_by_site(site_sources: pl.DataFrame) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in site_sources.to_dicts():
        if row["source_id"] != "wikidata":
            continue
        record = str(row["source_record_id"])
        qid = record.split(":", 1)[1] if ":" in record else record
        if qid.startswith("Q"):
            result.setdefault(row["site_id"], qid)
    return result


def _date_value(start: int | None, end: int | None, precision: str = "year") -> str:
    if start is None and end is None:
        return ""
    if start is not None and end is not None and start != end:
        return "\N{EN DASH}".join((str(start), str(end)))
    return str(start if start is not None else end)


def _image_fields(data: dict | None) -> dict[str, str]:
    if not data:
        return {
            "image_url": "",
            "image_page_url": "",
            "image_title": "",
            "image_licence": "",
            "image_licence_url": "",
            "image_attribution": "",
        }
    return {
        "image_url": data.get("image_url", ""),
        "image_page_url": data.get("image_page_url", ""),
        "image_title": data.get("image_title", ""),
        "image_licence": data.get("image_licence", ""),
        "image_licence_url": data.get("image_licence_url", ""),
        "image_attribution": data.get("image_attribution", ""),
    }


def _clean_file(value: str | None) -> str:
    if not value:
        return ""
    return value.removeprefix("File:").strip()


def _entity_dates(entity: HistoryEntity, enriched: dict) -> dict[str, object]:
    if entity.dates is not None:
        return date_fields(entity.dates)
    start = enriched.get("start_year")
    end = enriched.get("end_year")
    precision = enriched.get("date_precision") or "unknown"
    if start is None and end is None:
        return date_fields(None)
    return {
        "date_start": start,
        "date_end": end if end is not None else start,
        "date_precision": precision,
        "date_display": _date_value(start, end if end is not None else start, precision),
    }


def _theme_node(theme: ThemeSpec, images: dict[str, dict]) -> dict:
    image = images.get(_clean_file(theme.image.file if theme.image else ""), {})
    fields = _image_fields(image)
    date = date_fields(theme.period)
    return {
        "node_id": theme.id,
        "kind": "theme",
        "label": theme.title,
        "subtitle": theme.subtitle,
        "description": _text(theme.summary),
        "aliases": [],
        "wikidata_qid": "",
        "wikipedia_url": "",
        "lat": None,
        "lon": None,
        **date,
        "district_id": "",
        "site_type": "",
        "commodities": theme.focus_commodities,
        "n_sources": 0,
        "first_year": date["date_start"],
        "last_year": date["date_end"],
        "theme_subject": theme.subject,
        "theme_lenses": theme.lenses,
        "parent_theme_id": theme.parent_theme_id or "",
        "region": theme.region,
        **fields,
        "evidence_class": "curated",
        "confidence": 0.9,
        "basis": f"curated:theme:{_slug(theme.id)}",
        "citation_ids": theme.citation_ids,
        "source_id": "geocymru_curated",
        "licence_lane": "open",
        "review_status": theme.review_status,
    }


def _entity_node(entity: HistoryEntity, enriched: dict, images: dict[str, dict]) -> dict:
    image_file = _clean_file(
        (entity.image.file if entity.image else "") or enriched.get("image_file")
    )
    fields = _image_fields(images.get(image_file))
    dates = _entity_dates(entity, enriched)
    return {
        "node_id": entity.id,
        "kind": entity.kind,
        "label": entity.label or enriched.get("label") or entity.id,
        "subtitle": "",
        "description": _text(entity.description or enriched.get("description")),
        "aliases": entity.aliases or enriched.get("aliases") or [],
        "wikidata_qid": entity.wikidata_qid or "",
        "wikipedia_url": entity.wikipedia_url or enriched.get("wikipedia_url") or "",
        "lat": entity.lat if entity.lat is not None else enriched.get("lat"),
        "lon": entity.lon if entity.lon is not None else enriched.get("lon"),
        **dates,
        "district_id": "",
        "site_type": "",
        "commodities": [],
        "n_sources": 0,
        "first_year": dates["date_start"],
        "last_year": dates["date_end"],
        "theme_subject": "",
        "theme_lenses": [],
        "parent_theme_id": "",
        "region": "",
        **fields,
        "evidence_class": "curated",
        "confidence": 0.9,
        "basis": f"curated:entity:{_slug(entity.id)}",
        "citation_ids": entity.citation_ids,
        "source_id": "geocymru_curated",
        "licence_lane": "open",
        "review_status": entity.review_status,
    }


def _site_node(
    site: dict,
    index: SiteIndex,
    primary: dict | None,
    qid: str,
) -> dict:
    source_id = ""
    if primary:
        source_id = str(primary.get("source_id") or "")
    if source_id not in SOURCE_CITATIONS:
        source_id = "geocymru_curated"
    citation = _citation_for(source_id)
    first_year = site.get("first_year")
    last_year = site.get("last_year")
    return {
        "node_id": site["site_id"],
        "kind": "site",
        "label": site["canonical_name"],
        "subtitle": "",
        "description": "",
        "aliases": site.get("aliases") or [],
        "wikidata_qid": qid,
        "wikipedia_url": "",
        "lat": site.get("lat"),
        "lon": site.get("lon"),
        "date_start": first_year,
        "date_end": last_year,
        "date_precision": "year" if first_year is not None else "unknown",
        "date_display": _date_value(first_year, last_year),
        "district_id": index.district(site["site_id"]),
        "site_type": site.get("site_type", ""),
        "commodities": site.get("commodities") or [],
        "n_sources": site.get("n_sources") or 1,
        "first_year": first_year,
        "last_year": last_year,
        "theme_subject": "",
        "theme_lenses": [],
        "parent_theme_id": "",
        "region": site.get("region") or "",
        **_image_fields(None),
        "evidence_class": "stated",
        "confidence": float(site.get("confidence") or 0.0),
        "basis": f"source:{source_id}:site",
        "citation_ids": [citation],
        "source_id": source_id,
        "licence_lane": site.get("licence_lane") or "open",
        "review_status": "reviewed",
    }


def _district_nodes(districts: pl.DataFrame) -> list[dict]:
    rows: list[dict] = []
    for row in districts.to_dicts():
        rows.append(
            {
                "node_id": f"district:{row['district_id']}",
                "kind": "district",
                "label": row["name"],
                "subtitle": "",
                "description": f"{row.get('kind', 'district')} — approximate mining district",
                "aliases": [],
                "wikidata_qid": "",
                "wikipedia_url": "",
                "lat": None,
                "lon": None,
                **_no_date(),
                "district_id": row["district_id"],
                "site_type": "",
                "commodities": [],
                "n_sources": 0,
                "first_year": None,
                "last_year": None,
                "theme_subject": "",
                "theme_lenses": [],
                "parent_theme_id": "",
                "region": "",
                **_image_fields(None),
                "evidence_class": "curated",
                "confidence": 0.9,
                "basis": "curated:districts",
                "citation_ids": ["cite-geocymru-districts"],
                "source_id": "geocymru_curated",
                "licence_lane": "open",
                "review_status": "reviewed",
            }
        )
    rows.append(
        {
            "node_id": "district:unassigned",
            "kind": "district",
            "label": "Unassigned",
            "subtitle": "",
            "description": "No approximate mining district assigned.",
            "aliases": [],
            "wikidata_qid": "",
            "wikipedia_url": "",
            "lat": None,
            "lon": None,
            **_no_date(),
            "district_id": "unassigned",
            "site_type": "",
            "commodities": [],
            "n_sources": 0,
            "first_year": None,
            "last_year": None,
            "theme_subject": "",
            "theme_lenses": [],
            "parent_theme_id": "",
            "region": "",
            **_image_fields(None),
            "evidence_class": "curated",
            "confidence": 0.4,
            "basis": "curated:districts",
            "citation_ids": ["cite-geocymru-districts"],
            "source_id": "geocymru_curated",
            "licence_lane": "open",
            "review_status": "reviewed",
        }
    )
    return rows


def _no_date() -> dict[str, object]:
    return {
        "date_start": None,
        "date_end": None,
        "date_precision": "unknown",
        "date_display": "",
    }


def _province_node(row: dict) -> dict:
    targets = [value for value in str(row.get("targets") or "").split(";") if value]
    citations = [value for value in str(row.get("citation_ids") or "").split(";") if value]
    return {
        "node_id": row["province_id"],
        "kind": "province",
        "label": row["name"],
        "subtitle": row.get("accounting_unit") or "",
        "description": (
            f"{row.get('deposit_model') or 'unclassified'} province; "
            f"targets {', '.join(targets) or 'none'}. Inferred screening area, "
            "not a resource estimate."
        ),
        "aliases": [],
        "wikidata_qid": "",
        "wikipedia_url": "",
        "lat": None,
        "lon": None,
        **_no_date(),
        "district_id": str(row.get("district_ids") or "").split(";")[0],
        "site_type": "",
        "commodities": targets,
        "n_sources": 0,
        "first_year": None,
        "last_year": None,
        "theme_subject": "",
        "theme_lenses": [],
        "parent_theme_id": "",
        "region": "",
        **_image_fields(None),
        "evidence_class": "inferred",
        "confidence": float(row.get("confidence") or 0.0),
        "basis": f"model:{row.get('deposit_model') or 'unknown'}",
        "citation_ids": citations,
        "source_id": "geocymru_curated",
        "licence_lane": "open",
        "review_status": "reviewed",
    }


def _commodity_nodes(codes: set[str]) -> list[dict]:
    rows = []
    for code in sorted(codes):
        rows.append(
            {
                "node_id": f"commodity:{code}",
                "kind": "commodity",
                "label": code,
                "subtitle": "",
                "description": "Commodity code used by the site register.",
                "aliases": [],
                "wikidata_qid": "",
                "wikipedia_url": "",
                "lat": None,
                "lon": None,
                **_no_date(),
                "district_id": "",
                "site_type": "",
                "commodities": [code],
                "n_sources": 0,
                "first_year": None,
                "last_year": None,
                "theme_subject": "",
                "theme_lenses": [],
                "parent_theme_id": "",
                "region": "",
                **_image_fields(None),
                "evidence_class": "stated",
                "confidence": 1.0,
                "basis": "source:metal_mines:commodity",
                "citation_ids": ["cite-source-metal-mines"],
                "source_id": "metal_mines",
                "licence_lane": "open",
                "review_status": "reviewed",
            }
        )
    return rows


def _edge(
    subject: str,
    predicate: str,
    obj: str,
    *,
    label: str = "",
    evidence_class: str,
    link_basis: str,
    confidence: float,
    basis: str,
    citation_ids: list[str],
    source_id: str = "geocymru_curated",
    commodity: str = "",
    dates: dict | None = None,
) -> dict:
    date = dates or _no_date()
    return {
        "edge_id": _edge_id(subject, predicate, obj, source_id),
        "subject_id": subject,
        "predicate": predicate,
        "object_id": obj,
        "label": label,
        "evidence_class": evidence_class,
        "link_basis": link_basis,
        "confidence": confidence,
        "basis": basis,
        "commodity": commodity,
        **date,
        "citation_ids": citation_ids,
        "source_id": source_id,
        "licence_lane": "open",
        "review_status": "reviewed",
    }


def _merge_edges(edges: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for edge in edges:
        key = edge["edge_id"]
        if key not in merged:
            merged[key] = edge
            continue
        current = merged[key]
        if edge["confidence"] > current["confidence"]:
            merged[key] = edge
        else:
            existing = set(current["citation_ids"])
            current["citation_ids"] = current["citation_ids"] + [
                citation for citation in edge["citation_ids"] if citation not in existing
            ]
    return sorted(merged.values(), key=lambda row: row["edge_id"])


def _merge_site_history(rows: list[dict]) -> list[dict]:
    merged: dict[tuple[str, str, str, str], dict] = {}
    for row in rows:
        key = (row["site_id"], row["theme_id"], row["entity_id"], row["link_basis"])
        if key not in merged:
            merged[key] = row
            continue
        current = merged[key]
        if row["confidence"] > current["confidence"]:
            merged[key] = row
        else:
            existing = set(current["citation_ids"])
            current["citation_ids"] = current["citation_ids"] + [
                citation for citation in row["citation_ids"] if citation not in existing
            ]
            if not current.get("note") and row.get("note"):
                current["note"] = row["note"]
    return sorted(
        merged.values(),
        key=lambda row: (row["site_id"], row["theme_id"], row["entity_id"], row["link_basis"]),
    )


def _write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def build_history(*, force: bool = False) -> dict[str, int]:
    ensure_dirs()
    required = ["sites", "site_sources", "site_districts", "districts", "site_commodities"]
    missing = [name for name in required if not (NORMALIZED_DIR / f"{name}.parquet").exists()]
    if missing:
        raise FileNotFoundError(
            "run `geocymru resolve` and `geocymru infer` before `geocymru history`; "
            f"missing {', '.join(missing)}"
        )

    sites = pl.read_parquet(NORMALIZED_DIR / "sites.parquet")
    site_sources = pl.read_parquet(NORMALIZED_DIR / "site_sources.parquet")
    site_districts = pl.read_parquet(NORMALIZED_DIR / "site_districts.parquet")
    districts = pl.read_parquet(NORMALIZED_DIR / "districts.parquet")
    commodities = pl.read_parquet(NORMALIZED_DIR / "site_commodities.parquet")
    precious_path = NORMALIZED_DIR / "precious_provinces.parquet"
    precious_links_path = NORMALIZED_DIR / "precious_site_links.parquet"
    precious_provinces = (
        pl.read_parquet(precious_path) if precious_path.exists() else pl.DataFrame()
    )
    precious_site_links = (
        pl.read_parquet(precious_links_path) if precious_links_path.exists() else pl.DataFrame()
    )

    published = sites.filter(pl.col("is_published"))
    known_sites = set(published["site_id"].to_list())
    known_districts = set(districts["district_id"].to_list()) | {"unassigned"}
    config = load_history_config()
    require_valid(config, known_sites=known_sites, known_districts=known_districts)
    index = build_index(published, site_sources, site_districts, commodities)
    primary = _primary_sources(site_sources)
    qids = _wikidata_by_site(site_sources)

    enrichment: dict[str, dict] = {}
    wikidata_errors: list[str] = []
    try:
        enrichment = enrich_entities(config.entities, force=force)
    except Exception as error:  # network or source drift; curated graph still builds
        wikidata_errors.append(str(error))

    image_files: list[str] = []
    for entity in config.entities:
        if entity.image and entity.image.file:
            image_files.append(entity.image.file)
        enriched = enrichment.get(entity.id, {})
        if enriched.get("image_file"):
            image_files.append(str(enriched["image_file"]))
    for theme in config.themes:
        if theme.image and theme.image.file:
            image_files.append(theme.image.file)
    images: dict[str, dict] = {}
    if image_files:
        try:
            images = fetch_commons([_clean_file(name) for name in image_files], force=force)
        except Exception as error:
            wikidata_errors.append(f"commons: {error}")

    nodes: list[dict] = []
    for site in published.to_dicts():
        nodes.append(
            _site_node(
                site,
                index,
                primary.get(site["site_id"]),
                qids.get(site["site_id"], ""),
            )
        )
    nodes.extend(_district_nodes(districts))
    if precious_provinces.height:
        nodes.extend(_province_node(row) for row in precious_provinces.to_dicts())
    stated_codes = {
        row["commodity"]
        for row in commodities.filter(pl.col("evidence_class") == "stated").to_dicts()
    }
    relation_codes = {
        relation.object.split(":", 1)[1]
        for relation in config.relations
        if relation.object.startswith("commodity:")
    }
    theme_codes = {code for theme in config.themes for code in theme.focus_commodities}
    province_codes = (
        {
            code
            for row in precious_provinces.to_dicts()
            for code in str(row.get("targets") or "").split(";")
            if code
        }
        if precious_provinces.height
        else set()
    )
    nodes.extend(_commodity_nodes(stated_codes | relation_codes | theme_codes | province_codes))
    nodes.extend(_theme_node(theme, images) for theme in config.themes)
    nodes.extend(
        _entity_node(entity, enrichment.get(entity.id, {}), images) for entity in config.entities
    )
    node_by_id = {node["node_id"]: node for node in nodes}
    # Give a theme a hero image from its first illustrated stop entity, if the
    # curated config did not provide one.
    for theme in config.themes:
        theme_node = node_by_id[theme.id]
        if theme_node["image_url"]:
            continue
        for stop in theme.stops:
            for entity_id in stop.entity_ids:
                candidate = node_by_id.get(entity_id)
                if candidate and candidate["image_url"]:
                    for key in (
                        "image_url",
                        "image_page_url",
                        "image_title",
                        "image_licence",
                        "image_licence_url",
                        "image_attribution",
                    ):
                        theme_node[key] = candidate[key]
                    break
            if theme_node["image_url"]:
                break

    edges: list[dict] = []
    # Structural context: every published site to its district.
    district_rows = {row["site_id"]: row for row in site_districts.to_dicts()}
    for site_id in sorted(known_sites):
        row = district_rows.get(site_id, {})
        district_id = row.get("district_id", "unassigned")
        if district_id not in known_districts:
            district_id = "unassigned"
        edges.append(
            _edge(
                site_id,
                "located_in",
                f"district:{district_id}",
                evidence_class="curated",
                link_basis="structural",
                confidence=float(row.get("confidence") or 0.4),
                basis=f"spatial:site_districts:{row.get('method', 'unassigned')}",
                citation_ids=["cite-geocymru-districts"],
            )
        )

    # Documented site resources, stated only.
    stated_best: dict[tuple[str, str], dict] = {}
    for row in commodities.to_dicts():
        if row["site_id"] not in known_sites or row["evidence_class"] != "stated":
            continue
        key = (row["site_id"], row["commodity"])
        current = stated_best.get(key)
        if current is None or row["confidence"] > current["confidence"]:
            stated_best[key] = row
    for (site_id, code), row in sorted(stated_best.items()):
        source_id = _source_of(row)
        edges.append(
            _edge(
                site_id,
                "has_resource",
                f"commodity:{code}",
                label=f"{code} recorded",
                evidence_class="stated",
                link_basis="documented",
                confidence=float(row["confidence"]),
                basis=row.get("basis") or f"source:{source_id}:commodity",
                citation_ids=[_citation_for(source_id)],
                source_id=source_id,
                commodity=code,
            )
        )

    # District and parent-theme context.
    for theme in config.themes:
        for district_id in theme.focus_districts:
            if district_id not in known_districts:
                continue
            edges.append(
                _edge(
                    f"district:{district_id}",
                    "in_theme",
                    theme.id,
                    evidence_class="curated",
                    link_basis="structural",
                    confidence=0.6,
                    basis=f"curated:theme:{_slug(theme.id)}",
                    citation_ids=theme.citation_ids,
                )
            )
        if theme.parent_theme_id and theme.parent_theme_id in node_by_id:
            edges.append(
                _edge(
                    theme.id,
                    "part_of",
                    theme.parent_theme_id,
                    evidence_class="curated",
                    link_basis="structural",
                    confidence=0.8,
                    basis=f"curated:theme:{_slug(theme.id)}",
                    citation_ids=theme.citation_ids,
                )
            )

    # Precious-metal provinces: structural and documented context.
    if precious_provinces.height:
        for row in precious_provinces.to_dicts():
            province_id = row["province_id"]
            citations = [value for value in str(row.get("citation_ids") or "").split(";") if value]
            confidence = float(row.get("confidence") or 0.4)
            for code in str(row.get("targets") or "").split(";"):
                if not code:
                    continue
                edges.append(
                    _edge(
                        province_id,
                        "has_resource",
                        f"commodity:{code}",
                        label=f"{code} target",
                        evidence_class="inferred",
                        link_basis="documented",
                        confidence=min(0.85, confidence),
                        basis=f"model:{row.get('deposit_model') or 'unknown'}",
                        citation_ids=citations,
                    )
                )
            for district_id in str(row.get("district_ids") or "").split(";"):
                if not district_id or district_id not in known_districts:
                    continue
                edges.append(
                    _edge(
                        province_id,
                        "part_of",
                        f"district:{district_id}",
                        evidence_class="curated",
                        link_basis="structural",
                        confidence=0.8,
                        basis="curated:precious_province",
                        citation_ids=citations,
                    )
                )
            for theme_id in str(row.get("theme_ids") or "").split(";"):
                if theme_id and theme_id in node_by_id:
                    edges.append(
                        _edge(
                            province_id,
                            "in_theme",
                            theme_id,
                            evidence_class="curated",
                            link_basis="documented",
                            confidence=min(0.85, confidence),
                            basis="curated:precious_theme",
                            citation_ids=citations,
                        )
                    )
            for entity_id in str(row.get("entity_ids") or "").split(";"):
                if entity_id and entity_id in node_by_id:
                    edges.append(
                        _edge(
                            province_id,
                            "associated_with",
                            entity_id,
                            evidence_class="curated",
                            link_basis="documented",
                            confidence=min(0.85, confidence),
                            basis="curated:precious_entity",
                            citation_ids=citations,
                        )
                    )

    # Curated documented relations.
    for relation in config.relations:
        if relation.subject not in node_by_id or relation.object not in node_by_id:
            raise HistoryBuildError(
                [
                    f"relation endpoint missing: {relation.subject} {relation.predicate} "
                    f"{relation.object}"
                ]
            )
        edges.append(
            _edge(
                relation.subject,
                relation.predicate,
                relation.object,
                label=relation.label,
                evidence_class=relation.evidence_class,
                link_basis="documented",
                confidence=relation.confidence,
                basis=relation.basis,
                citation_ids=relation.citation_ids,
                commodity=relation.commodity or "",
                dates=date_fields(relation.dates),
            )
        )

    site_history: list[dict] = []
    review: list[dict] = []
    link_errors: list[str] = []
    theme_links: dict[tuple[str, str], dict] = {}

    # Site-to-province links from the precious-metal model.
    if precious_site_links.height:
        for row in precious_site_links.to_dicts():
            site_id = str(row.get("site_id") or "")
            province_id = str(row.get("province_id") or "")
            if site_id not in known_sites or province_id not in node_by_id:
                continue
            role = str(row.get("role") or "context")
            citations = [value for value in str(row.get("citation_ids") or "").split(";") if value]
            link_basis = "documented" if role.startswith("known") else "structural"
            edges.append(
                _edge(
                    site_id,
                    "associated_with",
                    province_id,
                    label=role.replace("_", " "),
                    evidence_class="curated",
                    link_basis=link_basis,
                    confidence=float(row.get("confidence") or 0.4),
                    basis=f"precious:{role}",
                    citation_ids=citations,
                )
            )
            site_history.append(
                {
                    "site_id": site_id,
                    "theme_id": "",
                    "entity_id": province_id,
                    "relation": "associated_with",
                    "evidence_class": "curated",
                    "link_basis": link_basis,
                    "confidence": float(row.get("confidence") or 0.4),
                    "basis": f"precious:{role}",
                    "citation_ids": citations,
                    "source_id": "geocymru_curated",
                    "note": role.replace("_", " "),
                }
            )

    def add_theme_link(
        site_id: str,
        theme_id: str,
        *,
        citations: list[str],
        basis: str,
        confidence: float,
        evidence: str = "curated",
        link_basis: str = "documented",
        note: str = "",
    ) -> None:
        key = (site_id, theme_id)
        current = theme_links.get(key)
        candidate = _edge(
            site_id,
            "in_theme",
            theme_id,
            label=note,
            evidence_class=evidence,
            link_basis=link_basis,
            confidence=confidence,
            basis=basis,
            citation_ids=citations,
        )
        if current is None or (
            (link_basis == "documented" and current["link_basis"] != "documented")
            or confidence > current["confidence"]
        ):
            theme_links[key] = candidate
        site_history.append(
            {
                "site_id": site_id,
                "theme_id": theme_id,
                "entity_id": "",
                "relation": "in_theme",
                "evidence_class": evidence,
                "link_basis": link_basis,
                "confidence": confidence,
                "basis": basis,
                "citation_ids": citations,
                "source_id": "geocymru_curated",
                "note": note,
            }
        )

    for link in config.site_links:
        site_id, error = resolve_link(link, index)
        if site_id is None:
            review.append({"kind": "site_link", "detail": error, "optional": link.optional})
            if not link.optional:
                link_errors.append(error)
            continue
        if link.theme:
            add_theme_link(
                site_id,
                link.theme,
                citations=link.citation_ids,
                basis=f"curated:site_link:{_slug(link.theme)}",
                confidence=link.confidence,
                evidence=link.evidence_class,
                note=link.note,
            )
        elif link.entity:
            if link.entity not in node_by_id:
                detail = f"unknown entity {link.entity}"
                review.append(
                    {
                        "kind": "site_link",
                        "detail": detail,
                        "optional": link.optional,
                    }
                )
                if not link.optional:
                    link_errors.append(detail)
                continue
            edges.append(
                _edge(
                    site_id,
                    link.relation,
                    link.entity,
                    label=link.note,
                    evidence_class=link.evidence_class,
                    link_basis="documented",
                    confidence=link.confidence,
                    basis=f"curated:site_link:{_slug(link.entity)}",
                    citation_ids=link.citation_ids,
                )
            )
            site_history.append(
                {
                    "site_id": site_id,
                    "theme_id": "",
                    "entity_id": link.entity,
                    "relation": link.relation,
                    "evidence_class": link.evidence_class,
                    "link_basis": "documented",
                    "confidence": link.confidence,
                    "basis": f"curated:site_link:{_slug(link.entity)}",
                    "citation_ids": link.citation_ids,
                    "source_id": "geocymru_curated",
                    "note": link.note,
                }
            )

    if link_errors:
        raise HistoryBuildError(link_errors)

    # Theme stops generate documented site-theme links.
    for theme in config.themes:
        for stop in theme.stops:
            for site_id in stop.site_ids:
                if site_id not in known_sites:
                    continue
                add_theme_link(
                    site_id,
                    theme.id,
                    citations=stop.citation_ids,
                    basis=f"curated:theme_stop:{_slug(theme.id)}:{stop.id}",
                    confidence=0.9,
                )

    # Entity-to-site relations become site history rows.
    for relation in config.relations:
        if relation.subject in known_sites and relation.object in node_by_id:
            target = node_by_id[relation.object]
            if target["kind"] in {"person", "organisation", "event", "artefact", "place"}:
                site_history.append(
                    {
                        "site_id": relation.subject,
                        "theme_id": "",
                        "entity_id": relation.object,
                        "relation": relation.predicate,
                        "evidence_class": relation.evidence_class,
                        "link_basis": "documented",
                        "confidence": relation.confidence,
                        "basis": relation.basis,
                        "citation_ids": relation.citation_ids,
                        "source_id": "geocymru_curated",
                        "note": relation.note,
                    }
                )
        if relation.object in known_sites and relation.subject in node_by_id:
            source = node_by_id[relation.subject]
            if source["kind"] in {"person", "organisation", "event", "artefact", "place"}:
                site_history.append(
                    {
                        "site_id": relation.object,
                        "theme_id": "",
                        "entity_id": relation.subject,
                        "relation": relation.predicate,
                        "evidence_class": relation.evidence_class,
                        "link_basis": "documented",
                        "confidence": relation.confidence,
                        "basis": relation.basis,
                        "citation_ids": relation.citation_ids,
                        "source_id": "geocymru_curated",
                        "note": relation.note,
                    }
                )

    # Thematic rules.
    documented_themes = {
        (row["site_id"], row["theme_id"])
        for row in site_history
        if row["theme_id"] and row["link_basis"] == "documented"
    }
    for rule in config.rules:
        matches: list[str] = []
        for site_id in sorted(known_sites):
            row = index.sites[site_id]
            if (site_id, rule.theme) in documented_themes:
                continue
            if rule_matches(rule, site_id, row, index):
                matches.append(site_id)
        if rule.max_sites is not None:
            matches = matches[: rule.max_sites]
        for site_id in matches:
            add_theme_link(
                site_id,
                rule.theme,
                citations=rule.citation_ids,
                basis=f"rule:{_slug(rule.theme)}:{rule.id}",
                confidence=rule.confidence,
                evidence="inferred",
                link_basis="thematic",
                note=rule.note,
            )

    edges.extend(theme_links.values())
    edges = _merge_edges(edges)
    site_history = _merge_site_history(site_history)

    # Stops.
    stops: list[dict] = []
    for theme in config.themes:
        for index_value, stop in enumerate(theme.stops):
            node = node_by_id.get(stop.node_id, {})
            lat = stop.lat if stop.lat is not None else node.get("lat")
            lon = stop.lon if stop.lon is not None else node.get("lon")
            if lat is None or lon is None:
                for site_id in stop.site_ids:
                    row = index.sites.get(site_id)
                    if row and row.get("lat") is not None:
                        lat, lon = row["lat"], row["lon"]
                        break
            stops.append(
                {
                    "theme_id": theme.id,
                    "stop_index": index_value,
                    "node_id": stop.node_id,
                    "title": stop.title,
                    "text": "\n\n".join(stop.text),
                    "lat": lat,
                    "lon": lon,
                    "zoom": stop.zoom,
                    "site_ids": stop.site_ids,
                    "entity_ids": stop.entity_ids,
                    "citation_ids": stop.citation_ids,
                }
            )

    citation_rows = [
        {
            "citation_id": citation.id,
            "tier": citation.tier,
            "scope": citation.scope,
            "title": citation.title,
            "authors": citation.authors,
            "year": citation.year,
            "publisher": citation.publisher,
            "url": citation.url,
            "doi": citation.doi,
            "isbn": citation.isbn,
            "licence": citation.licence,
            "licence_url": citation.licence_url,
            "source_id": citation.source_id,
            "accessed": citation.accessed,
            "quote": citation.quote,
            "note": citation.note,
        }
        for citation in sorted(config.citations, key=citation_sort_key)
    ]

    # Keep citation lists deterministic and in source-quality order everywhere.
    citations_by_id = {citation.id: citation for citation in config.citations}
    for rows in (nodes, edges, stops, site_history):
        for row in rows:
            ids = row.get("citation_ids")
            if ids:
                row["citation_ids"] = sort_citation_ids(list(ids), citations_by_id)

    # Write tables.
    pl.DataFrame(nodes, schema=NODE_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "history_nodes.parquet"
    )
    pl.DataFrame(edges, schema=EDGE_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "history_edges.parquet"
    )
    pl.DataFrame(citation_rows, schema=CITATION_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "history_citations.parquet"
    )
    pl.DataFrame(stops, schema=STOP_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "history_stops.parquet"
    )
    pl.DataFrame(site_history, schema=SITE_HISTORY_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "site_history.parquet"
    )

    # Coverage.
    theme_rows: list[dict] = []
    for theme in config.themes:
        documented = {
            row["site_id"]
            for row in site_history
            if row["theme_id"] == theme.id and row["link_basis"] == "documented"
        }
        thematic = {
            row["site_id"]
            for row in site_history
            if row["theme_id"] == theme.id and row["link_basis"] == "thematic"
        }
        context = {
            site_id for site_id in known_sites if index.district(site_id) in theme.focus_districts
        }
        source_summary = citation_summary(theme.citation_ids, citations_by_id)
        theme_rows.append(
            {
                "theme_id": theme.id,
                "title": theme.title,
                "subject": theme.subject,
                "lenses": theme.lenses,
                "n_sites_documented": len(documented),
                "n_sites_thematic": len(thematic),
                "n_sites_context": len(context),
                "n_stops": len(theme.stops),
                "n_citations": len(theme.citation_ids),
                "n_tier1": source_summary["n_tier1"],
                "n_tier2": source_summary["n_tier2"],
                "n_tier3": source_summary["n_tier3"],
                "has_tier1": source_summary["has_tier1"],
                "has_broad_tier1": source_summary["has_broad_tier1"],
            }
        )
    coverage = {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "n_sites": len(known_sites),
        "n_nodes": len(nodes),
        "n_edges": len(edges),
        "n_themes": len(config.themes),
        "n_citations": len(citation_rows),
        "citations_by_tier": {
            str(tier): count
            for tier, count in Counter(
                citation.tier for citation in config.citations
            ).items()
        },
        "citations_by_scope": dict(Counter(citation.scope for citation in config.citations)),
        "themes_with_tier1": sum(1 for row in theme_rows if row["has_broad_tier1"]),
        "n_stops": len(stops),
        "documented_site_links": sum(
            1 for row in site_history if row["link_basis"] == "documented"
        ),
        "thematic_site_links": sum(1 for row in site_history if row["link_basis"] == "thematic"),
        "themes": theme_rows,
    }
    (NORMALIZED_DIR / "history_coverage.json").write_bytes(
        orjson.dumps(coverage, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS)
    )
    _write_csv(
        REPORTS_DIR / "history_coverage.csv",
        theme_rows,
        [
            "theme_id",
            "title",
            "subject",
            "lenses",
            "n_sites_documented",
            "n_sites_thematic",
            "n_sites_context",
            "n_stops",
            "n_citations",
            "n_tier1",
            "n_tier2",
            "n_tier3",
            "has_tier1",
            "has_broad_tier1",
        ],
    )
    quality_rows = audit_rows(config)
    _write_csv(
        REPORTS_DIR / "history_source_quality.csv",
        [row.as_dict() for row in quality_rows],
        [
            "row_type",
            "row_id",
            "label",
            "citation_ids",
            "n_citations",
            "n_tier1",
            "n_tier2",
            "n_tier3",
            "has_tier1",
            "has_tier12",
            "has_broad_tier1",
            "status",
        ],
    )
    _write_csv(
        REPORTS_DIR / "history_link_review.csv",
        review,
        ["kind", "detail", "optional"],
    )
    suggestions = []
    for entity in config.entities:
        enriched = enrichment.get(entity.id, {})
        if entity.wikidata_qid and not enriched:
            suggestions.append(
                {"entity_id": entity.id, "qid": entity.wikidata_qid, "issue": "no Wikidata payload"}
            )
        elif enriched.get("label") and enriched["label"].casefold() != entity.label.casefold():
            suggestions.append(
                {
                    "entity_id": entity.id,
                    "qid": entity.wikidata_qid or "",
                    "issue": f"label differs: {enriched['label']}",
                }
            )
    _write_csv(
        REPORTS_DIR / "history_wikidata_suggestions.csv",
        suggestions,
        ["entity_id", "qid", "issue"],
    )
    error_path = REPORTS_DIR / "history_wikidata_errors.txt"
    if wikidata_errors:
        error_path.write_text("\n".join(wikidata_errors) + "\n", encoding="utf-8")
    else:
        error_path.unlink(missing_ok=True)

    # Fail on dangling graph edges; this is the graph-level equivalent of check_provenance.
    node_ids = {node["node_id"] for node in nodes}
    dangling = [
        edge
        for edge in edges
        if edge["subject_id"] not in node_ids or edge["object_id"] not in node_ids
    ]
    if dangling:
        raise HistoryBuildError([f"dangling edge {edge['edge_id']}" for edge in dangling[:20]])
    for site_id in known_sites:
        count = sum(
            1
            for edge in edges
            if edge["subject_id"] == site_id
            and edge["predicate"] == "located_in"
            and edge["link_basis"] == "structural"
            and edge["object_id"].startswith("district:")
        )
        if count != 1:
            raise HistoryBuildError(
                [f"{site_id}: expected one structural district edge, found {count}"]
            )

    return {
        "sites": len(known_sites),
        "nodes": len(nodes),
        "edges": len(edges),
        "themes": len(config.themes),
        "stops": len(stops),
        "citations": len(citation_rows),
        "documented_site_links": coverage["documented_site_links"],
        "thematic_site_links": coverage["thematic_site_links"],
        "wikidata_errors": len(wikidata_errors),
    }
