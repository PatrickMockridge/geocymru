// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import maplibregl, {
  Map as MlMap,
  type ExpressionSpecification,
  type GeoJSONSource,
  type MapGeoJSONFeature,
} from 'maplibre-gl';
import { Protocol } from 'pmtiles';
import { attributionHtml } from '../lib/legal';
import type {
  Bounds,
  FeatureHit,
  InfoPopover,
  LonLat,
  PinChoice,
  UiState,
} from '../interaction/model';
import {
  FEATURE_SPECS,
  LAYER_KIND,
  arbitrate,
  clickableLayerIds,
  isPinLayer,
  type MapLayerId,
} from '../interaction/registry';
import {
  PIN_QUERY_RADIUS,
  pinKey,
  resolveActivation,
  selectPin,
  type PinCandidate,
  type ScreenPoint,
} from '../interaction/pins';
import { normalizeUnitId } from '../lib/precious';
import type { LayerConfig } from './layerPlan';
import {
  buildScene,
  siteColourExpression,
  type HistoryFocusPoint,
  type Scene,
} from './scene';
import { ElevationReadout } from './terrain';

declare global {
  interface Window {
    __geocymruMap?: MlMap;
  }
}

export type { LayerConfig } from './layerPlan';

export const SOURCE_ID = 'sites';
export const CIRCLE_LAYER = 'sites-circles';
export const LABEL_LAYER = 'sites-labels';
export const DISTRICT_LAYER = 'districts-fill';
export const HERITAGE_LAYER = 'heritage-points';
export const HISTORY_SOURCE = 'history-focus';
export const HISTORY_CIRCLES = 'history-focus-circles';
export const HISTORY_LABELS = 'history-focus-labels';
export const HISTORY_SITE_HIGHLIGHT = 'history-site-highlight';
export const PRECIOUS_UNITS_SOURCE = 'precious-units';
export const PRECIOUS_TRACTS_SOURCE = 'precious-tracts';
export const PRECIOUS_SITES_SOURCE = 'precious-sites';
export const PRECIOUS_TARGETS_SOURCE = 'precious-targets';
const preciousBounds = new Map<string, [[number, number], [number, number]]>();
export let preciousLayersReady: Promise<void> = Promise.resolve();

const HERITAGE_COLOURS: maplibregl.ExpressionSpecification = [
  'match',
  ['get', 'feature_type'],
  'adit',
  '#0284c7',
  'shaft',
  '#111827',
  'incline',
  '#7c3aed',
  'leat',
  '#2563eb',
  'spoil',
  '#a16207',
  'quarry',
  '#64748b',
  'mine',
  '#9a3412',
  'pit',
  '#92400e',
  '#6b7280',
];

let protocolAdded = false;

function ensureProtocol(): void {
  if (protocolAdded) return;
  maplibregl.addProtocol('pmtiles', new Protocol().tile);
  protocolAdded = true;
}

export interface InitialView {
  z: number;
  lat: number;
  lon: number;
}

function addShapeIcons(map: MlMap): void {
  const size = 64;
  const make = (draw: (context: CanvasRenderingContext2D) => void): ImageData => {
    const canvas = document.createElement('canvas');
    canvas.width = size;
    canvas.height = size;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('canvas 2d context unavailable');
    context.clearRect(0, 0, size, size);
    context.fillStyle = '#ffffff';
    draw(context);
    return context.getImageData(0, 0, size, size);
  };
  const icons: [string, (context: CanvasRenderingContext2D) => void][] = [
    [
      'geocymru-circle',
      (context) => {
        context.beginPath();
        context.arc(32, 32, 24, 0, Math.PI * 2);
        context.fill();
      },
    ],
    [
      'geocymru-diamond',
      (context) => {
        context.beginPath();
        context.moveTo(32, 5);
        context.lineTo(59, 32);
        context.lineTo(32, 59);
        context.lineTo(5, 32);
        context.closePath();
        context.fill();
      },
    ],
    [
      'geocymru-square',
      (context) => {
        context.fillRect(8, 8, 48, 48);
      },
    ],
    [
      'geocymru-triangle',
      (context) => {
        context.beginPath();
        context.moveTo(32, 5);
        context.lineTo(59, 55);
        context.lineTo(5, 55);
        context.closePath();
        context.fill();
      },
    ],
  ];
  for (const [name, draw] of icons) {
    if (!map.hasImage(name)) map.addImage(name, make(draw), { sdf: true });
  }
}

