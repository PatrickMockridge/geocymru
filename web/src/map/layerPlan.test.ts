// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { MAP_LAYER_IDS } from '../interaction/registry';
import {
  CONFIG_LAYER_FAMILY,
  CONFIG_LAYER_IDS,
  DERIVED_LAYER_IDS,
  type ConfigLayerId,
} from './layerPlan';

describe('layer plan', () => {
  it('maps every config layer id', () => {
    expect(Object.keys(CONFIG_LAYER_FAMILY).sort()).toEqual([...CONFIG_LAYER_IDS].sort());
  });

  it('uses only registered MapLibre layer ids', () => {
    const registered = new Set<string>(MAP_LAYER_IDS);
    for (const family of Object.values(CONFIG_LAYER_FAMILY)) {
      for (const layerId of family) expect(registered.has(layerId)).toBe(true);
    }
    for (const layerId of DERIVED_LAYER_IDS) expect(registered.has(layerId)).toBe(true);
  });

  it('covers the registry exactly once', () => {
    const planned = [
      ...Object.values(CONFIG_LAYER_FAMILY).flat(),
      ...DERIVED_LAYER_IDS,
    ];
    expect(planned.sort()).toEqual([...MAP_LAYER_IDS].sort());
    expect(new Set(planned).size).toBe(planned.length);
  });

  it('gives every config layer at least one MapLibre layer', () => {
    for (const configId of CONFIG_LAYER_IDS) {
      const family: readonly string[] = CONFIG_LAYER_FAMILY[configId as ConfigLayerId];
      expect(family.length).toBeGreaterThan(0);
    }
  });
});
