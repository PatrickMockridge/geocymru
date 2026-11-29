// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export interface PreciousUnit {
  id: string;
  name: string;
  parent_region: string;
  region_name: string;
  commodity: string;
  deposit_model: string;
  boundary_source: string;
  boundary_basis: string;
  area_km2: number;
  recorded_oz: number | null;
  p50_oz: number | null;
  p90_oz: number | null;
  prior_only: boolean | null;
  citation_ids?: string;
}

export interface PreciousRegion {
  region_id: string;
  name: string;
  citation_ids: string;
}

export interface PreciousEstimate {
  estimate_id: string;
  scope: 'unit' | 'parent_record' | 'unallocated' | 'scenario';
  unit_id: string;
  parent_record_id: string;
  region_id: string;
  commodity: string;
  tier: string;
  recorded_oz: number;
  p10_oz: number;
  p50_oz: number;
  p90_oz: number;
  mean_oz: number;
  n_draws: number;
  method: string;
  prior_only: boolean;
  allocation_share: number;
  unallocated: boolean;
  anchors: number;
  source_variants?: string;
  assumptions: string;
  confidence: number;
  citation_ids: string;
  basis: string;
}

export interface PreciousAnchor {
  site_id: string;
  unit_id: string;
  parent_record_id: string;
  commodity: string;
  recorded_oz: number;
  period_start: number | null;
  period_end: number | null;
  quality: string;
  citation_ids: string;
}

export interface PreciousTract {
  tract_id: string;
  layer: 'geology' | 'brownfield';
  model_id: string;
  label: string;
  area_km2: number;
  threshold: number;
  capture: number;
  area_share: number;
  lift: number;
  control_capture: number;
  discrimination: string;
  calibration_status: string;
  mean_score: number;
  depth_class: string;
  citation_ids: string;
  geom_wkt?: string;
}

export interface PreciousModelEvidence {
  model: string;
  cells: number;
  mean_geology: number;
  mean_brownfield: number;
  mean_support: number;
  mean_confidence: number;
}

export interface PreciousUnitDetail {
  unit: PreciousUnit;
  region: PreciousRegion;
  estimates: PreciousEstimate[];
  anchors: PreciousAnchor[];
  tracts: PreciousTract[];
  model_evidence?: PreciousModelEvidence[];
}

export interface PreciousIndex {
  generated_at: string;
  method: string;
  regions: PreciousRegion[];
  units: PreciousUnit[];
  counts: {
    regions: number;
    units: number;
    tracts: number;
    grid_cells: number;
    site_links: number;
    anchors: number;
    estimates: number;
  };
  caveats: string[];
}

export interface PreciousSiteEstimate {
  site_id: string;
  name: string;
  unit_id: string;
  unit_name: string;
  parent_region: string;
  commodity: string;
  tier: string;
  recorded_oz: number;
  unit_p10_oz: number | null;
  unit_p50_oz: number | null;
  unit_p90_oz: number | null;
  prior_only: boolean | null;
}

export interface PreciousCitation {
  id: string;
  title: string;
  authors: string;
  year: number | null;
  publisher: string;
  url: string;
  licence: string;
  licence_url: string;
}

let indexPromise: Promise<PreciousIndex | null> | null = null;
let sitesPromise: Promise<Map<string, PreciousSiteEstimate>> | null = null;
let citationsPromise: Promise<PreciousCitation[]> | null = null;

const LEGACY_UNITS: Record<string, string> = {
  'prov:dolgellau-gold-belt': 'unit:harlech-gold',
  'prov:coed-y-brenin': 'unit:harlech-gold',
  'prov:harlech-dome': 'unit:harlech-gold',
  'prov:halkyn-minera': 'unit:ne-wales',
  'prov:anglesey-parys': 'unit:parys',
  'prov:dolaucothi': 'unit:dolaucothi',
  'prov:great-orme': 'unit:great-orme',
  'prov:llangynog': 'unit:llangynog',
  'prov:llanrwst': 'unit:llanrwst',
};

export function normalizeUnitId(id: string): string {
  return LEGACY_UNITS[id] ?? id;
}

export function unitSlug(id: string): string {
  return normalizeUnitId(id).replace(/^unit:/, '');
}

export function preciousSlug(id: string): string {
  return unitSlug(id);
}

export function loadPreciousIndex(base: string): Promise<PreciousIndex | null> {
  indexPromise ??= fetch(`${base}data/precious/index.json`)
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null);
  return indexPromise;
}

export function loadPreciousUnit(base: string, id: string): Promise<PreciousUnitDetail> {
  return fetch(`${base}data/precious/units/${unitSlug(id)}.json`).then((response) => {
    if (!response.ok) throw new Error('precious unit not found');
    return response.json() as Promise<PreciousUnitDetail>;
  });
}

export function loadPreciousSites(base: string): Promise<Map<string, PreciousSiteEstimate>> {
  if (!sitesPromise) {
    sitesPromise = fetch(`${base}data/precious/sites.geojson`)
      .then((response) => (response.ok ? response.json() : { features: [] }))
      .then((payload: { features?: { properties?: PreciousSiteEstimate }[] }) => {
        const result = new Map<string, PreciousSiteEstimate>();
        for (const feature of payload.features ?? []) {
          const properties = feature.properties;
          if (properties?.site_id) result.set(properties.site_id, properties);
        }
        return result;
      })
      .catch(() => new Map<string, PreciousSiteEstimate>());
  }
  return sitesPromise;
}

export function loadPreciousCitations(base: string): Promise<PreciousCitation[]> {
  citationsPromise ??= fetch(`${base}data/precious/citations.json`)
    .then((response) => (response.ok ? response.json() : []))
    .catch(() => []);
  return citationsPromise;
}

export function loadPreciousTracts(base: string): Promise<PreciousTract[]> {
  return fetch(`${base}data/precious/tracts.geojson`)
    .then((response) => (response.ok ? response.json() : { features: [] }))
    .then((payload: { features?: { properties?: PreciousTract }[] }) =>
      (payload.features ?? [])
        .map((feature) => feature.properties)
        .filter((value): value is PreciousTract => Boolean(value?.tract_id)),
    )
    .catch(() => []);
}

export function formatOz(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '—';
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)} Moz`;
  if (value >= 1_000) return `${Math.round(value / 1_000).toLocaleString()} koz`;
  return `${Math.round(value).toLocaleString()} oz`;
}

export function formatInterval(row: {
  p10_oz: number;
  p50_oz: number;
  p90_oz: number;
}): string {
  return `${formatOz(row.p10_oz)} – ${formatOz(row.p90_oz)} (80% interval, P10–P90)`;
}
