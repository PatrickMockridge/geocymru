// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { normaliseFeature } from '../lib/data';
import type {
  Action,
  FeatureHit,
  FeatureKind,
  InfoPopover,
  LonLat,
  RecordLink,
} from './model';

export const MAP_LAYER_IDS = [
  'sites-circles',
  'sites-labels',
  'districts-fill',
  'districts-line',
  'districts-label',
  'heritage-points',
  'geo-bedrock-fill',
  'geo-bedrock-line',
  'geo-superficial-fill',
  'geo-superficial-line',
  'geo-faults-line',
  'geo-faults-hit',
  'geo-gcr-fill',
  'geo-gcr-line',
  'geo-gcr-symbol',
  'geo-rigs-fill',
  'geo-rigs-line',
  'geo-rigs-symbol',
  'precious-units-fill',
  'precious-units-line',
  'precious-tracts-geology-fill',
  'precious-tracts-geology-line',
  'precious-tracts-brownfield-fill',
  'precious-tracts-brownfield-line',
  'precious-sites-circles',
  'precious-sites-symbol',
  'precious-targets-fill',
  'precious-targets-line',
  'history-focus-circles',
  'history-focus-labels',
  'history-site-highlight',
  'selection-site-halo',
  'selection-district-halo',
  'selection-unit-halo',
  'hillshade-raster',
  'hypsometric-raster',
  'geo-contours-line',
  'geo-wfd_rivers-line',
  'geo-alluvial_gold-line',
  'geo-alluvial_gold-hit',
  'geo-mine_structure-line',
  'geo-mine_structure-hit',
  'geo-railways-line',
  'geo-railways-hit',
  'geo-railways_heritage-line',
  'geo-railways_heritage-hit',
  'geo-railways_historic-line',
  'geo-railways_historic-hit',
  'geo-railways_historical-line',
  'geo-railways_historical-hit',
] as const;

export type MapLayerId = (typeof MAP_LAYER_IDS)[number];

/** Every rendered point mark. Area fills and lines are deliberately absent. */
export const PIN_LAYER_IDS = [
  'sites-circles',
  'sites-labels',
  'precious-sites-circles',
  'precious-sites-symbol',
  'history-focus-circles',
  'history-focus-labels',
  'heritage-points',
  'geo-gcr-symbol',
  'geo-rigs-symbol',
] as const satisfies readonly MapLayerId[];

export function isPinLayer(layerId: string): boolean {
  return (PIN_LAYER_IDS as readonly string[]).includes(layerId);
}

export type LegendRef = {
  readonly group: string;
  readonly label: string;
  readonly shape: 'circle' | 'diamond' | 'square' | 'triangle' | 'outline' | 'line';
  readonly colour: string;
};

export type FeatureSpec =
  | {
      readonly kind: FeatureKind;
      readonly click: 'select';
      readonly layers: readonly MapLayerId[];
      readonly cursor: 'pointer';
      readonly toAction: (hit: FeatureHit) => Action;
      readonly legend: LegendRef;
    }
  | {
      readonly kind: FeatureKind;
      readonly click: 'info';
      readonly layers: readonly MapLayerId[];
      readonly cursor: 'help';
      readonly toPopover: (hit: FeatureHit) => InfoPopover;
      readonly legend: LegendRef;
    }
  | {
      readonly kind: FeatureKind;
      readonly click: 'none';
      readonly layers: readonly MapLayerId[];
      readonly cursor: 'default';
      readonly legend: null;
    };

