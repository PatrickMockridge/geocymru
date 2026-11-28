# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Validation for the rights-gated source corpus."""

from __future__ import annotations

import sqlite3

import polars as pl

from geocymru.corpus.config import load_corpus_config, validate_config
from geocymru.settings import NORMALIZED_DIR, WEB_DATA_DIR


def _read(name: str) -> pl.DataFrame | None:
    path = NORMALIZED_DIR / f"{name}.parquet"
    return pl.read_parquet(path) if path.exists() else None


def check_corpus_config() -> list[str]:
    return validate_config(load_corpus_config())


def check_corpus_rights() -> list[str]:
    works = _read("corpus_works")
    passages = _read("corpus_passages")
    if works is None:
        return []
    errors: list[str] = []
    indexed = set(
        works.filter(pl.col("curation_status") == "indexed")["work_id"].to_list()
    )
    citation_only = set(
        works.filter(pl.col("curation_status") != "indexed")["work_id"].to_list()
    )
    if passages is not None and citation_only:
        leaked = set(passages["work_id"].to_list()) & citation_only
        if leaked:
            errors.append(f"corpus: passages for citation-only works {sorted(leaked)}")
    if passages is not None:
        unknown = set(passages["work_id"].to_list()) - indexed
        if unknown:
            errors.append(f"corpus: passages for unknown/unindexed works {sorted(unknown)}")
    return errors


def check_corpus_passages() -> list[str]:
    passages = _read("corpus_passages")
    if passages is None:
        return []
    errors: list[str] = []
    ids = passages["passage_id"].to_list()
    if len(ids) != len(set(ids)):
        errors.append("corpus_passages: duplicate passage_id")
    for row in passages.head(5000).to_dicts():
        if not row["locator"].startswith("p. "):
            errors.append(f"{row['passage_id']}: locator must start 'p. '")
        if row["n_chars"] <= 0:
            errors.append(f"{row['passage_id']}: empty passage")
        if row["char_end"] < row["char_start"]:
            errors.append(f"{row['passage_id']}: invalid character range")
    return errors[:100]


def check_corpus_citations() -> list[str]:
    works = _read("corpus_works")
    if works is None:
        return []
    history = NORMALIZED_DIR / "history_citations.parquet"
    if not history.exists():
        return ["history_citations.parquet missing"]
    known = set(pl.read_parquet(history)["citation_id"].to_list())
    errors: list[str] = []
    for row in works.to_dicts():
        if row["citation_id"] not in known:
            errors.append(f"{row['work_id']}: unknown citation {row['citation_id']}")
    return errors


def check_corpus_citation_passages() -> list[str]:
    history = NORMALIZED_DIR / "history_citations.parquet"
    passages = _read("corpus_passages")
    if not history.exists():
        return []
    citations = pl.read_parquet(history)
    if passages is None or passages.height == 0:
        return []
    known = set(passages["passage_id"].to_list())
    errors: list[str] = []
    for row in citations.filter(pl.col("passage_id") != "").to_dicts():
        if row["passage_id"] not in known:
            errors.append(f"{row['citation_id']}: unknown passage {row['passage_id']}")
    return errors


def check_corpus_takedowns() -> list[str]:
    works = _read("corpus_works")
    passages = _read("corpus_passages")
    if works is None or passages is None:
        return []
    removed = set(
        works.filter(pl.col("takedown_action").is_in(["remove_text", "remove_work"]))[
            "work_id"
        ].to_list()
    )
    leaked = set(passages["work_id"].to_list()) & removed
    return [f"corpus: takedown work still has passages: {sorted(leaked)}"] if leaked else []


def check_corpus_fts() -> list[str]:
    database = WEB_DATA_DIR / "sqlite" / "geocymru.sqlite"
    passages = _read("corpus_passages")
    if not database.exists() or passages is None or passages.height == 0:
        return []
    con = sqlite3.connect(database)
    try:
        row = con.execute("SELECT count(*) FROM corpus_passages_fts").fetchone()
    except sqlite3.OperationalError:
        return ["corpus_passages_fts is missing from the published SQLite database"]
    finally:
        con.close()
    if row and row[0] != passages.height:
        return [f"corpus FTS rows {row[0]} != passages {passages.height}"]
    return []


def run_corpus_checks() -> list[str]:
    errors: list[str] = []
    errors.extend(check_corpus_config())
    errors.extend(check_corpus_rights())
    errors.extend(check_corpus_passages())
    errors.extend(check_corpus_citations())
    errors.extend(check_corpus_citation_passages())
    errors.extend(check_corpus_takedowns())
    errors.extend(check_corpus_fts())
    return errors
