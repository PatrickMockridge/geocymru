# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

from geocymru.normalize import vocabulary


def test_parse_symbols_and_words():
    assert vocabulary.parse_commodities("Pb, Zn, Ag") == ["PB", "ZN", "AG"]
    assert vocabulary.parse_commodities("Lead and zinc") == ["PB", "ZN"]
    assert vocabulary.parse_commodities("gold;copper") == ["AU", "CU"]
    assert vocabulary.parse_commodities("") == []
    assert vocabulary.parse_commodities("unobtainium") == []


def test_minescan_types():
    assert vocabulary.parse_minescan_type("Named Workings") == "workings"
    assert vocabulary.parse_minescan_type("UNNAMED WORKINGS") == "workings"
    assert (
        vocabulary.parse_minescan_type("UNWORKED  OUTCROPPING MINERALISATION")
        == "mineralisation"
    )
    assert vocabulary.parse_minescan_type("SUPPLEMENTARY MINELIST") == "unknown"


def test_years():
    assert vocabulary.parse_years("1850-1900") == (1850, 1900)
    assert vocabulary.parse_years("operated c. 1870") == (1870, 1870)
    assert vocabulary.parse_years("") == (None, None)
    assert vocabulary.parse_years("no date") == (None, None)


def test_commodity_key_is_delimited():
    assert vocabulary.commodity_key([]) == "|NONE|"
    assert vocabulary.commodity_key(["COAL"]) == "|COAL|"
    assert vocabulary.commodity_key(["PB", "AG"]) == "|AG|PB|"
    assert "|CO|" not in vocabulary.commodity_key(["COAL"])


def test_name_normalisation():
    assert vocabulary.normalise_name("Abbey Consols Mine") == "abbey consols"
    assert vocabulary.normalise_name("  Pwll  Llai  ") == "pwll llai"
    assert vocabulary.slugify("St David's Pit") == "st-david-s-pit"
