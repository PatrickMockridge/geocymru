// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { Bounds, Effect, LonLat, Transition, UiState } from './model';
import { toSearchParams } from './url';

export interface FitOptions {
  readonly padding?: number;
  readonly maxZoom?: number;
}

export interface MapPort {
  /** Idempotent projection of state onto layers, filters, halos and popover. */
  applyPaint(state: UiState): void;
  flyTo(center: LonLat, zoom?: number, exact?: boolean): void;
  fitBounds(bounds: Bounds, options?: FitOptions): void;
  fitUnit(unitId: string): void;
  terrainPitch(enabled: boolean): void;
  notice(message: string): void;
}

export interface UrlPort {
  write(mode: 'push' | 'replace', search: string): void;
}

export function runTransition(
  transition: Transition,
  ports: { readonly map: MapPort; readonly url: UrlPort },
): void {
  ports.map.applyPaint(transition.state);
  for (const effect of transition.effects) {
    applyEffect(effect, ports);
  }
}

function applyEffect(
  effect: Effect,
  ports: { readonly map: MapPort; readonly url: UrlPort },
): void {
  switch (effect.kind) {
    case 'flyTo':
      ports.map.flyTo(effect.center, effect.zoom, effect.exact);
      break;
    case 'fitBounds':
      ports.map.fitBounds(effect.bounds, {
        padding: effect.padding,
        maxZoom: effect.maxZoom,
      });
      break;
    case 'fitUnit':
      ports.map.fitUnit(effect.unitId);
      break;
    case 'terrainPitch':
      ports.map.terrainPitch(effect.enabled);
      break;
    case 'writeUrl':
      ports.url.write(effect.mode, toSearchParams(effect.model));
      break;
    case 'notice':
      ports.map.notice(effect.message);
      break;
  }
}
