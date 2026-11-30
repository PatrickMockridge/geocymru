// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * The static bridge between config layer ids and MapLibre layer ids.
 *
 * The normative contract is docs/rendering-standard.md R7/R8. This module is
 * constants only: it performs no I/O and has no ambient reads. Keep the ids in
 * sync with config/layers.yaml and web/src/interaction/registry.ts; the
 * layerPlan test and ui-gate enforce the union.
 */

import type { MapLayerId } from '../interaction/registry';

export interface LayerConfig {
  id: string;
  title: string;
  kind: 'fill' | 'line' | 'vector' | 'image' | 'raster' | 'circle';
  path?: string;
  pmtiles?: string;
  source_layer?: string;
  min_zoom?: number;
  max_zoom?: number;
  default?: boolean;
  available?: boolean;
  colour?: string;
  colour_by?: string;
  colours?: Record<string, string>;
  dash?: number[];
  opacity?: number;
  radius?: number;
}

export const CONFIG_LAYER_IDS = [
  'sites',
  'bedrock',
  'superficial',
  'faults',
  'gcr',
  'rigs',
  'districts',
  'heritage',
  'hillshade',
  'hypsometric',
  'wfd_rivers',
  'contours',
  'alluvial_gold',
  'mine_structure',
  'railways',
  'railways_heritage',
  'railways_historic',
  'railways_historical',
] as const;

export type ConfigLayerId = (typeof CONFIG_LAYER_IDS)[number];

export const CONFIG_LAYER_FAMILY: Record<ConfigLayerId, readonly MapLayerId[]> = {
  sites: ['sites-circles', 'sites-labels'],
  bedrock: ['geo-bedrock-fill', 'geo-bedrock-line'],
  superficial: ['geo-superficial-fill', 'geo-superficial-line'],
  faults: ['geo-faults-line', 'geo-faults-hit'],
  gcr: ['geo-gcr-fill', 'geo-gcr-line', 'geo-gcr-symbol'],
  rigs: ['geo-rigs-fill', 'geo-rigs-line', 'geo-rigs-symbol'],
  districts: ['districts-fill', 'districts-line', 'districts-label'],
  heritage: ['heritage-points'],
  hillshade: ['hillshade-raster'],
  hypsometric: ['hypsometric-raster'],
  wfd_rivers: ['geo-wfd_rivers-line'],
  contours: ['geo-contours-line'],
  alluvial_gold: ['geo-alluvial_gold-line', 'geo-alluvial_gold-hit'],
  mine_structure: ['geo-mine_structure-line', 'geo-mine_structure-hit'],
  railways: ['geo-railways-line', 'geo-railways-hit'],
  railways_heritage: ['geo-railways_heritage-line', 'geo-railways_heritage-hit'],
  railways_historic: ['geo-railways_historic-line', 'geo-railways_historic-hit'],
  railways_historical: ['geo-railways_historical-line', 'geo-railways_historical-hit'],
};

export const PRECIOUS_UNIT_LAYER_IDS = [
  'precious-units-fill',
  'precious-units-line',
] as const satisfies readonly MapLayerId[];

export const PRECIOUS_TRACT_LAYER_IDS = [
  'precious-tracts-geology-fill',
  'precious-tracts-geology-line',
  'precious-tracts-brownfield-fill',
  'precious-tracts-brownfield-line',
] as const satisfies readonly MapLayerId[];

export const PRECIOUS_SITE_LAYER_IDS = [
  'precious-sites-circles',
  'precious-sites-symbol',
] as const satisfies readonly MapLayerId[];

export const PRECIOUS_TARGET_LAYER_IDS = [
  'precious-targets-fill',
  'precious-targets-line',
] as const satisfies readonly MapLayerId[];

export const PRECIOUS_ALL_LAYER_IDS = [
  ...PRECIOUS_UNIT_LAYER_IDS,
  ...PRECIOUS_TRACT_LAYER_IDS,
  ...PRECIOUS_SITE_LAYER_IDS,
  ...PRECIOUS_TARGET_LAYER_IDS,
] as const satisfies readonly MapLayerId[];

export const HISTORY_LAYER_IDS = [
  'history-focus-circles',
  'history-focus-labels',
  'history-site-highlight',
] as const satisfies readonly MapLayerId[];

/**
 * MapLibre layers that are not toggled by a config layer: the precious
 * overlay, the history focus, and the three selection halos.
 */
export const DERIVED_LAYER_IDS: readonly MapLayerId[] = [
  ...PRECIOUS_ALL_LAYER_IDS,
  ...HISTORY_LAYER_IDS,
  'selection-site-halo',
  'selection-district-halo',
  'selection-unit-halo',
];

export function isConfigLayerId(id: string): id is ConfigLayerId {
  return (CONFIG_LAYER_IDS as readonly string[]).includes(id);
}

export function familyOf(id: ConfigLayerId): readonly MapLayerId[] {
  return CONFIG_LAYER_FAMILY[id];
}
