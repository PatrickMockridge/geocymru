// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { FeatureHit, FeatureKind, LonLat, PinChoice } from './model';
import {
  commodityLabel,
  featureKindLabel,
  siteTypeLabel,
  statusLabel,
  titleCase,
} from './labels';
import { CLICK_PRIORITY, recordKey } from './registry';

export interface ScreenPoint {
  readonly x: number;
  readonly y: number;
}

/** One rendered point record before it becomes a panel or popover. */
export interface PinCandidate {
  readonly key: string;
  readonly kind: FeatureKind;
  readonly layerId: string;
  readonly properties: Readonly<Record<string, unknown>>;
  readonly lngLat: LonLat;
  readonly anchor: ScreenPoint;
}

export interface PinSelection {
  readonly primary: PinCandidate;
  readonly coincident: readonly PinCandidate[];
}

export interface Activation {
  readonly hit: FeatureHit;
  readonly choices: readonly PinChoice[];
}

export const PIN_HIT_RADIUS = 12;
export const PIN_CLUSTER_RADIUS = 4;
export const PIN_QUERY_RADIUS = PIN_HIT_RADIUS + PIN_CLUSTER_RADIUS;

function text(value: unknown, fallback = ''): string {
  return String(value ?? fallback);
}

function distance(a: ScreenPoint, b: ScreenPoint): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

const RANK = new Map<FeatureKind, number>(CLICK_PRIORITY.map((kind, index) => [kind, index]));

function rankOf(kind: FeatureKind): number {
  return RANK.get(kind) ?? CLICK_PRIORITY.length;
}

/** Stable key, or null when the feature cannot identify one record. */
export function pinKey(
  kind: FeatureKind,
  properties: Readonly<Record<string, unknown>>,
): string | null {
  if (kind === 'site' || kind === 'precious-site') {
    if (!text(properties.site_id)) return null;
  }
  if (kind === 'history-stop' && !text(properties.theme_id)) return null;
  return recordKey(kind, properties) || null;
}

function compareCandidates(
  a: PinCandidate,
  b: PinCandidate,
  click: ScreenPoint,
): number {
  const byDistance = distance(a.anchor, click) - distance(b.anchor, click);
  if (byDistance !== 0) return byDistance;
  const byRank = rankOf(a.kind) - rankOf(b.kind);
  if (byRank !== 0) return byRank;
  if (a.layerId !== b.layerId) return a.layerId < b.layerId ? -1 : 1;
  if (a.key === b.key) return 0;
  return a.key < b.key ? -1 : 1;
}

function compareCoincident(a: PinCandidate, b: PinCandidate): number {
  const byRank = rankOf(a.kind) - rankOf(b.kind);
  if (byRank !== 0) return byRank;
  if (a.layerId !== b.layerId) return a.layerId < b.layerId ? -1 : 1;
  if (a.key === b.key) return 0;
  return a.key < b.key ? -1 : 1;
}

/** Collapse circle/label/symbol features for one record to its nearest mark. */
export function dedupePins(
  candidates: readonly PinCandidate[],
  click: ScreenPoint,
): readonly PinCandidate[] {
  const sorted = [...candidates].sort((a, b) => compareCandidates(a, b, click));
  const byKey = new Map<string, PinCandidate>();
  for (const candidate of sorted) {
    if (!candidate.key) continue;
    if (!byKey.has(candidate.key)) byKey.set(candidate.key, candidate);
  }
  return [...byKey.values()].sort((a, b) => compareCandidates(a, b, click));
}

/**
 * Nearest pin within the hit radius; every other distinct record anchored
 * within the cluster radius is offered alongside it.
 */
export function selectPin(
  candidates: readonly PinCandidate[],
  click: ScreenPoint,
): PinSelection | null {
  const deduped = dedupePins(candidates, click);
  const primary = deduped.find((candidate) => distance(candidate.anchor, click) <= PIN_HIT_RADIUS);
  if (!primary) return null;
  const coincident = deduped
    .filter(
      (candidate) =>
        candidate.key !== primary.key &&
        distance(candidate.anchor, primary.anchor) <= PIN_CLUSTER_RADIUS,
    )
    .sort(compareCoincident);
  return { primary, coincident };
}

function pinLabel(kind: FeatureKind, properties: Readonly<Record<string, unknown>>): string {
  const name = text(properties.name ?? properties.title ?? properties.label).trim();
  if (name) return name;
  if (kind === 'history-stop') {
    return `History stop ${Number(properties.stop_index ?? properties.index ?? 0) + 1}`;
  }
  return featureKindLabel(kind);
}

function pinSubtitle(
  kind: FeatureKind,
  properties: Readonly<Record<string, unknown>>,
): string | null {
  if (kind === 'site') {
    const type = text(properties.site_type);
    const status = text(properties.status);
    return [
      type ? siteTypeLabel(type) : '',
      status ? statusLabel(status) : '',
      text(properties.county) || text(properties.region),
    ]
      .filter(Boolean)
      .join(' · ') || null;
  }
  if (kind === 'precious-site') {
    const commodity = text(properties.commodity);
    return [
      featureKindLabel(kind),
      commodity ? commodityLabel(commodity) : '',
      text(properties.unit_name),
    ]
      .filter(Boolean)
      .join(' · ');
  }
  if (kind === 'history-stop') {
    return `History stop ${Number(properties.stop_index ?? properties.index ?? 0) + 1}`;
  }
  if (kind === 'heritage') {
    return [text(properties.site_type), text(properties.period)]
      .filter(Boolean)
      .map((value) => titleCase(value))
      .join(' · ') || null;
  }
  if (kind === 'geosite-gcr' || kind === 'geosite-rigs') {
    return [text(properties.block), text(properties.authority)]
      .filter(Boolean)
      .join(' · ') || null;
  }
  return null;
}

export function pinChoice(candidate: PinCandidate): PinChoice {
  return {
    kind: candidate.kind,
    layerId: candidate.layerId,
    properties: candidate.properties,
    lngLat: candidate.lngLat,
    key: candidate.key,
    label: pinLabel(candidate.kind, candidate.properties),
    subtitle: pinSubtitle(candidate.kind, candidate.properties),
  };
}

/** Pins always outrank an area hit; areas are used only with no pin. */
export function resolveActivation(
  selection: PinSelection | null,
  areaHit: FeatureHit | null,
): Activation | null {
  if (selection) {
    const choices = [selection.primary, ...selection.coincident].map(pinChoice);
    return {
      hit: choices[0],
      choices: choices.length > 1 ? choices : [],
    };
  }
  if (areaHit) return { hit: areaHit, choices: [] };
  return null;
}
