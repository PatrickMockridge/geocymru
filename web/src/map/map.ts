import maplibregl, { Map as MlMap, type GeoJSONSource } from 'maplibre-gl';
import { Protocol } from 'pmtiles';
import { normaliseFeature, type SiteFeature } from '../lib/data';
import { buildSiteFilter, type FilterState } from '../lib/filters';

export const SOURCE_ID = 'sites';
export const CIRCLE_LAYER = 'sites-circles';
export const LABEL_LAYER = 'sites-labels';
export const DISTRICT_LAYER = 'districts-fill';
export const HERITAGE_LAYER = 'heritage-points';
export const HISTORY_SOURCE = 'history-focus';
export const HISTORY_CIRCLES = 'history-focus-circles';
export const HISTORY_LABELS = 'history-focus-labels';
export const HISTORY_SITE_HIGHLIGHT = 'history-site-highlight';
export const PRECIOUS_PROVINCES_SOURCE = 'precious-provinces';
export const PRECIOUS_FAIRWAYS_SOURCE = 'precious-fairways';
export const PRECIOUS_CLUSTERS_SOURCE = 'precious-clusters';
export const PRECIOUS_INDICATORS_SOURCE = 'precious-indicators';
export const PRECIOUS_SITES_SOURCE = 'precious-sites';
const PRECIOUS_FILL_LAYERS = ['precious-provinces-fill', 'precious-fairways-fill'];
const PRECIOUS_LINE_LAYERS = ['precious-provinces-line', 'precious-fairways-line', 'precious-clusters-line'];
const PRECIOUS_POINT_LAYERS = ['precious-indicators-points', 'precious-sites-circles'];
const PRECIOUS_ALL_LAYERS = [...PRECIOUS_FILL_LAYERS, ...PRECIOUS_LINE_LAYERS, ...PRECIOUS_POINT_LAYERS];
const preciousBounds = new Map<string, [[number, number], [number, number]]>();
export let preciousLayersReady: Promise<void> = Promise.resolve();

const ACCESS_COLOURS: maplibregl.ExpressionSpecification = [
  'match',
  ['get', 'access_type'],
  'adit_drainage',
  '#0284c7',
  'shaft',
  '#7c2d12',
  'adit_or_shaft',
  '#0e7490',
  'shaft_or_drift',
  '#92400e',
  'incline',
  '#7c3aed',
  'quarry_bench',
  '#475569',
  'opencast',
  '#7c2d12',
  'mixed',
  '#a16207',
  '#9ca3af',
];

const DEPTH_COLOURS: maplibregl.ExpressionSpecification = [
  'match',
  ['get', 'depth_class'],
  'surface_0_30m',
  '#94a3b8',
  'shallow_0_100m',
  '#38bdf8',
  'moderate_30_300m',
  '#0284c7',
  'deep_100_500m',
  '#1e3a8a',
  '#9ca3af',
];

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

export interface LayerConfig {
  id: string;
  title: string;
  kind: 'fill' | 'line' | 'vector' | 'image' | 'raster';
  path?: string;
  pmtiles?: string;
  source_layer?: string;
  min_zoom?: number;
  max_zoom?: number;
  default?: boolean;
  available?: boolean;
  colour?: string;
}

const TYPE_COLOURS: maplibregl.ExpressionSpecification = [
  'match',
  ['get', 'site_type'],
  'mine_underground',
  '#b45309',
  'workings',
  '#92400e',
  'quarry',
  '#475569',
  'opencast',
  '#7c2d12',
  'mineralisation',
  '#a16207',
  '#9ca3af',
];

function escapeHtml(value: unknown): string {
  return String(value ?? '').replace(
    /[&<>"']/g,
    (char) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char] ?? char,
  );
}

