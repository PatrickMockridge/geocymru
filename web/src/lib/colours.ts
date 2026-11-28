// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/** Hex swatches shared by the map and the legend. */

export const TYPE_HEX: Record<string, string> = {
  mine_underground: '#b45309',
  workings: '#92400e',
  quarry: '#475569',
  opencast: '#7c2d12',
  mineralisation: '#a16207',
};

export const ACCESS_HEX: Record<string, string> = {
  adit_drainage: '#0284c7',
  shaft: '#7c2d12',
  adit_or_shaft: '#0e7490',
  shaft_or_drift: '#92400e',
  incline: '#7c3aed',
  quarry_bench: '#475569',
  opencast: '#7c2d12',
  mixed: '#a16207',
  unknown: '#9ca3af',
};

export const DEPTH_HEX: Record<string, string> = {
  surface_0_30m: '#94a3b8',
  shallow_0_100m: '#38bdf8',
  moderate_30_300m: '#0284c7',
  deep_100_500m: '#1e3a8a',
  unknown: '#9ca3af',
};

export const HERITAGE_HEX: Record<string, string> = {
  adit: '#0284c7',
  shaft: '#111827',
  incline: '#7c3aed',
  leat: '#2563eb',
  spoil: '#a16207',
  quarry: '#64748b',
  mine: '#9a3412',
  pit: '#92400e',
  other: '#6b7280',
};

export const PRECIOUS_HEX: Record<string, string> = {
  AU: '#d97706',
  AG: '#64748b',
  tract_geology: '#b45309',
  tract_brownfield: '#0f766e',
};
