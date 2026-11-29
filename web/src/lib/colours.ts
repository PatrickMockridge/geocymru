// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/** Hex swatches shared by the map and the legend. */

export const TYPE_HEX: Record<string, string> = {
  mine_underground: '#b45309',
  workings: '#0f766e',
  quarry: '#475569',
  opencast: '#7e22ce',
  mineralisation: '#a16207',
};

export const ACCESS_HEX: Record<string, string> = {
  adit_drainage: '#0284c7',
  shaft: '#7c2d12',
  adit_or_shaft: '#0e7490',
  shaft_or_drift: '#4d7c0f',
  incline: '#7c3aed',
  quarry_bench: '#475569',
  opencast: '#0f766e',
  mixed: '#a16207',
  unknown: '#6b7280',
};

export const DEPTH_HEX: Record<string, string> = {
  surface_0_30m: '#64748b',
  shallow_0_100m: '#0369a1',
  moderate_30_300m: '#0f766e',
  deep_100_500m: '#1e3a8a',
  unknown: '#6b7280',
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
