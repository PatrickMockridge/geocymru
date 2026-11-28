# Security policy

## Supported versions

Only the current `main` branch is supported. There are no maintained release
branches; `0.1.x` is a pre-release version if tagged.

## Reporting a vulnerability

Report privately through GitHub Security Advisories:

https://github.com/PatrickMockridge/geocymru/security/advisories/new

Do not open a public issue for a vulnerability. If the advisory form is not
available, email patrickmockridge@gmail.com.

The repository owner must enable **Private vulnerability reporting** in the
repository settings for the advisory link to work.

## Scope

In scope:

- The web client: URL parsing, DOM injection, unsafe external links and
  dependency compromise.
- The Python pipeline: ingest, normalization, publish, path traversal and data
  poisoning.
- The MCP server: the `_safe_sql` read-only guard, external access and row
  limits.
- The deployment path: `scripts/deploy_pages.sh` and the published artifact.
- Supply chain: the Docker tippecanoe image and Python/npm dependencies.

Out of scope:

- Accuracy or licensing disputes about upstream data. Use the data-correction
  issue template instead.
- Vulnerabilities in third-party sites linked from the app.

## Response

Best-effort acknowledgement within seven days. There is no bug bounty.
Coordinated disclosure is preferred.
