// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import type { HistoryFocusPoint } from './scene';
import type { UiState } from '../interaction/model';
import { INITIAL_STATE } from '../interaction/reduce';
import { MAP_LAYER_IDS } from '../interaction/registry';
import { buildSiteFilter } from '../lib/filters';
import {
  CONFIG_LAYER_IDS,
  HISTORY_LAYER_IDS,
  type LayerConfig,
} from './layerPlan';
import { buildScene, siteColourExpression } from './scene';

const config: LayerConfig[] = CONFIG_LAYER_IDS.map((id) => ({
  id,
  title: id,
  kind: 'vector',
  default: ['sites', 'bedrock', 'faults', 'hillshade'].includes(id),
}));

const base: UiState = {
  ...INITIAL_STATE,
  layers: {
    visibility: {},
    defaults: { sites: true, bedrock: true, faults: true, hillshade: true },
  },
};

function patch(layerId: string) {
  const found = buildScene(base, config).layers.find((item) => item.layerId === layerId);
  if (!found) throw new Error(`missing patch ${layerId}`);
  return found;
}

function sceneWith(overrides: Partial<UiState>) {
  return buildScene({ ...base, ...overrides }, config);
}

describe('scene', () => {
  it('is deterministic and does not mutate its inputs', () => {
    const before = JSON.stringify(base);
    expect(buildScene(base, config)).toEqual(buildScene(base, config));
    expect(JSON.stringify(base)).toBe(before);
  });

  it('covers every non-history MapLayerId once, in registry order', () => {
    const scene = buildScene(base, config);
    const expected = MAP_LAYER_IDS.filter(
      (id) => !(HISTORY_LAYER_IDS as readonly string[]).includes(id),
    );
    expect(scene.layers.map((item) => item.layerId)).toEqual(expected);
    const history = new Set<string>(HISTORY_LAYER_IDS);
    expect(scene.layers.some((item) => history.has(item.layerId))).toBe(false);
    for (const item of scene.layers) {
      expect(item.z).toBe(MAP_LAYER_IDS.indexOf(item.layerId));
    }
  });

  it('uses visibility, then state defaults, then config default', () => {
    const defaults = buildScene(base, config);
    expect(defaults.layers.find((item) => item.layerId === 'sites-circles')?.visible).toBe(true);
    expect(defaults.layers.find((item) => item.layerId === 'geo-superficial-fill')?.visible).toBe(
      false,
    );

    const overridden = sceneWith({
      layers: { visibility: { sites: false }, defaults: { sites: true } },
    });
    expect(overridden.layers.find((item) => item.layerId === 'sites-circles')?.visible).toBe(
      false,
    );

    const configOnly = buildScene(
      { ...base, layers: { visibility: {}, defaults: {} } },
      config,
    );
    expect(configOnly.layers.find((item) => item.layerId === 'sites-circles')?.visible).toBe(
      true,
    );
  });

  it('applies the site filter and colour mode', () => {
    expect(patch('sites-circles').filter).toEqual(buildSiteFilter(base.filters));
    expect(patch('sites-labels').filter).toEqual(buildSiteFilter(base.filters));

    const access = sceneWith({ colourBy: 'access_type' });
    expect(access.layers.find((item) => item.layerId === 'sites-circles')?.paint).toEqual({
      'circle-color': siteColourExpression('access_type'),
    });
    expect(JSON.stringify(siteColourExpression('depth_class'))).toContain('depth_class');
    expect(JSON.stringify(siteColourExpression('site_type'))).toContain('site_type');
  });

  it('handles precious off, all and unit overlays', () => {
    const off = buildScene(base, config);
    expect(off.layers.find((item) => item.layerId === 'precious-units-fill')?.visible).toBe(false);

    const all = sceneWith({ precious: { kind: 'all' } });
    expect(all.layers.find((item) => item.layerId === 'precious-units-fill')?.visible).toBe(true);
    expect(all.layers.find((item) => item.layerId === 'precious-units-fill')?.filter).toBeNull();
    expect(
      all.layers.find((item) => item.layerId === 'precious-tracts-geology-fill')?.visible,
    ).toBe(true);

    const unit = sceneWith({
      precious: { kind: 'unit', unitId: 'prov:dolgellau-gold-belt' },
    });
    expect(unit.layers.find((item) => item.layerId === 'precious-units-fill')?.filter).toEqual([
      '==',
      ['get', 'id'],
      'unit:harlech-gold',
    ]);
    expect(unit.layers.find((item) => item.layerId === 'precious-sites-symbol')?.filter).toEqual([
      '==',
      ['get', 'unit_id'],
      'unit:harlech-gold',
    ]);
    expect(
      unit.layers.find((item) => item.layerId === 'precious-tracts-geology-fill')?.visible,
    ).toBe(false);
  });

  it('projects site, district and unit highlights', () => {
    const site = sceneWith({
      highlight: {
        kind: 'site',
        siteId: 'wls:test-1',
        label: 'Test',
        point: [-3.8, 52.4],
      },
    });
    expect(
      JSON.stringify(site.layers.find((item) => item.layerId === 'selection-site-halo')?.filter),
    ).toContain('wls:test-1');

    const district = sceneWith({
      focus: { kind: 'district', districtId: 'great_orme' },
    });
    expect(
      district.layers.find((item) => item.layerId === 'selection-district-halo')?.filter,
    ).toEqual(['==', ['get', 'district_id'], 'great_orme']);

    const unit = sceneWith({ focus: { kind: 'unit', unitId: 'unit:harlech-gold' } });
    expect(
      unit.layers.find((item) => item.layerId === 'selection-unit-halo')?.visible,
    ).toBe(true);
    expect(unit.layers.find((item) => item.layerId === 'selection-unit-halo')?.filter).toEqual([
      '==',
      ['get', 'id'],
      'unit:harlech-gold',
    ]);
  });

  it('projects theme stops into a history patch', () => {
    const stops = [
      {
        index: 0,
        title: 'Stop one',
        lon: -3.8,
        lat: 52.4,
        zoom: 12,
        siteIds: ['a', 'b'],
      },
      {
        index: 1,
        title: 'Stop two',
        lon: -3.9,
        lat: 52.5,
        zoom: 13,
        siteIds: ['b', 'c'],
      },
    ];
    const scene = sceneWith({
      highlight: {
        kind: 'theme-stops',
        themeId: 'hist:theme:welsh-gold',
        stops,
        activeIndex: 1,
      },
    });
    expect(scene.history.stops).toHaveLength(2);
    expect(scene.history.siteIds).toEqual(['a', 'b', 'c']);
    expect(scene.history.activeIndex).toBe(1);
    expect(scene.history.stops[0]).toMatchObject({
      label: 'Stop one',
      themeId: 'hist:theme:welsh-gold',
      stopIndex: 0,
    });

    const point: HistoryFocusPoint = scene.history.stops[0];
    expect(point.siteIds).toEqual(['a', 'b']);
  });

  it('keeps distinct stops at one point and collapses a duplicate stop', () => {
    const stop = {
      index: 0,
      title: 'Same place',
      lon: -3.8,
      lat: 52.4,
      zoom: 12,
      siteIds: ['a'],
    };
    const scene = sceneWith({
      highlight: {
        kind: 'theme-stops',
        themeId: 'hist:theme:welsh-gold',
        stops: [stop, { ...stop, index: 1, siteIds: ['b'] }, { ...stop }],
        activeIndex: 0,
      },
    });
    expect(scene.history.stops.map((item) => item.stopIndex)).toEqual([0, 1]);
    expect(scene.history.siteIds).toEqual(['a', 'b']);
  });

  it('passes terrain and popover through as values', () => {
    const popover = {
      id: 'popover-1',
      lngLat: [-3.8, 52.4] as [number, number],
      title: 'Popover',
      subtitle: null,
      rows: [],
      record: null,
    };
    const scene = sceneWith({ terrain3d: true, popover });
    expect(scene.terrain).toBe(true);
    expect(scene.popover).toEqual(popover);
    expect(scene.layers.some((item) => 'camera' in item)).toBe(false);
  });
});