function popupHtml(layer: LayerConfig, properties: Record<string, unknown>): string {
  if (layer.id === 'faults') {
    return `<strong>Fault</strong><br>${escapeHtml(properties.Fault_type ?? 'Mapped fault')}`;
  }
  if (layer.id === 'superficial') {
    return `<strong>${escapeHtml(properties.LEGEND_DESCRIPTION ?? 'Superficial deposit')}</strong>
      <br><small>${escapeHtml(properties.PROCESS ?? '')}</small>`;
  }
  if (layer.id === 'gcr' || layer.id === 'rigs') {
    return `<strong>${escapeHtml(properties.name ?? 'Geosite')}</strong>
      <br><small>${escapeHtml(properties.block ?? '')}</small>
      <br><small>${escapeHtml(properties.authority ?? '')}</small>`;
  }
  const rows = [
    ['Period', properties.PERIOD_TYPE ?? properties.PERIOD],
    ['Lithology', properties.LITHOLOGY],
    ['Type', properties.TYPE],
    ['Process', properties.PROCESS],
    ['Environment', properties.ENVIRONMENT],
  ].filter(([, value]) => value);
  return (
    `<strong>${escapeHtml(properties.BASE_TERM ?? 'Bedrock unit')}</strong>` +
    rows
      .map(
        ([label, value]) =>
          `<br><small>${escapeHtml(label)}: ${escapeHtml(value)}</small>`,
      )
      .join('')
  );
}

function geologyLayerIds(id: string): string[] {
  if (id === 'faults') return [`geo-${id}-line`];
  if (id === 'districts') return ['districts-fill', 'districts-line', 'districts-label'];
  if (id === 'heritage') return [HERITAGE_LAYER];
  if (id === 'hillshade') return ['hillshade-raster'];
  return [`geo-${id}-fill`, `geo-${id}-line`];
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
    type: 'circle',
    source: 'heritage',
    'source-layer': config.source_layer ?? 'heritage',
    layout: { visibility: visible },
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 1.6, 10, 3.2, 14, 5.5],
      'circle-color': HERITAGE_COLOURS,
      'circle-opacity': 0.85,
      'circle-stroke-color': '#fffdf7',
      'circle-stroke-width': 0.4,
    },
  });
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
    map.addLayer({
      id: `geo-${config.id}-line`,
      type: 'line',
      source: sourceId,
      'source-layer': sourceLayer,
      layout: { visibility: visible },
      paint: {
        'line-color': '#3f3528',
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.6, 10, 1.6],
        'line-dasharray': [3, 2],
        'line-opacity': 0.7,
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
      'circle-color': TYPE_COLOURS,
      'circle-opacity': 0.9,
      'circle-stroke-color': '#fffdf7',
      'circle-stroke-width': 0.7,
    },
  });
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

export function applyFilters(map: MlMap, filters: FilterState): void {
  const filter = buildSiteFilter(filters);
  for (const layer of [CIRCLE_LAYER, LABEL_LAYER]) {
    if (map.getLayer(layer)) map.setFilter(layer, filter);
  }
}

export function setLayerVisibility(map: MlMap, id: string, visible: boolean): void {
  const layerIds = id === 'sites' ? [CIRCLE_LAYER, LABEL_LAYER] : geologyLayerIds(id);
  for (const layerId of layerIds) {
    if (map.getLayer(layerId)) {
      map.setLayoutProperty(layerId, 'visibility', visible ? 'visible' : 'none');
    }
  }
}

