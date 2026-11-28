// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import type { SiteFeature } from '../lib/data';
import type { Action, FeatureHit, ThemeExtent, UiState } from './model';
import { INITIAL_STATE, reduce } from './reduce';

const site: SiteFeature = {
  site_id: 'wls:test-000001',
  name: 'Test mine',
  site_type: 'mine_underground',
  status: 'disused',
  commodities: ['PB'],
  aliases: [],
  region: 'Test',
  county: '',
  geology: '',
  geologyCode: '',
  first_year: 1800,
  last_year: 1900,
  n_sources: 2,
  confidence: 0.9,
  lat: 52.4,
  lon: -3.8,
};

const state: UiState = {
  ...INITIAL_STATE,
  filters: {
    types: ['mine_underground', 'workings', 'quarry', 'opencast', 'mineralisation', 'unknown'],
    commodities: ['PB'],
    minSources: 1,
  },
  layers: {
    visibility: { sites: true, bedrock: true },
    defaults: { sites: true, bedrock: true },
  },
};

const extent: ThemeExtent = {
  themeId: 'hist:theme:welsh-gold',
  label: 'Welsh gold',
  siteIds: ['wls:dolaucothi', 'wls:clogau'],
  bounds: [-3.97, 52.0, -3.94, 52.77],
};

function cameraEffects(action: Action) {
  return reduce(state, action).effects.filter(
    (effect) => effect.kind === 'flyTo' || effect.kind === 'fitBounds' || effect.kind === 'fitUnit',
  );
}

