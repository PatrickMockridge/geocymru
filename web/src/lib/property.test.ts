import fc from 'fast-check';
import { beforeEach, describe, expect, it } from 'vitest';
import {
  COMMODITY_UNIVERSE,
  LAYER_UNIVERSE,
  SITE_TYPE_UNIVERSE,
  DEFAULT_FILTERS,
  siteMatches,
  type FilterState,
} from './filters';
import { parseUrl, toSearchParams } from './urlState';
import { useMapStore } from '../store';

const layerRecord = fc.record(
  Object.fromEntries(LAYER_UNIVERSE.map((id) => [id, fc.boolean()])),
);

describe('filter algebra properties', () => {
  beforeEach(() => {
    useMapStore.setState(useMapStore.getInitialState(), true);
  });

  it('toggling a type twice is the identity', () => {
    fc.assert(
      fc.property(
        fc.subarray(SITE_TYPE_UNIVERSE),
        fc.constantFrom(...SITE_TYPE_UNIVERSE),
        (types, type) => {
          useMapStore.setState(
            { ...useMapStore.getState(), filters: { ...DEFAULT_FILTERS, types } },
            true,
          );
          useMapStore.getState().toggleType(type);
          useMapStore.getState().toggleType(type);
          expect(useMapStore.getState().filters.types.slice().sort()).toEqual(
            types.slice().sort(),
          );
        },
      ),
      { numRuns: 100 },
    );
  });

  it('toggling a commodity twice is the identity', () => {
    fc.assert(
      fc.property(
        fc.subarray(COMMODITY_UNIVERSE),
        fc.constantFrom(...COMMODITY_UNIVERSE),
        (commodities, commodity) => {
          useMapStore.setState(
            { ...useMapStore.getState(), filters: { ...DEFAULT_FILTERS, commodities } },
            true,
          );
          useMapStore.getState().toggleCommodity(commodity);
          useMapStore.getState().toggleCommodity(commodity);
          expect(useMapStore.getState().filters.commodities.slice().sort()).toEqual(
            commodities.slice().sort(),
          );
        },
      ),
      { numRuns: 100 },
    );
  });

  it('all types and all commodities is the top element', () => {
    const fixtures = [
      { site_type: 'mine_underground', commodities: ['AU'], n_sources: 1 },
      { site_type: 'quarry', commodities: ['SLATE'], n_sources: 1 },
      { site_type: 'workings', commodities: [], n_sources: 1 },
    ];
    const top: FilterState = {
      types: [...SITE_TYPE_UNIVERSE],
      commodities: [...COMMODITY_UNIVERSE],
      minSources: 1,
    };
    for (const site of fixtures) expect(siteMatches(site, top)).toBe(true);
  });

  it('URL round-trips theme focus and stop', () => {
    fc.assert(
      fc.property(
        fc.constantFrom('coal', 'welsh-gold', 'slate'),
        fc.integer({ min: 0, max: 20 }),
        (theme, stop) => {
          const state = {
            z: 8,
            lat: 52.4,
            lon: -3.7,
            types: [...SITE_TYPE_UNIVERSE],
            commodities: [...COMMODITY_UNIVERSE],
            minSources: 1,
            layers: null,
            query: '',
            site: null,
            district: null,
            theme,
            entity: null,
            stop,
          };
          const parsed = parseUrl(`?${toSearchParams(state)}`);
          expect(parsed.theme).toBe(theme);
          expect(parsed.stop).toBe(stop);
        },
      ),
      { numRuns: 50 },
    );
  });

  it('URL round-trips random filters and layers', () => {
    fc.assert(
      fc.property(
        fc.subarray(SITE_TYPE_UNIVERSE),
        fc.subarray(COMMODITY_UNIVERSE),
        fc.integer({ min: 1, max: 3 }),
        layerRecord,
        (types, commodities, minSources, layers) => {
          const state = {
            z: 8,
            lat: 52.4,
            lon: -3.7,
            types,
            commodities,
            minSources,
            layers,
            query: '',
            site: null,
          };
          const parsed = parseUrl(`?${toSearchParams(state)}`);
          expect(parsed.types.slice().sort()).toEqual(types.slice().sort());
          expect(parsed.commodities.slice().sort()).toEqual(commodities.slice().sort());
          expect(parsed.minSources).toBe(minSources);
          expect(parsed.layers).toEqual(layers);
        },
      ),
      { numRuns: 100 },
    );
  });
});
