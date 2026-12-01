// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import {
  COMMODITY_UNIVERSE,
  DISTRICT_UNIVERSE,
  LAYER_UNIVERSE,
  SITE_SOURCE_UNIVERSE,
  SITE_TYPE_UNIVERSE,
  decodeSet,
  encodeSet,
} from '../lib/filters';
import type {
  ColourMode,
  Focus,
  GuideRef,
  Lookups,
  PreciousOverlay,
  SynthesisMode,
  UrlFocus,
  UrlModel,
  UiState,
} from './model';

export const DEFAULT_COLOUR: ColourMode = 'site_type';
export const DEFAULT_PRECIOUS: PreciousOverlay = { kind: 'off' };

export const DEFAULT_URL_MODEL: UrlModel = {
  view: { z: 7, lat: 52.45, lon: -3.6 },
  filters: {
    types: [...SITE_TYPE_UNIVERSE],
    commodities: [...COMMODITY_UNIVERSE],
    minSources: 1,
    districts: [...DISTRICT_UNIVERSE],
    sources: [...SITE_SOURCE_UNIVERSE],
    yearMin: 0,
    yearMax: 9999,
    minConfidence: 0,
  },
  layers: null,
  query: '',
  colourBy: DEFAULT_COLOUR,
  precious: DEFAULT_PRECIOUS,
  terrain3d: false,
  synthesis: 'off',
  focus: { kind: 'none' },
  guide: null,
};

function decodeSynthesis(value: string | null): SynthesisMode {
  if (value === 'gold' || value === 'silver') return value;
  return 'off';
}

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

const GUIDE_SLUG_ALIASES: Record<string, string> = {
  'rheidol-silver': 'welsh-silver',
};

const GUIDE_SECTION_ALIASES: Record<string, Record<string, string>> = {
  'rheidol-silver': {
    cwmystwyth: 'central-wales',
    rheidol: 'central-wales',
    goginan: 'central-wales',
  },
};

function decodeGuide(params: URLSearchParams): GuideRef | null {
  const rawSlug = params.get('guide');
  if (!rawSlug || !SLUG.test(rawSlug)) return null;
  const slug = GUIDE_SLUG_ALIASES[rawSlug] ?? rawSlug;
  const rawSection = params.get('section');
  let section = rawSection && SLUG.test(rawSection) ? rawSection : null;
  if (section) section = GUIDE_SECTION_ALIASES[rawSlug]?.[section] ?? section;
  return { slug, section };
}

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

function encodeLayers(layers: Readonly<Record<string, boolean>> | null): string | null {
  if (layers === null) return null;
  const values = LAYER_UNIVERSE.map((id) => layers[id] ?? false);
  if (values.every(Boolean)) return 'all';
  if (values.every((value) => !value)) return 'none';
  return LAYER_UNIVERSE.filter((id) => layers[id]).join(',');
}

function decodeColour(value: string | null): ColourMode {
  if (value === 'access_type' || value === 'depth_class') return value;
  return DEFAULT_COLOUR;
}

function decodePrecious(value: string | null): PreciousOverlay {
  if (value === 'all') return { kind: 'all' };
  if (value?.startsWith('unit:') && value.length > 'unit:'.length) {
    return { kind: 'unit', unitId: value.slice('unit:'.length) };
  }
  return DEFAULT_PRECIOUS;
}

function decodeFocus(params: URLSearchParams): UrlFocus {
  const site = params.get('site');
  if (site) return { kind: 'site', id: site };
  const theme = params.get('theme');
  if (theme) {
    const stop = Math.min(20, Math.max(0, Math.round(number(params.get('stop'), 0))));
    return params.get('view') === 'stop'
      ? { kind: 'stop', id: theme, stop }
      : { kind: 'theme', id: theme, stop };
  }
  const entity = params.get('entity');
  if (entity) return { kind: 'entity', id: entity };
  const district = params.get('district');
  if (district) return { kind: 'district', id: district };
  const unit = params.get('unit') ?? params.get('province');
  if (unit) return { kind: 'unit', id: unit };
  const reach = params.get('reach');
  if (reach) return { kind: 'reach', id: reach };
  const org = params.get('org');
  if (org) {
    return { kind: 'org', id: org.includes(':') ? org : `tenure:org:${org}` };
  }
  const asset = params.get('asset');
  if (asset) {
    return { kind: 'asset', id: asset.includes(':') ? asset : `tenure:asset:${asset}` };
  }
  return { kind: 'none' };
}

