// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { createExpression } from '@maplibre/maplibre-gl-style-spec';
import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import {
  COMMODITY_UNIVERSE,
  DEFAULT_FILTERS,
  NO_COMMODITY,
  SITE_TYPE_UNIVERSE,
  buildSiteFilter,
  commodityKey,
  siteMatches,
  type FilterState,
  type FilterableSite,
} from './filters';

const fixtures: FilterableSite[] = [
  { site_type: 'mine_underground', commodities: ['AU'], n_sources: 2 },
  { site_type: 'mine_underground', commodities: ['COAL'], n_sources: 1 },
  { site_type: 'mine_underground', commodities: ['CO'], n_sources: 2 },
  { site_type: 'quarry', commodities: ['SLATE'], n_sources: 2 },
  { site_type: 'workings', commodities: [], n_sources: 1 },
  { site_type: 'unknown', commodities: ['PB', 'ZN'], n_sources: 1 },
];

function evaluate(filterState: FilterState, site: FilterableSite): boolean {
  const parsed = createExpression(buildSiteFilter(filterState), 'filter');
  if (parsed.result === 'error') {
    throw new Error(JSON.stringify(parsed.value));
  }
  const expression = parsed.value as {
    evaluate: (globals: unknown, feature: unknown) => unknown;
  };
  return Boolean(
    expression.evaluate(
      { zoom: 10 },
      {
        type: 1,
        properties: {
          ...site,
          commodities_key: commodityKey(site.commodities),
          district_id: site.district_id ?? 'unassigned',
          source_ids: '|minescan|',
          p_start: site.first_year ?? 0,
          p_end: site.last_year ?? 9999,
          confidence: site.confidence ?? 1,
        },
      },
    ),
  );
}

const typeSets = [
  [] as string[],
  ['mine_underground'],
  ['quarry'],
  [...SITE_TYPE_UNIVERSE],
];
const commoditySets = [
  [] as string[],
  ['AU'],
  ['COAL'],
  ['CO'],
  [NO_COMMODITY],
  ['SLATE', NO_COMMODITY],
  [...COMMODITY_UNIVERSE],
];

describe('map filter and JavaScript predicate agree', () => {
  it('matches exhaustively on small universes', () => {
    for (const types of typeSets) {
      for (const commodities of commoditySets) {
        for (const minSources of [1, 2, 3]) {
          const filterState = { ...DEFAULT_FILTERS, types, commodities, minSources };
          for (const site of fixtures) {
            expect(
              evaluate(filterState, site),
              `${site.site_type}/${site.commodities.join('+') || 'NONE'} with ${JSON.stringify(
                filterState,
              )}`,
            ).toBe(siteMatches(site, filterState));
          }
        }
      }
    }
  });

  it('matches on random filters', () => {
    fc.assert(
      fc.property(
        fc.subarray(SITE_TYPE_UNIVERSE),
        fc.subarray(COMMODITY_UNIVERSE),
        fc.integer({ min: 1, max: 3 }),
        (types, commodities, minSources) => {
          const filterState = { ...DEFAULT_FILTERS, types, commodities, minSources };
          for (const site of fixtures) {
            expect(evaluate(filterState, site)).toBe(siteMatches(site, filterState));
          }
        },
      ),
      { numRuns: 100 },
    );
  });
});
