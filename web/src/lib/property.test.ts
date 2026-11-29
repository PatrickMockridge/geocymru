// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import {
  COMMODITY_UNIVERSE,
  LAYER_UNIVERSE,
  SITE_TYPE_UNIVERSE,
  DEFAULT_FILTERS,
  siteMatches,
  type FilterState,
} from './filters';
import { DEFAULT_URL_MODEL, parseUrl, toSearchParams } from '../interaction/url';
import type { UiState } from '../interaction/model';
import { INITIAL_STATE, reduce } from '../interaction/reduce';

const layerRecord = fc.record(
  Object.fromEntries(LAYER_UNIVERSE.map((id) => [id, fc.boolean()])),
);

function withFilters(state: UiState, filters: FilterState): UiState {
  return { ...state, filters };
}

describe('filter algebra properties', () => {
  it('toggling a type twice is the identity', () => {
    fc.assert(
      fc.property(
        fc.subarray(SITE_TYPE_UNIVERSE),
        fc.constantFrom(...SITE_TYPE_UNIVERSE),
        (types, type) => {
          const start = withFilters(INITIAL_STATE, { ...DEFAULT_FILTERS, types });
          const once = reduce(start, { type: 'toggleType', value: type }).state;
          const twice = reduce(once, { type: 'toggleType', value: type }).state;
          expect(twice.filters.types.slice().sort()).toEqual(types.slice().sort());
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
          const start = withFilters(INITIAL_STATE, { ...DEFAULT_FILTERS, commodities });
          const once = reduce(start, { type: 'toggleCommodity', value: commodity }).state;
          const twice = reduce(once, { type: 'toggleCommodity', value: commodity }).state;
          expect(twice.filters.commodities.slice().sort()).toEqual(commodities.slice().sort());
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
      ...DEFAULT_FILTERS,
      types: [...SITE_TYPE_UNIVERSE],
      commodities: [...COMMODITY_UNIVERSE],
    };
    for (const site of fixtures) expect(siteMatches(site, top)).toBe(true);
  });

  it('URL round-trips theme focus and stop', () => {
    fc.assert(
      fc.property(
        fc.constantFrom('coal', 'welsh-gold', 'slate'),
        fc.integer({ min: 0, max: 20 }),
        (theme, stop) => {
          const model = {
            ...DEFAULT_URL_MODEL,
            view: { z: 8, lat: 52.4, lon: -3.7 },
            focus: { kind: 'theme' as const, id: theme, stop },
          };
          const parsed = parseUrl(`?${toSearchParams(model)}`);
          expect(parsed.focus).toEqual(model.focus);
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
          const model = {
            ...DEFAULT_URL_MODEL,
            view: { z: 8, lat: 52.4, lon: -3.7 },
            filters: { ...DEFAULT_FILTERS, types, commodities, minSources },
            layers,
          };
          const parsed = parseUrl(`?${toSearchParams(model)}`);
          expect(parsed.filters.types.slice().sort()).toEqual(types.slice().sort());
          expect(parsed.filters.commodities.slice().sort()).toEqual(commodities.slice().sort());
          expect(parsed.filters.minSources).toBe(minSources);
          expect(parsed.layers).toEqual(layers);
        },
      ),
      { numRuns: 100 },
    );
  });

  it('layer defaults preserve explicit overrides idempotently', () => {
    const defaults = reduce(INITIAL_STATE, {
      type: 'setLayerDefaults',
      layers: [
        { id: 'sites', default: true },
        { id: 'bedrock', default: false },
      ],
    }).state;
    const toggled = reduce(defaults, { type: 'toggleLayer', id: 'bedrock' }).state;
    const again = reduce(toggled, {
      type: 'setLayerDefaults',
      layers: [
        { id: 'sites', default: true },
        { id: 'bedrock', default: false },
      ],
    }).state;
    expect(again.layers.visibility.sites).toBe(true);
    expect(again.layers.visibility.bedrock).toBe(true);
  });
});
