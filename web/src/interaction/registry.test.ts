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
  recordKey,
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

  it('maps every railway layer to the railway kind', () => {
    expect(LAYER_KIND['geo-railways-line']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways-hit']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_heritage-line']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_heritage-hit']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_historic-line']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_historic-hit']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_historical-line']).toBe('railway-line');
    expect(LAYER_KIND['geo-railways_historical-hit']).toBe('railway-line');
  });

  it('prefers a railway line over a district but not a pin', () => {
    expect(
      arbitrate([feature('districts-fill'), feature('geo-railways-line')], [-3.8, 52.4])?.kind,
    ).toBe('railway-line');
    expect(
      arbitrate([feature('sites-circles'), feature('geo-railways-line')], [-3.8, 52.4])?.kind,
    ).toBe('site');
  });

  it('keys railway records by source record id', () => {
    expect(recordKey('railway-line', { source_record_id: 'osm:way:123' })).toBe(
      'railway:osm:way:123',
    );
    expect(recordKey('railway-line', { osm_id: 123 })).toBe('railway:123');
    expect(recordKey('railway-line', {})).toBe('');
  });

  it('builds a railway info popover with gauge and coverage caveat', () => {
    const spec = FEATURE_SPECS['railway-line'];
    if (spec.click !== 'info') throw new Error('railway-line must be informational');
    const popover = spec.toPopover({
      kind: 'railway-line',
      layerId: 'geo-railways-line',
      lngLat: [-3.94, 52.99],
      properties: {
        osm_id: 123,
        label: 'Ffestiniog Railway',
        status_label: 'Heritage',
        railway_class: 'preserved',
        era_label: '1850-1900',
        gauge_label: '597 mm (narrow gauge)',
        length_km: 1.2,
        licence: 'ODbL-1.0',
        osm_url: 'https://www.openstreetmap.org/way/123',
      },
    });
    expect(popover.title).toBe('Ffestiniog Railway');
    expect(popover.rows.map((row) => row.value)).toContain('597 mm (narrow gauge)');
    expect(popover.rows.map((row) => row.value).join(' ')).toContain('Not a complete');
    expect(popover.record?.href).toBe('https://www.openstreetmap.org/way/123');
  });

  it('links OHM railway features to OpenHistoricalMap', () => {
    const spec = FEATURE_SPECS['railway-line'];
    if (spec.click !== 'info') throw new Error('railway-line must be informational');
    const popover = spec.toPopover({
      kind: 'railway-line',
      layerId: 'geo-railways_historical-line',
      lngLat: [-3.4, 51.7],
      properties: {
        ohm_id: 456,
        source_record_id: 'ohm:way:456',
        label: 'Taff Vale Railway',
        status_label: 'Disused',
        era_label: '1850-1900',
        licence: 'CC0-1.0',
        ohm_url: 'https://www.openhistoricalmap.org/way/456',
      },
    });
    expect(popover.record?.href).toBe('https://www.openhistoricalmap.org/way/456');
    expect(popover.record?.label).toBe('View on OpenHistoricalMap');
  });
});
