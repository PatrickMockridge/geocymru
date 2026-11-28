// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import {
  citationScopeLabel,
  groupCitations,
  sortCitations,
  type Citation,
} from './history';

function citation(
  citation_id: string,
  tier: 1 | 2 | 3 | undefined,
  scope: 'national' | 'regional' | 'site' | undefined,
  year: number | null = null,
): Citation {
  return {
    citation_id,
    tier,
    scope,
    title: citation_id,
    authors: '',
    year,
    publisher: '',
    url: '',
    doi: '',
    isbn: '',
    licence: '',
    licence_url: '',
    source_id: '',
    accessed: '',
    quote: '',
    note: '',
    work_id: '',
    locator: '',
    passage_id: '',
  };
}

describe('citation ordering', () => {
  it('sorts by tier, then broad-to-specific scope, then year', () => {
    const citations = [
      citation('general', 3, 'national', 1990),
      citation('site-specialist', 2, 'site', 2000),
      citation('national-foundational', 1, 'national', 2010),
      citation('regional-foundational', 1, 'regional', 2001),
      citation('regional-specialist', 2, 'regional', 1999),
    ];
    expect(sortCitations(citations).map((item) => item.citation_id)).toEqual([
      'national-foundational',
      'regional-foundational',
      'regional-specialist',
      'site-specialist',
      'general',
    ]);
  });

  it('groups into tier headings with general reference last', () => {
    const groups = groupCitations([
      citation('general', 3, 'national'),
      citation('foundational', 1, 'national'),
      citation('specialist', 2, 'regional'),
    ]);
    expect(groups.map((group) => group.heading)).toEqual([
      'Foundational sources',
      'Specialist studies',
      'General reference',
    ]);
  });

  it('treats a missing tier as general reference', () => {
    const groups = groupCitations([citation('legacy', undefined, undefined)]);
    expect(groups).toHaveLength(1);
    expect(groups[0].tier).toBe(3);
  });

  it('labels scopes for display', () => {
    expect(citationScopeLabel('national')).toBe('National');
    expect(citationScopeLabel('regional')).toBe('Regional');
    expect(citationScopeLabel('site')).toBe('Site');
    expect(citationScopeLabel(undefined)).toBe('National');
  });
});
