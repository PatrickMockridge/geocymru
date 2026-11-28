# SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
# SPDX-License-Identifier: AGPL-3.0-or-later

import pytest

from geocymru.mcp.server import (
    DB_PATH,
    _safe_sql,
    history_search,
    history_theme,
    history_themes,
    precious_clusters,
    precious_estimates,
    precious_for_site,
    precious_overview,
    precious_province,
    precious_provinces,
    precious_validation,
    site_history,
)


def test_safe_sql_accepts_select_and_with():
    assert (
        _safe_sql("SELECT * FROM sites")
        == "SELECT * FROM (SELECT * FROM sites) AS result LIMIT 1000"
    )
    assert "WITH" in _safe_sql("WITH x AS (SELECT 1) SELECT * FROM x")


@pytest.mark.parametrize(
    "query",
    [
        "COPY sites TO '/tmp/out.csv'",
        "ATTACH '/tmp/other.duckdb'",
        "DROP TABLE sites",
        "SELECT 1; SELECT 2",
        "read_csv('/etc/passwd')",
        "INSTALL httpfs",
    ],
)
def test_safe_sql_rejects(query):
    with pytest.raises(ValueError):
        _safe_sql(query)


def test_history_tools_when_warehouse_is_built():
    if not DB_PATH.exists():
        pytest.skip("history warehouse not built")
    themes = history_themes()
    assert len(themes) >= 16
    assert history_search("Parys", limit=3)
    theme = history_theme("hist:theme:conder-tokens")
    assert theme["stops"]
    rows = site_history("wls:dolaucothi-74a4a6")
    assert any(row["link_basis"] == "documented" for row in rows)


def test_precious_tools_when_warehouse_is_built():
    if not DB_PATH.exists():
        pytest.skip("precious warehouse not built")
    overview = precious_overview()
    assert overview["counts"]["precious_reporting_units"] >= 13
    units = precious_provinces()
    assert len(units) >= 13
    unit = precious_province("unit:harlech-gold")
    assert unit["estimates"]
    assert unit["anchors"]
    site = precious_for_site("wls:clogau-0a01f8")
    assert site and site["unit_id"] == "unit:harlech-gold"
    rows = precious_estimates(unit_id="unit:central-wales", commodity="AG")
    assert rows
    assert all(row["p10_oz"] <= row["p50_oz"] <= row["p90_oz"] for row in rows)
    assert isinstance(precious_clusters("unit:ne-wales"), list)
    assert precious_validation()
