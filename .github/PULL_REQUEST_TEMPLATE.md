## Summary

<!-- What changed and why. -->

## Checks

- [ ] `make check` passes (or the data-dependent part is noted as deferred).
- [ ] `make web-check` passes for web changes.
- [ ] `make web-e2e` passes when click, camera or URL behaviour changed.
- [ ] `mdbook build` passes when docs changed.
- [ ] No generated files are included: `data/`, `web/public/data/`, `book/`,
      `dist/`.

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

## Code of Conduct

- [ ] I agree to follow the project's
      [Code of Conduct](../CODE_OF_CONDUCT.md).
