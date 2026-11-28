import pytest

from geocymru.mcp.server import _safe_sql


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
