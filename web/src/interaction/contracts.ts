// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { Action } from './model';

export type ActionDomain =
  | 'focus'
  | 'show'
  | 'filter'
  | 'layer'
  | 'overlay'
  | 'view'
  | 'map'
  | 'url'
  | 'ui';

export const ACTION_DOMAIN: { readonly [K in Action['type']]: ActionDomain } = {
  openSite: 'focus',
  openSiteRef: 'focus',
  openDistrict: 'focus',
  openTheme: 'focus',
  openStop: 'focus',
  openPinChoices: 'focus',
  choosePin: 'focus',
  openEntity: 'focus',
  openUnit: 'focus',
  openReach: 'focus',
  openOrg: 'focus',
  openAsset: 'focus',
  selectThemeStop: 'focus',
  closeFocus: 'focus',
  showSiteOnMap: 'show',
  showThemeExtent: 'show',
  showStopOnMap: 'show',
  showUnitOnMap: 'show',
  showReachOnMap: 'show',
  showAssetOnMap: 'show',
  clearHighlight: 'show',
  mapFeatureActivated: 'map',
  mapBackgroundClicked: 'map',
  toggleType: 'filter',
  allTypes: 'filter',
  noTypes: 'filter',
  toggleCommodity: 'filter',
  allCommodities: 'filter',
  noCommodities: 'filter',
  setMinSources: 'filter',
  toggleDistrict: 'filter',
  allDistricts: 'filter',
  noDistricts: 'filter',
  toggleSource: 'filter',
  allSources: 'filter',
  noSources: 'filter',
  setYearRange: 'filter',
  setMinConfidence: 'filter',
  resetFilters: 'filter',
  setQuery: 'filter',
  setLayer: 'layer',
  toggleLayer: 'layer',
  allLayers: 'layer',
  noLayers: 'layer',
  setLayerDefaults: 'layer',
  setColourBy: 'layer',
  setPreciousOverlay: 'overlay',
  setTerrain3d: 'view',
  setSynthesis: 'overlay',
  viewChanged: 'view',
  openGuide: 'show',
  closeGuide: 'ui',
  setGuideSection: 'ui',
  applyGuideState: 'show',
  hydrate: 'url',
  notice: 'ui',
  closeNotice: 'ui',
};

export const CAMERA_ACTIONS: ReadonlySet<Action['type']> = new Set([
  'showSiteOnMap',
  'showThemeExtent',
  'showStopOnMap',
  'showUnitOnMap',
  'showReachOnMap',
  'showAssetOnMap',
  'openGuide',
  'applyGuideState',
]);

export type ControlResult =
  | 'panel'
  | 'popover'
  | 'fit-bounds'
  | 'fly-to'
  | 'toggle'
  | 'external';

export interface ControlContract {
  readonly id: string;
  readonly label: string;
  readonly actionType: Action['type'];
  readonly result: ControlResult;
}