export function setSiteColour(
  map: MlMap,
  mode: 'site_type' | 'access_type' | 'depth_class',
): void {
  if (!map.getLayer(CIRCLE_LAYER)) return;
  const expression =
    mode === 'access_type'
      ? ACCESS_COLOURS
      : mode === 'depth_class'
        ? DEPTH_COLOURS
        : TYPE_COLOURS;
  map.setPaintProperty(CIRCLE_LAYER, 'circle-color', expression);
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

export async function addPreciousLayers(
  map: MlMap,
  base: string,
  onSelectProvince?: (provinceId: string) => void,
): Promise<void> {
  const [provinces, fairways, clusters, indicators, sites] = await Promise.all([
    fetch(`${base}data/precious/provinces.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/fairways.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/clusters.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/indicators.geojson`).then((r) => (r.ok ? r.json() : null)),
    fetch(`${base}data/precious/sites.geojson`).then((r) => (r.ok ? r.json() : null)),
  ]).catch(() => [null, null, null, null, null]);
  if (!provinces) return;
  for (const feature of provinces.features ?? []) {
    const id = String(feature.properties?.id ?? '');
    const bounds = _boundsFromFeature(feature);
    if (id && bounds) preciousBounds.set(id, bounds);
  }
  const addSource = (id: string, data: unknown) => {
    if (map.getSource(id)) return;
    map.addSource(id, { type: 'geojson', data: data as never });
  };
  addSource(PRECIOUS_PROVINCES_SOURCE, provinces);
  if (fairways) addSource(PRECIOUS_FAIRWAYS_SOURCE, fairways);
  if (clusters) addSource(PRECIOUS_CLUSTERS_SOURCE, clusters);
  if (indicators) addSource(PRECIOUS_INDICATORS_SOURCE, indicators);
  if (sites) addSource(PRECIOUS_SITES_SOURCE, sites);

  const hidden = { visibility: 'none' as const };
  map.addLayer(
    {
      id: 'precious-provinces-fill',
      type: 'fill',
      source: PRECIOUS_PROVINCES_SOURCE,
      layout: hidden,
      paint: {
        'fill-color': [
          'interpolate',
          ['linear'],
          ['get', 'confidence'],
          0.2,
          '#f5f0e6',
          0.5,
          '#fbbf24',
          0.85,
          '#b45309',
        ],
        'fill-opacity': 0.22,
      },
    },
    CIRCLE_LAYER,
  );
  map.addLayer(
    {
      id: 'precious-provinces-line',
      type: 'line',
      source: PRECIOUS_PROVINCES_SOURCE,
      layout: hidden,
      paint: {
        'line-color': '#92400e',
        'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1, 10, 2],
        'line-dasharray': [3, 2],
        'line-opacity': 0.8,
      },
    },
    CIRCLE_LAYER,
  );
  if (fairways) {
    map.addLayer(
      {
        id: 'precious-fairways-fill',
        type: 'fill',
        source: PRECIOUS_FAIRWAYS_SOURCE,
        layout: hidden,
        paint: {
          'fill-color': '#b45309',
          'fill-opacity': ['interpolate', ['linear'], ['get', 'confidence'], 0.2, 0.05, 0.85, 0.35],
        },
      },
      CIRCLE_LAYER,
    );
    map.addLayer(
      {
        id: 'precious-fairways-line',
        type: 'line',
        source: PRECIOUS_FAIRWAYS_SOURCE,
        layout: hidden,
        paint: { 'line-color': '#7c2d12', 'line-width': 1.2, 'line-opacity': 0.8 },
      },
      CIRCLE_LAYER,
    );
  }
  if (clusters) {
    map.addLayer(
      {
        id: 'precious-clusters-line',
        type: 'line',
        source: PRECIOUS_CLUSTERS_SOURCE,
        layout: hidden,
        paint: {
          'line-color': '#0f766e',
          'line-width': 1.4,
          'line-dasharray': [2, 2],
          'line-opacity': 0.9,
        },
      },
      CIRCLE_LAYER,
    );
  }
  if (indicators) {
    map.addLayer({
      id: 'precious-indicators-points',
      type: 'circle',
      source: PRECIOUS_INDICATORS_SOURCE,
      layout: hidden,
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 2.5, 12, 4.5],
        'circle-color': [
          'match',
          ['get', 'kind'],
          'quartz_vein',
          '#eab308',
          'gossan',
          '#b45309',
          'basalt_lava',
          '#7c3aed',
          'rhyolite_tuff',
          '#db2777',
          'felsic_intrusion',
          '#dc2626',
          'mafic_intrusion',
          '#4c1d95',
          'geosite',
          '#0f766e',
          'mineralised_fault',
          '#475569',
          '#9ca3af',
        ],
        'circle-opacity': 0.8,
        'circle-stroke-color': '#fffdf7',
        'circle-stroke-width': 0.5,
      },
    });
  }
  if (sites) {
    map.addLayer({
      id: 'precious-sites-circles',
      type: 'circle',
      source: PRECIOUS_SITES_SOURCE,
      layout: hidden,
      paint: {
        'circle-radius': [
          'interpolate',
          ['linear'],
          ['get', 'p50_oz'],
          0,
          2,
          10000,
          4,
          100000,
          8,
          1000000,
          14,
        ],
        'circle-color': [
          'match',
          ['get', 'commodity'],
          'AU',
          '#d97706',
          'AG',
          '#64748b',
          'AU+AG',
          '#7c3aed',
          '#9ca3af',
        ],
        'circle-opacity': 0.8,
        'circle-stroke-color': '#fffdf7',
        'circle-stroke-width': 0.5,
      },
    });
  }
  if (onSelectProvince) {
    map.on('click', 'precious-provinces-fill', (event) => {
      const id = event.features?.[0]?.properties?.id;
      if (id) onSelectProvince(String(id));
    });
    map.on('mouseenter', 'precious-provinces-fill', () => {
      map.getCanvas().style.cursor = 'pointer';
    });
    map.on('mouseleave', 'precious-provinces-fill', () => {
      map.getCanvas().style.cursor = '';
    });
  }
}

