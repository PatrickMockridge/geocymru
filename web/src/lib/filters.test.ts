// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import {
  COMMODITY_UNIVERSE,
  DEFAULT_FILTERS,
  NO_COMMODITY,
  SITE_TYPE_UNIVERSE,
  buildSiteFilter,
  commodityKey,
  decodeSet,
  encodeSet,
  siteMatches,
  type FilterState,
  type FilterableSite,
} from './filters';

const gold: FilterableSite = {
  site_type: 'mine_underground',
  commodities: ['AU'],
  n_sources: 2,
};
const coal: FilterableSite = {
  site_type: 'mine_underground',
  commodities: ['COAL'],
  n_sources: 1,
};
const cobalt: FilterableSite = { site_type: 'mine_underground', commodities: ['CO'], n_sources: 2 };
const slateQuarry: FilterableSite = { site_type: 'quarry', commodities: ['SLATE'], n_sources: 2 };
const unresolved: FilterableSite = { site_type: 'workings', commodities: [], n_sources: 1 };
const fixtures = [gold, coal, cobalt, slateQuarry, unresolved];

function filters(overrides: Partial<FilterState>): FilterState {
  return { ...DEFAULT_FILTERS, ...overrides };
}

describe('siteMatches', () => {
  it('shows nothing when no site types are selected', () => {
    for (const site of fixtures) {
      expect(siteMatches(site, filters({ types: [] }))).toBe(false);
    }
  });

  it('shows every site when all site types are selected', () => {
    for (const site of fixtures) {
      expect(siteMatches(site, filters({ types: [...SITE_TYPE_UNIVERSE] }))).toBe(true);
    }
  });

  it('shows nothing when no commodities are selected', () => {
    for (const site of fixtures) {
      expect(siteMatches(site, filters({ commodities: [] }))).toBe(false);
    }
  });

  it('shows every site, including unresolved, when all commodities are selected', () => {
    for (const site of fixtures) {
      expect(siteMatches(site, filters({ commodities: [...COMMODITY_UNIVERSE] }))).toBe(true);
    }
  });

  it('selects exactly the chosen commodity', () => {
    expect(siteMatches(coal, filters({ commodities: ['COAL'] }))).toBe(true);
    expect(siteMatches(cobalt, filters({ commodities: ['COAL'] }))).toBe(false);
    expect(siteMatches(cobalt, filters({ commodities: ['CO'] }))).toBe(true);
    expect(siteMatches(coal, filters({ commodities: ['CO'] }))).toBe(false);
  });

  it('applies district, source, year and confidence gates', () => {
    const dated: FilterableSite = {
      ...gold,
      district_id: 'central_wales',
      source_ids: ['minescan'],
      first_year: 1850,
      last_year: 1900,
      confidence: 0.8,
    };
    expect(siteMatches(dated, filters({ districts: ['central_wales'] }))).toBe(true);
    expect(siteMatches(dated, filters({ districts: ['anglesey'] }))).toBe(false);
    expect(siteMatches(dated, filters({ sources: ['minescan'] }))).toBe(true);
    expect(siteMatches(dated, filters({ sources: ['wikidata'] }))).toBe(false);
    expect(siteMatches(dated, filters({ yearMin: 1800, yearMax: 1900 }))).toBe(true);
    expect(siteMatches(dated, filters({ yearMin: 1901 }))).toBe(false);
    expect(siteMatches(dated, filters({ minConfidence: 0.7 }))).toBe(true);
    expect(siteMatches(dated, filters({ minConfidence: 0.9 }))).toBe(false);
  });

  it('selects unresolved sites only with NONE', () => {
    expect(siteMatches(unresolved, filters({ commodities: [NO_COMMODITY] }))).toBe(true);
    expect(siteMatches(gold, filters({ commodities: [NO_COMMODITY] }))).toBe(false);
  });

  it('applies the source threshold', () => {
    expect(siteMatches(coal, filters({ minSources: 2 }))).toBe(false);
    expect(siteMatches(gold, filters({ minSources: 2 }))).toBe(true);
  });
});

describe('buildSiteFilter', () => {
  it('emits an impossible clause for an empty set', () => {
    expect(JSON.stringify(buildSiteFilter(filters({ types: [] })))).toContain('"boolean",false');
    expect(JSON.stringify(buildSiteFilter(filters({ commodities: [] })))).toContain(
      '"boolean",false',
    );
  });

  it('emits the full universe for All', () => {
    const expression = JSON.stringify(buildSiteFilter(DEFAULT_FILTERS));
    for (const type of SITE_TYPE_UNIVERSE) expect(expression).toContain(type);
    for (const commodity of COMMODITY_UNIVERSE) expect(expression).toContain(commodity);
  });
});

describe('commodity key', () => {
  it('uses a NONE sentinel for an empty record', () => {
    expect(commodityKey([])).toBe('|NONE|');
  });

  it('delimits codes so CO does not match COAL', () => {
    expect(commodityKey(['COAL'])).toBe('|COAL|');
    expect('|COAL|'.includes('|CO|')).toBe(false);
    expect(commodityKey(['CO', 'COAL'])).toBe('|CO|COAL|');
  });
});

describe('set encoding', () => {
  it('distinguishes all, none and a subset', () => {
    expect(encodeSet([...SITE_TYPE_UNIVERSE], SITE_TYPE_UNIVERSE)).toBe('all');
    expect(encodeSet([], SITE_TYPE_UNIVERSE)).toBe('none');
    expect(encodeSet(['quarry', 'workings'], SITE_TYPE_UNIVERSE)).toBe('quarry,workings');
    expect(decodeSet('all', SITE_TYPE_UNIVERSE)).toEqual(SITE_TYPE_UNIVERSE);
    expect(decodeSet('none', SITE_TYPE_UNIVERSE)).toEqual([]);
    expect(decodeSet(null, SITE_TYPE_UNIVERSE)).toEqual(SITE_TYPE_UNIVERSE);
  });
});

describe('universe completeness', () => {
  it('covers every published site type and commodity', () => {
    const path = 'public/data/search-index.json';
    if (!existsSync(path)) {
      console.warn('search-index.json absent; run `make data` to enable this check');
      return;
    }
    const index = JSON.parse(readFileSync(path, 'utf8')) as { t: string; c: string[] }[];
    const types = new Set(SITE_TYPE_UNIVERSE);
    const commodities = new Set(COMMODITY_UNIVERSE);
    for (const entry of index) {
      expect(types.has(entry.t), `unknown site type ${entry.t}`).toBe(true);
      for (const code of entry.c) {
        expect(commodities.has(code), `unknown commodity ${code}`).toBe(true);
      }
    }
  });
});