function addDistrictLayers(map: MlMap, config: LayerConfig, base: string): void {
  if (!config.pmtiles || config.available === false) return;
  const visible = config.default === false ? 'none' : 'visible';
  map.addSource('districts', {
    type: 'vector',
    url: `pmtiles://${window.location.origin}${base}data/${config.pmtiles}`,
  });
  map.addLayer({
    id: 'districts-fill',
    type: 'fill',
    source: 'districts',
    'source-layer': config.source_layer ?? 'districts',
    layout: { visibility: visible },
    paint: {
      'fill-color': config.colour ?? '#a16207',
      'fill-opacity': 0.08,
    },
  });
  map.addLayer({
    id: 'districts-line',
    type: 'line',
    source: 'districts',
    'source-layer': config.source_layer ?? 'districts',
    layout: { visibility: visible },
    paint: {
      'line-color': config.colour ?? '#a16207',
      'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.8, 10, 1.8],
      'line-dasharray': [4, 2],
      'line-opacity': 0.75,
    },
  });
  map.addLayer({
    id: 'selection-district-halo',
    type: 'line',
    source: 'districts',
    'source-layer': config.source_layer ?? 'districts',
    filter: ['==', ['get', 'district_id'], '__none__'],
    paint: {
      'line-color': '#b45309',
      'line-width': ['interpolate', ['linear'], ['zoom'], 5, 2, 10, 3.5],
      'line-opacity': 0.95,
    },
  });
  map.addLayer({
    id: 'districts-label',
    type: 'symbol',
    source: 'districts',
    'source-layer': config.source_layer ?? 'districts',
    minzoom: 6,
    layout: {
      visibility: visible,
      'text-field': ['get', 'name'],
      'text-font': ['Noto Sans Regular'],
      'text-size': 11,
      'text-transform': 'uppercase',
      'text-letter-spacing': 0.08,
    },
    paint: {
      'text-color': '#7c2d12',
      'text-halo-color': '#fffdf7',
      'text-halo-width': 1.4,
      'text-opacity': 0.8,
    },
  });
}

function addHeritageLayers(map: MlMap, config: LayerConfig, base: string): void {
  if (!config.pmtiles || config.available === false) return;
  const visible = config.default === false ? 'none' : 'visible';
  map.addSource('heritage', {
    type: 'vector',
    url: `pmtiles://${window.location.origin}${base}data/${config.pmtiles}`,
  });
  map.addLayer({
    id: HERITAGE_LAYER,
    type: 'symbol',
    source: 'heritage',
    'source-layer': config.source_layer ?? 'heritage',
    layout: {
      visibility: visible,
      'icon-image': 'geocymru-square',
      'icon-size': ['interpolate', ['linear'], ['zoom'], 6, 0.12, 10, 0.2, 14, 0.28],
      'icon-allow-overlap': true,
      'icon-ignore-placement': true,
    },
    paint: {
      'icon-color': HERITAGE_COLOURS,
      'icon-opacity': 0.9,
    },
  });
}

export const TERRAIN_DEM_SOURCE = 'terrain-dem';

function addRasterLayer(map: MlMap, config: LayerConfig, base: string): void {
  if (!config.path || config.available === false) return;
  const sourceId = `${config.id}-source`;
  const visible = config.default === false ? 'none' : 'visible';
  map.addSource(sourceId, {
    type: 'raster',
    tiles: [`${base}data/${config.path}/{z}/{x}/{y}.png`],
    tileSize: 256,
    minzoom: config.min_zoom ?? 6,
    maxzoom: config.max_zoom ?? 11,
  });
  map.addLayer({
    id: `${config.id}-raster`,
    type: 'raster',
    source: sourceId,
    layout: { visibility: visible },
    paint: {
      'raster-opacity': config.opacity ?? (config.id === 'hillshade' ? 0.45 : 0.55),
      'raster-resampling': 'linear',
    },
  });
}

function applyTerrain(map: MlMap, enabled: boolean): void {
  if (!map.getSource(TERRAIN_DEM_SOURCE)) return;
  if (enabled) {
    map.setTerrain({ source: TERRAIN_DEM_SOURCE, exaggeration: 1.2 });
  } else {
    map.setTerrain(null);
  }
}

export function applyScene(
  map: MlMap,
  scene: Scene,
  popup: maplibregl.Popup,
): void {
  for (const patch of scene.layers) {
    if (!map.getLayer(patch.layerId)) continue;
    map.setLayoutProperty(
      patch.layerId,
      'visibility',
      patch.visible ? 'visible' : 'none',
    );
    if (patch.filter !== undefined) {
      map.setFilter(patch.layerId, patch.filter as never);
    }
    if (patch.paint) {
      for (const [property, value] of Object.entries(patch.paint)) {
        map.setPaintProperty(patch.layerId, property, value as never);
      }
    }
  }
  clearHistoryFocus(map);
  if (scene.history.stops.length > 0) {
    setHistoryFocus(
      map,
      scene.history.stops,
      scene.history.siteIds,
      scene.history.activeIndex,
    );
  }
  applyTerrain(map, scene.terrain);
  setInfoPopover(map, popup, scene.popover);
}

