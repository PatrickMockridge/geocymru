// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { SiteFeature } from '../lib/data';
import type { FilterState } from '../lib/filters';

export type LonLat = readonly [lon: number, lat: number];
export type Bounds = readonly [west: number, south: number, east: number, north: number];

export type ColourMode = 'site_type' | 'access_type' | 'depth_class';

export interface MapView {
  readonly z: number;
  readonly lat: number;
  readonly lon: number;
}

export interface LayerState {
  readonly visibility: Readonly<Record<string, boolean>>;
  readonly defaults: Readonly<Record<string, boolean>>;
}

export interface StopView {
  readonly index: number;
  readonly title: string;
  readonly lon: number;
  readonly lat: number;
  readonly zoom: number;
  readonly siteIds: readonly string[];
}

export interface ThemeExtent {
  readonly themeId: string;
  readonly label: string;
  readonly siteIds: readonly string[];
  readonly bounds: Bounds;
}

export interface RecordLink {
  readonly label: string;
  readonly href: string;
  readonly external: boolean;
}

export interface InfoRow {
  readonly label: string;
  readonly value: string;
}

export interface InfoPopover {
  readonly id: string;
  readonly lngLat: LonLat;
  readonly title: string;
  readonly subtitle: string | null;
  readonly rows: readonly InfoRow[];
  readonly record: RecordLink | null;
}

export const FEATURE_KINDS = [
  'site',
  'district',
  'precious-unit',
  'precious-site',
  'heritage',
  'geosite-gcr',
  'geosite-rigs',
  'tract',
  'bedrock',
  'superficial',
  'fault',
  'railway-line',
  'history-stop',
  'alluvial-reach',
  'mine-trend',
  'precious-target',
] as const;

export type FeatureKind = (typeof FEATURE_KINDS)[number];

export interface FeatureHit {
  readonly kind: FeatureKind;
  readonly layerId: string;
  readonly properties: Readonly<Record<string, unknown>>;
  readonly lngLat: LonLat;
}

/** A point record offered when several distinct records share one location. */
export interface PinChoice extends FeatureHit {
  readonly key: string;
  readonly label: string;
  readonly subtitle: string | null;
}

/** Pure data lookups supplied at the React edge; the reducer never fetches. */
export interface Lookups {
  site(siteId: string): SiteFeature | null;
  unit(unitId: string): string | null;
  reach(wbid: string): string | null;
  theme(themeId: string): boolean;
  entity(entityId: string): boolean;
  district(districtId: string): boolean;
  org(orgId: string): string | null;
  asset(assetId: string): string | null;
  guide(slug: string): boolean;
}

export type Focus =
  | { readonly kind: 'none' }
  | { readonly kind: 'site'; readonly site: SiteFeature }
  | { readonly kind: 'district'; readonly districtId: string }
  | { readonly kind: 'theme'; readonly themeId: string; readonly stopIndex: number }
  | { readonly kind: 'stop'; readonly themeId: string; readonly stopIndex: number }
  | { readonly kind: 'pin-choice'; readonly choices: readonly PinChoice[] }
  | { readonly kind: 'entity'; readonly entityId: string }
  | { readonly kind: 'unit'; readonly unitId: string }
  | { readonly kind: 'reach'; readonly wbid: string }
  | { readonly kind: 'org'; readonly orgId: string }
  | { readonly kind: 'asset'; readonly assetId: string };

export type PreciousOverlay =
  | { readonly kind: 'off' }
  | { readonly kind: 'all' }
  | { readonly kind: 'unit'; readonly unitId: string };

export type SynthesisMode = 'off' | 'gold' | 'silver';

export type Highlight =
  | { readonly kind: 'none' }
  | {
      readonly kind: 'site';
      readonly siteId: string;
      readonly label: string;
      readonly point: LonLat;
    }
  | {
      readonly kind: 'theme-sites';
      readonly themeId: string;
      readonly label: string;
      readonly siteIds: readonly string[];
    }
  | {
      readonly kind: 'theme-stops';
      readonly themeId: string;
      readonly stops: readonly StopView[];
      readonly activeIndex: number;
    }
  | { readonly kind: 'unit'; readonly unitId: string; readonly label: string }
  | {
      readonly kind: 'asset';
      readonly assetId: string;
      readonly label: string;
      readonly siteIds: readonly string[];
    };

/** A guide article open beside the map. Reading surface, not a focus. */
export interface GuideRef {
  readonly slug: string;
  readonly section: string | null;
}

export interface UiState {
  readonly focus: Focus;
  readonly highlight: Highlight;
  readonly popover: InfoPopover | null;
  readonly filters: FilterState;
  readonly query: string;
  readonly layers: LayerState;
  readonly colourBy: ColourMode;
  readonly precious: PreciousOverlay;
  readonly terrain3d: boolean;
  readonly synthesis: SynthesisMode;
  readonly guide: GuideRef | null;
  readonly sidebarOpen: boolean;
  readonly view: MapView;
  readonly notice: string | null;
}

export type UrlFocus =
  | { readonly kind: 'none' }
  | { readonly kind: 'site'; readonly id: string }
  | { readonly kind: 'district'; readonly id: string }
  | { readonly kind: 'theme'; readonly id: string; readonly stop: number }
  | { readonly kind: 'stop'; readonly id: string; readonly stop: number }
  | { readonly kind: 'entity'; readonly id: string }
  | { readonly kind: 'unit'; readonly id: string }
  | { readonly kind: 'reach'; readonly id: string }
  | { readonly kind: 'org'; readonly id: string }
  | { readonly kind: 'asset'; readonly id: string };