export function parseUrl(search: string): UrlModel {
  const params = new URLSearchParams(search);
  return {
    view: {
      z: Math.min(16, Math.max(0, number(params.get('z'), DEFAULT_URL_MODEL.view.z))),
      lat: Math.min(54, Math.max(51, number(params.get('lat'), DEFAULT_URL_MODEL.view.lat))),
      lon: Math.min(-2, Math.max(-6, number(params.get('lon'), DEFAULT_URL_MODEL.view.lon))),
    },
    filters: {
      types: decodeSet(params.get('types'), SITE_TYPE_UNIVERSE),
      commodities: decodeSet(params.get('commodities'), COMMODITY_UNIVERSE),
      minSources: Math.min(3, Math.max(1, Math.round(number(params.get('min'), 1)))),
      districts: decodeSet(params.get('districts'), DISTRICT_UNIVERSE),
      sources: decodeSet(params.get('sources'), SITE_SOURCE_UNIVERSE),
      yearMin: Math.max(0, Math.round(number(params.get('year_min'), 0))),
      yearMax: Math.min(9999, Math.round(number(params.get('year_max'), 9999))),
      minConfidence: Math.min(1, Math.max(0, number(params.get('conf'), 0))),
    },
    layers: parseLayers(params.get('layers')),
    query: params.get('q') ?? '',
    colourBy: decodeColour(params.get('colour')),
    precious: decodePrecious(params.get('precious')),
    terrain3d: params.get('dem3d') === '1',
    synthesis: decodeSynthesis(params.get('synthesis')),
    focus: decodeFocus(params),
    guide: decodeGuide(params),
  };
}

function unitSlug(unitId: string): string {
  return unitId.replace(/^unit:/, '').replace(/^prov:/, '');
}

function orgSlug(orgId: string): string {
  return orgId.replace(/^tenure:org:/, '');
}

function assetSlug(assetId: string): string {
  return assetId.replace(/^tenure:asset:/, '');
}

function encodeFocus(focus: UrlFocus): [string, string] | null {
  switch (focus.kind) {
    case 'none':
      return null;
    case 'site':
      return ['site', focus.id];
    case 'theme':
    case 'stop':
      return ['theme', focus.id.replace(/^hist:theme:/, '')];
    case 'entity':
      return ['entity', focus.id];
    case 'district':
      return ['district', focus.id];
    case 'unit':
      return ['unit', unitSlug(focus.id)];
    case 'reach':
      return ['reach', focus.id];
    case 'org':
      return ['org', orgSlug(focus.id)];
    case 'asset':
      return ['asset', assetSlug(focus.id)];
  }
}

export function toSearchParams(model: UrlModel): string {
  const params = new URLSearchParams();
  params.set('z', model.view.z.toFixed(2));
  params.set('lat', model.view.lat.toFixed(4));
  params.set('lon', model.view.lon.toFixed(4));

  const types = encodeSet(model.filters.types, SITE_TYPE_UNIVERSE);
  if (types !== 'all') params.set('types', types);
  const commodities = encodeSet(model.filters.commodities, COMMODITY_UNIVERSE);
  if (commodities !== 'all') params.set('commodities', commodities);
  const districts = encodeSet(model.filters.districts, DISTRICT_UNIVERSE);
  if (districts !== 'all') params.set('districts', districts);
  const sources = encodeSet(model.filters.sources, SITE_SOURCE_UNIVERSE);
  if (sources !== 'all') params.set('sources', sources);
  if (model.filters.yearMin > 0) params.set('year_min', String(model.filters.yearMin));
  if (model.filters.yearMax < 9999) params.set('year_max', String(model.filters.yearMax));
  if (model.filters.minConfidence > 0) {
    params.set('conf', String(model.filters.minConfidence));
  }
  const layers = encodeLayers(model.layers);
  if (layers !== null) params.set('layers', layers);
  if (model.filters.minSources > 1) params.set('min', String(model.filters.minSources));
  if (model.query) params.set('q', model.query);
  if (model.colourBy !== DEFAULT_COLOUR) params.set('colour', model.colourBy);
  if (model.precious.kind === 'all') params.set('precious', 'all');
  if (model.precious.kind === 'unit') {
    params.set('precious', `unit:${unitSlug(model.precious.unitId)}`);
  }
  if (model.terrain3d) params.set('dem3d', '1');
  if (model.synthesis !== 'off') params.set('synthesis', model.synthesis);
  if (model.guide) {
    params.set('guide', model.guide.slug);
    if (model.guide.section) params.set('section', model.guide.section);
  }

  const focus = encodeFocus(model.focus);
  if (focus) {
    params.set(focus[0], focus[1]);
    if (model.focus.kind === 'theme' && model.focus.stop > 0) {
      params.set('stop', String(model.focus.stop));
    }
    if (model.focus.kind === 'stop') {
      params.set('stop', String(model.focus.stop));
      params.set('view', 'stop');
    }
  }
  return params.toString();
}

