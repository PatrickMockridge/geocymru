// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export const SITE_TYPES = [
  { id: 'mine_underground', label: 'Underground mine', colour: '#b45309' },
  { id: 'workings', label: 'Workings', colour: '#0f766e' },
  { id: 'quarry', label: 'Quarry', colour: '#475569' },
  { id: 'opencast', label: 'Opencast', colour: '#7e22ce' },
  { id: 'mineralisation', label: 'Mineralisation', colour: '#a16207' },
  { id: 'unknown', label: 'Unknown', colour: '#6b7280' },
];

export const NO_COMMODITY = 'NONE';

// Every commodity code present in the published data. Keep this list complete:
// the filter's "All" state is exactly this universe, and a completeness test
// compares it with the published search index.
export const COMMODITIES = [
  { id: 'AU', label: 'Gold', group: 'metal' },
  { id: 'AG', label: 'Silver', group: 'metal' },
  { id: 'CU', label: 'Copper', group: 'metal' },
  { id: 'PB', label: 'Lead', group: 'metal' },
  { id: 'ZN', label: 'Zinc', group: 'metal' },
  { id: 'FE', label: 'Iron', group: 'metal' },
  { id: 'MN', label: 'Manganese', group: 'metal' },
  { id: 'CO', label: 'Cobalt', group: 'metal' },
  { id: 'NI', label: 'Nickel', group: 'metal' },
  { id: 'SB', label: 'Antimony', group: 'metal' },
  { id: 'AS', label: 'Arsenic', group: 'metal' },
  { id: 'BA', label: 'Barytes', group: 'industrial' },
  { id: 'CALCITE', label: 'Calcite', group: 'industrial' },
  { id: 'COAL', label: 'Coal', group: 'industrial' },
  { id: 'SLATE', label: 'Slate', group: 'industrial' },
  { id: 'STONE', label: 'Stone', group: 'industrial' },
];

export const COMMODITY_LABELS: Record<string, string> = {
  ...Object.fromEntries(COMMODITIES.map((item) => [item.id, item.label])),
  [NO_COMMODITY]: 'No commodity (unresolved)',
};

export interface SiteFeature {
  site_id: string;
  name: string;
  site_type: string;
  status: string;
  commodities: string[];
  commodities_observed?: string[];
  commodities_inferred?: string[];
  aliases: string[];
  region: string;
  county: string;
  geology: string;
  geologyCode: string;
  first_year: number;
  last_year: number;
  n_sources: number;
  confidence: number;
  lat: number;
  lon: number;
}

function parseCommodities(value: unknown, separator: string): string[] {
  if (Array.isArray(value)) return value as string[];
  return String(value ?? '')
    .split(separator)
    .filter(Boolean);
}

export function normaliseFeature(properties: Record<string, unknown>, lon: number, lat: number): SiteFeature {
  const commodities = parseCommodities(
    properties.commodities_stated ?? properties.commodities,
    ',',
  );
  const commoditiesObserved = parseCommodities(properties.commodities_observed, ',');
  const commoditiesInferred = parseCommodities(properties.commodities_inferred, ',');
  const rawAliases = properties.aliases;
  const aliases = Array.isArray(rawAliases)
    ? (rawAliases as string[])
    : String(rawAliases ?? '').split(';').filter(Boolean);
  return {
    site_id: String(properties.site_id ?? ''),
    name: String(properties.name ?? properties.canonical_name ?? 'Unnamed site'),
    site_type: String(properties.site_type ?? 'unknown'),
    status: String(properties.status ?? 'unknown'),
    commodities,
    commodities_observed: commoditiesObserved,
    commodities_inferred: commoditiesInferred,
    aliases,
    region: String(properties.region ?? ''),
    county: String(properties.county ?? ''),
    geology: String(properties.geology ?? properties.geology_raw ?? ''),
    geologyCode: String(properties.geology_code ?? ''),
    first_year: Number(properties.first_year ?? 0),
    last_year: Number(properties.last_year ?? 0),
    n_sources: Number(properties.n_sources ?? 1),
    confidence: Number(properties.confidence ?? 0.6),
    lon,
    lat,
  };
}

export interface LegendItem {
  period: string;
  colour: string;
  count: number;
}

export interface SourceLink {
  source_id: string;
  source_record_id: string;
}

export async function loadSiteSources(base: string): Promise<Map<string, SourceLink[]>> {
  const response = await fetch(`${base}data/site_sources.csv`);
  const text = await response.text();
  const [header, ...rows] = text.trim().split('\n');
  const columns = header.split(',');
  const siteIndex = columns.indexOf('site_id');
  const sourceIndex = columns.indexOf('source_id');
  const recordIndex = columns.indexOf('source_record_id');
  const bySite = new Map<string, SourceLink[]>();
  for (const row of rows) {
    const cells = row.split(',');
    const site = cells[siteIndex];
    if (!site) continue;
    const list = bySite.get(site) ?? [];
    list.push({ source_id: cells[sourceIndex], source_record_id: cells[recordIndex] });
    bySite.set(site, list);
  }
  return bySite;
}

export function sourceUrl(link: SourceLink): string {
  if (link.source_id === 'wikidata') {
    return `https://www.wikidata.org/wiki/${link.source_record_id.replace('wikidata:', '')}`;
  }
  if (link.source_id === 'minescan') {
    return 'https://datamap.gov.wales/layers/geonode:nrw_minescan';
  }
  if (link.source_id === 'metal_mines') {
    return 'https://datamap.gov.wales/layers/geonode:nrw_metal_mines';
  }
  return 'https://datamap.gov.wales/';
}

export const SOURCE_LABELS: Record<string, string> = {
  minescan: 'MINESCAN (NRW)',
  metal_mines: 'Metal Mines (NRW)',
  wikidata: 'Wikidata',
  bgs_625k: 'BGS 1:625k',
  osm: 'OpenStreetMap',
  ohm: 'OpenHistoricalMap',
};
