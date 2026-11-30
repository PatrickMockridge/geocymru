// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import {
  COMMODITY_UNIVERSE,
  DEFAULT_FILTERS,
  DISTRICT_UNIVERSE,
  SITE_SOURCE_UNIVERSE,
  SITE_TYPE_UNIVERSE,
} from '../lib/filters';
import type { SiteFeature } from '../lib/data';
import type { Lookups, UrlStateModel } from './model';
import { applyUrlModel, INITIAL_STATE, reduce } from './reduce';
import { DEFAULT_URL_MODEL, parseUrl, toSearchParams, urlModelOf } from './url';

const site: SiteFeature = {
  site_id: 'wls:clogau-0a01f8',
  name: 'CLOGAU',
  site_type: 'mine_underground',
  status: 'disused',
  commodities: ['AU'],
  aliases: [],
  region: 'Meirionnydd',
  county: 'Gwynedd',
  geology: '',
  geologyCode: '',
  first_year: 1854,
  last_year: 1998,
  n_sources: 2,
  confidence: 0.9,
  lat: 52.7622,
  lon: -3.9636,
};

const guide = { slug: 'welsh-gold', section: 'clogau' };

const lookups: Lookups = {
  site: (id) => (id === site.site_id ? site : null),
  unit: (value) => (value === 'unit:rheidol-valley' ? 'unit:rheidol-valley' : null),
  reach: (value) => (value === 'GB110064048710' ? value : null),
  theme: () => true,
  entity: () => true,
  district: () => true,
  org: () => null,
  asset: () => null,
  guide: (slug) => slug === 'welsh-gold',
};

const model: UrlStateModel = {
  view: { z: 13, lat: 52.7622, lon: -3.9636 },
  filters: {
    types: [...SITE_TYPE_UNIVERSE],
    commodities: ['AU'],
    minSources: 1,
    districts: ['dolgellau_gold_belt'],
    sources: [...SITE_SOURCE_UNIVERSE],
    yearMin: 0,
    yearMax: 9999,
    minConfidence: 0,
  },
  layers: Object.fromEntries(
    [
      'sites',
      'bedrock',
      'superficial',
      'faults',
      'gcr',
      'rigs',
      'districts',
      'heritage',
      'hillshade',
      'hypsometric',
      'contours',
      'wfd_rivers',
      'alluvial_gold',
      'mine_structure',
      'railways',
      'railways_heritage',
      'railways_historic',
      'railways_historical',
      'gold_targets',
      'silver_targets',
      'quarry_exposure',
    ].map((id) => [id, id === 'sites']),
  ),
  query: '',
  colourBy: 'site_type',
  precious: { kind: 'off' },
  terrain3d: false,
  synthesis: 'gold',
  focus: { kind: 'site', id: site.site_id },
};

