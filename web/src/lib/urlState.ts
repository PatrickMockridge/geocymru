import {
  COMMODITY_UNIVERSE,
  LAYER_UNIVERSE,
  SITE_TYPE_UNIVERSE,
  decodeSet,
  encodeSet,
} from './filters';

export interface ViewState {
  z: number;
  lat: number;
  lon: number;
  types: string[];
  commodities: string[];
  minSources: number;
  layers: Record<string, boolean> | null;
  query: string;
  site: string | null;
  district?: string | null;
  theme?: string | null;
  entity?: string | null;
  province?: string | null;
  stop?: number | null;
}

export const DEFAULT_STATE: ViewState = {
  z: 7,
  lat: 52.45,
  lon: -3.6,
  types: [...SITE_TYPE_UNIVERSE],
  commodities: [...COMMODITY_UNIVERSE],
  minSources: 1,
  layers: null,
  query: '',
  site: null,
  district: null,
  theme: null,
  entity: null,
  province: null,
  stop: null,
};

function number(value: string | null, fallback: number): number {
  if (value === null || value === '') return fallback;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function parseLayers(value: string | null): Record<string, boolean> | null {
  if (value === null) return null;
  if (value === 'all') {
    return Object.fromEntries(LAYER_UNIVERSE.map((id) => [id, true]));
  }
  if (value === 'none' || value === '') {
    return Object.fromEntries(LAYER_UNIVERSE.map((id) => [id, false]));
  }
  const allowed = new Set(LAYER_UNIVERSE);
  const visible = new Set(value.split(',').filter((id) => allowed.has(id)));
  return Object.fromEntries(LAYER_UNIVERSE.map((id) => [id, visible.has(id)]));
}

function encodeLayers(layers: Record<string, boolean> | null): string | null {
  if (layers === null) return null;
  const values = LAYER_UNIVERSE.map((id) => layers[id] ?? false);
  if (values.every(Boolean)) return 'all';
  if (values.every((value) => !value)) return 'none';
  return LAYER_UNIVERSE.filter((id) => layers[id]).join(',');
}

export function parseUrl(search: string): ViewState {
  const params = new URLSearchParams(search);
  return {
    z: Math.min(16, Math.max(0, number(params.get('z'), DEFAULT_STATE.z))),
    lat: Math.min(54, Math.max(51, number(params.get('lat'), DEFAULT_STATE.lat))),
    lon: Math.min(-2, Math.max(-6, number(params.get('lon'), DEFAULT_STATE.lon))),
    types: decodeSet(params.get('types'), SITE_TYPE_UNIVERSE),
    commodities: decodeSet(params.get('commodities'), COMMODITY_UNIVERSE),
    minSources: Math.min(3, Math.max(1, number(params.get('min'), 1))),
    layers: parseLayers(params.get('layers')),
    query: params.get('q') ?? '',
    site: params.get('site'),
    district: params.get('district'),
    theme: params.get('theme'),
    entity: params.get('entity'),
    province: params.get('province'),
    stop: params.get('theme')
      ? Math.min(20, Math.max(0, Math.round(number(params.get('stop'), 0))))
      : null,
  };
}

export function toSearchParams(state: ViewState): string {
  const params = new URLSearchParams();
  params.set('z', state.z.toFixed(2));
  params.set('lat', state.lat.toFixed(4));
  params.set('lon', state.lon.toFixed(4));

  const types = encodeSet(state.types, SITE_TYPE_UNIVERSE);
  if (types !== 'all') params.set('types', types);
  const commodities = encodeSet(state.commodities, COMMODITY_UNIVERSE);
  if (commodities !== 'all') params.set('commodities', commodities);

  const layers = encodeLayers(state.layers);
  if (layers !== null) params.set('layers', layers);
  if (state.minSources > 1) params.set('min', String(state.minSources));
  if (state.query) params.set('q', state.query);
  if (state.site) {
    params.set('site', state.site);
  } else if (state.theme) {
    params.set('theme', state.theme);
    if (state.stop != null && state.stop > 0) params.set('stop', String(state.stop));
  } else if (state.entity) {
    params.set('entity', state.entity);
  } else if (state.district) {
    params.set('district', state.district);
  } else if (state.province) {
    params.set('province', state.province);
  }
  return params.toString();
}