export function urlModelOf(state: UiState): UrlModel {
  let focus: UrlFocus = { kind: 'none' };
  switch (state.focus.kind) {
    case 'site':
      focus = { kind: 'site', id: state.focus.site.site_id };
      break;
    case 'theme':
      focus = { kind: 'theme', id: state.focus.themeId, stop: state.focus.stopIndex };
      break;
    case 'stop':
      focus = { kind: 'stop', id: state.focus.themeId, stop: state.focus.stopIndex };
      break;
    case 'pin-choice':
      focus = { kind: 'none' };
      break;
    case 'entity':
      focus = { kind: 'entity', id: state.focus.entityId };
      break;
    case 'district':
      focus = { kind: 'district', id: state.focus.districtId };
      break;
    case 'unit':
      focus = { kind: 'unit', id: state.focus.unitId };
      break;
    case 'reach':
      focus = { kind: 'reach', id: state.focus.wbid };
      break;
    case 'org':
      focus = { kind: 'org', id: state.focus.orgId };
      break;
    case 'asset':
      focus = { kind: 'asset', id: state.focus.assetId };
      break;
    case 'none':
      focus = { kind: 'none' };
      break;
  }
  return {
    view: state.view,
    filters: state.filters,
    layers: state.layers.visibility,
    query: state.query,
    colourBy: state.colourBy,
    precious: state.precious,
    terrain3d: state.terrain3d,
    synthesis: state.synthesis,
    focus,
    guide: state.guide,
  };
}

export function resolveFocus(focus: UrlFocus, lookups: Lookups): Focus {
  switch (focus.kind) {
    case 'none':
      return { kind: 'none' };
    case 'site': {
      const site = lookups.site(focus.id);
      return site ? { kind: 'site', site } : { kind: 'none' };
    }
    case 'theme':
      return lookups.theme(focus.id)
        ? { kind: 'theme', themeId: focus.id, stopIndex: focus.stop }
        : { kind: 'none' };
    case 'stop':
      return lookups.theme(focus.id)
        ? { kind: 'stop', themeId: focus.id, stopIndex: focus.stop }
        : { kind: 'none' };
    case 'entity':
      return lookups.entity(focus.id) ? { kind: 'entity', entityId: focus.id } : { kind: 'none' };
    case 'district':
      return lookups.district(focus.id)
        ? { kind: 'district', districtId: focus.id }
        : { kind: 'none' };
    case 'unit': {
      const unitId = lookups.unit(focus.id);
      return unitId ? { kind: 'unit', unitId } : { kind: 'none' };
    }
    case 'reach': {
      const wbid = lookups.reach(focus.id);
      return wbid ? { kind: 'reach', wbid } : { kind: 'none' };
    }
    case 'org': {
      const orgId = lookups.org(focus.id);
      return orgId ? { kind: 'org', orgId } : { kind: 'none' };
    }
    case 'asset': {
      const assetId = lookups.asset(focus.id);
      return assetId ? { kind: 'asset', assetId } : { kind: 'none' };
    }
  }
}

export function resolvePrecious(
  overlay: PreciousOverlay,
  lookups: Lookups,
): PreciousOverlay {
  if (overlay.kind !== 'unit') return overlay;
  const unitId = lookups.unit(overlay.unitId);
  return unitId ? { kind: 'unit', unitId } : { kind: 'off' };
}

export function resolveGuide(
  guide: GuideRef | null,
  lookups: Lookups,
): GuideRef | null {
  return guide && lookups.guide(guide.slug) ? guide : null;
}