export const LAYER_KIND: Record<MapLayerId, FeatureKind | 'decorative'> = {
  'sites-circles': 'site',
  'sites-labels': 'site',
  'districts-fill': 'district',
  'districts-line': 'district',
  'districts-label': 'district',
  'heritage-points': 'heritage',
  'geo-bedrock-fill': 'bedrock',
  'geo-bedrock-line': 'bedrock',
  'geo-superficial-fill': 'superficial',
  'geo-superficial-line': 'superficial',
  'geo-faults-line': 'fault',
  'geo-faults-hit': 'fault',
  'geo-gcr-fill': 'geosite-gcr',
  'geo-gcr-line': 'geosite-gcr',
  'geo-gcr-symbol': 'geosite-gcr',
  'geo-rigs-fill': 'geosite-rigs',
  'geo-rigs-line': 'geosite-rigs',
  'geo-rigs-symbol': 'geosite-rigs',
  'precious-units-fill': 'precious-unit',
  'precious-units-line': 'precious-unit',
  'precious-tracts-geology-fill': 'tract',
  'precious-tracts-geology-line': 'tract',
  'precious-tracts-brownfield-fill': 'tract',
  'precious-tracts-brownfield-line': 'tract',
  'precious-targets-fill': 'precious-target',
  'precious-targets-line': 'precious-target',
  'precious-sites-circles': 'precious-site',
  'precious-sites-symbol': 'precious-site',
  'history-focus-circles': 'history-stop',
  'history-focus-labels': 'history-stop',
  'history-site-highlight': 'decorative',
  'selection-site-halo': 'decorative',
  'selection-district-halo': 'decorative',
  'selection-unit-halo': 'decorative',
  'hillshade-raster': 'decorative',
  'hypsometric-raster': 'decorative',
  'geo-contours-line': 'decorative',
  'geo-wfd_rivers-line': 'decorative',
  'geo-alluvial_gold-line': 'alluvial-reach',
  'geo-alluvial_gold-hit': 'alluvial-reach',
  'geo-mine_structure-line': 'mine-trend',
  'geo-mine_structure-hit': 'mine-trend',
  'geo-railways-line': 'railway-line',
  'geo-railways-hit': 'railway-line',
  'geo-railways_heritage-line': 'railway-line',
  'geo-railways_heritage-hit': 'railway-line',
  'geo-railways_historic-line': 'railway-line',
  'geo-railways_historic-hit': 'railway-line',
  'geo-railways_historical-line': 'railway-line',
  'geo-railways_historical-hit': 'railway-line',
};

export const CLICK_PRIORITY: readonly FeatureKind[] = [
  'history-stop',
  'precious-site',
  'site',
  'heritage',
  'geosite-gcr',
  'geosite-rigs',
  'fault',
  'railway-line',
  'alluvial-reach',
  'mine-trend',
  'district',
  'precious-unit',
  'tract',
  'precious-target',
  'superficial',
  'bedrock',
];

function text(value: unknown, fallback = ''): string {
  return String(value ?? fallback);
}

function stableValue(value: unknown): string {
  if (Array.isArray(value)) return value.map((item) => stableValue(item)).join(',');
  if (value === null || value === undefined) return '';
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return Object.keys(record)
      .sort()
      .map((key) => `${key}=${stableValue(record[key])}`)
      .join(';');
  }
  return String(value);
}

function fallbackKey(properties: Readonly<Record<string, unknown>>): string {
  return Object.keys(properties)
    .sort()
    .map((key) => `${key}=${stableValue(properties[key])}`)
    .join('|');
}

function nprnFromUrl(value: string): string {
  const match = /\/site\/(\d+)/.exec(value);
  return match ? match[1] : '';
}

