export interface PreciousProvinceIndex {
  id: string;
  name: string;
  deposit_model: string;
  targets: string;
  accounting_unit: string;
  confidence: number;
  confidence_band: string;
  favourability: number;
  evidence_completeness: number;
  n_candidate_sites: number;
  n_known_au: number;
  n_known_ag: number;
  reporting_bias: string;
  crown_interest: boolean;
  p10_oz: number | null;
  p50_oz: number | null;
  p90_oz: number | null;
  recorded_oz: number | null;
  total_tier: string | null;
  prior_only: boolean | null;
}

export interface PreciousEstimate {
  estimate_id: string;
  scope: 'site' | 'province' | 'accounting_unit' | 'wales';
  site_id: string;
  province_id: string;
  accounting_unit: string;
  commodity: string;
  unit: string;
  estimate_kind: string;
  total_tier: string;
  recorded_oz: number;
  p10_oz: number;
  p50_oz: number;
  p90_oz: number;
  mean_oz: number;
  n_draws: number;
  method: string;
  prior_only: boolean;
  anchors: number;
  source_variants: string;
  assumptions: string;
  confidence: number;
  citation_ids: string;
  basis: string;
}

export interface PreciousEvidence {
  evidence_id: string;
  province_id: string;
  criterion: string;
  layer: string;
  value: number;
  value_text: string;
  present: boolean;
  weight: number;
  contribution: number;
  known: boolean;
  resolution: string;
  source_id: string;
  citation_ids: string;
  note: string;
  basis: string;
}

export interface PreciousPanelVote {
  province_id: string;
  lens_id: string;
  lens_name: string;
  deposit_model: string;
  vote: number;
  confidence: number;
  rationale: string;
  citation_ids: string;
  dissent: string;
}

export interface PreciousCluster {
  cluster_id: string;
  province_id: string;
  name: string;
  n_sites: number;
  n_small: number;
  n_recorded: number;
  recorded_fraction: number;
  data_completeness: number;
  cluster_sparsity: number;
  underreporting_score: number;
  confidence: number;
  citation_ids: string;
  geom_wkt: string;
}

export interface PreciousIndicator {
  indicator_id: string;
  province_id: string;
  kind: string;
  name: string;
  description: string;
  lon: number;
  lat: number;
  evidence_class: string;
  confidence: number;
  resolution: string;
  source_id: string;
  citation_ids: string;
  basis: string;
}

export interface PreciousFairway {
  fairway_id: string;
  province_id: string;
  name: string;
  confidence: number;
  confidence_band: string;
  favourability: number;
  depth_class: string;
  area_km2: number;
  n_known_sites: number;
  citation_ids: string;
  geom_wkt: string;
}

export interface PreciousKnownSite {
  site_id: string;
  province_id: string;
  role: string;
  target_commodity: string;
  confidence: number;
  note: string;
  name: string;
  lat: number | null;
  lon: number | null;
}

export interface PreciousDetail {
  province: PreciousProvinceIndex & {
    district_ids: string;
    host_periods: string;
    host_lithologies: string;
    n_clusters: number;
    area_km2: number;
    citation_ids: string;
    basis: string;
    method: string;
  };
  estimates: PreciousEstimate[];
  site_estimates: PreciousEstimate[];
  known_sites: PreciousKnownSite[];
  evidence: PreciousEvidence[];
  panel: PreciousPanelVote[];
  clusters: PreciousCluster[];
  indicators: PreciousIndicator[];
  fairways: PreciousFairway[];
}

export interface PreciousIndex {
  generated_at: string;
  provinces: PreciousProvinceIndex[];
  counts: {
    provinces: number;
    fairways: number;
    clusters: number;
    indicators: number;
    candidate_sites: number;
    known_sites: number;
    estimates: number;
  };
  wales_totals: {
    tier: string;
    p10_oz: number;
    p50_oz: number;
    p90_oz: number;
    recorded_oz: number;
    prior_only: boolean;
  }[];
  caveats: string[];
}

export interface PreciousSiteEstimate {
  site_id: string;
  name: string;
  province_id: string;
  role: string;
  commodity: string;
  estimate_kind: string;
  total_tier: string;
  recorded_oz: number;
  p10_oz: number;
  p50_oz: number;
  p90_oz: number;
  prior_only: boolean;
  confidence: number;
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

export function preciousSlug(id: string): string {
  return id.replace(/^prov:/, '');
}

export function loadPreciousIndex(base: string): Promise<PreciousIndex | null> {
  indexPromise ??= fetch(`${base}data/precious/index.json`)
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null);
  return indexPromise;
}

export function loadPreciousDetail(base: string, id: string): Promise<PreciousDetail> {
  return fetch(`${base}data/precious/provinces/${preciousSlug(id)}.json`).then((response) => {
    if (!response.ok) throw new Error('precious province not found');
    return response.json() as Promise<PreciousDetail>;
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
  return `${formatOz(row.p10_oz)} – ${formatOz(row.p90_oz)}`;
}