function addGeologyLayers(map: MlMap, config: LayerConfig, base: string): void {
  if (!config.pmtiles || config.available === false) return;
  const sourceId = `geo-${config.id}`;
  map.addSource(sourceId, {
    type: 'vector',
    url: `pmtiles://${window.location.origin}${base}data/${config.pmtiles}`,
  });
  const sourceLayer = config.source_layer ?? config.id;
  const visible = config.default === false ? 'none' : 'visible';

  if (config.kind === 'fill') {
    map.addLayer({
      id: `geo-${config.id}-fill`,
      type: 'fill',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'fill-color': ['coalesce', ['get', 'HEX_COLOR'], config.colour ?? '#cbbf9f'],
        'fill-opacity': ['superficial', 'gcr', 'rigs'].includes(config.id) ? 0.45 : 0.62,
      },
    });
    const designation = config.id === 'gcr' || config.id === 'rigs';
    map.addLayer({
      id: `geo-${config.id}-line`,
      type: 'line',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'line-color': designation
          ? config.colour ?? '#0f766e'
          : 'rgba(60, 48, 32, 0.28)',
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, designation ? 0.8 : 0.2, 10, 1.3],
        'line-opacity': designation ? 0.9 : 1,
      },
    });
  } else if (config.kind === 'line') {
    const lineColour: string | ExpressionSpecification =
      config.colours && config.colour_by
        ? ([
            'match',
            ['get', config.colour_by],
            ...Object.entries(config.colours).flatMap(([key, value]) => [key, value]),
            config.colour ?? '#3f3528',
          ] as unknown as ExpressionSpecification)
        : config.colour ?? '#3f3528';
    const lineWidth =
      config.id === 'railways' ||
      config.id === 'railways_heritage' ||
      config.id === 'railways_historic' ||
      config.id === 'railways_historical'
        ? ([
            'match',
            ['get', 'gauge_class'],
            'narrow',
            3.0,
            'mixed',
            2.2,
            'broad',
            2.2,
            'standard',
            1.5,
            1.2,
          ] as unknown as ExpressionSpecification)
        : config.id === 'faults'
          ? (['interpolate', ['linear'], ['zoom'], 5, 0.5, 10, 1.0] as unknown as ExpressionSpecification)
          : config.id === 'alluvial_gold'
            ? (['match', ['get', 'class'], 'high', 2.8, 'moderate', 2.0, 'low', 1.4, 1.8] as unknown as ExpressionSpecification)
            : config.id === 'mine_structure'
              ? 3.0
              : (['interpolate', ['linear'], ['zoom'], 5, 0.6, 10, 1.6] as unknown as ExpressionSpecification);
    map.addLayer({
      id: `geo-${config.id}-line`,
      type: 'line',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'line-color': lineColour,
        'line-width': lineWidth,
        'line-dasharray': config.dash ?? [3, 2],
        'line-opacity': config.opacity ?? 0.85,
      },
    });
  } else if (config.kind === 'circle') {
    map.addLayer({
      id: `geo-${config.id}-circles`,
      type: 'circle',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'circle-radius': config.radius ?? ['interpolate', ['linear'], ['zoom'], 6, 2, 11, 5],
        'circle-color': ['coalesce', ['get', 'colour'], config.colour ?? '#b45309'],
        'circle-opacity': config.opacity ?? 0.7,
        'circle-stroke-color': '#fffdf7',
        'circle-stroke-width': 0.6,
      },
    });
  }
  if (config.id === 'gcr' || config.id === 'rigs') {
    map.addLayer({
      id: `geo-${config.id}-symbol`,
      type: 'symbol',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: {
        visibility: visible,
        'icon-image': 'geocymru-triangle',
        'icon-size': ['interpolate', ['linear'], ['zoom'], 5, 0.16, 10, 0.26, 14, 0.34],
        'icon-allow-overlap': true,
        'icon-ignore-placement': true,
      },
      paint: {
        'icon-color': config.colour ?? (config.id === 'gcr' ? '#1d4ed8' : '#7e22ce'),
        'icon-opacity': 0.95,
      },
    });
  }
  if (
    config.id === 'faults' ||
    config.id === 'alluvial_gold' ||
    config.id === 'mine_structure' ||
    config.id === 'railways' ||
    config.id === 'railways_heritage' ||
    config.id === 'railways_historic' ||
    config.id === 'railways_historical'
  ) {
    map.addLayer({
      id: `geo-${config.id}-hit`,
      type: 'line',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'line-color': 'rgba(0, 0, 0, 0)',
        'line-width':
          config.id === 'alluvial_gold'
            ? 12
            : config.id === 'mine_structure' ||
                config.id === 'railways' ||
                config.id === 'railways_heritage' ||
                config.id === 'railways_historic' ||
                config.id === 'railways_historical'
              ? 10
              : 8,
      },
    });
  }
}

