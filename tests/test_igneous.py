# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Igneous classification tests for the volcanic-host criterion."""

from __future__ import annotations

from geocymru.precious.igneous import _composition, _emplacement


def test_composition_classes() -> None:
    assert _composition("Felsic Extrusive", "Felsic Lava") == "felsic"
    assert _composition("Mafic Extrusive", "Mafic Lava") == "mafic"
    assert _composition("Ultramafic Intrusive", "Ultramafitite") == "ultramafic"
    assert _composition("Intrusive", "Andesite") == "intermediate"


def test_tuff_override() -> None:
    emplacement, override = _emplacement("Intrusive processes", "Felsic Tuff")
    assert emplacement == "volcaniclastic"
    assert override is True


def test_extrusive_detection() -> None:
    emplacement, override = _emplacement("Extrusive processes", "Mafic Lava")
    assert emplacement == "extrusive"
    assert override is False
