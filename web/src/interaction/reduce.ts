// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import {
  COMMODITY_UNIVERSE,
  DEFAULT_FILTERS,
  DISTRICT_UNIVERSE,
  SITE_SOURCE_UNIVERSE,
  SITE_TYPE_UNIVERSE,
  clampMinSources,
} from '../lib/filters';
import { assertNever } from './match';
import type {
  Action,
  Effect,
  FeatureHit,
  GuideRef,
  Highlight,
  Lookups,
  Transition,
  UiState,
  UrlStateModel,
} from './model';
import { FEATURE_SPECS } from './registry';
import {
  DEFAULT_COLOUR,
  DEFAULT_PRECIOUS,
  DEFAULT_URL_MODEL,
  resolveFocus,
  resolveGuide,
  resolvePrecious,
  urlModelOf,
} from './url';

const EMPTY_LOOKUPS: Lookups = {
  site: () => null,
  unit: () => null,
  reach: () => null,
  theme: () => false,
  entity: () => false,
  district: () => false,
  org: () => null,
  asset: () => null,
  guide: () => false,
};

export const INITIAL_STATE: UiState = {
  focus: { kind: 'none' },
  highlight: { kind: 'none' },
  popover: null,
  filters: {
    ...DEFAULT_FILTERS,
    types: [...DEFAULT_FILTERS.types],
    commodities: [...DEFAULT_FILTERS.commodities],
    districts: [...DEFAULT_FILTERS.districts],
    sources: [...DEFAULT_FILTERS.sources],
  },
  query: '',
  layers: { visibility: {}, defaults: {} },
  colourBy: DEFAULT_COLOUR,
  precious: DEFAULT_PRECIOUS,
  terrain3d: false,
  synthesis: 'off',
  guide: null,
  sidebarOpen: false,
  view: DEFAULT_URL_MODEL.view,
  notice: null,
};

