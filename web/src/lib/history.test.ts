import { describe, expect, it } from 'vitest';
import {
  documentedFirst,
  neighbours,
  themeSlug,
  type HistoryGraph,
  type SiteHistoryRow,
} from './history';

const graph: HistoryGraph = {
  generated_at: '',
  nodes: [
    { id: 'hist:theme:coal', kind: 'theme', label: 'Coal', evidence_class: 'curated' },
    { id: 'hist:person:mabon', kind: 'person', label: 'Mabon', evidence_class: 'curated' },
    { id: 'wls:tower', kind: 'site', label: 'Tower', evidence_class: 'stated' },
  ],
  edges: [
    {
      id: 'edge:1',
      subject: 'wls:tower',
      predicate: 'in_theme',
      object: 'hist:theme:coal',
      evidence_class: 'curated',
      link_basis: 'documented',
    },
    {
      id: 'edge:2',
      subject: 'hist:person:mabon',
      predicate: 'associated_with',
      object: 'wls:tower',
      evidence_class: 'curated',
      link_basis: 'documented',
    },
  ],
};

function row(overrides: Partial<SiteHistoryRow>): SiteHistoryRow {
  return {
    site_id: 'wls:tower',
    theme_id: '',
    entity_id: '',
    relation: 'in_theme',
    evidence_class: 'curated',
    link_basis: 'thematic',
    confidence: 0.6,
    basis: '',
    citation_ids: [],
    source_id: 'geocymru_curated',
    note: '',
    ...overrides,
  };
}

describe('history helpers', () => {
  it('filters neighbours by predicate and direction', () => {
    expect(neighbours(graph, 'wls:tower')).toHaveLength(2);
    expect(neighbours(graph, 'wls:tower', 'in_theme')).toHaveLength(1);
    expect(neighbours(graph, 'hist:theme:coal', undefined, 'in')).toHaveLength(1);
    expect(neighbours(graph, 'hist:theme:coal', undefined, 'out')).toHaveLength(0);
  });

  it('sorts documented links before thematic links', () => {
    const rows = [
      row({ link_basis: 'thematic', confidence: 0.8 }),
      row({ link_basis: 'documented', confidence: 0.9 }),
    ];
    expect(documentedFirst(rows)[0].link_basis).toBe('documented');
  });

  it('uses the theme slug in the published path', () => {
    expect(themeSlug('hist:theme:coal')).toBe('coal');
    expect(themeSlug('coal')).toBe('coal');
  });
});
