# MCP for agents

GeoCymru ships a local Model Context Protocol server. It reads the same
warehouse as the map and exposes tools and resources over stdio.

## Prerequisites

Build the warehouse first (or run the full `make data` chain):

```bash
uv sync --all-groups
uv run geocymru ingest --source all
uv run geocymru normalize
uv run geocymru resolve
uv run geocymru build
```

The server does not fetch data. It queries the local DuckDB file.

## Run it

```bash
uv run geocymru mcp
```

The default transport is stdio. `geocymru mcp --transport sse` is also
available for an HTTP-style client.

Example client configuration:

```json
{
  "mcpServers": {
    "geocymru": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/geocymru", "geocymru", "mcp"]
    }
  }
}
```

## What it exposes

The tools are grouped by task:

- **Sites** — search, record, sources, commodity evidence, nearby and bounding
  box queries.
- **Districts and inference** — district profiles, nearby districts, mine
  clusters and an explanation of an inferred field.
- **History** — search, entities, relations, neighbourhoods, themes, timeline
  and citations.
- **Gold and silver** — overview, units, tracts, site assignment, estimates and
  validation.
- **Tenure and corpus** — cited tenure records and rights-cleared corpus
  passages.
- **Geology and SQL** — the host geology at a point and a guarded, read-only
  `sql_query`.

Resources expose the data package, source registry, history and precious
schemas, themes, citations and the published assumptions.

The exact tool and resource inventory is defined by
`src/geocymru/mcp/server.py` and listed in the repository README. It changes
more often than this page. The live [`llms.txt`](../../data/llms.txt) is the
short agent-facing summary.

## Reading the output

The same evidence rules apply as in the map: `stated` and `observed` come from
sources, `inferred` comes from a rule or model and carries `basis` and
`confidence`. Depth is a class. Precious-metal estimates are modelled
historical output with intervals, not reserves. See
[Reading the map honestly](reading-the-map.md).
