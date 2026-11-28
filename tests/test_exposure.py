# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Quarry exposure classification tests."""

from __future__ import annotations

from geocymru.precious.exposure import _host_class


def test_carbonate_host() -> None:
    assert _host_class({"TYPE": "Sedimentary", "LITHOLOGY": "Limestone"}) == "carbonate"


def test_felsic_volcanic_host() -> None:
    assert (
        _host_class(
            {
                "TYPE": "Igneous",
                "BASE_TERM": "Felsic Extrusive",
                "LITHOLOGY": "Felsic Tuff",
            }
        )
        == "felsic_volcanic"
    )


def test_mafic_intrusive_host() -> None:
    assert (
        _host_class(
            {
                "TYPE": "Igneous",
                "BASE_TERM": "Mafic Intrusive",
                "LITHOLOGY": "Mafic Igneous-Rock",
            }
        )
        == "mafic_intrusive"
    )