/** Stable identity for one rendered record, independent of query order. */
export function recordKey(
  kind: FeatureKind,
  properties: Readonly<Record<string, unknown>>,
): string {
  const fallback = fallbackKey(properties);
  if (kind === 'site' || kind === 'precious-site') {
    return `site:${text(properties.site_id) || fallback}`;
  }
  if (kind === 'history-stop') {
    const theme = text(properties.theme_id);
    if (!theme) return '';
    return `history:${theme}:${text(properties.stop_index ?? properties.index, '0')}`;
  }
  if (kind === 'heritage') {
    const nprn = text(properties.nprn) || nprnFromUrl(text(properties.url));
    return `heritage:${nprn || fallback}`;
  }
  if (kind === 'geosite-gcr' || kind === 'geosite-rigs') {
    return `${kind}:${text(properties.ref ?? properties.id) || fallback}`;
  }
  if (kind === 'district') {
    return `district:${text(properties.district_id ?? properties.id) || fallback}`;
  }
  if (kind === 'precious-unit') {
    return `unit:${text(properties.id ?? properties.unit_id) || fallback}`;
  }
  if (kind === 'tract') {
    return `tract:${
      text(properties.tract_id ?? properties.model_id ?? properties.label) || fallback
    }`;
  }
  if (kind === 'precious-target') {
    return `target:${text(properties.target_id ?? properties.label) || fallback}`;
  }
  if (kind === 'alluvial-reach') {
    const wbid = text(properties.wbid);
    if (!wbid) return '';
    return `reach:${wbid}`;
  }
  if (kind === 'mine-trend') {
    const cluster = text(properties.cluster_id);
    if (!cluster) return '';
    return `trend:${cluster}`;
  }
  if (kind === 'railway-line') {
    const sourceRecord = text(properties.source_record_id);
    if (sourceRecord) return `railway:${sourceRecord}`;
    const osm = text(properties.osm_id);
    return osm ? `railway:${osm}` : '';
  }
  return `${kind}:${fallback}`;
}

function recordLink(label: string, href: string): RecordLink {
  return { label, href, external: true };
}

function datasetLink(kind: FeatureKind, properties: Record<string, unknown>): RecordLink {
  const own = text(properties.url);
  if (own) return recordLink('View record', own);
  switch (kind) {
    case 'heritage':
      return recordLink('View Coflein record', 'https://coflein.gov.uk/');
    case 'geosite-gcr':
    case 'geosite-rigs':
      return recordLink('View designation dataset', 'https://datamap.gov.wales/');
    case 'bedrock':
    case 'superficial':
    case 'fault':
      return recordLink('View BGS dataset', 'https://www.bgs.ac.uk/datasets/bgs-geology/');
    case 'tract':
      return recordLink(
        'View screening dataset',
        'https://github.com/PatrickMockridge/geocymru',
      );
    case 'railway-line': {
      const ohmUrl = text(properties.ohm_url);
      if (ohmUrl) return recordLink('View on OpenHistoricalMap', ohmUrl);
      const osmId = text(properties.osm_id);
      return recordLink(
        'View on OpenStreetMap',
        text(properties.osm_url) ||
          (osmId
            ? `https://www.openstreetmap.org/way/${osmId}`
            : 'https://www.openstreetmap.org/copyright'),
      );
    }
    default:
      return recordLink('View dataset', 'https://datamap.gov.wales/');
  }
}

function popover(
  kind: FeatureKind,
  hit: FeatureHit,
  title: string,
  subtitle: string | null,
  rows: { label: string; value: string }[],
): InfoPopover {
  const properties = hit.properties;
  return {
    id: recordKey(kind, properties) || `${kind}:${title}`,
    lngLat: hit.lngLat,
    title,
    subtitle,
    rows: rows.filter((row) => row.value.length > 0),
    record: datasetLink(kind, properties),
  };
}