function addSiteLayers(map: MlMap, vector: boolean): void {
  const sourceLayer = vector ? { 'source-layer': 'sites' } : {};
  map.addLayer({
    id: CIRCLE_LAYER,
    type: 'circle',
    source: SOURCE_ID,
    ...sourceLayer,
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, 1.8, 8, 3.2, 11, 5.5, 14, 8],
      'circle-color': siteColourExpression('site_type'),
      'circle-opacity': 0.9,
      'circle-stroke-color': '#fffdf7',
      'circle-stroke-width': 0.7,
    },
  });
  map.addLayer(
    {
      id: 'selection-site-halo',
      type: 'circle',
      source: SOURCE_ID,
      ...sourceLayer,
      filter: ['==', ['get', 'site_id'], '__none__'],
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, 6, 8, 9, 11, 14, 14, 20],
        'circle-color': '#f59e0b',
        'circle-opacity': 0.2,
        'circle-stroke-color': '#b45309',
        'circle-stroke-width': 2,
      },
    },
    CIRCLE_LAYER,
  );
  map.addLayer({
    id: LABEL_LAYER,
    type: 'symbol',
    source: SOURCE_ID,
    ...sourceLayer,
    minzoom: 10,
    layout: {
      'text-field': ['get', 'name'],
      'text-font': ['Noto Sans Regular'],
      'text-size': 11,
      'text-offset': [0, 1.1],
      'text-anchor': 'top',
      'text-max-width': 12,
      'text-allow-overlap': false,
    },
    paint: {
      'text-color': '#3b2f22',
      'text-halo-color': '#fffdf7',
      'text-halo-width': 1.4,
    },
  });
}

export function flyToSite(map: MlMap, site: { lat: number; lon: number }): void {
  map.flyTo({ center: [site.lon, site.lat], zoom: Math.max(map.getZoom(), 12), duration: 900 });
}

function _boundsFromFeature(feature: { geometry?: { coordinates?: unknown }; properties?: Record<string, unknown> }): [[number, number], [number, number]] | null {
  const geometry = feature.geometry;
  if (!geometry || !geometry.coordinates) return null;
  const coords: number[][] = [];
  const walk = (value: unknown) => {
    if (!Array.isArray(value)) return;
    if (typeof value[0] === 'number' && typeof value[1] === 'number') coords.push(value as number[]);
    else value.forEach(walk);
  };
  walk(geometry.coordinates);
  if (!coords.length) return null;
  const xs = coords.map((point) => point[0]);
  const ys = coords.map((point) => point[1]);
  return [
    [Math.min(...xs), Math.min(...ys)],
    [Math.max(...xs), Math.max(...ys)],
  ];
}

