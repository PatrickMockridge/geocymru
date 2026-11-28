// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { formatInterval, formatOz, preciousSlug } from './precious';

describe('precious helpers', () => {
  it('uses the reporting-unit slug in the URL', () => {
    expect(preciousSlug('unit:dolgellau-gold-belt')).toBe('dolgellau-gold-belt');
    expect(preciousSlug('dolgellau-gold-belt')).toBe('dolgellau-gold-belt');
  });

  it('formats ounces without false precision', () => {
    expect(formatOz(950)).toBe('950 oz');
    expect(formatOz(9500)).toBe('10 koz');
    expect(formatOz(2_500_000)).toBe('2.50 Moz');
    expect(formatInterval({ p10_oz: 1000, p50_oz: 2000, p90_oz: 4000 })).toContain('–');
  });
});
