// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import type { FeatureHit, FeatureKind } from './model';
import {
  PIN_HIT_RADIUS,
  dedupePins,
  pinKey,
  resolveActivation,
  selectPin,
  type PinCandidate,
} from './pins';

const click = { x: 0, y: 0 };

function candidate(
  kind: FeatureKind,
  layerId: string,
  properties: Record<string, unknown>,
  x: number,
  y = 0,
): PinCandidate {
  const key = pinKey(kind, properties);
  if (!key) throw new Error('missing pin key');
  return {
    key,
    kind,
    layerId,
    properties,
    lngLat: [-3.8, 52.4],
    anchor: { x, y },
  };
}

describe('pin identity', () => {
  it('shares one key for a site and its precious overlay mark', () => {
    expect(pinKey('site', { site_id: 'wls:test' })).toBe('site:wls:test');
    expect(pinKey('precious-site', { site_id: 'wls:test' })).toBe('site:wls:test');
  });

  it('identifies history stops by theme and stop index', () => {
    expect(
      pinKey('history-stop', { theme_id: 'hist:theme:gold', stop_index: 2 }),
    ).toBe('history:hist:theme:gold:2');
    expect(pinKey('history-stop', { stop_index: 2 })).toBeNull();
  });

  it('identifies heritage pins by NPRN or Coflein URL', () => {
    expect(pinKey('heritage', { nprn: '503534' })).toBe('heritage:503534');
    expect(
      pinKey('heritage', { url: 'https://coflein.gov.uk/en/site/503534' }),
    ).toBe('heritage:503534');
  });

  it('identifies geosites by reference and is stable across key order', () => {
    expect(pinKey('geosite-gcr', { ref: 'GCR1' })).toBe('geosite-gcr:GCR1');
    const a = pinKey('geosite-rigs', { name: 'A', block: 'B' });
    const b = pinKey('geosite-rigs', { block: 'B', name: 'A' });
    expect(a).toBe(b);
  });

  it('rejects a site without a site id', () => {
    expect(pinKey('site', { name: 'Trial' })).toBeNull();
  });
});

describe('pin selection', () => {
  it('selects a pin nine pixels from the click', () => {
    const site = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 9);
    expect(selectPin([site], click)?.primary.key).toBe('site:wls:a');
    expect(PIN_HIT_RADIUS).toBe(12);
  });

  it('does not select a pin beyond the hit radius', () => {
    const site = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 13);
    expect(selectPin([site], click)).toBeNull();
  });

  it('lists every distinct record anchored at the same point', () => {
    const first = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 0);
    const second = candidate('site', 'sites-circles', { site_id: 'wls:b' }, 0);
    const selection = selectPin([first, second], click);
    expect(selection?.primary.key).toBe('site:wls:a');
    expect(selection?.coincident.map((item) => item.key)).toEqual(['site:wls:b']);
    const activation = resolveActivation(selection, null);
    expect(activation?.choices.map((choice) => choice.key)).toEqual([
      'site:wls:a',
      'site:wls:b',
    ]);
  });

  it('does not list a record eight pixels away', () => {
    const first = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 0);
    const second = candidate('site', 'sites-circles', { site_id: 'wls:b' }, 8);
    const selection = selectPin([first, second], click);
    expect(selection?.coincident).toHaveLength(0);
  });

  it('deduplicates circle and label features for one record', () => {
    const circle = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 2);
    const label = candidate('site', 'sites-labels', { site_id: 'wls:a' }, 4);
    expect(dedupePins([circle, label], click)).toHaveLength(1);
    expect(dedupePins([circle, label], click)[0].layerId).toBe('sites-circles');
  });

  it('is independent of query result order', () => {
    const first = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 0);
    const second = candidate('history-stop', 'history-focus-circles', {
      theme_id: 'hist:theme:gold',
      stop_index: 0,
    }, 0);
    const one = selectPin([first, second], click);
    const two = selectPin([second, first], click);
    expect(one?.primary.key).toBe(two?.primary.key);
    expect(one?.coincident.map((item) => item.key)).toEqual(
      two?.coincident.map((item) => item.key),
    );
  });

  it('always prefers a pin over an area hit', () => {
    const site = candidate('site', 'sites-circles', { site_id: 'wls:a' }, 4);
    const area: FeatureHit = {
      kind: 'district',
      layerId: 'districts-fill',
      properties: { district_id: 'dolaucothi' },
      lngLat: [-3.8, 52.4],
    };
    const activation = resolveActivation(selectPin([site], click), area);
    expect(activation?.hit.kind).toBe('site');
    expect(activation?.choices).toHaveLength(0);
  });
});
