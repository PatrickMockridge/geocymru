## Summary

<!-- What changed and why. -->

## Checks

- [ ] `make ci` passes (the data-free gate CI runs).
- [ ] `make check` passes, or the data-dependent validation is noted as
      deferred.
- [ ] `make web-check` passes for web changes.
- [ ] `make web-e2e` passes when click, camera or URL behaviour changed.
- [ ] `make docs` passes when docs changed.
- [ ] No generated files are included: `data/`, `web/public/data/`,
      `web/public/docs/`, `book/`, `dist/`.

## Documentation checklist

Required when `docs/` changed.

- [ ] User chapters are in `docs/user/` and listed in `docs/SUMMARY.md`.
- [ ] No internal review or audit paper was added under `docs/`; those belong
      in `docs-internal/`.
- [ ] User pages do not hard-code data counts or copy full tool/download
      tables.
- [ ] `uv run pytest tests/test_docs.py` passes.

## Data and licence impact

- [ ] No new source, or the source is registered in `config/sources.yaml`
      with a licence lane, attribution and licence URL.
- [ ] No data was relicensed, and no OSM, coal-tip, Mindat or BGS premium
      content was merged into an open collection.
- [ ] `config/expected_counts.yaml` was updated deliberately, with the reason
      stated, if a count changed.

## Rendering checklist

Required when `web/src/map`, `web/src/interaction`, `config/layers.yaml`, the
`layers.json` writer, tiles or terrain changed.

- [ ] I read `docs/rendering-standard.md`.
- [ ] New layer ids are registered in `web/src/map/layerPlan.ts` and
      `web/src/interaction/registry.ts`.
- [ ] New actions update `contracts.ts`, labels, legend and conformance tests.
- [ ] No MapLibre mutation was added outside `web/src/map/map.ts`.

## Release and headers

- [ ] New or changed first-party source files carry the SPDX header
      (`make test` runs `tests/test_spdx.py`).
- [ ] `CHANGELOG.md` is updated for a notable change.
- [ ] `AUTHORS.md` is updated if a new copyright holder or contributor is
      added.

## Code of Conduct

- [ ] I agree to follow the project's
      [Code of Conduct](../CODE_OF_CONDUCT.md).
