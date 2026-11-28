.PHONY: sync lint typecheck test check data web web-check web-e2e check-all clean corpus-fetch tenure-refresh

sync:
	uv sync --all-groups

lint:
	uv run ruff check src tests

typecheck:
	uv run pyright

test:
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run pytest

check: lint typecheck test validate

validate:
	uv run geocymru validate

data: sync
	uv run geocymru ingest --source all
	uv run geocymru normalize
	uv run geocymru geology
	uv run geocymru designations
	uv run geocymru catchments
	uv run geocymru rivers
	uv run geocymru nmrw
	uv run geocymru resolve
	uv run geocymru lidar
	uv run geocymru terrain
	uv run geocymru infer
	uv run geocymru precious
	uv run geocymru history
	uv run geocymru tenure
	uv run geocymru corpus-index
	uv run geocymru build
	uv run geocymru tiles
	uv run geocymru publish
	uv run geocymru validate

web:
	cd web && npm run build

web-check:
	cd web && npm run gate:ui

web-e2e:
	cd web && npm run gate:e2e

corpus-fetch:
	uv run geocymru corpus-fetch

tenure-refresh:
	uv run geocymru tenure-refresh

check-all: check web-check web-e2e web

clean:
	rm -rf data reports .cache web/dist
