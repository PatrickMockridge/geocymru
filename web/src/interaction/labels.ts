// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import {
  COMMODITY_LABELS,
  SITE_TYPES,
  SOURCE_LABELS,
  type SiteFeature,
} from '../lib/data';
import type { HistoryKind, HistoryNode } from '../lib/history';
import {
  ACCESS_LABELS,
  DEPTH_LABELS,
  FEATURE_LABELS,
  SURFACE_LABELS,
} from '../lib/inference';
import type { Action, FeatureKind, Focus } from './model';

const SITE_TYPE_LABELS = new Map(SITE_TYPES.map((type) => [type.id, type.label]));

export function humanise(value: string): string {
  return value.replaceAll('_', ' ').replaceAll('-', ' ').replace(/\s+/g, ' ').trim();
}

export function titleCase(value: string): string {
  return humanise(value).replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function siteTypeLabel(value: string): string {
  return SITE_TYPE_LABELS.get(value) ?? titleCase(value || 'Unknown site type');
}

export const FEATURE_KIND_LABELS: Record<FeatureKind, string> = {
  site: 'Mine, quarry or working',
  district: 'Mining district',
  'precious-unit': 'Precious-metal unit',
  'precious-site': 'Precious-metal occurrence',
  heritage: 'Heritage feature',
  'geosite-gcr': 'GCR geosite',
  'geosite-rigs': 'RIGS geosite',
  tract: 'Screening tract',
  bedrock: 'Bedrock unit',
  superficial: 'Superficial deposit',
  fault: 'Mapped fault',
  'railway-line': 'Railway line',
  'history-stop': 'History stop',
  'alluvial-reach': 'Alluvial gold estimate',
  'mine-trend': 'Interpreted mine trend',
  'precious-target': 'Target synthesis',
};

export function featureKindLabel(kind: FeatureKind): string {
  return FEATURE_KIND_LABELS[kind];
}

export function commodityLabel(value: string): string {
  return COMMODITY_LABELS[value] ?? titleCase(value);
}

export function sourceLabel(value: string): string {
  return SOURCE_LABELS[value] ?? titleCase(value);
}

export function historyKindLabel(kind: HistoryKind): string {
  const labels: Record<HistoryKind, string> = {
    site: 'Mine site',
    district: 'Mining district',
    commodity: 'Commodity',
    theme: 'History theme',
    person: 'Person',
    organisation: 'Organisation',
    event: 'Event',
    artefact: 'Artefact',
    place: 'Place',
    province: 'Precious unit',
  };
  return labels[kind];
}

export function featureLabel(value: string): string {
  return FEATURE_LABELS[value] ?? titleCase(value);
}

export function accessLabel(value: string): string {
  return ACCESS_LABELS[value] ?? titleCase(value);
}

export function depthLabel(value: string): string {
  return DEPTH_LABELS[value] ?? titleCase(value);
}

export function surfaceLabel(value: string): string {
  return SURFACE_LABELS[value] ?? titleCase(value);
}

export function siteLabel(site: SiteFeature): string {
  return site.name?.trim() || 'Site record';
}

export function unitLabel(id: string, fallback = 'Precious unit'): string {
  const slug = id.replace(/^unit:/, '').replace(/^prov:/, '');
  return slug ? titleCase(slug) : fallback;
}

export function tenureSlug(id: string): string {
  return id.replace(/^tenure:(org|asset):/, '');
}

export function recordLabel(id: string, fallback: string): string {
  const slug = id
    .replace(/^wls:/, '')
    .replace(/^district:/, '')
    .replace(/^hist:[a-z]+:/, '')
    .replace(/^tenure:(org|asset):/, '');
  return slug ? titleCase(slug) : fallback;
}

export const STATUS_LABELS: Record<string, string> = {
  producing: 'Producing',
  development: 'Development',
  care_and_maintenance: 'Care and maintenance',
  mothballed: 'Mothballed',
  dormant_with_support: 'Dormant with ongoing support',
  closed: 'Closed',
  restoration: 'Restoration',
  unknown: 'Unknown',
  permit_active: 'Permit active',
  permit_surrendered: 'Permit surrendered',
  permit_expired: 'Permit expired',
  remediation: 'Remediation',
  heritage_attraction: 'Heritage attraction',
  museum: 'Museum',
  power_station: 'Power station',
  visitor_attraction: 'Visitor attraction',
  none: 'No after-use recorded',
};

export const RIGHT_KIND_LABELS: Record<string, string> = {
  crown_mines_royal: 'Crown Mines Royal',
  mra_coal_vesting: 'Coal vesting',
  freehold_minerals: 'Freehold minerals',
  lease: 'Lease',
  option: 'Option',
  exploration_licence: 'Exploration licence',
  mining_licence: 'Mining licence',
  coal_licence: 'Coal licence',
  unknown: 'Right kind not recorded',
};

export function statusLabel(value: string): string {
  return STATUS_LABELS[value] ?? titleCase(value || 'Not recorded');
}

export function rightKindLabel(value: string): string {
  return RIGHT_KIND_LABELS[value] ?? titleCase(value);
}

export function focusLabel(focus: Focus): string {
  switch (focus.kind) {
    case 'none':
      return 'Nothing selected';
    case 'site':
      return siteLabel(focus.site);
    case 'district':
      return titleCase(focus.districtId.replace(/^district:/, ''));
    case 'theme':
      return 'History theme';
    case 'stop':
      return 'History stop';
    case 'pin-choice':
      return 'Records at this point';
    case 'entity':
      return 'History record';
    case 'unit':
      return 'Precious unit';
    case 'reach':
      return 'Alluvial gold estimate';
    case 'org':
      return 'Stewardship record';
    case 'asset':
      return 'Mining asset';
  }
}

export function openVerb(focus: Focus): string {
  switch (focus.kind) {
    case 'none':
      return 'Open';
    case 'site':
      return 'Open site';
    case 'district':
      return 'Open district';
    case 'theme':
      return 'Open theme';
    case 'stop':
      return 'Open history stop';
    case 'pin-choice':
      return 'Choose record';
    case 'entity':
      return 'Open history record';
    case 'unit':
      return 'Open precious unit';
    case 'reach':
      return 'Open alluvial estimate';
    case 'org':
      return 'Open stewardship record';
    case 'asset':
      return 'Open asset';
  }
}

export function historyNodeTarget(node: HistoryNode): Action {
  switch (node.kind) {
    case 'site':
      return { type: 'openSiteRef', siteId: node.id };
    case 'theme':
      return { type: 'openTheme', themeId: node.id };
    case 'province':
      return { type: 'openUnit', unitId: node.id };
    case 'district':
      return {
        type: 'openDistrict',
        districtId: node.id.replace(/^district:/, ''),
      };
    default:
      return { type: 'openEntity', entityId: node.id };
  }
}

export function cleanLabel(value: string | null | undefined, fallback: string): string {
  const trimmed = value?.trim();
  return trimmed ? trimmed : fallback;
}
