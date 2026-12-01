// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { DEFAULT_FILTERS } from '../lib/filters';
import { DEFAULT_URL_MODEL, parseUrl, toSearchParams } from './url';

describe('url codec', () => {
  it('uses defaults for an empty URL', () => {
    const model = parseUrl('');
    expect(model.focus).toEqual({ kind: 'none' });
    expect(model.filters.minSources).toBe(1);
    expect(model.colourBy).toBe('site_type');
    expect(model.precious).toEqual({ kind: 'off' });
  });

  it('clamps the view and ignores a stop without a theme', () => {
    const model = parseUrl('?z=99&lat=10&lon=-99&stop=7');
    expect(model.view.z).toBe(16);
    expect(model.view.lat).toBe(51);
    expect(model.view.lon).toBe(-6);
    expect(model.focus).toEqual({ kind: 'none' });
  });

  it('falls back to the universe for stale filter ids', () => {
    const model = parseUrl('?types=not_a_type&commodities=not_a_commodity');
    expect(model.filters.types).toContain('mine_underground');
    expect(model.filters.commodities).toContain('AU');
  });

  it('redirects the old Rheidol silver guide URL to Welsh Silver', () => {
    expect(parseUrl('?guide=rheidol-silver&section=cwmystwyth').guide).toEqual({
      slug: 'welsh-silver',
      section: 'central-wales',
    });
  });

  it('emits a theme slug and stop, never a raw theme id', () => {
    const search = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'theme', id: 'hist:theme:welsh-gold', stop: 2 },
    });
    const params = new URLSearchParams(search);
    expect(params.get('theme')).toBe('welsh-gold');
    expect(params.get('stop')).toBe('2');
    expect(params.get('site')).toBeNull();
  });

  it('separates the history stop view from the theme-at-stop view', () => {
    expect(parseUrl('?theme=welsh-gold&stop=0&view=stop').focus).toEqual({
      kind: 'stop',
      id: 'welsh-gold',
      stop: 0,
    });
    expect(parseUrl('?theme=welsh-gold&stop=2').focus).toEqual({
      kind: 'theme',
      id: 'welsh-gold',
      stop: 2,
    });
    const search = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'stop', id: 'hist:theme:welsh-gold', stop: 0 },
    });
    const params = new URLSearchParams(search);
    expect(params.get('theme')).toBe('welsh-gold');
    expect(params.get('stop')).toBe('0');
    expect(params.get('view')).toBe('stop');
  });

  it('emits exactly one focus key even when the model has other ids', () => {
    const search = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'unit', id: 'unit:harlech-gold' },
    });
    const params = new URLSearchParams(search);
    expect(params.get('unit')).toBe('harlech-gold');
    for (const key of ['site', 'theme', 'entity', 'district', 'province', 'reach']) {
      expect(params.get(key)).toBeNull();
    }
  });

  it('round-trips an alluvial reach focus', () => {
    expect(parseUrl('?reach=GB109054044840').focus).toEqual({
      kind: 'reach',
      id: 'GB109054044840',
    });
    const search = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'reach', id: 'GB109054044840' },
    });
    const params = new URLSearchParams(search);
    expect(params.get('reach')).toBe('GB109054044840');
    expect(params.get('unit')).toBeNull();
  });

  it('accepts legacy province links as units', () => {
    const model = parseUrl('?province=dolgellau-gold-belt');
    expect(model.focus).toEqual({ kind: 'unit', id: 'dolgellau-gold-belt' });
  });

  it('encodes tenure records as slugs and accepts full ids', () => {
    const org = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'org', id: 'tenure:org:anglesey-mining-plc' },
    });
    expect(new URLSearchParams(org).get('org')).toBe('anglesey-mining-plc');
    expect(parseUrl('?org=anglesey-mining-plc').focus).toEqual({
      kind: 'org',
      id: 'tenure:org:anglesey-mining-plc',
    });
    const asset = toSearchParams({
      ...DEFAULT_URL_MODEL,
      focus: { kind: 'asset', id: 'tenure:asset:parys-mountain' },
    });
    expect(new URLSearchParams(asset).get('asset')).toBe('parys-mountain');
    expect(parseUrl('?asset=tenure:asset:parys-mountain').focus).toEqual({
      kind: 'asset',
      id: 'tenure:asset:parys-mountain',
    });
  });

  it('round-trips district, source, year and confidence filters', () => {
    const model = {
      ...DEFAULT_URL_MODEL,
      filters: {
        ...DEFAULT_FILTERS,
        districts: ['central_wales'],
        sources: ['minescan'],
        yearMin: 1800,
        yearMax: 1900,
        minConfidence: 0.5,
      },
    };
    const parsed = parseUrl(toSearchParams(model));
    expect(parsed.filters.districts).toEqual(['central_wales']);
    expect(parsed.filters.sources).toEqual(['minescan']);
    expect(parsed.filters.yearMin).toBe(1800);
    expect(parsed.filters.yearMax).toBe(1900);
    expect(parsed.filters.minConfidence).toBe(0.5);
  });

  it('round-trips filters, layers, colour and overlay', () => {
    const model = {
      ...DEFAULT_URL_MODEL,
      view: { z: 9.5, lat: 52.4, lon: -3.8 },
      filters: {
        ...DEFAULT_FILTERS,
        types: ['quarry'],
        commodities: ['PB'],
        minSources: 2,
      },
      layers: { sites: true, bedrock: false },
      query: 'lead',
      colourBy: 'access_type' as const,
      precious: { kind: 'all' as const },
      focus: { kind: 'site' as const, id: 'wls:test' },
    };
    const parsed = parseUrl(toSearchParams(model));
    expect(parsed.focus).toEqual(model.focus);
    expect(parsed.filters).toEqual(model.filters);
    expect(parsed.layers?.sites).toBe(true);
    expect(parsed.layers?.bedrock).toBe(false);
    expect(parsed.layers?.heritage).toBe(false);
    expect(parsed.query).toBe('lead');
    expect(parsed.colourBy).toBe('access_type');
    expect(parsed.precious).toEqual({ kind: 'all' });
    expect(parsed.view.z).toBeCloseTo(9.5, 2);
  });

  it('uses a declared priority for malformed multi-focus links', () => {
    const model = parseUrl('?unit=harlech-gold&site=wls:test&theme=welsh-gold');
    expect(model.focus.kind).toBe('site');
  });
});
