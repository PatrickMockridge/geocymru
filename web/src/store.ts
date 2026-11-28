import { create } from 'zustand';
import type { SiteFeature } from './lib/data';
import {
  COMMODITY_UNIVERSE,
  DEFAULT_FILTERS,
  SITE_TYPE_UNIVERSE,
  type FilterState,
  clampMinSources,
} from './lib/filters';

interface MapStore {
  filters: FilterState;
  query: string;
  selected: SiteFeature | null;
  selectedDistrict: string | null;
  selectedTheme: string | null;
  selectedEntity: string | null;
  selectedProvince: string | null;
  preciousMode: boolean;
  themeStop: number;
  colourBy: 'site_type' | 'access_type' | 'depth_class';
  layerVisibility: Record<string, boolean>;
  layerDefaults: Record<string, boolean>;

  toggleType: (value: string) => void;
  allTypes: () => void;
  noTypes: () => void;
  toggleCommodity: (value: string) => void;
  allCommodities: () => void;
  noCommodities: () => void;
  setMinSources: (value: number) => void;
  resetFilters: () => void;
  setQuery: (value: string) => void;

  setLayer: (id: string, value: boolean) => void;
  toggleLayer: (id: string) => void;
  allLayers: () => void;
  noLayers: () => void;
  setLayerDefaults: (layers: { id: string; default?: boolean }[]) => void;

  hydrateFromUrl: (state: {
    types: string[];
    commodities: string[];
    minSources: number;
    query: string;
    layers: Record<string, boolean> | null;
  }) => void;
  select: (site: SiteFeature | null) => void;
  selectDistrict: (districtId: string | null) => void;
  selectTheme: (themeId: string | null, stop?: number) => void;
  selectEntity: (entityId: string | null) => void;
  selectProvince: (provinceId: string | null) => void;
  setPreciousMode: (value: boolean) => void;
  setThemeStop: (stop: number) => void;
  setColourBy: (value: 'site_type' | 'access_type' | 'depth_class') => void;
}

function toggle(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

export const useMapStore = create<MapStore>((set) => ({
  filters: {
    types: [...SITE_TYPE_UNIVERSE],
    commodities: [...COMMODITY_UNIVERSE],
    minSources: DEFAULT_FILTERS.minSources,
  },
  query: '',
  selected: null,
  selectedDistrict: null,
  selectedTheme: null,
  selectedEntity: null,
  selectedProvince: null,
  preciousMode: false,
  themeStop: 0,
  colourBy: 'site_type',
  layerVisibility: {},
  layerDefaults: {},

  toggleType: (value) =>
    set((state) => ({
      filters: { ...state.filters, types: toggle(state.filters.types, value) },
    })),
  allTypes: () =>
    set((state) => ({
      filters: { ...state.filters, types: [...SITE_TYPE_UNIVERSE] },
    })),
  noTypes: () =>
    set((state) => ({ filters: { ...state.filters, types: [] } })),
  toggleCommodity: (value) =>
    set((state) => ({
      filters: {
        ...state.filters,
        commodities: toggle(state.filters.commodities, value),
      },
    })),
  allCommodities: () =>
    set((state) => ({
      filters: { ...state.filters, commodities: [...COMMODITY_UNIVERSE] },
    })),
  noCommodities: () =>
    set((state) => ({ filters: { ...state.filters, commodities: [] } })),
  setMinSources: (value) =>
    set((state) => ({
      filters: { ...state.filters, minSources: clampMinSources(value) },
    })),
  resetFilters: () =>
    set({
      filters: {
        types: [...SITE_TYPE_UNIVERSE],
        commodities: [...COMMODITY_UNIVERSE],
        minSources: 1,
      },
      query: '',
    }),
  setQuery: (value) => set({ query: value }),

  setLayer: (id, value) =>
    set((state) => ({ layerVisibility: { ...state.layerVisibility, [id]: value } })),
  toggleLayer: (id) =>
    set((state) => {
      const current = state.layerVisibility[id] ?? state.layerDefaults[id] ?? false;
      return { layerVisibility: { ...state.layerVisibility, [id]: !current } };
    }),
  allLayers: () =>
    set((state) => {
      const ids = new Set([
        ...Object.keys(state.layerDefaults),
        ...Object.keys(state.layerVisibility),
      ]);
      return { layerVisibility: Object.fromEntries([...ids].map((id) => [id, true])) };
    }),
  noLayers: () =>
    set((state) => {
      const ids = new Set([
        ...Object.keys(state.layerDefaults),
        ...Object.keys(state.layerVisibility),
      ]);
      return { layerVisibility: Object.fromEntries([...ids].map((id) => [id, false])) };
    }),
  setLayerDefaults: (layers) =>
    set((state) => {
      const defaults = Object.fromEntries(
        layers.map((layer) => [layer.id, layer.default === true]),
      );
      const overrides = Object.fromEntries(
        Object.entries(state.layerVisibility).filter(([id]) => id in defaults),
      );
      return {
        layerDefaults: defaults,
        layerVisibility: { ...defaults, ...overrides },
      };
    }),

  hydrateFromUrl: (state) =>
    set((current) => ({
      filters: {
        types: state.types,
        commodities: state.commodities,
        minSources: state.minSources,
      },
      query: state.query,
      layerVisibility: state.layers
        ? { ...current.layerVisibility, ...state.layers }
        : current.layerVisibility,
    })),
  select: (site) =>
    set({
      selected: site,
      selectedDistrict: null,
      selectedTheme: null,
      selectedEntity: null,
      selectedProvince: null,
    }),
  selectDistrict: (districtId) =>
    set({
      selected: null,
      selectedDistrict: districtId,
      selectedTheme: null,
      selectedEntity: null,
      selectedProvince: null,
    }),
  selectTheme: (themeId, stop = 0) =>
    set({
      selected: null,
      selectedDistrict: null,
      selectedTheme: themeId,
      selectedEntity: null,
      selectedProvince: null,
      themeStop: Math.min(20, Math.max(0, Math.round(stop))),
    }),
  selectEntity: (entityId) =>
    set({
      selected: null,
      selectedDistrict: null,
      selectedTheme: null,
      selectedEntity: entityId,
      selectedProvince: null,
    }),
  selectProvince: (provinceId) =>
    set({
      selected: null,
      selectedDistrict: null,
      selectedTheme: null,
      selectedEntity: null,
      selectedProvince: provinceId,
      preciousMode: provinceId !== null,
    }),
  setPreciousMode: (value) =>
    set((state) => ({
      preciousMode: value,
      selectedProvince: value ? state.selectedProvince : null,
    })),
  setThemeStop: (stop) =>
    set({ themeStop: Math.min(20, Math.max(0, Math.round(stop))) }),
  setColourBy: (value) => set({ colourBy: value }),
}));
