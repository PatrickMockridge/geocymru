// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export interface TenureStatus {
  status: string;
  detail: string;
  as_of: string;
  event_display?: string;
  is_current: boolean;
  is_stale: boolean;
  conflict: boolean;
  evidence_rank: string;
  citation_ids: string[];
}

export type TenureStatusMap = Record<string, TenureStatus>;

export interface TenureAsset {
  id: string;
  label: string;
  asset_type: string;
  site_ids: string[];
  district_id: string;
  operator_id: string;
  operator_label: string;
  commodity_focus: string[];
  status: TenureStatusMap;
  as_of: string;
  citation_ids: string[];
}

export interface TenureOrganisation {
  id: string;
  label: string;
  aliases: string[];
  kind: string;
  company_number: string;
  jurisdiction: string;
  company_status: string;
  history_entity_id: string;
  as_of: string;
  citation_ids: string[];
}

export interface TenureSiteSummary {
  asset_id: string;
  asset_label: string;
  operator_id: string;
  operator_label: string;
  status: string;
  status_detail: string;
  status_as_of: string;
  status_event_display: string;
  status_is_current: boolean;
  status_is_stale: boolean;
  regulatory_status: string;
  use_status: string;
  rights: string[];
  citation_ids: string[];
}

export interface TenureRight {
  id: string;
  asset_id: string;
  right_kind: string;
  holder_kind: string;
  holder_org_id: string;
  holder_label: string;
  grantor_label: string;
  minerals: string[];
  mineral_scope: string;
  instrument_reference: string;
  title_number: string;
  tenure_basis: string;
  registration_status: string;
  citation_ids: string[];
  note: string;
}

export interface TenurePermit {
  id: string;
  asset_id: string;
  permit_kind: string;
  regulator: string;
  permit_reference: string;
  holder_label: string;
  status: string;
  citation_ids: string[];
  note: string;
}

export interface TenureFiling {
  id: string;
  org_id: string;
  asset_ids: string[];
  filing_type: string;
  title: string;
  filed_at: string;
  url: string;
  citation_id: string;
  note: string;
}

export interface TenureStatusRow {
  asset_id: string;
  dimension: string;
  status: string;
  status_detail: string;
  is_current: boolean;
  is_stale: boolean;
  conflict: boolean;
  conflict_ids: string[];
  as_of: string;
  evidence_rank: string;
  confidence: number;
  citation_ids: string[];
  event_id: string;
  event_display: string;
}

export interface TenureAssetDetail {
  asset: TenureAsset;
  rights: TenureRight[];
  permits: TenurePermit[];
  status: TenureStatusRow[];
  status_history: Array<Record<string, unknown>>;
  filings: TenureFiling[];
  citation_ids: string[];
}

export interface TenureOrganisationDetail {
  organisation: TenureOrganisation;
  assets: TenureAsset[];
  filings: TenureFiling[];
  citation_ids: string[];
}

const cache = new Map<string, Promise<unknown>>();

function cachedJson<T>(url: string): Promise<T> {
  const hit = cache.get(url);
  if (hit) return hit as Promise<T>;
  const promise = fetch(url)
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null) as Promise<T>;
  cache.set(url, promise);
  return promise;
}

export function tenureSlug(id: string): string {
  return id.replace(/^tenure:(org|asset):/, '');
}

export function loadTenureSites(
  base: string,
): Promise<Record<string, TenureSiteSummary>> {
  return cachedJson<Record<string, TenureSiteSummary>>(`${base}data/tenure/sites.json`).then(
    (value) => value ?? {},
  );
}

export function loadTenureIndex(base: string): Promise<{
  organisations: TenureOrganisation[];
  assets: TenureAsset[];
}> {
  return Promise.all([
    cachedJson<TenureOrganisation[]>(`${base}data/tenure/organisations.json`),
    cachedJson<TenureAsset[]>(`${base}data/tenure/assets.json`),
  ]).then(([organisations, assets]) => ({
    organisations: organisations ?? [],
    assets: assets ?? [],
  }));
}

export function loadTenureAsset(
  base: string,
  assetId: string,
): Promise<TenureAssetDetail | null> {
  return cachedJson<TenureAssetDetail>(
    `${base}data/tenure/assets/${tenureSlug(assetId)}.json`,
  );
}

export function loadTenureOrg(
  base: string,
  orgId: string,
): Promise<TenureOrganisationDetail | null> {
  return cachedJson<TenureOrganisationDetail>(
    `${base}data/tenure/orgs/${tenureSlug(orgId)}.json`,
  );
}

export function assetStatus(
  asset: TenureAsset,
  dimension = 'operational',
): TenureStatus | null {
  return asset.status?.[dimension] ?? null;
}

export function parseRightSummary(value: string): {
  kind: string;
  holder: string;
  minerals: string;
} {
  const match = /^([^:]+):([^:]*):(.*)$/.exec(value);
  return match
    ? { kind: match[1], holder: match[2], minerals: match[3] }
    : { kind: value, holder: '', minerals: '' };
}

export function formatAsOf(value: string): string {
  if (!value) return '';
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  });
}