/** The complete canonical map state. Published guide states are this shape. */
export interface UrlStateModel {
  readonly view: MapView;
  readonly filters: FilterState;
  readonly layers: Readonly<Record<string, boolean>> | null;
  readonly query: string;
  readonly colourBy: ColourMode;
  readonly precious: PreciousOverlay;
  readonly terrain3d: boolean;
  readonly synthesis: SynthesisMode;
  readonly focus: UrlFocus;
}

export interface UrlModel extends UrlStateModel {
  readonly guide: GuideRef | null;
}

export type Action =
  | { readonly type: 'openSite'; readonly site: SiteFeature }
  | { readonly type: 'openSiteRef'; readonly siteId: string }
  | { readonly type: 'openDistrict'; readonly districtId: string }
  | { readonly type: 'openTheme'; readonly themeId: string; readonly stopIndex?: number }
  | { readonly type: 'openStop'; readonly themeId: string; readonly stopIndex?: number }
  | { readonly type: 'openPinChoices'; readonly choices: readonly PinChoice[] }
  | { readonly type: 'choosePin'; readonly choice: PinChoice }
  | { readonly type: 'openEntity'; readonly entityId: string }
  | { readonly type: 'openUnit'; readonly unitId: string }
  | { readonly type: 'openReach'; readonly wbid: string }
  | { readonly type: 'openOrg'; readonly orgId: string }
  | { readonly type: 'openAsset'; readonly assetId: string }
  | { readonly type: 'selectThemeStop'; readonly stopIndex: number }
  | { readonly type: 'closeFocus' }
  | {
      readonly type: 'showSiteOnMap';
      readonly siteId: string;
      readonly point: LonLat;
      readonly label: string;
      readonly zoom?: number;
    }
  | { readonly type: 'showThemeExtent'; readonly extent: ThemeExtent }
  | {
      readonly type: 'showStopOnMap';
      readonly themeId: string;
      readonly stops: readonly StopView[];
      readonly stopIndex: number;
    }
  | { readonly type: 'showUnitOnMap'; readonly unitId: string; readonly label: string }
  | {
      readonly type: 'showReachOnMap';
      readonly wbid: string;
      readonly label: string;
      readonly bounds: Bounds;
    }
  | {
      readonly type: 'showAssetOnMap';
      readonly assetId: string;
      readonly label: string;
      readonly siteIds: readonly string[];
      readonly bounds: Bounds;
    }
  | { readonly type: 'clearHighlight' }
  | { readonly type: 'mapFeatureActivated'; readonly hit: FeatureHit }
  | { readonly type: 'mapBackgroundClicked' }
  | { readonly type: 'toggleType'; readonly value: string }
  | { readonly type: 'allTypes' }
  | { readonly type: 'noTypes' }
  | { readonly type: 'toggleCommodity'; readonly value: string }
  | { readonly type: 'allCommodities' }
  | { readonly type: 'noCommodities' }
  | { readonly type: 'setMinSources'; readonly value: number }
  | { readonly type: 'toggleDistrict'; readonly value: string }
  | { readonly type: 'allDistricts' }
  | { readonly type: 'noDistricts' }
  | { readonly type: 'toggleSource'; readonly value: string }
  | { readonly type: 'allSources' }
  | { readonly type: 'noSources' }
  | { readonly type: 'setYearRange'; readonly min: number; readonly max: number }
  | { readonly type: 'setMinConfidence'; readonly value: number }
  | { readonly type: 'resetFilters' }
  | { readonly type: 'setQuery'; readonly value: string }
  | { readonly type: 'setLayer'; readonly id: string; readonly value: boolean }
  | { readonly type: 'toggleLayer'; readonly id: string }
  | { readonly type: 'allLayers' }
  | { readonly type: 'noLayers' }
  | {
      readonly type: 'setLayerDefaults';
      readonly layers: readonly { readonly id: string; readonly default?: boolean }[];
    }
  | { readonly type: 'setColourBy'; readonly value: ColourMode }
  | { readonly type: 'setPreciousOverlay'; readonly value: PreciousOverlay }
  | { readonly type: 'setTerrain3d'; readonly value: boolean }
  | { readonly type: 'setSynthesis'; readonly value: SynthesisMode }
  | { readonly type: 'viewChanged'; readonly view: MapView }
  | {
      readonly type: 'openGuide';
      readonly slug: string;
      readonly section?: string;
      readonly model: UrlStateModel;
      readonly label: string;
    }
  | { readonly type: 'closeGuide' }
  | { readonly type: 'setGuideSection'; readonly section: string }
  | {
      readonly type: 'applyGuideState';
      readonly model: UrlStateModel;
      readonly label: string;
    }
  | { readonly type: 'hydrate'; readonly state: UrlModel }
  | { readonly type: 'notice'; readonly message: string }
  | { readonly type: 'closeNotice' };

export type Effect =
  | {
      readonly kind: 'flyTo';
      readonly center: LonLat;
      readonly zoom?: number;
      readonly exact?: boolean;
    }
  | {
      readonly kind: 'fitBounds';
      readonly bounds: Bounds;
      readonly padding?: number;
      readonly maxZoom?: number;
    }
  | { readonly kind: 'fitUnit'; readonly unitId: string }
  | { readonly kind: 'terrainPitch'; readonly enabled: boolean }
  | {
      readonly kind: 'writeUrl';
      readonly mode: 'push' | 'replace';
      readonly model: UrlModel;
    }
  | { readonly kind: 'notice'; readonly message: string };

export interface Transition {
  readonly state: UiState;
  readonly effects: readonly Effect[];
}