export const CONTROL_CONTRACTS: readonly ControlContract[] = [
  { id: 'map.site', label: 'Open site', actionType: 'openSite', result: 'panel' },
  { id: 'map.district', label: 'Open district', actionType: 'openDistrict', result: 'panel' },
  { id: 'map.unit', label: 'Open precious unit', actionType: 'openUnit', result: 'panel' },
  { id: 'map.history-stop', label: 'Open history stop', actionType: 'openStop', result: 'panel' },
  { id: 'map.info', label: 'Open map record', actionType: 'mapFeatureActivated', result: 'popover' },
  { id: 'map.background', label: 'Dismiss popover', actionType: 'mapBackgroundClicked', result: 'popover' },
  { id: 'sidebar.search-result', label: 'Open site', actionType: 'openSiteRef', result: 'panel' },
  { id: 'sidebar.theme', label: 'Open theme', actionType: 'openTheme', result: 'panel' },
  { id: 'sidebar.unit', label: 'Open precious unit', actionType: 'openUnit', result: 'panel' },
  { id: 'sidebar.overlay', label: 'Toggle precious overlay', actionType: 'setPreciousOverlay', result: 'toggle' },
  { id: 'sidebar.alluvial', label: 'Toggle alluvial gold estimate', actionType: 'toggleLayer', result: 'toggle' },
  { id: 'sidebar.terrain3d', label: 'Toggle 3D terrain', actionType: 'setTerrain3d', result: 'toggle' },
  { id: 'sidebar.synthesis-gold', label: 'Show gold target synthesis', actionType: 'setSynthesis', result: 'toggle' },
  { id: 'sidebar.synthesis-silver', label: 'Show silver target synthesis', actionType: 'setSynthesis', result: 'toggle' },
  { id: 'sidebar.layer', label: 'Toggle layer', actionType: 'toggleLayer', result: 'toggle' },
  { id: 'sidebar.colour', label: 'Change site colour', actionType: 'setColourBy', result: 'toggle' },
  { id: 'sidebar.filter-type', label: 'Toggle site type', actionType: 'toggleType', result: 'toggle' },
  { id: 'sidebar.filter-commodity', label: 'Toggle commodity', actionType: 'toggleCommodity', result: 'toggle' },
  { id: 'sidebar.filter-district', label: 'Toggle district', actionType: 'toggleDistrict', result: 'toggle' },
  { id: 'sidebar.filter-source', label: 'Toggle source', actionType: 'toggleSource', result: 'toggle' },
  { id: 'sidebar.year-min', label: 'Set earliest year', actionType: 'setYearRange', result: 'toggle' },
  { id: 'sidebar.year-max', label: 'Set latest year', actionType: 'setYearRange', result: 'toggle' },
  { id: 'sidebar.min-confidence', label: 'Set confidence floor', actionType: 'setMinConfidence', result: 'toggle' },
  { id: 'sidebar.min-sources', label: 'Change corroboration floor', actionType: 'setMinSources', result: 'toggle' },
  { id: 'topbar.guide', label: 'Open guide', actionType: 'openGuide', result: 'panel' },
  { id: 'sidebar.guide', label: 'Open guide', actionType: 'openGuide', result: 'panel' },
  { id: 'guide.close', label: 'Close guide', actionType: 'closeGuide', result: 'panel' },
  { id: 'guide.section', label: 'Go to guide section', actionType: 'setGuideSection', result: 'panel' },
  { id: 'guide.explore', label: 'Explore guide section on map', actionType: 'applyGuideState', result: 'fly-to' },
  { id: 'guide.state-link', label: 'Apply guide map state', actionType: 'applyGuideState', result: 'fly-to' },
  { id: 'guide.theme-link', label: 'Open theme record', actionType: 'openTheme', result: 'panel' },
  { id: 'guide.open', label: 'Open linked guide', actionType: 'openGuide', result: 'panel' },
  { id: 'panel.close', label: 'Close panel', actionType: 'closeFocus', result: 'panel' },
  { id: 'panel.stop-prev', label: 'Previous stop', actionType: 'selectThemeStop', result: 'panel' },
  { id: 'panel.stop-next', label: 'Next stop', actionType: 'selectThemeStop', result: 'panel' },
  { id: 'panel.show-theme-extent', label: 'Show theme extent', actionType: 'showThemeExtent', result: 'fit-bounds' },
  { id: 'panel.open-theme', label: 'Open theme', actionType: 'openTheme', result: 'panel' },
  { id: 'panel.choose-pin', label: 'Choose record', actionType: 'choosePin', result: 'panel' },
  { id: 'panel.show-stop', label: 'Show stop on map', actionType: 'showStopOnMap', result: 'fly-to' },
  { id: 'panel.show-site', label: 'Show site on map', actionType: 'showSiteOnMap', result: 'fly-to' },
  { id: 'panel.show-unit', label: 'Show precious unit on map', actionType: 'showUnitOnMap', result: 'fit-bounds' },
  { id: 'panel.show-reach', label: 'Show alluvial reach on map', actionType: 'showReachOnMap', result: 'fit-bounds' },
  { id: 'panel.open-org', label: 'Open stewardship record', actionType: 'openOrg', result: 'panel' },
  { id: 'panel.open-asset', label: 'Open asset', actionType: 'openAsset', result: 'panel' },
  { id: 'panel.show-asset', label: 'Show asset on map', actionType: 'showAssetOnMap', result: 'fit-bounds' },
  { id: 'panel.open-passage', label: 'View passage', actionType: 'notice', result: 'panel' },
  { id: 'panel.close-passage', label: 'Close passage', actionType: 'notice', result: 'panel' },
  { id: 'panel.clear-highlight', label: 'Clear highlight', actionType: 'clearHighlight', result: 'toggle' },
  { id: 'popover.record', label: 'View record', actionType: 'notice', result: 'external' },
  { id: 'footer.source-code', label: 'Source code', actionType: 'notice', result: 'external' },
];

export function contractById(id: string): ControlContract | null {
  return CONTROL_CONTRACTS.find((contract) => contract.id === id) ?? null;
}
