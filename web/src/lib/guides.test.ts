// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { LAYER_UNIVERSE } from './filters';
import { normaliseGuide, normaliseGuideIndex, normaliseUrlState } from './guides';

const model = {
  view: { z: 9, lat: 52.7, lon: -3.9 },
  filters: {
    types: ['mine_underground'],
    commodities: ['AU'],
    minSources: 1,
    districts: ['dolgellau_gold_belt'],
    sources: ['minescan', 'metal_mines', 'wikidata'],
    yearMin: 0,
    yearMax: 9999,
    minConfidence: 0,
  },
  layers: Object.fromEntries(
    LAYER_UNIVERSE.map((id) => [id, id === 'sites' || id === 'bedrock']),
  ),
  query: '',
  colourBy: 'site_type',
  precious: { kind: 'off' },
  terrain3d: false,
  synthesis: 'gold',
  focus: { kind: 'site', id: 'wls:clogau-0a01f8' },
};

const guide = {
  slug: 'welsh-gold',
  title: 'Welsh Gold',
  subtitle: 'A guide',
  summary: 'A guide.',
  subject: 'Gold',
  region: 'Wales',
  period: { display: 'Roman period–1998', start_year: 75, end_year: 1998 },
  theme: {
    id: 'hist:theme:welsh-gold',
    slug: 'welsh-gold',
    label: 'Welsh gold',
    image: {
      url: 'https://example.org/image.jpg',
      page_url: 'https://example.org/page',
      title: 'Image',
      licence: 'CC BY-SA 4.0',
      licence_url: 'https://creativecommons.org/licenses/by-sa/4.0/',
      attribution: 'Photographer',
    },
  },
  citation_ids: ['cite-bgs-gold-in-britain'],
  start_state: model,
  states: {
    clogau: { label: 'Clogau', model },
    broken: { label: 'Broken', model: { view: { z: 9 } } },
  },
  sections: [
    {
      id: 'clogau',
      title: 'Clogau',
      state_id: 'clogau',
      citation_ids: ['cite-bgs-gold-in-britain'],
      blocks: [
        {
          kind: 'paragraph',
          tone: 'note',
          spans: [
            { kind: 'text', text: 'Open ' },
            {
              kind: 'link',
              text: 'Clogau',
              spans: [{ kind: 'text', text: 'Clogau' }],
              link: { kind: 'state', id: 'clogau', stop: 0, section: '', href: '' },
            },
            {
              kind: 'link',
              text: 'bad',
              spans: [{ kind: 'text', text: 'bad' }],
              link: { kind: 'state', id: '', stop: 0, section: '', href: '' },
            },
          ],
        },
        { kind: 'unknown', spans: [] },
      ],
    },
  ],
  citations: [],
  licence: 'CC-BY-4.0',
  attribution: 'GeoCymru contributors',
};

describe('guide normalisation', () => {
  it('normalises a complete published guide', () => {
    const detail = normaliseGuide(guide);
    expect(detail?.slug).toBe('welsh-gold');
    expect(detail?.states.clogau.model.filters.commodities).toEqual(['AU']);
    expect(detail?.states.broken).toBeUndefined();
    expect(detail?.sections[0].blocks).toHaveLength(1);
  });

  it('drops malformed links and unknown blocks', () => {
    const detail = normaliseGuide(guide);
    const block = detail?.sections[0].blocks[0];
    expect(block?.kind).toBe('paragraph');
    if (block?.kind === 'paragraph') {
      expect(block.spans).toHaveLength(2);
      expect(block.spans[1].link?.id).toBe('clogau');
    }
  });

  it('rejects a malformed canonical state', () => {
    expect(normaliseUrlState({ view: { z: 9 } })).toBeNull();
    expect(
      normaliseUrlState({
        ...model,
        filters: { ...model.filters, commodities: 'AU' },
      }),
    ).toBeNull();
  });

  it('indexes only guides with a complete start state', () => {
    const rows = normaliseGuideIndex({
      guides: [
        {
          slug: 'welsh-gold',
          title: 'Welsh Gold',
          start_state: model,
          section_count: 1,
          state_count: 1,
          link_count: 1,
        },
        { slug: 'broken', title: 'Broken', start_state: {} },
      ],
    });
    expect(rows).toHaveLength(1);
    expect(rows[0].slug).toBe('welsh-gold');
    expect(rows[0].licence).toBe('CC-BY-4.0');
  });
});
