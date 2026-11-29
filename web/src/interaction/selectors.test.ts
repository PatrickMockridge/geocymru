// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { siteFromSearchEntry } from './selectors';

describe('search entry projection', () => {
  it('keeps the richer published site fields', () => {
    const site = siteFromSearchEntry(
      {
        i: 'wls:test',
        n: 'Test mine',
        a: ['Old name'],
        t: 'mine_underground',
        c: ['PB'],
        r: 'Central Wales',
        y: 1800,
        lat: 52.4,
        lon: -3.8,
        s: 2,
        st: 'disused',
        county: 'Ceredigion',
        geology: 'Silurian mudstone',
        geology_code: 'SIL',
        last_year: 1900,
        confidence: 0.93,
      },
      -3.8,
      52.4,
    );
    expect(site.county).toBe('Ceredigion');
    expect(site.geology).toBe('Silurian mudstone');
    expect(site.geologyCode).toBe('SIL');
    expect(site.last_year).toBe(1900);
    expect(site.confidence).toBe(0.93);
  });

  it('does not project inferred commodities as stated', () => {
    const site = siteFromSearchEntry(
      {
        i: 'wls:inferred',
        n: 'Inferred only',
        a: [],
        t: 'workings',
        c: ['AG', 'PB'],
        cs: [],
        co: [],
        ci: ['AG', 'PB'],
        r: 'Central Wales',
        y: null,
        lat: 52.4,
        lon: -3.8,
        s: 1,
      },
      -3.8,
      52.4,
    );
    expect(site.commodities).toEqual([]);
    expect(site.commodities_inferred).toEqual(['AG', 'PB']);
    expect(site.commodities_observed).toEqual([]);
  });

  it('keeps observed and inferred classes separate from stated', () => {
    const site = siteFromSearchEntry(
      {
        i: 'wls:mixed',
        n: 'Mixed',
        a: [],
        t: 'mine_underground',
        c: ['PB', 'ZN', 'AG'],
        cs: ['PB'],
        co: ['ZN'],
        ci: ['AG'],
        r: 'Central Wales',
        y: null,
        lat: 52.4,
        lon: -3.8,
        s: 2,
      },
      -3.8,
      52.4,
    );
    expect(site.commodities).toEqual(['PB']);
    expect(site.commodities_observed).toEqual(['ZN']);
    expect(site.commodities_inferred).toEqual(['AG']);
  });

  it('keeps the old-index defaults when the new fields are absent', () => {
    const site = siteFromSearchEntry(
      {
        i: 'wls:test',
        n: 'Test mine',
        a: [],
        t: 'mine_underground',
        c: ['PB'],
        r: 'Central Wales',
        y: 1800,
        lat: null,
        lon: null,
        s: 2,
      },
      52.4,
      -3.8,
    );
    expect(site.county).toBe('');
    expect(site.geology).toBe('');
    expect(site.geologyCode).toBe('');
    expect(site.last_year).toBe(0);
    expect(site.lat).toBe(52.4);
    expect(site.lon).toBe(-3.8);
  });
});
