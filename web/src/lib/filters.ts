// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * Pure filter model. The formal statement is in docs/state-model.md.
 *
 * The key property is that a filter is a positive selection: the checked set is
 * exactly the set of allowed values. An empty set allows nothing; the full
 * universe allows everything. There is no "empty means all" special case.
 */

import type { FilterSpecification } from 'maplibre-gl';
import { COMMODITIES, NO_COMMODITY, SITE_TYPES } from './data';

export { NO_COMMODITY };

export const LAYER_UNIVERSE: string[] = [
  'sites',
  'bedrock',
  'superficial',
  'faults',
  'gcr',
  'rigs',
  'districts',
  'heritage',
  'hillshade',
  'hypsometric',
  'contours',
  'wfd_rivers',
  'alluvial_gold',
  'mine_structure',
  'gold_targets',
  'silver_targets',
  'quarry_exposure',
];

export const SITE_TYPE_UNIVERSE: string[] = SITE_TYPES.map((type) => type.id);
export const COMMODITY_UNIVERSE: string[] = [
  ...COMMODITIES.map((commodity) => commodity.id),
  NO_COMMODITY,
];

export type FilterState = {
  types: string[];
  commodities: string[];
  minSources: number;
};

export const DEFAULT_FILTERS: FilterState = {
  types: [...SITE_TYPE_UNIVERSE],
  commodities: [...COMMODITY_UNIVERSE],
  minSources: 1,
};

/** The site fields the gate reads. */
export interface FilterableSite {
  site_type: string;
  commodities: string[];
  n_sources: number;
}

export function siteCommodityCodes(raw: unknown): string[] {
  if (Array.isArray(raw)) {
    return raw.filter((value): value is string => typeof value === 'string' && value.length > 0);
  }
  return String(raw ?? '')
    .split(',')
    .map((value) => value.trim())
    .filter(Boolean);
}

function commoditySet(site: FilterableSite): string[] {
  const codes = siteCommodityCodes(site.commodities);
  return codes.length ? codes : [NO_COMMODITY];
}

/** I7's JavaScript side: the same predicate as buildSiteFilter. */
export function siteMatches(site: FilterableSite, filters: FilterState): boolean {
  if (!filters.types.includes(site.site_type)) return false;
  const allowed = commoditySet(site);
  if (!allowed.some((code) => filters.commodities.includes(code))) return false;
  return site.n_sources >= filters.minSources;
}

/**
 * I7's MapLibre side. Both gates are always emitted. An empty set emits
 * `['boolean', false]`, not a missing clause, so it matches nothing.
 */
export function buildSiteFilter(filters: FilterState): FilterSpecification {
  const typeExpression = filters.types.length
    ? ['in', ['get', 'site_type'], ['literal', filters.types]]
    : ['boolean', false];
  const commodityExpression = filters.commodities.length
    ? [
        'any',
        ...filters.commodities.map((commodity) => [
          'in',
          `|${commodity}|`,
          ['coalesce', ['get', 'commodities_key'], '|NONE|'],
        ]),
      ]
    : ['boolean', false];
  return [
    'all',
    ['>=', ['get', 'n_sources'], filters.minSources],
    typeExpression,
    commodityExpression,
  ] as unknown as FilterSpecification;
}

/** The delimited property written by tiles/build.py and publish.py. */
export function commodityKey(codes: string[]): string {
  const values = [...new Set(codes.filter((code) => code && code !== NO_COMMODITY))].sort();
  return values.length ? `|${values.join('|')}|` : '|NONE|';
}

export function encodeSet(values: string[], universe: string[]): 'all' | 'none' | string {
  const set = new Set(values);
  if (set.size === 0) return 'none';
  if (universe.every((value) => set.has(value)) && set.size === universe.length) return 'all';
  return [...set].sort().join(',');
}

export function decodeSet(value: string | null, universe: string[]): string[] {
  if (value === null || value === 'all') return [...universe];
  if (value === '' || value === 'none') return [];
  const allowed = new Set(universe);
  const items = [...new Set(value.split(',').filter((item) => allowed.has(item)))];
  // An explicit list with no known ids is a stale link, not a request for none.
  return items.length ? items : [...universe];
}

export function clampMinSources(value: number): number {
  return Math.min(3, Math.max(1, Math.round(value)));
}
