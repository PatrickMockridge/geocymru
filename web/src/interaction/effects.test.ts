// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import type { Transition } from './model';
import { runTransition } from './effects';
import { INITIAL_STATE } from './reduce';
import { urlModelOf } from './url';

describe('effect interpreter', () => {
  it('applies paint before interpreting terrain pitch and URL effects', () => {
    const calls: string[] = [];
    const transition: Transition = {
      state: INITIAL_STATE,
      effects: [
        { kind: 'terrainPitch', enabled: true },
        { kind: 'writeUrl', mode: 'replace', model: urlModelOf(INITIAL_STATE) },
      ],
    };

    runTransition(transition, {
      map: {
        applyPaint: () => calls.push('paint'),
        flyTo: () => calls.push('flyTo'),
        fitBounds: () => calls.push('fitBounds'),
        fitUnit: () => calls.push('fitUnit'),
        terrainPitch: (enabled) => calls.push(`pitch:${enabled}`),
        notice: () => calls.push('notice'),
      },
      url: {
        write: (mode) => calls.push(`url:${mode}`),
      },
    });

    expect(calls).toEqual(['paint', 'pitch:true', 'url:replace']);
  });
});