export async function addPreciousLayers(map: MlMap, base: string): Promise<void> {
  const [units, tracts, sites, targets] = await Promise.all([
    fetch(`${base}data/precious/units.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/tracts.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/sites.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/targets.geojson`).then((r) => (r.ok ? r.json() : null)),
  ]).catch(() => [null, null, null, null]);
  if (!units) return;
  for (const feature of units.features ?? []) {
    const id = String(feature.properties?.id ?? '');
    const bounds = _boundsFromFeature(feature);
    if (id && bounds) preciousBounds.set(id, bounds);
  }
  const addSource = (id: string, data: unknown) => {
    if (map.getSource(id)) return;
    map.addSource(id, { type: 'geojson', data: data as never });
  };
  addSource(PRECIOUS_UNITS_SOURCE, units);
  if (tracts) addSource(PRECIOUS_TRACTS_SOURCE, tracts);
  if (sites) addSource(PRECIOUS_SITES_SOURCE, sites);
  if (targets) addSource(PRECIOUS_TARGETS_SOURCE, targets);

  const hidden = { visibility: 'none' as const };
  map.addLayer(
    {
      id: 'precious-units-fill',
      type: 'fill',
      source: PRECIOUS_UNITS_SOURCE,
      layout: hidden,
      paint: {
        'fill-color': [
          'match',
          ['get', 'commodity'],
          'AU',
          '#d97706',
          'AG',
          '#64748b',
          '#9ca3af',
        ],
        'fill-opacity': 0.12,
      },
    },
    CIRCLE_LAYER,
  );
  map.addLayer(
    {
      id: 'precious-units-line',
      type: 'line',
      source: PRECIOUS_UNITS_SOURCE,
      layout: hidden,
      paint: {
        'line-color': '#475569',
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.8, 10, 1.8],
        'line-dasharray': [4, 2],
        'line-opacity': 0.8,
      },
    },
    CIRCLE_LAYER,
  );
  map.addLayer(
    {
      id: 'selection-unit-halo',
      type: 'line',
      source: PRECIOUS_UNITS_SOURCE,
      filter: ['==', ['get', 'id'], '__none__'],
      layout: hidden,
      paint: {
        'line-color': '#b45309',
        'line-width': 3,
        'line-opacity': 0.95,
      },
    },
    CIRCLE_LAYER,
  );
  if (tracts) {
    for (const [layer, colour] of [
      ['geology', '#b45309'],
      ['brownfield', '#0f766e'],
    ] as const) {
      map.addLayer(
        {
          id: `precious-tracts-${layer}-fill`,
          type: 'fill',
          source: PRECIOUS_TRACTS_SOURCE,
          filter: ['==', ['get', 'layer'], layer],
          layout: hidden,
          paint: {
            'fill-color': colour,
            'fill-opacity': [
              'interpolate',
              ['linear'],
              ['get', 'capture'],
              0.1,
              0.05,
              0.8,
              0.35,
            ],
          },
        },
        CIRCLE_LAYER,
      );
      map.addLayer(
        {
          id: `precious-tracts-${layer}-line`,
          type: 'line',
          source: PRECIOUS_TRACTS_SOURCE,
          filter: ['==', ['get', 'layer'], layer],
          layout: hidden,
          paint: {
            'line-color': colour,
            'line-width': 1.2,
            'line-opacity': 0.8,
          },
        },
        CIRCLE_LAYER,
      );
    }
  }
  if (targets) {
    const targetColour: maplibregl.ExpressionSpecification = [
      'match',
      ['get', 'synthesis'],
      'gold',
      '#d97706',
      'silver',
      '#64748b',
      '#9ca3af',
    ];
    map.addLayer(
      {
        id: 'precious-targets-fill',
        type: 'fill',
        source: PRECIOUS_TARGETS_SOURCE,
        layout: hidden,
        paint: {
          'fill-color': targetColour,
          'fill-opacity': 0.18,
        },
      },
      CIRCLE_LAYER,
    );
    map.addLayer(
      {
        id: 'precious-targets-line',
        type: 'line',
        source: PRECIOUS_TARGETS_SOURCE,
        layout: hidden,
        paint: {
          'line-color': targetColour,
          'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.2, 10, 2.4],
          'line-dasharray': [3, 2],
          'line-opacity': 0.9,
        },
      },
      CIRCLE_LAYER,
    );
  }
  if (sites) {
    map.addLayer({
      id: 'precious-sites-circles',
      type: 'circle',
      source: PRECIOUS_SITES_SOURCE,
      layout: hidden,
      paint: {
        'circle-radius': 12,
        'circle-color': '#d97706',
        'circle-opacity': 0.01,
        'circle-stroke-width': 0,
      },
    });
    map.addLayer({
      id: 'precious-sites-symbol',
      type: 'symbol',
      source: PRECIOUS_SITES_SOURCE,
      layout: {
        ...hidden,
        'icon-image': 'geocymru-diamond',
        'icon-size': ['interpolate', ['linear'], ['zoom'], 5, 0.1, 10, 0.16, 14, 0.22],
        'icon-allow-overlap': true,
        'icon-ignore-placement': true,
      },
      paint: {
        'icon-color': [
          'match',
          ['get', 'commodity'],
          'AU',
          '#d97706',
          'AG',
          '#64748b',
          '#9ca3af',
        ],
        'icon-opacity': 0.9,
      },
    });
  }
}

export function focusPreciousProvince(map: MlMap, provinceId: string): void {
  const bounds = preciousBounds.get(normalizeUnitId(provinceId));
  if (bounds) map.fitBounds(bounds, { padding: 48, duration: 900, maxZoom: 11 });
}

export interface MapController {
  applyPaint(state: UiState): void;
  flyTo(center: LonLat, zoom?: number, exact?: boolean): void;
  fitBounds(bounds: Bounds, options?: { padding?: number; maxZoom?: number }): void;
  fitUnit(unitId: string): void;
  terrainPitch(enabled: boolean): void;
  notice(message: string): void;
}

export function setInfoPopover(
  map: MlMap,
  popup: maplibregl.Popup,
  info: InfoPopover | null,
): void {
  if (!info) {
    popup.remove();
    return;
  }
  const node = document.createElement('div');
  node.className = 'map-popover';
  const title = document.createElement('strong');
  title.textContent = info.title;
  node.append(title);
  if (info.subtitle) {
    const subtitle = document.createElement('div');
    subtitle.className = 'map-popover-subtitle';
    subtitle.textContent = info.subtitle;
    node.append(subtitle);
  }
  for (const row of info.rows) {
    const line = document.createElement('div');
    line.className = 'map-popover-row';
    const label = document.createElement('span');
    label.textContent = `${row.label}: `;
    const value = document.createElement('span');
    value.textContent = row.value;
    line.append(label, value);
    node.append(line);
  }
  if (info.record) {
    const link = document.createElement('a');
    link.href = info.record.href;
    link.target = '_blank';
    link.rel = 'noreferrer';
    link.textContent = info.record.label;
    node.append(link);
  }
  popup.setLngLat([info.lngLat[0], info.lngLat[1]]).setDOMContent(node).addTo(map);
}