function toggle(values: readonly string[], value: string): string[] {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

function withUrl(
  state: UiState,
  mode: 'push' | 'replace',
  effects: readonly Effect[] = [],
): Transition {
  return {
    state,
    effects: [...effects, { kind: 'writeUrl', mode, model: urlModelOf(state) }],
  };
}

function plain(state: UiState, effects: readonly Effect[] = []): Transition {
  return { state, effects };
}

function focusEffects(state: UiState): Transition {
  return withUrl(state, 'push');
}

function stopIndex(value: number): number {
  return Math.min(20, Math.max(0, Math.round(value)));
}

/** Apply one complete canonical state. Used by hydrate and by guide links. */
export function applyUrlModel(
  state: UiState,
  model: UrlStateModel,
  lookups: Lookups,
  guide: GuideRef | null,
): { state: UiState; unresolvedFocus: boolean } {
  const focus = resolveFocus(model.focus, lookups);
  const precious = resolvePrecious(model.precious, lookups);
  const unresolvedFocus = model.focus.kind !== 'none' && focus.kind === 'none';
  const layers = model.layers
    ? {
        ...state.layers,
        visibility: { ...state.layers.defaults, ...model.layers },
      }
    : state.layers;
  return {
    state: {
      ...state,
      focus,
      precious,
      filters: {
        ...model.filters,
        types: [...model.filters.types],
        commodities: [...model.filters.commodities],
        districts: [...model.filters.districts],
        sources: [...model.filters.sources],
      },
      query: model.query,
      layers,
      colourBy: model.colourBy,
      terrain3d: model.terrain3d,
      synthesis: model.synthesis,
      view: model.view,
      guide,
      notice: unresolvedFocus
        ? 'The linked record could not be found.'
        : state.notice,
    },
    unresolvedFocus,
  };
}

function guideTransition(
  state: UiState,
  model: UrlStateModel,
  guide: GuideRef | null,
  label: string,
  lookups: Lookups,
): Transition {
  const applied = applyUrlModel(state, model, lookups, guide);
  const notice = applied.unresolvedFocus
    ? 'The linked record could not be found.'
    : label;
  const next = { ...applied.state, notice };
  const effects: Effect[] = [
    // Apply pitch before the camera move: a pitch animation would otherwise
    // interrupt the exact flyTo and leave the guide at an intermediate zoom.
    { kind: 'terrainPitch', enabled: model.terrain3d },
    {
      kind: 'flyTo',
      center: [model.view.lon, model.view.lat],
      zoom: model.view.z,
      exact: true,
    },
    { kind: 'writeUrl', mode: 'push', model: urlModelOf(next) },
  ];
  if (notice) effects.push({ kind: 'notice', message: notice });
  return { state: next, effects };
}

export function reduce(state: UiState, action: Action, lookups: Lookups = EMPTY_LOOKUPS): Transition {
  switch (action.type) {
    case 'openSite':
      return focusEffects({ ...state, focus: { kind: 'site', site: action.site }, popover: null });
    case 'openSiteRef': {
      const site = lookups.site(action.siteId);
      if (!site) {
        return plain({ ...state, notice: 'Site record not found.' });
      }
      return reduce(state, { type: 'openSite', site }, lookups);
    }
    case 'openDistrict':
      return focusEffects({
        ...state,
        focus: { kind: 'district', districtId: action.districtId },
        popover: null,
      });
    case 'openTheme':
      return focusEffects({
        ...state,
        focus: {
          kind: 'theme',
          themeId: action.themeId,
          stopIndex: stopIndex(action.stopIndex ?? 0),
        },
        popover: null,
      });
    case 'openStop': {
      const index = stopIndex(action.stopIndex ?? 0);
      if (!lookups.theme(action.themeId)) {
        return plain({ ...state, notice: 'Theme record not found.' });
      }
      const highlight =
        state.highlight.kind === 'theme-stops' &&
        state.highlight.themeId === action.themeId
          ? { ...state.highlight, activeIndex: index }
          : state.highlight;
      return focusEffects({
        ...state,
        focus: { kind: 'stop', themeId: action.themeId, stopIndex: index },
        highlight,
        popover: null,
      });
    }
    case 'openPinChoices': {
      if (action.choices.length === 0) return plain(state);
      return withUrl(
        {
          ...state,
          focus: { kind: 'pin-choice', choices: action.choices },
          popover: null,
        },
        'replace',
      );
    }
    case 'choosePin': {
      const spec = FEATURE_SPECS[action.choice.kind];
      const hit: FeatureHit = action.choice;
      if (spec.click === 'select') {
        return reduce({ ...state, focus: { kind: 'none' } }, spec.toAction(hit), lookups);
      }
      if (spec.click === 'info') {
        return plain({
          ...state,
          focus: { kind: 'none' },
          popover: spec.toPopover(hit),
        });
      }
      return plain({ ...state, focus: { kind: 'none' } });
    }
    case 'openEntity':
      return focusEffects({
        ...state,
        focus: { kind: 'entity', entityId: action.entityId },
        popover: null,
      });
    case 'openUnit':
      return focusEffects({
        ...state,
        focus: { kind: 'unit', unitId: action.unitId },
        popover: null,
      });
    case 'openReach':
      return focusEffects({
        ...state,
        focus: { kind: 'reach', wbid: action.wbid },
        popover: null,
      });
    case 'openOrg':
      return focusEffects({
        ...state,
        focus: { kind: 'org', orgId: action.orgId },
        popover: null,
      });
    case 'openAsset':
      return focusEffects({
        ...state,
        focus: { kind: 'asset', assetId: action.assetId },
        popover: null,
      });
    case 'selectThemeStop': {
      if (state.focus.kind !== 'theme' && state.focus.kind !== 'stop') return plain(state);
      const index = stopIndex(action.stopIndex);
      const themeId = state.focus.themeId;
      const highlight: Highlight =
        state.highlight.kind === 'theme-stops' &&
        state.highlight.themeId === themeId
          ? { ...state.highlight, activeIndex: index }
          : state.highlight;
      return focusEffects({
        ...state,
        focus:
          state.focus.kind === 'theme'
            ? { kind: 'theme', themeId, stopIndex: index }
            : { kind: 'stop', themeId, stopIndex: index },
        highlight,
      });
    }
    case 'closeFocus': {
      if (state.focus.kind === 'none' && state.popover === null) return plain(state);
      if (state.focus.kind === 'pin-choice') {
        return plain({ ...state, focus: { kind: 'none' }, popover: null });
      }
      return focusEffects({ ...state, focus: { kind: 'none' }, popover: null });
    }
    case 'showSiteOnMap':
      return plain(
        {
          ...state,
          highlight: {
            kind: 'site',
            siteId: action.siteId,
            label: action.label,
            point: action.point,
          },
        },
        [
          {
            kind: 'flyTo',
            center: action.point,
            zoom: action.zoom,
          },
        ],
      );
    case 'showThemeExtent':
      return plain(
        {
          ...state,
          highlight: {
            kind: 'theme-sites',
            themeId: action.extent.themeId,
            label: action.extent.label,
            siteIds: action.extent.siteIds,
          },
        },
        [
          {
            kind: 'fitBounds',
            bounds: action.extent.bounds,
            padding: 48,
            maxZoom: 11,
          },
        ],
      );
    case 'showStopOnMap': {
      const stop = action.stops.find((item) => item.index === action.stopIndex);
      if (!stop) return plain(state);
      return plain(
        {
          ...state,
          highlight: {
            kind: 'theme-stops',
            themeId: action.themeId,
            stops: action.stops,
            activeIndex: action.stopIndex,
          },
        },
        [{ kind: 'flyTo', center: [stop.lon, stop.lat], zoom: stop.zoom }],
      );
    }
    case 'showUnitOnMap':
      return plain(
        {
          ...state,
          precious: { kind: 'unit', unitId: action.unitId },
          highlight: { kind: 'unit', unitId: action.unitId, label: action.label },
        },
        [{ kind: 'fitUnit', unitId: action.unitId }],
      );
    case 'showReachOnMap':
      return withUrl(
        {
          ...state,
          layers: {
            ...state.layers,
            visibility: { ...state.layers.visibility, alluvial_gold: true },
          },
        },
        'replace',
        [{ kind: 'fitBounds', bounds: action.bounds, padding: 48, maxZoom: 12 }],
      );
    case 'showAssetOnMap':
      return plain(
        {
          ...state,
          highlight: {
            kind: 'asset',
            assetId: action.assetId,
            label: action.label,
            siteIds: action.siteIds,
          },
        },
        [{ kind: 'fitBounds', bounds: action.bounds, padding: 56, maxZoom: 12 }],
      );
    case 'clearHighlight':
      return plain({ ...state, highlight: { kind: 'none' } });
    case 'mapFeatureActivated': {
      const base =
        state.focus.kind === 'pin-choice'
          ? { ...state, focus: { kind: 'none' as const } }
          : state;
      const spec = FEATURE_SPECS[action.hit.kind];
      if (spec.click === 'select') {
        return reduce(base, spec.toAction(action.hit), lookups);
      }
      if (spec.click === 'info') {
        return plain({ ...base, popover: spec.toPopover(action.hit) });
      }
      return plain(base);
    }
    case 'mapBackgroundClicked':
      return state.popover === null ? plain(state) : plain({ ...state, popover: null });
    case 'toggleType':
      return withUrl(
        {
          ...state,
          filters: { ...state.filters, types: toggle(state.filters.types, action.value) },
        },
        'replace',
      );
    case 'allTypes':
      return withUrl(
        { ...state, filters: { ...state.filters, types: [...SITE_TYPE_UNIVERSE] } },
        'replace',
      );
    case 'noTypes':
      return withUrl({ ...state, filters: { ...state.filters, types: [] } }, 'replace');
    case 'toggleCommodity':
      return withUrl(
        {
          ...state,
          filters: {
            ...state.filters,
            commodities: toggle(state.filters.commodities, action.value),
          },
        },
        'replace',
      );
    case 'allCommodities':
      return withUrl(
        {
          ...state,
          filters: { ...state.filters, commodities: [...COMMODITY_UNIVERSE] },
        },
        'replace',
      );
    case 'noCommodities':
      return withUrl({ ...state, filters: { ...state.filters, commodities: [] } }, 'replace');
    case 'setMinSources':
      return withUrl(
        {
          ...state,
          filters: { ...state.filters, minSources: clampMinSources(action.value) },
        },
        'replace',
      );
    case 'toggleDistrict':
      return withUrl(
        {
          ...state,
          filters: {
            ...state.filters,
            districts: toggle(state.filters.districts, action.value),
          },
        },
        'replace',
      );
    case 'allDistricts':
      return withUrl(
        {
          ...state,
          filters: { ...state.filters, districts: [...DISTRICT_UNIVERSE] },
        },
        'replace',
      );
    case 'noDistricts':
      return withUrl({ ...state, filters: { ...state.filters, districts: [] } }, 'replace');
    case 'toggleSource':
      return withUrl(
        {
          ...state,
          filters: {
            ...state.filters,
            sources: toggle(state.filters.sources, action.value),
          },
        },
        'replace',
      );
    case 'allSources':
      return withUrl(
        {
          ...state,
          filters: { ...state.filters, sources: [...SITE_SOURCE_UNIVERSE] },
        },
        'replace',
      );
    case 'noSources':
      return withUrl({ ...state, filters: { ...state.filters, sources: [] } }, 'replace');
    case 'setYearRange':
      return withUrl(
        {
          ...state,
          filters: {
            ...state.filters,
            yearMin: Math.max(0, Math.min(action.min, action.max)),
            yearMax: Math.min(9999, Math.max(action.min, action.max)),
          },
        },
        'replace',
      );
    case 'setMinConfidence':
      return withUrl(
        {
          ...state,
          filters: {
            ...state.filters,
            minConfidence: Math.max(0, Math.min(1, action.value)),
          },
        },
        'replace',
      );
    case 'resetFilters':
      return withUrl(
        {
          ...state,
          filters: {
            ...DEFAULT_FILTERS,
            types: [...DEFAULT_FILTERS.types],
            commodities: [...DEFAULT_FILTERS.commodities],
            districts: [...DEFAULT_FILTERS.districts],
            sources: [...DEFAULT_FILTERS.sources],
          },
          query: '',
        },
        'replace',
      );
    case 'setQuery':
      return withUrl({ ...state, query: action.value }, 'replace');
    case 'setLayer':
      return withUrl(
        {
          ...state,
          layers: {
            ...state.layers,
            visibility: { ...state.layers.visibility, [action.id]: action.value },
          },
        },
        'replace',
      );
    case 'toggleLayer': {
      const current =
        state.layers.visibility[action.id] ?? state.layers.defaults[action.id] ?? false;
      return reduce(state, { type: 'setLayer', id: action.id, value: !current }, lookups);
    }
    case 'allLayers':
    case 'noLayers': {
      const ids = new Set([
        ...Object.keys(state.layers.defaults),
        ...Object.keys(state.layers.visibility),
      ]);
      const value = action.type === 'allLayers';
      return withUrl(
        {
          ...state,
          layers: {
            ...state.layers,
            visibility: Object.fromEntries([...ids].map((id) => [id, value])),
          },
        },
        'replace',
      );
    }
    case 'setLayerDefaults': {
      const defaults = Object.fromEntries(
        action.layers.map((layer) => [layer.id, layer.default === true]),
      );
      const overrides = Object.fromEntries(
        Object.entries(state.layers.visibility).filter(([id]) => id in defaults),
      );
      return plain({
        ...state,
        layers: { defaults, visibility: { ...defaults, ...overrides } },
      });
    }
    case 'setColourBy':
      return withUrl({ ...state, colourBy: action.value }, 'replace');
    case 'setPreciousOverlay':
      return withUrl({ ...state, precious: action.value }, 'replace');
    case 'setTerrain3d':
      return withUrl({ ...state, terrain3d: action.value }, 'replace', [
        { kind: 'terrainPitch', enabled: action.value },
      ]);
    case 'setSynthesis':
      return withUrl({ ...state, synthesis: action.value }, 'replace');
    case 'viewChanged':
      return withUrl({ ...state, view: action.view }, 'replace');
    case 'openGuide':
      if (!lookups.guide(action.slug)) {
        return plain({ ...state, notice: 'Guide not found.' });
      }
      return guideTransition(
        state,
        action.model,
        { slug: action.slug, section: action.section ?? null },
        action.label,
        lookups,
      );
    case 'closeGuide':
      if (!state.guide) return plain(state);
      return withUrl({ ...state, guide: null }, 'push');
    case 'setGuideSection':
      if (!state.guide) return plain(state);
      return withUrl(
        { ...state, guide: { ...state.guide, section: action.section } },
        'push',
      );
    case 'applyGuideState':
      return guideTransition(
        state,
        action.model,
        state.guide,
        action.label,
        lookups,
      );
    case 'hydrate': {
      const guide = resolveGuide(action.state.guide, lookups);
      const unresolvedGuide = action.state.guide !== null && guide === null;
      const applied = applyUrlModel(state, action.state, lookups, guide);
      return plain(
        {
          ...applied.state,
          notice: unresolvedGuide
            ? 'The linked guide could not be found.'
            : applied.state.notice,
        },
        [{ kind: 'terrainPitch', enabled: action.state.terrain3d }],
      );
    }
    case 'notice':
      return plain({ ...state, notice: action.message });
    case 'closeNotice':
      return plain({ ...state, notice: null });
    default:
      return assertNever(action);
  }
}