export const FEATURE_SPECS: { readonly [K in FeatureKind]: FeatureSpec & { kind: K } } = {
  site: {
    kind: 'site',
    click: 'select',
    layers: ['sites-circles', 'sites-labels'],
    cursor: 'pointer',
    toAction: (hit) => ({
      type: 'openSite',
      site: normaliseFeature({ ...hit.properties }, hit.lngLat[0], hit.lngLat[1]),
    }),
    legend: { group: 'marks', label: 'Mine, quarry or working', shape: 'circle', colour: '#b45309' },
  },
  district: {
    kind: 'district',
    click: 'select',
    layers: ['districts-fill', 'districts-line', 'districts-label'],
    cursor: 'pointer',
    toAction: (hit) => ({
      type: 'openDistrict',
      districtId: text(hit.properties.district_id ?? hit.properties.id),
    }),
    legend: { group: 'marks', label: 'Mining district', shape: 'outline', colour: '#a16207' },
  },
  'precious-unit': {
    kind: 'precious-unit',
    click: 'select',
    layers: ['precious-units-fill', 'precious-units-line'],
    cursor: 'pointer',
    toAction: (hit) => ({
      type: 'openUnit',
      unitId: text(hit.properties.id ?? hit.properties.unit_id),
    }),
    legend: { group: 'marks', label: 'Precious-metal unit', shape: 'outline', colour: '#475569' },
  },
  'precious-site': {
    kind: 'precious-site',
    click: 'select',
    layers: ['precious-sites-circles', 'precious-sites-symbol'],
    cursor: 'pointer',
    toAction: (hit) => ({ type: 'openSiteRef', siteId: text(hit.properties.site_id) }),
    legend: { group: 'marks', label: 'Precious-metal occurrence', shape: 'diamond', colour: '#d97706' },
  },
  'history-stop': {
    kind: 'history-stop',
    click: 'select',
    layers: ['history-focus-circles', 'history-focus-labels'],
    cursor: 'pointer',
    toAction: (hit) => ({
      type: 'openStop',
      themeId: text(hit.properties.theme_id),
      stopIndex: Number(hit.properties.stop_index ?? 0),
    }),
    legend: { group: 'marks', label: 'History stop', shape: 'diamond', colour: '#0f766e' },
  },
  heritage: {
    kind: 'heritage',
    click: 'info',
    layers: ['heritage-points'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'heritage',
        hit,
        text(hit.properties.name, 'Heritage feature'),
        [text(hit.properties.site_type), text(hit.properties.period)].filter(Boolean).join(' · ') ||
          null,
        [
          { label: 'Type', value: text(hit.properties.site_type) },
          { label: 'Period', value: text(hit.properties.period) },
          { label: 'Evidence', value: text(hit.properties.evidence) },
          {
            label: 'Reference',
            value: text(hit.properties.nprn) || nprnFromUrl(text(hit.properties.url)),
          },
        ],
      ),
    legend: { group: 'marks', label: 'Heritage feature', shape: 'square', colour: '#111827' },
  },
  'geosite-gcr': {
    kind: 'geosite-gcr',
    click: 'info',
    layers: ['geo-gcr-fill', 'geo-gcr-line', 'geo-gcr-symbol'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'geosite-gcr',
        hit,
        text(hit.properties.name, 'GCR geosite'),
        text(hit.properties.block) || null,
        [
          { label: 'Type', value: 'Geological Conservation Review site' },
          { label: 'Block', value: text(hit.properties.block) },
          { label: 'Authority', value: text(hit.properties.authority) },
          { label: 'Area', value: text(hit.properties.area_ha) && `${text(hit.properties.area_ha)} ha` },
          { label: 'Reference', value: text(hit.properties.ref) },
        ],
      ),
    legend: { group: 'marks', label: 'GCR geosite', shape: 'triangle', colour: '#1d4ed8' },
  },
  'geosite-rigs': {
    kind: 'geosite-rigs',
    click: 'info',
    layers: ['geo-rigs-fill', 'geo-rigs-line', 'geo-rigs-symbol'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'geosite-rigs',
        hit,
        text(hit.properties.name, 'RIGS geosite'),
        text(hit.properties.block) || null,
        [
          { label: 'Type', value: 'Regionally Important Geodiversity Site' },
          { label: 'Block', value: text(hit.properties.block) },
          { label: 'Authority', value: text(hit.properties.authority) },
          { label: 'Reference', value: text(hit.properties.ref) },
        ],
      ),
    legend: { group: 'marks', label: 'RIGS geosite', shape: 'triangle', colour: '#7e22ce' },
  },
  tract: {
    kind: 'tract',
    click: 'info',
    layers: [
      'precious-tracts-geology-fill',
      'precious-tracts-geology-line',
      'precious-tracts-brownfield-fill',
      'precious-tracts-brownfield-line',
    ],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'tract',
        hit,
        text(hit.properties.label ?? hit.properties.model_id, 'Screening tract'),
        text(hit.properties.layer) || null,
        [
          { label: 'Capture', value: text(hit.properties.capture) },
          { label: 'Area share', value: text(hit.properties.area_share) },
          { label: 'Calibration', value: text(hit.properties.calibration_status) },
        ],
      ),
    legend: { group: 'marks', label: 'Screening tract', shape: 'outline', colour: '#b45309' },
  },
  'precious-target': {
    kind: 'precious-target',
    click: 'info',
    layers: ['precious-targets-fill', 'precious-targets-line'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'precious-target',
        hit,
        text(hit.properties.label, 'Target synthesis'),
        `${text(hit.properties.synthesis)} synthesis`,
        [
          { label: 'Score', value: text(hit.properties.score) },
          { label: 'Geology', value: text(hit.properties.score_geology) },
          { label: 'Evidence', value: text(hit.properties.score_evidence) },
          { label: 'Support', value: text(hit.properties.score_support) },
          { label: 'Calibration', value: text(hit.properties.calibration_status) },
          { label: 'Rank', value: text(hit.properties.rank) },
          { label: 'Caveat', value: text(hit.properties.caveats) },
        ],
      ),
    legend: { group: 'marks', label: 'Target synthesis', shape: 'outline', colour: '#d97706' },
  },
  'alluvial-reach': {
    kind: 'alluvial-reach',
    click: 'select',
    layers: ['geo-alluvial_gold-line', 'geo-alluvial_gold-hit'],
    cursor: 'pointer',
    toAction: (hit) => ({ type: 'openReach', wbid: text(hit.properties.wbid) }),
    legend: { group: 'marks', label: 'Alluvial gold estimate', shape: 'line', colour: '#7a5c00' },
  },
  'mine-trend': {
    kind: 'mine-trend',
    click: 'info',
    layers: ['geo-mine_structure-line', 'geo-mine_structure-hit'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'mine-trend',
        hit,
        text(hit.properties.name, 'Interpreted mine trend'),
        `${text(hit.properties.n_sites, '?')} sites · ${
          text(hit.properties.n_anchors, '?')
        } anchors`,
        [
          { label: 'Dominant commodity', value: text(hit.properties.dominant_commodity) },
          {
            label: 'Strike',
            value: text(hit.properties.strike_deg)
              ? `${text(hit.properties.strike_deg)}°`
              : '',
          },
          { label: 'Linearity', value: text(hit.properties.linearity) },
          { label: 'Fault alignment', value: text(hit.properties.fault_alignment) },
          { label: 'Cluster confidence', value: text(hit.properties.confidence) },
          { label: 'Trend confidence', value: text(hit.properties.trend_confidence) },
          { label: 'Length', value: text(hit.properties.length_km) },
          { label: 'Width', value: text(hit.properties.width_km) },
          { label: 'Valley share', value: text(hit.properties.valley_share) },
          {
            label: 'Caveat',
            value: 'Alignment of recorded workings and mapped faults, not a vein or resource.',
          },
          { label: 'Basis', value: text(hit.properties.basis) },
        ],
      ),
    legend: {
      group: 'marks',
      label: 'Interpreted mine trend',
      shape: 'line',
      colour: '#8b5e34',
    },
  },
  'railway-line': {
    kind: 'railway-line',
    click: 'info',
    layers: [
      'geo-railways-line',
      'geo-railways-hit',
      'geo-railways_heritage-line',
      'geo-railways_heritage-hit',
      'geo-railways_historic-line',
      'geo-railways_historic-hit',
      'geo-railways_historical-line',
      'geo-railways_historical-hit',
    ],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'railway-line',
        hit,
        text(hit.properties.label ?? hit.properties.name) || 'Railway line',
        [text(hit.properties.status_label), text(hit.properties.gauge_label)]
          .filter(Boolean)
          .join(' · ') || null,
        [
          { label: 'Status', value: text(hit.properties.status_label) },
          { label: 'Class', value: text(hit.properties.railway_class) },
          { label: 'Era', value: text(hit.properties.era_label) },
          { label: 'Gauge', value: text(hit.properties.gauge_label) },
          { label: 'Opened', value: text(hit.properties.start_date) },
          { label: 'Closed', value: text(hit.properties.end_date) },
          { label: 'Usage', value: text(hit.properties.usage) },
          { label: 'Operator', value: text(hit.properties.operator) },
          { label: 'Owner', value: text(hit.properties.owner) },
          {
            label: 'Mapped length',
            value: text(hit.properties.length_km)
              ? `${text(hit.properties.length_km)} km`
              : '',
          },
          { label: 'Licence', value: text(hit.properties.licence) },
          {
            label: 'Caveat',
            value: text(hit.properties.ohm_url)
              ? 'OpenHistoricalMap dated reconstruction; coverage is incomplete and dates are source-tagged.'
              : 'OpenStreetMap alignment; closed and industrial lines are mapped where OSM records them. Not a complete historical reconstruction.',
          },
        ],
      ),
    legend: {
      group: 'marks',
      label: 'Railway line',
      shape: 'line',
      colour: '#334155',
    },
  },
  bedrock: {
    kind: 'bedrock',
    click: 'info',
    layers: ['geo-bedrock-fill', 'geo-bedrock-line'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'bedrock',
        hit,
        text(hit.properties.BASE_TERM, 'Bedrock unit'),
        text(hit.properties.PERIOD_TYPE ?? hit.properties.PERIOD) || null,
        [
          { label: 'Lithology', value: text(hit.properties.LITHOLOGY) },
          { label: 'Process', value: text(hit.properties.PROCESS) },
        ],
      ),
    legend: { group: 'marks', label: 'Bedrock', shape: 'outline', colour: '#cbbf9f' },
  },
  superficial: {
    kind: 'superficial',
    click: 'info',
    layers: ['geo-superficial-fill', 'geo-superficial-line'],
    cursor: 'help',
    toPopover: (hit) =>
      popover(
        'superficial',
        hit,
        text(hit.properties.LEGEND_DESCRIPTION, 'Superficial deposit'),
        text(hit.properties.ENVIRONMENT) || null,
        [{ label: 'Process', value: text(hit.properties.PROCESS) }],
      ),
    legend: { group: 'marks', label: 'Superficial deposit', shape: 'outline', colour: '#cbbf9f' },
  },
  fault: {
    kind: 'fault',
    click: 'info',
    layers: ['geo-faults-line', 'geo-faults-hit'],
    cursor: 'help',
    toPopover: (hit) =>
      popover('fault', hit, 'Mapped fault', null, [
        { label: 'Type', value: text(hit.properties.Fault_type) },
      ]),
    legend: { group: 'marks', label: 'Fault', shape: 'line', colour: '#3f3528' },
  },
};