export function setPreciousFocus(map: MlMap, enabled: boolean, provinceId: string | null): void {
  for (const layer of PRECIOUS_ALL_LAYERS) {
    if (!map.getLayer(layer)) continue;
    map.setLayoutProperty(layer, 'visibility', enabled ? 'visible' : 'none');
  }
  if (!enabled) return;
  const provinceFilter = provinceId ? ['==', ['get', 'id'], provinceId] : null;
  if (map.getLayer('precious-provinces-fill')) {
    map.setFilter('precious-provinces-fill', provinceFilter as never);
    map.setFilter('precious-provinces-line', provinceFilter as never);
  }
  for (const layer of ['precious-fairways-fill', 'precious-fairways-line', 'precious-clusters-line', 'precious-indicators-points', 'precious-sites-circles']) {
    if (!map.getLayer(layer)) continue;
    map.setFilter(layer, provinceId ? ['==', ['get', 'province_id'], provinceId] : null);
  }
  const bounds = provinceId ? preciousBounds.get(provinceId) : null;
  if (bounds) map.fitBounds(bounds, { padding: 48, duration: 900, maxZoom: 11 });
}

export async function createMap(
  container: HTMLElement,
  base: string,
  initial: InitialView,
  onSelect: (site: SiteFeature | null) => void,
  onSelectDistrict: (districtId: string) => void,
  onSelectProvince?: (provinceId: string) => void,
): Promise<{ map: MlMap; layers: LayerConfig[] }> {
  ensureProtocol();
  const map = new maplibregl.Map({
    container,
    style: 'https://tiles.openfreemap.org/styles/positron',
    center: [initial.lon, initial.lat],
    zoom: initial.z,
    attributionControl: false,
    maxBounds: [
      [-7.5, 50.5],
      [-1.2, 54.6],
    ],
  });

  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left');
  map.addControl(
    new maplibregl.AttributionControl({
      compact: true,
      customAttribution:
        'Mines: Natural Resources Wales · Geology: BGS © UKRI · OSM contributors · <a href="' +
        base +
        'data/llms.txt">data notes</a>',
    }),
    'bottom-right',
  );

  const response = await fetch(`${base}data/layers.json`)
    .then((result) => (result.ok ? result.json() : null))
    .catch(() => null);
  const configs: LayerConfig[] = response?.layers ?? [];
  const hillshadeConfig = configs.find((layer) => layer.id === 'hillshade');

  return new Promise((resolve) => {
    map.once('load', () => {
      if (hillshadeConfig) {
        map.addSource('hillshade', {
          type: 'raster',
          tiles: [`${base}data/hillshade_tiles/{z}/{x}/{y}.png`],
          tileSize: 256,
          minzoom: hillshadeConfig.min_zoom ?? 6,
          maxzoom: hillshadeConfig.max_zoom ?? 11,
        });
        map.addLayer({
          id: 'hillshade-raster',
          type: 'raster',
          source: 'hillshade',
          layout: {
            visibility: hillshadeConfig.default === false ? 'none' : 'visible',
          },
          paint: { 'raster-opacity': 0.45, 'raster-resampling': 'linear' },
        });
      }

      const geology = configs.filter(
        (layer) => !['sites', 'districts', 'heritage', 'hillshade'].includes(layer.id),
      );
      for (const layer of geology) addGeologyLayers(map, layer, base);

      const districtConfig = configs.find((layer) => layer.id === 'districts');
      if (districtConfig) addDistrictLayers(map, districtConfig, base);
      const heritageConfig = configs.find((layer) => layer.id === 'heritage');
      if (heritageConfig) addHeritageLayers(map, heritageConfig, base);

      const siteLayer = configs.find((layer) => layer.id === 'sites');
      const useTiles = Boolean(siteLayer?.pmtiles) && siteLayer?.available !== false;
      if (useTiles && siteLayer?.pmtiles) {
        map.addSource(SOURCE_ID, {
          type: 'vector',
          url: `pmtiles://${window.location.origin}${base}data/${siteLayer.pmtiles}`,
        });
        addSiteLayers(map, true);
      } else {
        fetch(`${base}data/sites.geojson`)
          .then((result) => result.json())
          .then((geojson) => {
            map.addSource(SOURCE_ID, { type: 'geojson', data: geojson });
            addSiteLayers(map, false);
            preciousLayersReady = addPreciousLayers(map, base, onSelectProvince);
            resolve({ map, layers: configs });
          });
        return;
      }

      const popup = new maplibregl.Popup({ closeButton: true, maxWidth: '320px' });

      if (districtConfig) {
        map.on('click', DISTRICT_LAYER, (event) => {
          const feature = event.features?.[0];
          const districtId = feature?.properties?.district_id;
          if (districtId) onSelectDistrict(String(districtId));
        });
        map.on('mouseenter', DISTRICT_LAYER, () => {
          map.getCanvas().style.cursor = 'pointer';
        });
        map.on('mouseleave', DISTRICT_LAYER, () => {
          map.getCanvas().style.cursor = '';
        });
      }

      if (heritageConfig) {
        map.on('click', HERITAGE_LAYER, (event) => {
          const feature = event.features?.[0];
          if (!feature) return;
          const props = (feature.properties ?? {}) as Record<string, unknown>;
          const url = props.url ? String(props.url) : '';
          popup
            .setLngLat(event.lngLat)
            .setHTML(
              `<strong>${escapeHtml(props.name ?? 'Heritage feature')}</strong>` +
                `<br><small>${escapeHtml(props.site_type ?? '')} · ${escapeHtml(props.period ?? '')}</small>` +
                `<br><small>${escapeHtml(props.evidence ?? '')}</small>` +
                (url
                  ? `<br><a href="${escapeHtml(url)}" target="_blank" rel="noreferrer">Coflein record</a>`
                  : ''),
            )
            .addTo(map);
        });
        map.on('mouseenter', HERITAGE_LAYER, () => {
          map.getCanvas().style.cursor = 'pointer';
        });
        map.on('mouseleave', HERITAGE_LAYER, () => {
          map.getCanvas().style.cursor = '';
        });
      }

      for (const layer of geology) {
        if (!layer.pmtiles || layer.available === false) continue;
        const layerIds =
          layer.kind === 'line' ? [`geo-${layer.id}-line`] : [`geo-${layer.id}-fill`];
        for (const layerId of layerIds) {
          map.on('click', layerId, (event) => {
            const siteHits = map.queryRenderedFeatures(event.point, { layers: [CIRCLE_LAYER] });
            if (siteHits.length) return;
            const feature = event.features?.[0];
            if (!feature) return;
            popup
              .setLngLat(event.lngLat)
              .setHTML(popupHtml(layer, (feature.properties ?? {}) as Record<string, unknown>))
              .addTo(map);
          });
          map.on('mouseenter', layerId, () => {
            map.getCanvas().style.cursor = 'pointer';
          });
          map.on('mouseleave', layerId, () => {
            map.getCanvas().style.cursor = '';
          });
        }
      }

      map.on('click', CIRCLE_LAYER, (event) => {
        const feature = event.features?.[0];
        if (!feature) return;
        const properties = (feature.properties ?? {}) as Record<string, unknown>;
        const geometry = feature.geometry as
          | { type: string; coordinates: [number, number] }
          | undefined;
        const coordinates = geometry?.coordinates ?? [event.lngLat.lng, event.lngLat.lat];
        popup.remove();
        onSelect(normaliseFeature(properties, coordinates[0], coordinates[1]));
      });

      map.on('click', (event) => {
        const hits = map.queryRenderedFeatures(event.point, {
          layers: [
            CIRCLE_LAYER,
            ...(districtConfig ? [DISTRICT_LAYER] : []),
            ...(heritageConfig ? [HERITAGE_LAYER] : []),
            ...geology.flatMap((layer) => geologyLayerIds(layer.id)),
            ...PRECIOUS_ALL_LAYERS,
          ].filter((id) => map.getLayer(id)),
        });
        if (!hits.length) {
          popup.remove();
          onSelect(null);
        }
      });

      map.on('mouseenter', CIRCLE_LAYER, () => {
        map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', CIRCLE_LAYER, () => {
        map.getCanvas().style.cursor = '';
      });

      preciousLayersReady = addPreciousLayers(map, base, onSelectProvince);

      resolve({ map, layers: configs });
    });
  });
}

