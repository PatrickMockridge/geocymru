# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Corpus rights, segmentation and Welsh normalisation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from geocymru.corpus.config import load_corpus_config, validate_config
from geocymru.corpus.models import Repository, Rights, Work
from geocymru.corpus.segment import segment_page
from geocymru.corpus.welsh import normalise


def test_seed_corpus_config_is_valid() -> None:
    config = load_corpus_config()
    assert validate_config(config) == []
    assert any(work.curation_status == "indexed" for work in config.works)
    assert any(work.rights.status == "in_copyright" for work in config.works)


def test_in_copyright_work_cannot_be_indexed() -> None:
    with pytest.raises(ValidationError):
        Work(
            work_id="work:test",
            citation_id="cite-otjones-lead-zinc-1922",
            title="Test",
            rights=Rights(status="in_copyright", basis="test"),
            repository=Repository(provider="hathitrust", access_mode="full_text"),
            curation_status="indexed",
        )


def test_segmentation_preserves_page_and_locator() -> None:
    text = "\n\n".join(
        [
            "COPPER SMELTING IN THE SWANSEA DISTRICT. " * 12,
            "The Mines Royal was still at the Mumbles. " * 14,
            "A short note.",
        ]
    )
    passages = segment_page("work:test", 7, "7", text)
    assert passages
    assert all(passage.passage_id.startswith("work:test:p7:") for passage in passages)
    assert passages[0].locator == "p. 7 para 1"
    assert all(passage.text.strip() for passage in passages)
    assert len({passage.passage_id for passage in passages}) == len(passages)


def test_welsh_normalisation_folds_diacritics_and_ligatures() -> None:
    value = "Llŷn a Mynydd ﬀ Ffestiniog — Cwmystwyth"
    folded = normalise(value)
    assert "llyn" in folded
    assert "ff" in folded
    assert "festiniog" in folded
    assert "cwmystwyth" in folded