export function clickableLayerIds(): readonly MapLayerId[] {
  return MAP_LAYER_IDS.filter((id) => LAYER_KIND[id] !== 'decorative');
}

export interface RenderedFeature {
  readonly layer: { readonly id: string };
  readonly properties: Readonly<Record<string, unknown>> | null;
}

/** Pick one feature by declared priority, independent of MapLibre result order. */
export function arbitrate(
  features: readonly RenderedFeature[],
  lngLat: LonLat,
): FeatureHit | null {
  const rank = new Map<FeatureKind, number>(CLICK_PRIORITY.map((kind, index) => [kind, index]));
  let best: {
    kind: FeatureKind;
    layerId: string;
    properties: Record<string, unknown>;
    rank: number;
    key: string;
  } | null = null;
  for (const feature of features) {
    const layerId = feature.layer.id as MapLayerId;
    const kind = LAYER_KIND[layerId];
    if (!kind || kind === 'decorative') continue;
    const priority = rank.get(kind);
    if (priority === undefined) continue;
    const properties = { ...(feature.properties ?? {}) };
    const key = recordKey(kind, properties);
    if (best !== null && (priority > best.rank || (priority === best.rank && key >= best.key))) {
      continue;
    }
    best = { kind, layerId, properties, rank: priority, key };
  }
  return best
    ? { kind: best.kind, layerId: best.layerId, properties: best.properties, lngLat }
    : null;
}

export function actionForHit(hit: FeatureHit): Action {
  return { type: 'mapFeatureActivated', hit };
}