describe('interaction reducer', () => {
  it('opens a theme without moving the camera', () => {
    const transition = reduce(state, { type: 'openTheme', themeId: 'hist:theme:welsh-gold' });
    expect(transition.state.focus).toEqual({
      kind: 'theme',
      themeId: 'hist:theme:welsh-gold',
      stopIndex: 0,
    });
    expect(cameraEffects({ type: 'openTheme', themeId: 'hist:theme:welsh-gold' })).toHaveLength(0);
  });

  it('shows a theme extent with fitBounds, not a single-stop flyTo', () => {
    const transition = reduce(state, { type: 'showThemeExtent', extent });
    expect(transition.state.highlight).toEqual({
      kind: 'theme-sites',
      themeId: extent.themeId,
      label: extent.label,
      siteIds: extent.siteIds,
    });
    expect(transition.effects.some((effect) => effect.kind === 'fitBounds')).toBe(true);
    expect(transition.effects.some((effect) => effect.kind === 'flyTo')).toBe(false);
  });

  it('opens a site without moving the camera', () => {
    const transition = reduce(state, { type: 'openSite', site });
    expect(transition.state.focus.kind).toBe('site');
    expect(transition.effects.some((effect) => effect.kind === 'flyTo')).toBe(false);
  });

  it('shows a stop on the map and keeps the theme focus', () => {
    const opened = reduce(state, { type: 'openTheme', themeId: 'hist:theme:welsh-gold' });
    const transition = reduce(opened.state, {
      type: 'showStopOnMap',
      themeId: 'hist:theme:welsh-gold',
      stops: [
        { index: 0, title: 'Dolaucothi', lon: -3.95, lat: 52.045, zoom: 12, siteIds: ['wls:a'] },
      ],
      stopIndex: 0,
    });
    expect(transition.state.focus.kind).toBe('theme');
    expect(transition.state.highlight).toEqual({
      kind: 'theme-stops',
      themeId: 'hist:theme:welsh-gold',
      stops: [
        { index: 0, title: 'Dolaucothi', lon: -3.95, lat: 52.045, zoom: 12, siteIds: ['wls:a'] },
      ],
      activeIndex: 0,
    });
    expect(transition.effects.some((effect) => effect.kind === 'flyTo')).toBe(true);
  });

  it('opens a tenure record without moving the camera', () => {
    const org = reduce(state, {
      type: 'openOrg',
      orgId: 'tenure:org:anglesey-mining-plc',
    });
    expect(org.state.focus).toEqual({
      kind: 'org',
      orgId: 'tenure:org:anglesey-mining-plc',
    });
    expect(cameraEffects({ type: 'openOrg', orgId: 'tenure:org:anglesey-mining-plc' })).toHaveLength(0);
    const asset = reduce(state, {
      type: 'openAsset',
      assetId: 'tenure:asset:parys-mountain',
    });
    expect(asset.state.focus.kind).toBe('asset');
    expect(cameraEffects({ type: 'openAsset', assetId: 'tenure:asset:parys-mountain' })).toHaveLength(0);
  });

  it('shows an asset with fitBounds and keeps its focus', () => {
    const opened = reduce(state, {
      type: 'openAsset',
      assetId: 'tenure:asset:parys-mountain',
    });
    const shown = reduce(opened.state, {
      type: 'showAssetOnMap',
      assetId: 'tenure:asset:parys-mountain',
      label: 'Parys Mountain',
      siteIds: ['wls:parys-mountain-393517'],
      bounds: [-4.36, 53.38, -4.33, 53.4],
    });
    expect(shown.state.focus.kind).toBe('asset');
    expect(shown.state.highlight).toEqual({
      kind: 'asset',
      assetId: 'tenure:asset:parys-mountain',
      label: 'Parys Mountain',
      siteIds: ['wls:parys-mountain-393517'],
    });
    expect(shown.effects.some((effect) => effect.kind === 'fitBounds')).toBe(true);
    expect(shown.effects.some((effect) => effect.kind === 'flyTo')).toBe(false);
  });

  it('hydrates a tenure focus through lookups and reports a missing record', () => {
    const lookups = {
      site: () => null,
      unit: () => null,
      theme: () => false,
      entity: () => false,
      district: () => false,
      org: (value: string) =>
        value === 'tenure:org:anglesey-mining-plc' ? value : null,
      asset: () => null,
    };
    const hydrated = reduce(
      state,
      {
        type: 'hydrate',
        state: {
          view: state.view,
          filters: state.filters,
          layers: null,
          query: '',
          colourBy: 'site_type',
          precious: { kind: 'off' },
          terrain3d: false,
          synthesis: 'off',
          focus: { kind: 'org', id: 'tenure:org:anglesey-mining-plc' },
        },
      },
      lookups,
    );
    expect(hydrated.state.focus.kind).toBe('org');
    expect(hydrated.effects).toEqual([{ kind: 'terrainPitch', enabled: false }]);
    const missing = reduce(
      state,
      {
        type: 'hydrate',
        state: {
          view: state.view,
          filters: state.filters,
          layers: null,
          query: '',
          colourBy: 'site_type',
          precious: { kind: 'off' },
          terrain3d: false,
          synthesis: 'off',
          focus: { kind: 'asset', id: 'tenure:asset:missing' },
        },
      },
      lookups,
    );
    expect(missing.state.focus.kind).toBe('none');
    expect(missing.state.notice).toBeTruthy();
  });

  it('shows a precious unit with fitUnit and separates overlay from focus', () => {
    const opened = reduce(state, { type: 'openUnit', unitId: 'unit:harlech-gold' });
    expect(opened.state.focus.kind).toBe('unit');
    expect(cameraEffects({ type: 'openUnit', unitId: 'unit:harlech-gold' })).toHaveLength(0);
    const shown = reduce(opened.state, {
      type: 'showUnitOnMap',
      unitId: 'unit:harlech-gold',
      label: 'Harlech Dome Gold',
    });
    expect(shown.state.precious).toEqual({ kind: 'unit', unitId: 'unit:harlech-gold' });
    expect(shown.effects.some((effect) => effect.kind === 'fitUnit')).toBe(true);
  });

  it('routes a map site hit to the site panel without camera effects', () => {
    const hit: FeatureHit = {
      kind: 'site',
      layerId: 'sites-circles',
      lngLat: [site.lon, site.lat],
      properties: {
        site_id: site.site_id,
        name: site.name,
        site_type: site.site_type,
        commodities: ['PB'],
      },
    };
    const transition = reduce(state, { type: 'mapFeatureActivated', hit });
    expect(transition.state.focus.kind).toBe('site');
    expect(transition.effects.some((effect) => effect.kind === 'flyTo')).toBe(false);
  });

  it('routes an information hit to one popover', () => {
    const hit: FeatureHit = {
      kind: 'bedrock',
      layerId: 'geo-bedrock-fill',
      lngLat: [-3.8, 52.4],
      properties: { BASE_TERM: 'Test formation', PERIOD_TYPE: 'Cambrian' },
    };
    const transition = reduce(state, { type: 'mapFeatureActivated', hit });
    expect(transition.state.popover?.title).toBe('Test formation');
    expect(transition.state.focus.kind).toBe('none');
  });

  it('background click clears the popover and leaves the panel alone', () => {
    const opened = reduce(state, { type: 'openTheme', themeId: 'hist:theme:welsh-gold' });
    const withPopover: UiState = {
      ...opened.state,
      popover: {
        id: 'test',
        lngLat: [-3.8, 52.4],
        title: 'Test',
        subtitle: null,
        rows: [],
        record: null,
      },
    };
    const transition = reduce(withPopover, { type: 'mapBackgroundClicked' });
    expect(transition.state.popover).toBeNull();
    expect(transition.state.focus).toEqual(opened.state.focus);
  });

  it('closes focus idempotently', () => {
    const once = reduce(state, { type: 'closeFocus' });
    const twice = reduce(once.state, { type: 'closeFocus' });
    expect(twice.state.focus.kind).toBe('none');
    expect(twice.effects).toHaveLength(0);
  });

  it('emits a terrain pitch effect without a camera fly', () => {
    const on = reduce(state, { type: 'setTerrain3d', value: true });
    expect(on.state.terrain3d).toBe(true);
    expect(on.effects).toContainEqual({ kind: 'terrainPitch', enabled: true });
    expect(
      on.effects.some(
        (effect) =>
          effect.kind === 'flyTo' ||
          effect.kind === 'fitBounds' ||
          effect.kind === 'fitUnit',
      ),
    ).toBe(false);

    const off = reduce(on.state, { type: 'setTerrain3d', value: false });
    expect(off.effects).toContainEqual({ kind: 'terrainPitch', enabled: false });
  });

  it('does not mutate the input state', () => {
    const before = JSON.stringify(state);
    reduce(state, { type: 'openSite', site });
    expect(JSON.stringify(state)).toBe(before);
  });
});