export async function createMap(
  container: HTMLElement,
  base: string,
  initial: InitialView,
  onFeature: (hit: FeatureHit, choices?: readonly PinChoice[]) => void,
  onBackground: () => void,
): Promise<{ map: MlMap; layers: LayerConfig[]; controller: MapController }> {
  ensureProtocol();
  const map = new maplibregl.Map({
    container,
    style: 'https://tiles.openfreemap.org/styles/positron',
    center: [initial.lon, initial.lat],
    zoom: initial.z,
    attributionControl: false,
    maxPitch: 70,
    maxBounds: [
      [-7.5, 50.5],
      [-1.2, 54.6],
    ],
  });

  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left');
  map.addControl(new ElevationReadout(base), 'bottom-left');
  map.addControl(
    new maplibregl.AttributionControl({
      compact: true,
      customAttribution: attributionHtml(base),
    }),
    'bottom-right',
  );

  const response = await fetch(`${base}data/layers.json`)
    .then((result) => (result.ok ? result.json() : null))
    .catch(() => null);
  const configs: LayerConfig[] = response?.layers ?? [];

  return new Promise((resolve) => {
    map.once('load', () => {
      addShapeIcons(map);
      for (const layer of configs.filter((item) => item.kind === 'raster')) {
        addRasterLayer(map, layer, base);
      }
      map.addSource(TERRAIN_DEM_SOURCE, {
        type: 'raster-dem',
        tiles: [`${base}data/terrain_rgb_tiles/{z}/{x}/{y}.png`],
        tileSize: 256,
        maxzoom: 11,
        encoding: 'mapbox',
      });

      const geology = configs.filter(
        (layer) =>
          !['sites', 'districts', 'heritage'].includes(layer.id) && layer.kind !== 'raster',
      );
      for (const layer of geology) addGeologyLayers(map, layer, base);

      const districtConfig = configs.find((layer) => layer.id === 'districts');
      if (districtConfig) addDistrictLayers(map, districtConfig, base);
      const heritageConfig = configs.find((layer) => layer.id === 'heritage');
      if (heritageConfig) addHeritageLayers(map, heritageConfig, base);

      const siteLayer = configs.find((layer) => layer.id === 'sites');
      const useTiles = Boolean(siteLayer?.pmtiles) && siteLayer?.available !== false;
      const popup = new maplibregl.Popup({ closeButton: true, maxWidth: '320px' });

      const finish = () => {
        const livePinLayers = () =>
          clickableLayerIds().filter((id) => isPinLayer(id) && map.getLayer(id));
        const liveAreaLayers = () =>
          clickableLayerIds().filter((id) => !isPinLayer(id) && map.getLayer(id));

        const ringCentroid = (ring: readonly (readonly number[])[]): [number, number] | null => {
          if (ring.length === 0) return null;
          let twiceArea = 0;
          let cx = 0;
          let cy = 0;
          for (let index = 0; index < ring.length; index += 1) {
            const [x0, y0] = ring[index];
            const [x1, y1] = ring[(index + 1) % ring.length];
            const cross = x0 * y1 - x1 * y0;
            twiceArea += cross;
            cx += (x0 + x1) * cross;
            cy += (y0 + y1) * cross;
          }
          if (Math.abs(twiceArea) < 1e-12) {
            return [
              ring.reduce((sum, position) => sum + position[0], 0) / ring.length,
              ring.reduce((sum, position) => sum + position[1], 0) / ring.length,
            ];
          }
          const factor = 1 / (3 * twiceArea);
          return [cx * factor, cy * factor];
        };

        const exteriorRings = (
          geometry: NonNullable<MapGeoJSONFeature['geometry']>,
        ): readonly (readonly (readonly number[])[])[] => {
          if (geometry.type === 'Polygon') {
            const rings = geometry.coordinates as number[][][];
            return rings.length > 0 ? [rings[0]] : [];
          }
          if (geometry.type === 'MultiPolygon') {
            return (geometry.coordinates as number[][][][])
              .map((polygon) => polygon[0])
              .filter((ring): ring is number[][] => Boolean(ring));
          }
          return [];
        };

        const anchorFor = (
          feature: MapGeoJSONFeature,
          click: ScreenPoint,
        ): { lngLat: LonLat; point: ScreenPoint } | null => {
          const geometry = feature.geometry;
          if (!geometry) return null;
          if (geometry.type === 'Point') {
            const [lon, lat] = geometry.coordinates;
            const point = map.project([lon, lat]);
            return { lngLat: [lon, lat], point: { x: point.x, y: point.y } };
          }
          let nearest: { lngLat: LonLat; point: ScreenPoint; distance: number } | null = null;
          for (const ring of exteriorRings(geometry)) {
            const centroid = ringCentroid(ring);
            if (!centroid) continue;
            const point = map.project(centroid);
            const distance = Math.hypot(point.x - click.x, point.y - click.y);
            if (!nearest || distance < nearest.distance) {
              nearest = {
                lngLat: centroid,
                point: { x: point.x, y: point.y },
                distance,
              };
            }
          }
          if (nearest) return { lngLat: nearest.lngLat, point: nearest.point };
          const positions: [number, number][] = [];
          const walk = (value: unknown): void => {
            if (!Array.isArray(value)) return;
            if (typeof value[0] === 'number' && typeof value[1] === 'number') {
              positions.push([value[0], value[1]]);
              return;
            }
            value.forEach(walk);
          };
          walk(geometry.coordinates);
          if (positions.length === 0) return null;
          const lon =
            positions.reduce((sum, position) => sum + position[0], 0) / positions.length;
          const lat =
            positions.reduce((sum, position) => sum + position[1], 0) / positions.length;
          const point = map.project([lon, lat]);
          return { lngLat: [lon, lat], point: { x: point.x, y: point.y } };
        };

        const pinSelectionAt = (click: ScreenPoint) => {
          const features = map.queryRenderedFeatures(
            [
              [click.x - PIN_QUERY_RADIUS, click.y - PIN_QUERY_RADIUS],
              [click.x + PIN_QUERY_RADIUS, click.y + PIN_QUERY_RADIUS],
            ],
            { layers: livePinLayers() },
          );
          const candidates: PinCandidate[] = [];
          for (const feature of features) {
            const layerId = feature.layer.id as MapLayerId;
            const kind = LAYER_KIND[layerId];
            if (!kind || kind === 'decorative' || !isPinLayer(layerId)) continue;
            const properties = { ...(feature.properties ?? {}) };
            const key = pinKey(kind, properties);
            if (!key) continue;
            const anchor = anchorFor(feature, click);
            if (!anchor) continue;
            candidates.push({
              key,
              kind,
              layerId,
              properties,
              lngLat: anchor.lngLat,
              anchor: anchor.point,
            });
          }
          return selectPin(candidates, click);
        };

        const activationAt = (
          point: ScreenPoint,
          lngLat: { lng: number; lat: number },
        ) => {
          const selection = pinSelectionAt(point);
          if (selection) return resolveActivation(selection, null);
          const areaFeatures = map.queryRenderedFeatures([point.x, point.y], {
            layers: liveAreaLayers(),
          });
          const area = arbitrate(areaFeatures, [lngLat.lng, lngLat.lat]);
          return resolveActivation(null, area);
        };

        const cursorFor = (kind: FeatureHit['kind'] | null): string => {
          if (!kind) return '';
          return FEATURE_SPECS[kind].cursor;
        };

        map.on('click', (event) => {
          const activation = activationAt(event.point, event.lngLat);
          if (activation) onFeature(activation.hit, activation.choices);
          else onBackground();
        });
        let frame = 0;
        map.on('mousemove', (event) => {
          if (frame) return;
          frame = requestAnimationFrame(() => {
            frame = 0;
            const activation = activationAt(event.point, event.lngLat);
            map.getCanvas().style.cursor = cursorFor(activation ? activation.hit.kind : null);
          });
        });

        if (new URLSearchParams(window.location.search).get('e2e') === '1') {
          window.__geocymruMap = map;
        }
        const controller: MapController = {
          applyPaint(state) {
            applyScene(map, buildScene(state, configs), popup);
          },
          flyTo(center, zoom, exact = false) {
            map.flyTo({
              center: [center[0], center[1]],
              zoom: exact ? (zoom ?? map.getZoom()) : Math.max(map.getZoom(), zoom ?? 12),
              duration: 900,
            });
          },
          fitBounds(bounds, options) {
            map.fitBounds(
              [
                [bounds[0], bounds[1]],
                [bounds[2], bounds[3]],
              ],
              {
                padding: options?.padding ?? 48,
                maxZoom: options?.maxZoom ?? 11,
                duration: 900,
              },
            );
          },
          fitUnit(unitId) {
            void preciousLayersReady.then(() => focusPreciousProvince(map, unitId));
          },
          terrainPitch(enabled) {
            if (!map.getSource(TERRAIN_DEM_SOURCE)) return;
            const target = enabled ? 55 : 0;
            if (Math.abs(map.getPitch() - target) > 0.5) {
              // Jump, do not ease: this effect is interpreted before a guide
              // flyTo, and an animated pitch would cancel the camera move.
              map.jumpTo({ pitch: target });
            }
          },
          notice() {
            /* reducer state carries notices; the map port has no UI of its own. */
          },
        };
        resolve({ map, layers: configs, controller });
      };

      if (useTiles && siteLayer?.pmtiles) {
        map.addSource(SOURCE_ID, {
          type: 'vector',
          url: `pmtiles://${window.location.origin}${base}data/${siteLayer.pmtiles}`,
        });
        addSiteLayers(map, true);
        preciousLayersReady = addPreciousLayers(map, base);
        finish();
      } else {
        fetch(`${base}data/sites.geojson`)
          .then((result) => result.json())
          .then((geojson) => {
            map.addSource(SOURCE_ID, { type: 'geojson', data: geojson });
            addSiteLayers(map, false);
            preciousLayersReady = addPreciousLayers(map, base);
            finish();
          });
      }
    });
  });
}

