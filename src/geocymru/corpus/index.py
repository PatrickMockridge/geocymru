# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Extract pages, segment passages and build the corpus index."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import polars as pl

from geocymru.corpus.config import load_corpus_config, require_valid
from geocymru.corpus.gazetteer import build_rows as gazetteer_rows
from geocymru.corpus.models import Work
from geocymru.corpus.segment import segment_page
from geocymru.corpus.snapshot import object_path, read_manifest
from geocymru.corpus.welsh import clean_text
from geocymru.settings import NORMALIZED_DIR, ensure_dirs

WORK_SCHEMA = {
    "work_id": pl.String,
    "citation_id": pl.String,
    "title": pl.String,
    "authors": pl.String,
    "year": pl.Int64,
    "publisher": pl.String,
    "language": pl.String,
    "topics": pl.List(pl.String),
    "relevance": pl.List(pl.String),
    "rights_status": pl.String,
    "rights_jurisdiction": pl.String,
    "rights_basis": pl.String,
    "licence": pl.String,
    "licence_url": pl.String,
    "provider": pl.String,
    "provider_id": pl.String,
    "access_mode": pl.String,
    "source_url": pl.String,
    "attribution": pl.String,
    "checksum": pl.String,
    "n_pages": pl.Int64,
    "n_passages": pl.Int64,
    "curation_status": pl.String,
    "index_status": pl.String,
    "takedown_action": pl.String,
    "tier": pl.Int64,
    "scope": pl.String,
    "indexed_at": pl.String,
}

PAGE_SCHEMA = {
    "work_id": pl.String,
    "page_no": pl.Int64,
    "page_label": pl.String,
    "char_count": pl.Int64,
    "text_sha256": pl.String,
    "source_locator": pl.String,
}

PASSAGE_SCHEMA = {
    "passage_id": pl.String,
    "work_id": pl.String,
    "page_no": pl.Int64,
    "page_label": pl.String,
    "para_no": pl.Int64,
    "char_start": pl.Int64,
    "char_end": pl.Int64,
    "locator": pl.String,
    "text": pl.String,
    "text_norm": pl.String,
    "n_chars": pl.Int64,
    "citation_id": pl.String,
    "relevance": pl.String,
}

GAZETTEER_SCHEMA = {
    "term_id": pl.String,
    "canonical_name": pl.String,
    "alias": pl.String,
    "term_norm": pl.String,
    "kind": pl.String,
    "source": pl.String,
}

ATTRIBUTION = {
    "internet_archive": "Internet Archive and the contributing library",
    "pdf": "See the work's rights record",
    "bgs_earthwise": "Contains British Geological Survey materials © UKRI",
}


def _object_bytes(work: Work, role: str) -> bytes:
    manifest = read_manifest(work.repository.provider, work.work_id)
    record = manifest.get(role)
    if not record:
        raise FileNotFoundError(f"{work.work_id}: missing {role} snapshot; run corpus fetch")
    return object_path(
        work.repository.provider, work.work_id, record["sha256"]
    ).read_bytes()


def _xml_pages(data: bytes) -> list[tuple[str, str]]:
    root = ET.fromstring(data)
    pages: list[tuple[str, str]] = []
    for index, obj in enumerate(root.iter("OBJECT"), start=1):
        label_node = obj.find(".//PARAM[@name='page']")
        label = (label_node.text or "").strip() if label_node is not None else ""
        words = [node.text or "" for node in obj.iter("WORD")]
        text = " ".join(word for word in words if word)
        if not text:
            text = " ".join("".join(obj.itertext()).split())
        pages.append((label or str(index), text))
    return pages


def _text_pages(data: bytes) -> list[tuple[str, str]]:
    text = data.decode("utf-8", errors="ignore")
    parts = text.split("\f")
    if len(parts) == 1:
        parts = re.split(r"\n{6,}", text)
    return [(str(index), part) for index, part in enumerate(parts, start=1)]


