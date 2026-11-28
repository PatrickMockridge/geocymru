// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { FEATURE_KINDS } from './model';
import {
  FEATURE_SPECS,
  LAYER_KIND,
  MAP_LAYER_IDS,
  PIN_LAYER_IDS,
  arbitrate,
  isPinLayer,
  type RenderedFeature,
} from './registry';

function feature(layerId: string, properties: Record<string, unknown> = {}): RenderedFeature {
  return { layer: { id: layerId }, properties };
}

describe('feature registry', () => {
  it('covers every feature kind', () => {
    expect(Object.keys(FEATURE_SPECS).sort()).toEqual([...FEATURE_KINDS].sort());
  });

  it('maps every map layer to a feature kind or decorative', () => {
    expect(Object.keys(LAYER_KIND).sort()).toEqual([...MAP_LAYER_IDS].sort());
    for (const value of Object.values(LAYER_KIND)) {
      expect(value === 'decorative' || FEATURE_KINDS.includes(value)).toBe(true);
    }
  });

  it('gives every selectable spec an action and every info spec a popover', () => {
    for (const spec of Object.values(FEATURE_SPECS)) {
      if (spec.click === 'select') {
        expect(typeof spec.toAction).toBe('function');
        expect(spec.legend).not.toBeNull();
      }
      if (spec.click === 'info') {
        expect(typeof spec.toPopover).toBe('function');
        expect(spec.legend).not.toBeNull();
      }
    }
  });

  it('prefers pins over areas and areas over geology', () => {
    expect(arbitrate([feature('geo-bedrock-fill'), feature('sites-circles')], [-3.8, 52.4])?.kind).toBe(
      'site',
    );
    expect(
      arbitrate([feature('geo-bedrock-fill'), feature('districts-fill')], [-3.8, 52.4])?.kind,
    ).toBe('district');
    expect(
      arbitrate([feature('geo-bedrock-fill'), feature('heritage-points')], [-3.8, 52.4])?.kind,
    ).toBe('heritage');
    expect(
      arbitrate(
        [feature('sites-circles'), feature('precious-sites-circles')],
        [-3.8, 52.4],
      )?.kind,
    ).toBe('precious-site');
  });

  it('puts point records and specific areas above broad areas', () => {
    expect(
      arbitrate([feature('districts-fill'), feature('heritage-points')], [-3.8, 52.4])?.kind,
    ).toBe('heritage');
    expect(
      arbitrate([feature('districts-fill'), feature('geo-gcr-fill')], [-3.8, 52.4])?.kind,
    ).toBe('geosite-gcr');
    expect(
      arbitrate([feature('districts-fill'), feature('geo-faults-line')], [-3.8, 52.4])?.kind,
    ).toBe('fault');
  });

  it('breaks equal-rank ties by record key, not result order', () => {
    const a = feature('districts-fill', { district_id: 'a' });
    const b = feature('districts-fill', { district_id: 'b' });
    expect(arbitrate([b, a], [-3.8, 52.4])?.properties.district_id).toBe('a');
    expect(arbitrate([a, b], [-3.8, 52.4])?.properties.district_id).toBe('a');
  });

  it('classifies every pin layer as non-decorative', () => {
    for (const layerId of PIN_LAYER_IDS) {
      expect(isPinLayer(layerId)).toBe(true);
      expect(LAYER_KIND[layerId]).not.toBe('decorative');
    }
  });

  it('prefers every pin layer over a district fill', () => {
    for (const layerId of PIN_LAYER_IDS) {
      expect(
        arbitrate([feature('districts-fill'), feature(layerId)], [-3.8, 52.4])?.layerId,
      ).toBe(layerId);
    }
  });

  it('ignores decorative layers', () => {
    expect(arbitrate([feature('hillshade-raster')], [-3.8, 52.4])).toBeNull();
  });
});