function historySitesLayer(
  map: MlMap,
  siteIds: readonly string[],
  visible: boolean,
): void {
  if (!map.getLayer(CIRCLE_LAYER)) return;
  if (!visible || siteIds.length === 0) {
    if (map.getLayer(HISTORY_SITE_HIGHLIGHT)) {
      map.removeLayer(HISTORY_SITE_HIGHLIGHT);
    }
    return;
  }
  const source = map.getSource(SOURCE_ID) as { type?: string } | undefined;
  const sourceLayer = source?.type === 'vector' ? { 'source-layer': 'sites' } : {};
  if (map.getLayer(HISTORY_SITE_HIGHLIGHT)) {
    map.setFilter(HISTORY_SITE_HIGHLIGHT, [
      'in',
      ['get', 'site_id'],
      ['literal', siteIds],
    ]);
    return;
  }
  map.addLayer(
    {
      id: HISTORY_SITE_HIGHLIGHT,
      type: 'circle',
      source: SOURCE_ID,
      ...sourceLayer,
      filter: ['in', ['get', 'site_id'], ['literal', siteIds]],
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 8, 10, 14, 14, 20],
        'circle-color': '#f59e0b',
        'circle-opacity': 0.28,
        'circle-stroke-color': '#b45309',
        'circle-stroke-width': 1.2,
      },
    },
    CIRCLE_LAYER,
  );
}