describe('guide state transition', () => {
  it('applies the complete model and retains the guide', () => {
    const state = { ...INITIAL_STATE, guide };
    const applied = applyUrlModel(state, model, lookups, state.guide);
    expect(applied.unresolvedFocus).toBe(false);
    expect(applied.state.guide).toEqual(guide);
    expect(applied.state.filters).toEqual(model.filters);
    expect(applied.state.filters).not.toBe(model.filters);
    expect(applied.state.focus.kind).toBe('site');
    expect(applied.state.synthesis).toBe('gold');
    expect(applied.state.layers.visibility).toEqual(model.layers);
  });

  it('shares the same state path as hydrate', () => {
    const hydrated = reduce(
      INITIAL_STATE,
      { type: 'hydrate', state: { ...DEFAULT_URL_MODEL, ...model, guide } },
      lookups,
    );
    const clicked = reduce(
      { ...INITIAL_STATE, guide },
      { type: 'applyGuideState', model, label: 'Clogau' },
      lookups,
    );
    expect(clicked.state.filters).toEqual(hydrated.state.filters);
    expect(clicked.state.focus).toEqual(hydrated.state.focus);
    expect(clicked.state.layers).toEqual(hydrated.state.layers);
    expect(clicked.state.synthesis).toBe(hydrated.state.synthesis);
    expect(clicked.state.guide).toEqual(hydrated.state.guide);
  });

  it('flies exactly, writes the URL and keeps guide= in it', () => {
    const transition = reduce(
      { ...INITIAL_STATE, guide },
      { type: 'applyGuideState', model, label: 'Clogau' },
      lookups,
    );
    expect(transition.state.guide).toEqual(guide);
    expect(transition.state.notice).toBe('Clogau');
    expect(transition.effects[0]).toEqual({ kind: 'terrainPitch', enabled: false });
    expect(transition.effects.find((effect) => effect.kind === 'flyTo')).toEqual({
      kind: 'flyTo',
      center: [-3.9636, 52.7622],
      zoom: 13,
      exact: true,
    });
    const write = transition.effects.find((effect) => effect.kind === 'writeUrl');
    expect(write?.kind).toBe('writeUrl');
    if (write?.kind === 'writeUrl') {
      expect(write.mode).toBe('push');
      expect(write.model.guide).toEqual(guide);
    }
  });

  it('keeps the filters and reports a missing focus', () => {
    const missing = {
      ...model,
      focus: { kind: 'site' as const, id: 'wls:missing' },
    };
    const transition = reduce(
      { ...INITIAL_STATE, guide },
      { type: 'applyGuideState', model: missing, label: 'Missing' },
      lookups,
    );
    expect(transition.state.filters).toEqual(model.filters);
    expect(transition.state.focus).toEqual({ kind: 'none' });
    expect(transition.state.notice).toBe('The linked record could not be found.');
  });

  it('opens a guide with its start state and closes without touching filters', () => {
    const opened = reduce(
      INITIAL_STATE,
      {
        type: 'openGuide',
        slug: 'welsh-gold',
        section: 'clogau',
        model,
        label: 'Welsh Gold',
      },
      lookups,
    );
    expect(opened.state.guide).toEqual(guide);
    expect(opened.state.filters).toEqual(model.filters);
    const closed = reduce(opened.state, { type: 'closeGuide' }, lookups);
    expect(closed.state.guide).toBeNull();
    expect(closed.state.filters).toEqual(model.filters);
    expect(closed.effects).toEqual([
      { kind: 'writeUrl', mode: 'push', model: urlModelOf(closed.state) },
    ]);
  });

  it('changes section without moving the camera', () => {
    const transition = reduce(
      { ...INITIAL_STATE, guide },
      { type: 'setGuideSection', section: 'dolgellau' },
      lookups,
    );
    expect(transition.state.guide).toEqual({
      slug: 'welsh-gold',
      section: 'dolgellau',
    });
    expect(transition.effects).toEqual([
      { kind: 'writeUrl', mode: 'push', model: urlModelOf(transition.state) },
    ]);
  });

  it('preserves an open guide when a site is opened', () => {
    const transition = reduce(
      { ...INITIAL_STATE, guide },
      { type: 'openSite', site },
      lookups,
    );
    expect(transition.state.guide).toEqual(guide);
  });
});

describe('guide URL codec', () => {
  it('round-trips guide and section', () => {
    const parsed = parseUrl('?guide=welsh-gold&section=dolgellau');
    expect(parsed.guide).toEqual({ slug: 'welsh-gold', section: 'dolgellau' });
    const search = toSearchParams({ ...DEFAULT_URL_MODEL, guide: parsed.guide });
    expect(parseUrl(`?${search}`).guide).toEqual(parsed.guide);
  });

  it('ignores section without guide', () => {
    expect(parseUrl('?section=dolgellau').guide).toBeNull();
  });

  it('ignores malformed guide slugs', () => {
    expect(parseUrl('?guide=Not A Slug').guide).toBeNull();
  });

  it('drops a stale guide on hydrate without touching the URL filters', () => {
    const hydration = reduce(
      INITIAL_STATE,
      {
        type: 'hydrate',
        state: {
          ...DEFAULT_URL_MODEL,
          filters: { ...DEFAULT_FILTERS, commodities: ['AU'] },
          guide: { slug: 'missing', section: null },
        },
      },
      lookups,
    );
    expect(hydration.state.guide).toBeNull();
    expect(hydration.state.filters.commodities).toEqual(['AU']);
    expect(hydration.state.notice).toBe('The linked guide could not be found.');
    expect(hydration.effects).toEqual([{ kind: 'terrainPitch', enabled: false }]);
  });

  it('keeps the filter universes in one state', () => {
    expect(model.filters.types).toEqual([...SITE_TYPE_UNIVERSE]);
    expect(model.filters.districts).toContain('dolgellau_gold_belt');
    expect(COMMODITY_UNIVERSE).toContain('AU');
    expect(DISTRICT_UNIVERSE).toContain('dolgellau_gold_belt');
  });
});
