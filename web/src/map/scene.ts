// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { ExpressionSpecification, FilterSpecification } from 'maplibre-gl';
import type {
  ColourMode,
  Highlight,
  InfoPopover,
  UiState,
} from '../interaction/model';
import { MAP_LAYER_IDS, type MapLayerId } from '../interaction/registry';
import { layerVisible } from '../interaction/selectors';
import { ACCESS_HEX, DEPTH_HEX, TYPE_HEX } from '../lib/colours';
import { buildSiteFilter } from '../lib/filters';
import { normalizeUnitId } from '../lib/precious';
import {
  CONFIG_LAYER_IDS,
  HISTORY_LAYER_IDS,
  PRECIOUS_SITE_LAYER_IDS,
  PRECIOUS_TARGET_LAYER_IDS,
  PRECIOUS_TRACT_LAYER_IDS,
  PRECIOUS_UNIT_LAYER_IDS,
  familyOf,
  type ConfigLayerId,
  type LayerConfig,
} from './layerPlan';

export type PaintValue =
  | ExpressionSpecification
  | string
  | number
  | boolean
  | null;

export interface LayerPatch {
  readonly layerId: MapLayerId;
  /** Position in MAP_LAYER_IDS; applied patches never reorder layers. */
  readonly z: number;
  readonly visible: boolean;
  /** Absent: keep the construction-time filter. null: clear it. */
  readonly filter?: FilterSpecification | null;
  readonly paint?: Readonly<Record<string, PaintValue>>;
}

export interface HistoryFocusPoint {
  readonly lon: number;
  readonly lat: number;
  readonly label: string;
  readonly index: number;
  readonly zoom?: number;
  readonly themeId?: string;
  readonly stopIndex?: number;
  readonly siteIds: readonly string[];
}

export interface HistoryPatch {
  readonly stops: readonly HistoryFocusPoint[];
  readonly siteIds: readonly string[];
  readonly activeIndex: number;
}

export interface Scene {
  /** Every MapLayerId except HISTORY_LAYER_IDS, in MAP_LAYER_IDS order. */
  readonly layers: readonly LayerPatch[];
  readonly history: HistoryPatch;
  readonly terrain: boolean;
  readonly popover: InfoPopover | null;
}

const EMPTY_HISTORY: HistoryPatch = {
  stops: [],
  siteIds: [],
  activeIndex: 0,
};

function paletteFor(mode: ColourMode): {
  property: string;
  palette: Readonly<Record<string, string>>;
} {
  if (mode === 'access_type') {
    return { property: 'access_type', palette: ACCESS_HEX };
  }
  if (mode === 'depth_class') {
    return { property: 'depth_class', palette: DEPTH_HEX };
  }
  return { property: 'site_type', palette: TYPE_HEX };
}

export function siteColourExpression(mode: ColourMode): ExpressionSpecification {
  const { property, palette } = paletteFor(mode);
  return [
    'match',
    ['get', property],
    ...Object.entries(palette).flat(),
    '#6b7280',
  ] as unknown as ExpressionSpecification;
}

function highlightSelection(state: UiState): {
  siteIds: string[];
  districtId: string;
  unitId: string;
} {
  let siteIds: string[] = [];
  let districtId = '';
  let unitId = '';
  const { focus, highlight } = state;
  if (highlight.kind === 'site') {
    siteIds = [highlight.siteId];
  } else if (highlight.kind === 'theme-sites') {
    siteIds = [...highlight.siteIds];
  } else if (highlight.kind === 'theme-stops') {
    siteIds = [...new Set(highlight.stops.flatMap((stop) => stop.siteIds))];
  } else if (highlight.kind === 'unit') {
    unitId = highlight.unitId;
  } else if (highlight.kind === 'asset') {
    siteIds = [...highlight.siteIds];
  } else if (focus.kind === 'site') {
    siteIds = [focus.site.site_id];
  } else if (focus.kind === 'district') {
    districtId = focus.districtId;
  } else if (focus.kind === 'unit') {
    unitId = focus.unitId;
  }
  return { siteIds, districtId, unitId };
}

