// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { SiteFeature } from '../lib/data';
import type { HistoryThemeDetail } from '../lib/history';
import type { Bounds, StopView, ThemeExtent } from './model';

/** Total layer-visibility chain: explicit toggle, state default, config default. */
export function layerVisible(
  visibility: Readonly<Record<string, boolean>>,
  defaults: Readonly<Record<string, boolean>>,
  id: string,
  fallback = false,
): boolean {
  return visibility[id] ?? defaults[id] ?? fallback;
}

export interface SearchEntryLike {
  readonly i: string;
  readonly n: string;
  readonly a: readonly string[];
  readonly t: string;
  readonly c: readonly string[];
  readonly cs?: readonly string[];
  readonly co?: readonly string[];
  readonly ci?: readonly string[];
  readonly r: string;
  readonly y: number | null;
  readonly lat: number | null;
  readonly lon: number | null;
  readonly s?: number;
  readonly st?: string;
  readonly county?: string;
  readonly geology?: string;
  readonly geology_code?: string;
  readonly last_year?: number | null;
  readonly confidence?: number | null;
}

export function siteFromSearchEntry(
  entry: SearchEntryLike,
  fallbackLat: number,
  fallbackLon: number,
): SiteFeature {
  return {
    site_id: entry.i,
    name: entry.n,
    site_type: entry.t,
    status: entry.st ?? 'unknown',
    commodities: [...(entry.cs ?? entry.c)],
    commodities_observed: [...(entry.co ?? [])],
    commodities_inferred: [...(entry.ci ?? [])],
    aliases: [...entry.a],
    region: entry.r,
    county: entry.county ?? '',
    geology: entry.geology ?? '',
    geologyCode: entry.geology_code ?? '',
    first_year: entry.y ?? 0,
    last_year: entry.last_year ?? 0,
    n_sources: entry.s ?? 1,
    confidence: entry.confidence ?? (entry.s && entry.s > 1 ? 0.9 : 0.6),
    lat: entry.lat ?? fallbackLat,
    lon: entry.lon ?? fallbackLon,
  };
}

export function themeExtent(detail: HistoryThemeDetail): ThemeExtent | null {
  const sites = [...detail.documented_sites, ...detail.thematic_sites];
  const seen = new Set<string>();
  const points: { siteId: string; lon: number; lat: number }[] = [];
  for (const site of sites) {
    if (seen.has(site.site_id)) continue;
    if (site.lon == null || site.lat == null) continue;
    seen.add(site.site_id);
    points.push({ siteId: site.site_id, lon: site.lon, lat: site.lat });
  }
  if (points.length === 0) return null;
  const lons = points.map((point) => point.lon);
  const lats = points.map((point) => point.lat);
  const bounds: Bounds = [
    Math.min(...lons),
    Math.min(...lats),
    Math.max(...lons),
    Math.max(...lats),
  ];
  return {
    themeId: detail.theme.id,
    label: detail.theme.label,
    siteIds: points.map((point) => point.siteId),
    bounds,
  };
}

export function stopsFromTheme(detail: HistoryThemeDetail): StopView[] {
  return detail.stops
    .filter((stop) => stop.lat != null && stop.lon != null)
    .map((stop) => ({
      index: stop.stop_index,
      title: stop.title,
      lon: stop.lon as number,
      lat: stop.lat as number,
      zoom: stop.zoom ?? 12,
      siteIds: stop.site_ids,
    }));
}
