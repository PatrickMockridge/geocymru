# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Load and validate ``config/corpus/*.yaml``."""

from __future__ import annotations

from pathlib import Path

import yaml

from geocymru.corpus.models import CorpusConfig
from geocymru.history.config import load_history_config
from geocymru.settings import CONFIG_DIR


class CorpusConfigError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_corpus_config(config_dir: Path | None = None) -> CorpusConfig:
    root = config_dir or (CONFIG_DIR / "corpus")
    return CorpusConfig.model_validate(
        {
            "works": _read(root / "works.yaml").get("works", []),
            "excluded": _read(root / "excluded.yaml").get("excluded", []),
            "takedowns": _read(root / "takedowns.yaml").get("takedowns", []),
        }
    )


def validate_config(config: CorpusConfig) -> list[str]:
    errors: list[str] = []
    history = load_history_config()
    citations = {citation.id for citation in history.citations}
    work_ids: set[str] = set()
    for work in config.works:
        if work_ids & {work.work_id}:
            errors.append(f"{work.work_id}: duplicate work id")
        work_ids.add(work.work_id)
        if not work.work_id.startswith("work:"):
            errors.append(f"{work.work_id}: id must start 'work:'")
        if work.citation_id not in citations:
            errors.append(f"{work.work_id}: unknown citation {work.citation_id!r}")
        if work.curation_status == "indexed":
            if work.rights.status not in {
                "public_domain",
                "cc0",
                "cc_by",
                "cc_by_sa",
                "ogl",
            }:
                errors.append(f"{work.work_id}: indexed work has non-open rights")
            if work.repository.access_mode not in {"full_text", "page_images"}:
                errors.append(f"{work.work_id}: indexed work needs full text")
        if not work.rights.basis:
            errors.append(f"{work.work_id}: rights basis is required")
        if work.rights.status in {"cc_by", "cc_by_sa", "ogl"} and not work.rights.licence_url:
            errors.append(f"{work.work_id}: open licence needs licence_url")
    for takedown in config.takedowns:
        if takedown.work_id not in work_ids:
            errors.append(f"takedown: unknown work {takedown.work_id}")
    return errors


def require_valid(config: CorpusConfig) -> None:
    errors = validate_config(config)
    if errors:
        raise CorpusConfigError(errors)
