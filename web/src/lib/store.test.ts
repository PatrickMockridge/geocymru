import { beforeEach, describe, expect, it } from 'vitest';
import { COMMODITY_UNIVERSE, SITE_TYPE_UNIVERSE } from './filters';
import { useMapStore } from '../store';

function reset() {
  useMapStore.setState(useMapStore.getInitialState(), true);
}

describe('filter store', () => {
  beforeEach(reset);

  it('starts with all types and commodities selected', () => {
    const state = useMapStore.getState();
    expect(state.filters.types.slice().sort()).toEqual(SITE_TYPE_UNIVERSE.slice().sort());
    expect(state.filters.commodities.slice().sort()).toEqual(
      COMMODITY_UNIVERSE.slice().sort(),
    );
    expect(state.filters.minSources).toBe(1);
  });

  it('None selects the empty set and All restores the universe', () => {
    useMapStore.getState().noTypes();
    expect(useMapStore.getState().filters.types).toEqual([]);
    useMapStore.getState().allTypes();
    expect(useMapStore.getState().filters.types.slice().sort()).toEqual(
      SITE_TYPE_UNIVERSE.slice().sort(),
    );

    useMapStore.getState().noCommodities();
    expect(useMapStore.getState().filters.commodities).toEqual([]);
    useMapStore.getState().allCommodities();
    expect(useMapStore.getState().filters.commodities.slice().sort()).toEqual(
      COMMODITY_UNIVERSE.slice().sort(),
    );
  });

  it('toggling twice is the identity', () => {
    const before = useMapStore.getState().filters.types.slice().sort();
    useMapStore.getState().toggleType('quarry');
    useMapStore.getState().toggleType('quarry');
    expect(useMapStore.getState().filters.types.slice().sort()).toEqual(before);
  });

  it('resetFilters restores all filters but leaves layers alone', () => {
    useMapStore.getState().noTypes();
    useMapStore.getState().noCommodities();
    useMapStore.getState().setMinSources(3);
    useMapStore.getState().setLayer('sites', false);
    useMapStore.getState().resetFilters();
    const state = useMapStore.getState();
    expect(state.filters.types.slice().sort()).toEqual(SITE_TYPE_UNIVERSE.slice().sort());
    expect(state.filters.commodities.slice().sort()).toEqual(
      COMMODITY_UNIVERSE.slice().sort(),
    );
    expect(state.filters.minSources).toBe(1);
    expect(state.layerVisibility.sites).toBe(false);
  });

  it('layer defaults preserve explicit overrides when applied twice', () => {
    const layers = [
      { id: 'sites', default: true },
      { id: 'bedrock', default: true },
      { id: 'superficial', default: false },
    ];
    useMapStore.getState().setLayerDefaults(layers);
    expect(useMapStore.getState().layerVisibility).toEqual({
      sites: true,
      bedrock: true,
      superficial: false,
    });
    useMapStore.getState().toggleLayer('sites');
    expect(useMapStore.getState().layerVisibility.sites).toBe(false);
    useMapStore.getState().setLayerDefaults(layers);
    expect(useMapStore.getState().layerVisibility.sites).toBe(false);
  });

  it('province focus is mutually exclusive with other panels', () => {
    useMapStore.getState().selectProvince('prov:central-wales');
    let state = useMapStore.getState();
    expect(state.selectedProvince).toBe('prov:central-wales');
    expect(state.preciousMode).toBe(true);
    expect(state.selected).toBeNull();
    expect(state.selectedDistrict).toBeNull();
    expect(state.selectedTheme).toBeNull();
    expect(state.selectedEntity).toBeNull();

    useMapStore.getState().selectTheme('hist:theme:coal');
    state = useMapStore.getState();
    expect(state.selectedProvince).toBeNull();
    expect(state.selectedTheme).toBe('hist:theme:coal');
  });

  it('All/None layers set every known layer', () => {
    useMapStore.getState().setLayerDefaults([
      { id: 'sites', default: true },
      { id: 'bedrock', default: false },
    ]);
    useMapStore.getState().allLayers();
    expect(useMapStore.getState().layerVisibility).toEqual({ sites: true, bedrock: true });
    useMapStore.getState().noLayers();
    expect(useMapStore.getState().layerVisibility).toEqual({ sites: false, bedrock: false });
  });

  it('toggling an unknown layer is safe', () => {
    useMapStore.getState().toggleLayer('does-not-exist');
    expect(useMapStore.getState().layerVisibility['does-not-exist']).toBe(true);
  });

  it('theme, entity, district and site focus are mutually exclusive', () => {
    useMapStore.getState().selectTheme('hist:theme:coal', 2);
    expect(useMapStore.getState().selectedTheme).toBe('hist:theme:coal');
    expect(useMapStore.getState().themeStop).toBe(2);
    useMapStore.getState().selectEntity('hist:person:mabon');
    expect(useMapStore.getState().selectedTheme).toBeNull();
    expect(useMapStore.getState().selectedEntity).toBe('hist:person:mabon');
    useMapStore.getState().selectDistrict('central_wales');
    expect(useMapStore.getState().selectedEntity).toBeNull();
    expect(useMapStore.getState().selectedDistrict).toBe('central_wales');
    useMapStore.getState().select(null);
    expect(useMapStore.getState().selectedDistrict).toBeNull();
  });

  it('clamps theme stop indexes', () => {
    useMapStore.getState().selectTheme('hist:theme:coal', 99);
    expect(useMapStore.getState().themeStop).toBe(20);
    useMapStore.getState().setThemeStop(-4);
    expect(useMapStore.getState().themeStop).toBe(0);
  });
});
