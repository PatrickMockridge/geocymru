// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { attributionHtml, CODE_LICENCE, SOURCE_CODE_URL } from './legal';

describe('legal chrome', () => {
  it('offers the AGPL source', () => {
    expect(SOURCE_CODE_URL).toBe('https://github.com/PatrickMockridge/geocymru');
    expect(CODE_LICENCE).toBe('AGPL-3.0-or-later');
    const html = attributionHtml('/geocymru/');
    expect(html).toContain(`href="${SOURCE_CODE_URL}"`);
    expect(html).toContain('AGPL-3.0-or-later');
  });

  it('links the data licences under the app base', () => {
    expect(attributionHtml('/geocymru/')).toContain(
      'href="/geocymru/data/licences.json"',
    );
  });

  it('keeps the required source attributions', () => {
    const html = attributionHtml('/');
    expect(html).toContain('Natural Resources Wales');
    expect(html).toContain('BGS © UKRI');
    expect(html).toContain('OSM contributors');
    expect(html).toContain('OHM contributors');
  });
});
