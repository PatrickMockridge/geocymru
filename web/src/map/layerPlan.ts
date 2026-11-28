/**
 * The static bridge between config layer ids and MapLibre layer ids.
 *
 * The normative contract is docs/rendering-standard.md R7/R8. This module is
 * constants only: it performs no I/O and has no ambient reads. Keep the ids in
 * sync with config/layers.yaml and web/src/interaction/registry.ts; the
 * layerPlan test and ui-gate enforce the union.
 */

import type { MapLayerId } from '../interaction/registry';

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
] as const;

export type ConfigLayerId = (typeof CONFIG_LAYER_IDS)[number];

export const CONFIG_LAYER_FAMILY: Record<ConfigLayerId, readonly MapLayerId[]> = {
  sites: ['sites-circles', 'sites-labels', 'selection-site-halo'],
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
};

/**
 * MapLibre layers that are not toggled by a config layer: the precious
 * overlay, the history focus, and the district/unit selection halos.
 */
export const DERIVED_LAYER_IDS: readonly MapLayerId[] = [
  'precious-units-fill',
  'precious-units-line',
  'precious-tracts-geology-fill',
  'precious-tracts-geology-line',
  'precious-tracts-brownfield-fill',
  'precious-tracts-brownfield-line',
  'precious-sites-circles',
  'precious-sites-symbol',
  'history-focus-circles',
  'history-focus-labels',
  'history-site-highlight',
  'selection-district-halo',
  'selection-unit-halo',
];
