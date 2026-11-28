import { describe, expect, it } from 'vitest';
import { COMMODITY_UNIVERSE, LAYER_UNIVERSE, SITE_TYPE_UNIVERSE } from './filters';
import { DEFAULT_STATE, parseUrl, toSearchParams } from './urlState';

describe('url state', () => {
  it('returns all filters and config layer defaults for an empty query', () => {
    expect(parseUrl('')).toEqual(DEFAULT_STATE);
    expect(parseUrl('').types).toEqual(SITE_TYPE_UNIVERSE);
    expect(parseUrl('').commodities).toEqual(COMMODITY_UNIVERSE);
    expect(parseUrl('').layers).toBeNull();
  });

  it('round-trips a subset with layers, query and selected site', () => {
    const state = {
      z: 9.5,
      lat: 52.98,
      lon: -3.75,
      types: ['mine_underground', 'quarry'],
      commodities: ['AU', 'SLATE', 'NONE'],
      minSources: 2,
      layers: Object.fromEntries(
        LAYER_UNIVERSE.map((id) => [id, ['sites', 'bedrock'].includes(id)]),
      ),
      query: 'dolaucothi',
      site: 'wls:dolaucothi-abc123',
      district: null,
      theme: null,
      entity: null,
      province: null,
      stop: null,
    };
    expect(parseUrl(`?${toSearchParams(state)}`)).toEqual({
      ...state,
      types: [...state.types].sort(),
      commodities: [...state.commodities].sort(),
    });
  });

  it('round-trips all and none distinctly', () => {
    const all = parseUrl('?types=all&commodities=all&layers=all');
    expect(all.types).toEqual(SITE_TYPE_UNIVERSE);
    expect(all.commodities).toEqual(COMMODITY_UNIVERSE);
    expect(Object.values(all.layers ?? {}).every(Boolean)).toBe(true);

    const none = parseUrl('?types=none&commodities=none&layers=none');
    expect(none.types).toEqual([]);
    expect(none.commodities).toEqual([]);
    expect(Object.values(none.layers ?? {}).every((value) => !value)).toBe(true);
  });

  it('treats a present but empty value as none', () => {
    expect(parseUrl('?types=&commodities=&layers=').types).toEqual([]);
    expect(parseUrl('?types=&commodities=&layers=').commodities).toEqual([]);
    expect(
      Object.values(parseUrl('?types=&commodities=&layers=').layers ?? {}).every(
        (value) => !value,
      ),
    ).toBe(true);
  });

  it('drops unknown ids and falls back to all for an entirely stale list', () => {
    expect(parseUrl('?types=mine_underground,bogus').types).toEqual(['mine_underground']);
    expect(parseUrl('?types=bogus').types).toEqual(SITE_TYPE_UNIVERSE);
  });

  it('clamps zoom and latitude to Wales', () => {
    const state = parseUrl('?z=99&lat=10&lon=0&min=9');
    expect(state.z).toBe(16);
    expect(state.lat).toBe(51);
    expect(state.lon).toBe(-2);
    expect(state.minSources).toBe(3);
  });

  it('round-trips theme and entity focus without filters changing', () => {
    const theme = parseUrl('?theme=conder-tokens&stop=2');
    expect(theme.theme).toBe('conder-tokens');
    expect(theme.stop).toBe(2);
    expect(toSearchParams(theme)).toContain('theme=conder-tokens');
    expect(toSearchParams(theme)).toContain('stop=2');

    const entity = parseUrl('?entity=hist:person:thomas-williams-llanidan');
    expect(entity.entity).toBe('hist:person:thomas-williams-llanidan');
    expect(toSearchParams(entity)).toContain('entity=hist%3Aperson%3Athomas-williams-llanidan');
  });

  it('round-trips a province focus', () => {
    const province = parseUrl('?province=dolgellau-gold-belt');
    expect(province.province).toBe('dolgellau-gold-belt');
    expect(toSearchParams(province)).toContain('province=dolgellau-gold-belt');
  });

  it('round-trips a district focus and clamps stop', () => {
    const district = parseUrl('?district=central_wales');
    expect(district.district).toBe('central_wales');
    expect(toSearchParams(district)).toContain('district=central_wales');
    expect(parseUrl('?theme=coal&stop=99').stop).toBe(20);
    expect(parseUrl('?stop=3').stop).toBeNull();
  });
});