export interface HistoryFocusPoint {
  lon: number;
  lat: number;
  label: string;
  index: number;
  zoom?: number;
}

function historySitesLayer(map: MlMap, siteIds: string[], visible: boolean): void {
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
  points: HistoryFocusPoint[],
  siteIds: string[] = [],
  activeIndex = 0,
): void {
  const data = {
    type: 'FeatureCollection' as const,
    features: points.map((point) => ({
      type: 'Feature' as const,
      geometry: { type: 'Point' as const, coordinates: [point.lon, point.lat] },
      properties: { label: point.label, index: point.index },
    })),
  };
  const existing = map.getSource(HISTORY_SOURCE) as GeoJSONSource | undefined;
  if (existing) {
    existing.setData(data);
  } else {
    map.addSource(HISTORY_SOURCE, { type: 'geojson', data });
    map.addLayer({
      id: HISTORY_CIRCLES,
      type: 'circle',
      source: HISTORY_SOURCE,
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 7, 10, 11, 14, 16],
        'circle-color': [
          'case',
          ['==', ['get', 'index'], activeIndex],
          '#b45309',
          '#0f766e',
        ],
        'circle-opacity': 0.9,
        'circle-stroke-color': '#fffdf7',
        'circle-stroke-width': 2,
      },
    });
    map.addLayer({
      id: HISTORY_LABELS,
      type: 'symbol',
      source: HISTORY_SOURCE,
      layout: {
        'text-field': ['to-string', ['get', 'index']],
        'text-font': ['Noto Sans Regular'],
        'text-size': 11,
        'text-offset': [0, 0],
      },
      paint: {
        'text-color': '#ffffff',
      },
    });
  }
  map.setPaintProperty(HISTORY_CIRCLES, 'circle-color', [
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