function historyPatch(highlight: Highlight): HistoryPatch {
  if (highlight.kind !== 'theme-stops') return EMPTY_HISTORY;
  const seen = new Set<string>();
  const stops: HistoryFocusPoint[] = [];
  for (const stop of highlight.stops) {
    const key = `${highlight.themeId}|${stop.index}`;
    if (seen.has(key)) continue;
    seen.add(key);
    stops.push({
      lon: stop.lon,
      lat: stop.lat,
      label: stop.title,
      index: stop.index,
      zoom: stop.zoom,
      themeId: highlight.themeId,
      stopIndex: stop.index,
      siteIds: [...stop.siteIds],
    });
  }
  return {
    stops,
    siteIds: [...new Set(stops.flatMap((stop) => stop.siteIds))],
    activeIndex: highlight.activeIndex,
  };
}

export function buildScene(state: UiState, config: readonly LayerConfig[]): Scene {
  const zIndex = new Map<MapLayerId, number>(
    MAP_LAYER_IDS.map((layerId, index) => [layerId, index]),
  );
  const patches = new Map<MapLayerId, LayerPatch>();
  const put = (
    layerId: MapLayerId,
    patch: Omit<LayerPatch, 'layerId' | 'z'>,
  ): void => {
    patches.set(layerId, {
      layerId,
      z: zIndex.get(layerId) ?? 0,
      ...patch,
    });
  };

  const configDefault = new Map(
    config.map((layer) => [layer.id, layer.default === true]),
  );
  const visibleFor = (id: ConfigLayerId): boolean =>
    layerVisible(
      state.layers.visibility,
      state.layers.defaults,
      id,
      configDefault.get(id) ?? false,
    );

  for (const id of CONFIG_LAYER_IDS) {
    const visible = visibleFor(id);
    for (const layerId of familyOf(id)) put(layerId, { visible });
  }

  const siteFilter = buildSiteFilter(state.filters);
  put('sites-circles', {
    visible: visibleFor('sites'),
    filter: siteFilter,
    paint: { 'circle-color': siteColourExpression(state.colourBy) },
  });
  put('sites-labels', {
    visible: visibleFor('sites'),
    filter: siteFilter,
  });

  const preciousOn = state.precious.kind !== 'off';
  const preciousUnit =
    state.precious.kind === 'unit'
      ? normalizeUnitId(state.precious.unitId)
      : null;
  for (const layerId of PRECIOUS_UNIT_LAYER_IDS) {
    put(layerId, {
      visible: preciousOn,
      filter: preciousUnit ? ['==', ['get', 'id'], preciousUnit] : null,
    });
  }
  for (const layerId of PRECIOUS_SITE_LAYER_IDS) {
    put(layerId, {
      visible: preciousOn,
      filter: preciousUnit ? ['==', ['get', 'unit_id'], preciousUnit] : null,
    });
  }
  for (const layerId of PRECIOUS_TRACT_LAYER_IDS) {
    put(layerId, { visible: preciousOn && !preciousUnit });
  }
  const synthesisOn = state.synthesis !== 'off';
  for (const layerId of PRECIOUS_TARGET_LAYER_IDS) {
    put(layerId, {
      visible: synthesisOn,
      filter: synthesisOn
        ? (['==', ['get', 'synthesis'], state.synthesis] as unknown as FilterSpecification)
        : null,
    });
  }

  const { siteIds, districtId, unitId } = highlightSelection(state);
  const siteHaloFilter = (
    siteIds.length > 0
      ? [
          'all',
          ['in', ['get', 'site_id'], ['literal', siteIds]],
          buildSiteFilter(state.filters),
        ]
      : ['==', ['get', 'site_id'], '__none__']
  ) as unknown as FilterSpecification;
  put('selection-site-halo', {
    visible: true,
    filter: siteHaloFilter,
  });
  put('selection-district-halo', {
    visible: true,
    filter: districtId
      ? ['==', ['get', 'district_id'], districtId]
      : ['==', ['get', 'district_id'], '__none__'],
  });
  put('selection-unit-halo', {
    visible: unitId.length > 0,
    filter: unitId
      ? ['==', ['get', 'id'], unitId]
      : ['==', ['get', 'id'], '__none__'],
  });

  const historyIds = new Set<string>(HISTORY_LAYER_IDS);
  const layers = MAP_LAYER_IDS.flatMap((layerId, z): LayerPatch[] => {
    if (historyIds.has(layerId)) return [];
    const patch = patches.get(layerId);
    return [patch ?? { layerId, z, visible: false }];
  });

  return {
    layers,
    history: historyPatch(state.highlight),
    terrain: state.terrain3d,
    popover: state.popover,
  };
}
