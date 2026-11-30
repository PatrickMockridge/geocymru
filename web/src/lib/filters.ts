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
  'railways',
  'railways_heritage',
  'railways_historic',
  'railways_historical',
  'gold_targets',
  'silver_targets',
  'quarry_exposure',
];

export const SITE_TYPE_UNIVERSE: string[] = SITE_TYPES.map((type) => type.id);
export const COMMODITY_UNIVERSE: string[] = [
  ...COMMODITIES.map((commodity) => commodity.id),
  NO_COMMODITY,
];
// Keep in sync with reference/districts.yaml. The sidebar fetches the names.
export const DISTRICT_UNIVERSE: string[] = [
  'great_orme',
  'dolaucothi',
  'coed_y_brenin',
  'dolgellau_gold_belt',
  'anglesey',
  'south_wales_coalfield',
  'pembrokeshire_anthracite',
  'harlech_dome',
  'halkyn_minera',
  'snowdonia',
  'slate_belt',
  'llanharry',
  'welsh_borderland',
  'central_wales',
  'south_wales_limestone',
  'west_wales',
  'north_east_wales',
  'mid_wales',
  'unassigned',
];
export const SITE_SOURCE_UNIVERSE: string[] = ['minescan', 'metal_mines', 'wikidata'];

export type FilterState = {
  types: string[];
  commodities: string[];
  minSources: number;
  districts: string[];
  sources: string[];
  yearMin: number;
  yearMax: number;
  minConfidence: number;
};

export const DEFAULT_FILTERS: FilterState = {
  types: [...SITE_TYPE_UNIVERSE],
  commodities: [...COMMODITY_UNIVERSE],
  minSources: 1,
  districts: [...DISTRICT_UNIVERSE],
  sources: [...SITE_SOURCE_UNIVERSE],
  yearMin: 0,
  yearMax: 9999,
  minConfidence: 0,
};

/** The site fields the gate reads. */
export interface FilterableSite {
  site_type: string;
  commodities: string[];
  n_sources: number;
  district_id?: string;
  source_ids?: string[];
  first_year?: number;
  last_year?: number;
  confidence?: number;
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
  if (site.n_sources < filters.minSources) return false;
  if (!filters.districts.includes(site.district_id ?? 'unassigned')) return false;
  if (site.source_ids !== undefined) {
    const sources = Array.isArray(site.source_ids)
      ? site.source_ids
      : String(site.source_ids ?? '')
          .split('|')
          .filter(Boolean);
    if (!sources.some((source) => filters.sources.includes(source))) return false;
  }
  if ((site.first_year ?? 0) < filters.yearMin) return false;
  if ((site.last_year ?? 9999) > filters.yearMax) return false;
  if ((site.confidence ?? 0) < filters.minConfidence) return false;
  return true;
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
  const districtExpression = filters.districts.length
    ? ['in', ['get', 'district_id'], ['literal', filters.districts]]
    : ['boolean', false];
  const sourceExpression = filters.sources.length
    ? [
        'any',
        ...filters.sources.map((source) => [
          'in',
          `|${source}|`,
          ['coalesce', ['get', 'source_ids'], '||'],
        ]),
      ]
    : ['boolean', false];
  return [
    'all',
    ['>=', ['get', 'n_sources'], filters.minSources],
    ['>=', ['coalesce', ['get', 'confidence'], 0], filters.minConfidence],
    ['>=', ['coalesce', ['get', 'p_start'], 0], filters.yearMin],
    ['<=', ['coalesce', ['get', 'p_end'], 9999], filters.yearMax],
    typeExpression,
    commodityExpression,
    districtExpression,
    sourceExpression,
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