def _pdf_pages(data: bytes) -> list[tuple[str, str]]:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext is required for PDF corpus works")
    result = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
        input=data,
        capture_output=True,
        check=True,
    )
    parts = result.stdout.decode("utf-8", errors="ignore").split("\f")
    return [(str(index), part) for index, part in enumerate(parts, start=1)]


def _wikitext_pages(data: bytes) -> list[tuple[str, str]]:
    text = data.decode("utf-8", errors="ignore")
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return [("1", clean_text(text))]


def extract_pages(work: Work) -> list[tuple[str, str]]:
    if work.repository.provider == "internet_archive":
        data = _object_bytes(work, "text")
        if data.lstrip().startswith((b"<?xml", b"<OBJECT")):
            return _xml_pages(data)
        return _text_pages(data)
    if work.repository.provider == "pdf":
        return _pdf_pages(_object_bytes(work, "text"))
    if work.repository.provider == "bgs_earthwise":
        return _wikitext_pages(_object_bytes(work, "text"))
    raise ValueError(f"{work.work_id}: provider {work.repository.provider!r} is not indexed")


def build() -> dict[str, int]:
    ensure_dirs()
    config = load_corpus_config()
    require_valid(config)
    takedowns = {item.work_id: item.action for item in config.takedowns}
    works_rows: list[dict] = []
    page_rows: list[dict] = []
    passage_rows: list[dict] = []
    missing: list[str] = []
    indexed_at = datetime.now(UTC).replace(microsecond=0).isoformat()

    for work in config.works:
        if work.curation_status != "indexed":
            continue
        action = takedowns.get(work.work_id, "")
        try:
            manifest = read_manifest(work.repository.provider, work.work_id)
            if not manifest.get("text"):
                raise FileNotFoundError("no text snapshot")
            pages = extract_pages(work)
        except (FileNotFoundError, RuntimeError, ValueError) as error:
            missing.append(f"{work.work_id}: {error}")
            works_rows.append(
                {
                    "work_id": work.work_id,
                    "citation_id": work.citation_id,
                    "title": work.title,
                    "authors": "; ".join(work.authors),
                    "year": work.year,
                    "publisher": work.publisher,
                    "language": work.language,
                    "rights_status": work.rights.status,
                    "rights_jurisdiction": work.rights.jurisdiction,
                    "rights_basis": work.rights.basis,
                    "licence": work.rights.licence,
                    "licence_url": work.rights.licence_url,
                    "provider": work.repository.provider,
                    "provider_id": work.repository.provider_id,
                    "access_mode": work.repository.access_mode,
                    "source_url": work.repository.item_url,
                    "attribution": ATTRIBUTION.get(work.repository.provider, ""),
                    "checksum": "",
                    "n_pages": 0,
                    "n_passages": 0,
                    "curation_status": work.curation_status,
                    "index_status": "not_fetched",
                    "takedown_action": action,
                    "tier": work.tier,
                    "scope": work.scope,
                    "indexed_at": "",
                }
            )
            continue
        n_passages = 0
        if action not in {"remove_text", "remove_work"}:
            for page_no, (page_label, text) in enumerate(pages, start=1):
                cleaned = clean_text(text)
                page_rows.append(
                    {
                        "work_id": work.work_id,
                        "page_no": page_no,
                        "page_label": page_label,
                        "char_count": len(cleaned),
                        "text_sha256": hashlib.sha256(
                            cleaned.encode("utf-8")
                        ).hexdigest(),
                        "source_locator": (
                            f"{work.repository.provider}:"
                            f"{work.repository.provider_id}"
                        ),
                    }
                )
                for passage in segment_page(work.work_id, page_no, page_label, cleaned):
                    passage_rows.append(
                        {
                            "passage_id": passage.passage_id,
                            "work_id": passage.work_id,
                            "page_no": passage.page_no,
                            "page_label": passage.page_label,
                            "para_no": passage.para_no,
                            "char_start": passage.char_start,
                            "char_end": passage.char_end,
                            "locator": passage.locator,
                            "text": passage.text,
                            "text_norm": passage.text_norm,
                            "n_chars": len(passage.text),
                            "citation_id": work.citation_id,
                            "relevance": ";".join(work.relevance),
                        }
                    )
                    n_passages += 1
        works_rows.append(
            {
                "work_id": work.work_id,
                "citation_id": work.citation_id,
                "title": work.title,
                "authors": "; ".join(work.authors),
                "year": work.year,
                "publisher": work.publisher,
                "language": work.language,
                "topics": work.topics,
                "relevance": work.relevance,
                "rights_status": work.rights.status,
                "rights_jurisdiction": work.rights.jurisdiction,
                "rights_basis": work.rights.basis,
                "licence": work.rights.licence,
                "licence_url": work.rights.licence_url,
                "provider": work.repository.provider,
                "provider_id": work.repository.provider_id,
                "access_mode": work.repository.access_mode,
                "source_url": work.repository.item_url,
                "attribution": ATTRIBUTION.get(work.repository.provider, ""),
                "checksum": manifest.get("text", {}).get("sha256", ""),
                "n_pages": len(pages),
                "n_passages": n_passages,
                "curation_status": work.curation_status,
                "index_status": "indexed",
                "takedown_action": action,
                "tier": work.tier,
                "scope": work.scope,
                "indexed_at": indexed_at,
            }
        )

    for work in config.works:
        if work.curation_status == "indexed":
            continue
        works_rows.append(
            {
                "work_id": work.work_id,
                "citation_id": work.citation_id,
                "title": work.title,
                "authors": "; ".join(work.authors),
                "year": work.year,
                "publisher": work.publisher,
                "language": work.language,
                "topics": work.topics,
                "relevance": work.relevance,
                "rights_status": work.rights.status,
                "rights_jurisdiction": work.rights.jurisdiction,
                "rights_basis": work.rights.basis,
                "licence": work.rights.licence,
                "licence_url": work.rights.licence_url,
                "provider": work.repository.provider,
                "provider_id": work.repository.provider_id,
                "access_mode": work.repository.access_mode,
                "source_url": work.repository.item_url,
                "attribution": "",
                "checksum": "",
                "n_pages": 0,
                "n_passages": 0,
                "curation_status": work.curation_status,
                "index_status": "citation_only",
                "takedown_action": takedowns.get(work.work_id, ""),
                "tier": work.tier,
                "scope": work.scope,
                "indexed_at": "",
            }
        )

    works_rows.sort(key=lambda row: row["work_id"])
    passage_rows.sort(key=lambda row: row["passage_id"])
    pl.DataFrame(works_rows, schema=WORK_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "corpus_works.parquet"
    )
    pl.DataFrame(page_rows, schema=PAGE_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "corpus_pages.parquet"
    )
    pl.DataFrame(passage_rows, schema=PASSAGE_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "corpus_passages.parquet"
    )
    pl.DataFrame(gazetteer_rows(), schema=GAZETTEER_SCHEMA, strict=False).write_parquet(
        NORMALIZED_DIR / "corpus_gazetteer.parquet"
    )

    coverage = {
        "generated_at": indexed_at,
        "works": len(works_rows),
        "indexed": sum(1 for row in works_rows if row["curation_status"] == "indexed"),
        "citation_only": sum(
            1 for row in works_rows if row["curation_status"] == "citation_only"
        ),
        "pages": len(page_rows),
        "passages": len(passage_rows),
        "missing": missing,
        "takedowns": [
            item.model_dump() for item in config.takedowns
        ],
        "rights": {
            status: sum(1 for row in works_rows if row["rights_status"] == status)
            for status in sorted({row["rights_status"] for row in works_rows})
        },
    }
    (NORMALIZED_DIR / "corpus_coverage.json").write_text(
        json.dumps(coverage, indent=2, sort_keys=True), encoding="utf-8"
    )
    return {
        "works": len(works_rows),
        "indexed": coverage["indexed"],
        "pages": len(page_rows),
        "passages": len(passage_rows),
        "missing": len(missing),
    }