export function setHistoryFocus(
  map: MlMap,
  points: readonly HistoryFocusPoint[],
  siteIds: readonly string[] = [],
  activeIndex = 0,
): void {
  const keyOf = (point: HistoryFocusPoint): string =>
    `${point.themeId ?? ''}|${point.stopIndex ?? point.index}`;
  const uniquePoints = points.filter(
    (point, index) =>
      points.findIndex((candidate) => keyOf(candidate) === keyOf(point)) === index,
  );
  const data = {
    type: 'FeatureCollection' as const,
    features: uniquePoints.map((point) => ({
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: [point.lon, point.lat] },
      properties: {
        label: point.label,
        index: point.index,
        title: point.label,
        theme_id: point.themeId ?? '',
        stop_index: point.stopIndex ?? point.index,
        site_ids: (point.siteIds ?? []).join(';'),
      },
    })),
  };
  const existing = map.getSource(HISTORY_SOURCE) as GeoJSONSource | undefined;
  if (existing) {
    existing.setData(data);
  } else {
    map.addSource(HISTORY_SOURCE, { type: 'geojson', data });
    map.addLayer({
      id: HISTORY_CIRCLES,
      type: 'symbol',
      source: HISTORY_SOURCE,
      layout: {
        'icon-image': 'geocymru-diamond',
        'icon-size': ['interpolate', ['linear'], ['zoom'], 6, 0.18, 10, 0.28, 14, 0.4],
        'icon-allow-overlap': true,
        'icon-ignore-placement': true,
      },
      paint: {
        'icon-color': [
          'case',
          ['==', ['get', 'index'], activeIndex],
          '#b45309',
          '#0f766e',
        ],
        'icon-halo-color': '#fffdf7',
        'icon-halo-width': 1.5,
        'icon-opacity': 0.95,
      },
    });
    map.addLayer({
      id: HISTORY_LABELS,
      type: 'symbol',
      source: HISTORY_SOURCE,
      layout: {
        'text-field': ['get', 'title'],
        'text-font': ['Noto Sans Regular'],
        'text-size': 10,
        'text-offset': [0, 1.6],
        'text-anchor': 'top',
        'text-max-width': 12,
      },
      paint: {
        'text-color': '#1f2937',
        'text-halo-color': '#fffdf7',
        'text-halo-width': 1.4,
      },
    });
  }
  map.setPaintProperty(HISTORY_CIRCLES, 'icon-color', [
    'case',
    ['==', ['get', 'index'], activeIndex],
    '#b45309',
    '#0f766e',
  ]);
  historySitesLayer(map, siteIds, true);
}

export function clearHistoryFocus(map: MlMap): void {
  historySitesLayer(map, [], false);
  for (const layer of [HISTORY_LABELS, HISTORY_CIRCLES]) {
    if (map.getLayer(layer)) map.removeLayer(layer);
  }
  if (map.getSource(HISTORY_SOURCE)) map.removeSource(HISTORY_SOURCE);
}

export function flyToHistoryStop(map: MlMap, point: HistoryFocusPoint, zoom = 12): void {
  map.flyTo({
    center: [point.lon, point.lat],
    zoom: Math.max(map.getZoom(), zoom),
    duration: 900,
  });
}

export function focusSiteOnMap(
  map: MlMap,
  site: { lon: number; lat: number },
  zoom = 12,
): void {
  setHistoryFocus(
    map,
    [{ lon: site.lon, lat: site.lat, label: '', index: 0, zoom, siteIds: [] }],
    [],
    0,
  );
  map.flyTo({
    center: [site.lon, site.lat],
    zoom: Math.max(map.getZoom(), zoom),
    duration: 900,
  });
}
