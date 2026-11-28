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
import type { Action, Focus } from './model';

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

export function recordLabel(id: string, fallback: string): string {
  const slug = id.replace(/^wls:/, '').replace(/^district:/, '').replace(/^hist:[a-z]+:/, '');
  return slug ? titleCase(slug) : fallback;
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
    case 'entity':
      return 'History record';
    case 'unit':
      return 'Precious unit';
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
    case 'entity':
      return 'Open history record';
    case 'unit':
      return 'Open precious unit';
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
