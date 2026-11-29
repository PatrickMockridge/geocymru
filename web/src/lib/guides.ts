// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { Citation } from './history';
import type {
  ColourMode,
  PreciousOverlay,
  SynthesisMode,
  UrlFocus,
  UrlStateModel,
} from '../interaction/model';
import { LAYER_UNIVERSE, type FilterState } from './filters';

export interface GuideLink {
  readonly kind: 'state' | 'theme' | 'guide' | 'citation' | 'external';
  readonly id: string;
  readonly stop: number;
  readonly section: string;
  readonly href: string;
}

export interface GuideSpan {
  readonly kind: 'text' | 'strong' | 'em' | 'link';
  readonly text: string;
  readonly spans?: readonly GuideSpan[];
  readonly link?: GuideLink;
}

export type GuideBlock =
  | {
      readonly kind: 'paragraph' | 'subhead' | 'callout';
      readonly tone?: string;
      readonly spans: readonly GuideSpan[];
    }
  | { readonly kind: 'list'; readonly items: readonly (readonly GuideSpan[])[] }
  | {
      readonly kind: 'inference';
      readonly label: string;
      readonly basis: readonly GuideSpan[];
      readonly confidence: readonly GuideSpan[];
      readonly caveat: readonly GuideSpan[];
    };

export interface GuideSection {
  readonly id: string;
  readonly title: string;
  readonly state_id: string | null;
  readonly citation_ids: readonly string[];
  readonly blocks: readonly GuideBlock[];
}

export interface GuideImage {
  readonly url: string;
  readonly page_url: string;
  readonly title: string;
  readonly licence: string;
  readonly licence_url: string;
  readonly attribution: string;
}

export interface GuidePeriod {
  readonly display: string;
  readonly start_year: number | null;
  readonly end_year: number | null;
}

export interface GuideTheme {
  readonly id: string;
  readonly slug: string;
  readonly label: string;
  readonly image: GuideImage;
}

export interface GuideState {
  readonly label: string;
  readonly model: UrlStateModel;
}

export type GuideGroup = 'mineral' | 'geographical' | 'historical';

export const GUIDE_GROUP_ORDER = ['mineral', 'geographical', 'historical'] as const;

export const GUIDE_GROUP_LABELS: Record<GuideGroup, string> = {
  mineral: 'Mineral',
  geographical: 'Geographical',
  historical: 'Historical',
};

export interface GuideMenuSection {
  readonly id: GuideGroup | 'other' | null;
  readonly label: string;
  readonly guides: readonly GuideIndexEntry[];
}

export interface GuideIndexEntry {
  readonly slug: string;
  readonly title: string;
  readonly subtitle: string;
  readonly summary: string;
  readonly group: GuideGroup | null;
  readonly subject: string;
  readonly region: string;
  readonly period: GuidePeriod;
  readonly theme_slug: string;
  readonly citation_ids: readonly string[];
  readonly start_state: UrlStateModel;
  readonly section_count: number;
  readonly state_count: number;
  readonly link_count: number;
  readonly licence: string;
  readonly attribution: string;
}

export interface GuideDetail {
  readonly slug: string;
  readonly title: string;
  readonly subtitle: string;
  readonly summary: string;
  readonly subject: string;
  readonly region: string;
  readonly period: GuidePeriod;
  readonly theme: GuideTheme;
  readonly citation_ids: readonly string[];
  readonly start_state: UrlStateModel;
  readonly states: Readonly<Record<string, GuideState>>;
  readonly sections: readonly GuideSection[];
  readonly citations: readonly Citation[];
  readonly licence: string;
  readonly attribution: string;
}

export async function loadGuideIndex(base: string): Promise<GuideIndexEntry[]> {
  const response = await fetch(`${base}data/guides/index.json`);
  if (!response.ok) return [];
  return normaliseGuideIndex(await response.json());
}

export async function loadGuide(base: string, slug: string): Promise<GuideDetail> {
  const response = await fetch(`${base}data/guides/${encodeURIComponent(slug)}.json`);
  if (!response.ok) throw new Error(`guide ${slug} is not published`);
  const guide = normaliseGuide(await response.json());
  if (!guide) throw new Error(`guide ${slug} is malformed`);
  return guide;
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function text(value: unknown, fallback = ''): string {
  return typeof value === 'string' ? value : fallback;
}

function finite(value: unknown, fallback = 0): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function strings(value: unknown): string[] | null {
  if (!Array.isArray(value)) return null;
  return value.every((item) => typeof item === 'string') ? [...value] : null;
}

function booleanRecord(value: unknown): Record<string, boolean> | null {
  const source = record(value);
  if (!source) return null;
  const entries = Object.entries(source);
  if (entries.length === 0) return null;
  if (!entries.every(([, item]) => typeof item === 'boolean')) return null;
  return Object.fromEntries(entries) as Record<string, boolean>;
}

function normaliseColour(value: unknown): ColourMode | null {
  if (value === 'site_type' || value === 'access_type' || value === 'depth_class') {
    return value;
  }
  return null;
}

function normaliseFocus(value: unknown): UrlFocus | null {
  const source = record(value);
  if (!source) return null;
  const kind = source.kind;
  const id = text(source.id);
  if (kind === 'none') return { kind: 'none' };
  if (!id) return null;
  switch (kind) {
    case 'site':
    case 'district':
    case 'entity':
    case 'unit':
    case 'reach':
    case 'org':
    case 'asset':
      return { kind, id };
    case 'theme':
    case 'stop':
      return {
        kind,
        id,
        stop: Math.min(20, Math.max(0, Math.round(finite(source.stop)))),
      };
    default:
      return null;
  }
}

function normalisePrecious(value: unknown): PreciousOverlay | null {
  const source = record(value);
  if (!source) return null;
  if (source.kind === 'off') return { kind: 'off' };
  if (source.kind === 'all') return { kind: 'all' };
  if (source.kind === 'unit') {
    const unitId = text(source.unitId);
    return unitId ? { kind: 'unit', unitId } : null;
  }
  return null;
}

function normaliseSynthesis(value: unknown): SynthesisMode | null {
  if (value === 'off' || value === 'gold' || value === 'silver') return value;
  return null;
}

export function normaliseUrlState(value: unknown): UrlStateModel | null {
  const source = record(value);
  if (!source) return null;
  const view = record(source.view);
  const filters = record(source.filters);
  const focus = normaliseFocus(source.focus);
  const precious = normalisePrecious(source.precious);
  const colourBy = normaliseColour(source.colourBy);
  const synthesis = normaliseSynthesis(source.synthesis);
  const layers = booleanRecord(source.layers);
  const types = strings(filters?.types);
  const commodities = strings(filters?.commodities);
  const districts = strings(filters?.districts);
  const sources = strings(filters?.sources);
  if (
    !view ||
    !filters ||
    !focus ||
    !precious ||
    !colourBy ||
    !synthesis ||
    !layers ||
    !LAYER_UNIVERSE.every((id) => id in layers) ||
    !types ||
    !commodities ||
    !districts ||
    !sources ||
    typeof source.terrain3d !== 'boolean' ||
    typeof source.query !== 'string'
  ) {
    return null;
  }
  const parsedFilters: FilterState = {
    types,
    commodities,
    minSources: Math.min(3, Math.max(1, Math.round(finite(filters.minSources, 1)))),
    districts,
    sources,
    yearMin: Math.max(0, Math.round(finite(filters.yearMin))),
    yearMax: Math.min(9999, Math.round(finite(filters.yearMax, 9999))),
    minConfidence: Math.min(1, Math.max(0, finite(filters.minConfidence))),
  };
  return {
    view: {
      z: Math.min(16, Math.max(0, finite(view.z))),
      lat: Math.min(54, Math.max(51, finite(view.lat))),
      lon: Math.min(-2, Math.max(-6, finite(view.lon))),
    },
    filters: parsedFilters,
    layers,
    query: source.query,
    colourBy,
    precious,
    terrain3d: source.terrain3d,
    synthesis,
    focus,
  };
}

function normaliseLink(value: unknown): GuideLink | null {
  const source = record(value);
  if (!source) return null;
  const kind = source.kind;
  if (
    kind !== 'state' &&
    kind !== 'theme' &&
    kind !== 'guide' &&
    kind !== 'citation' &&
    kind !== 'external'
  ) {
    return null;
  }
  const href = text(source.href);
  if (kind === 'external') {
    if (!href.startsWith('https://')) return null;
    return { kind, id: '', stop: 0, section: '', href };
  }
  const id = text(source.id);
  if (!id) return null;
  return {
    kind,
    id,
    stop: Math.min(20, Math.max(0, Math.round(finite(source.stop)))),
    section: text(source.section),
    href,
  };
}

function normaliseSpan(value: unknown): GuideSpan | null {
  const source = record(value);
  if (!source) return null;
  const kind = source.kind;
  if (kind === 'text') {
    return { kind, text: text(source.text) };
  }
  if (kind === 'strong' || kind === 'em') {
    const nested = Array.isArray(source.spans)
      ? source.spans.map(normaliseSpan).filter((span): span is GuideSpan => span !== null)
      : [];
    const spans = nested.length > 0 ? nested : [{ kind: 'text' as const, text: text(source.text) }];
    return { kind, text: text(source.text), spans };
  }
  if (kind === 'link') {
    const link = normaliseLink(source.link);
    const nested = Array.isArray(source.spans)
      ? source.spans.map(normaliseSpan).filter((span): span is GuideSpan => span !== null)
      : [];
    if (!link) return null;
    const spans = nested.length > 0 ? nested : [{ kind: 'text' as const, text: text(source.text) }];
    return { kind, text: text(source.text), spans, link };
  }
  return null;
}

function normaliseSpans(value: unknown): GuideSpan[] {
  if (!Array.isArray(value)) return [];
  return value.map(normaliseSpan).filter((span): span is GuideSpan => span !== null);
}

function normaliseBlock(value: unknown): GuideBlock | null {
  const source = record(value);
  if (!source) return null;
  if (source.kind === 'list') {
    const items = Array.isArray(source.items)
      ? source.items.map(normaliseSpans).filter((item) => item.length > 0)
      : [];
    return items.length > 0 ? { kind: 'list', items } : null;
  }
  if (source.kind === 'inference') {
    const basis = normaliseSpans(source.basis);
    const confidence = normaliseSpans(source.confidence);
    const caveat = normaliseSpans(source.caveat);
    if (basis.length === 0 || confidence.length === 0 || caveat.length === 0) {
      return null;
    }
    return {
      kind: 'inference',
      label: text(source.label, 'GeoCymru inference'),
      basis,
      confidence,
      caveat,
    };
  }
  if (
    source.kind === 'paragraph' ||
    source.kind === 'subhead' ||
    source.kind === 'callout'
  ) {
    const spans = normaliseSpans(source.spans);
    if (spans.length === 0) return null;
    return {
      kind: source.kind,
      tone: text(source.tone, 'note'),
      spans,
    };
  }
  return null;
}

function normaliseSection(value: unknown): GuideSection | null {
  const source = record(value);
  if (!source) return null;
  const id = text(source.id);
  const title = text(source.title);
  if (!id || !title) return null;
  const stateId = text(source.state_id);
  return {
    id,
    title,
    state_id: stateId || null,
    citation_ids: strings(source.citation_ids) ?? [],
    blocks: Array.isArray(source.blocks)
      ? source.blocks.map(normaliseBlock).filter((block): block is GuideBlock => block !== null)
      : [],
  };
}

function normalisePeriod(value: unknown): GuidePeriod {
  const source = record(value);
  return {
    display: text(source?.display),
    start_year: typeof source?.start_year === 'number' ? source.start_year : null,
    end_year: typeof source?.end_year === 'number' ? source.end_year : null,
  };
}

function normaliseImage(value: unknown): GuideImage {
  const source = record(value);
  return {
    url: text(source?.url),
    page_url: text(source?.page_url),
    title: text(source?.title),
    licence: text(source?.licence),
    licence_url: text(source?.licence_url),
    attribution: text(source?.attribution),
  };
}

function guideGroupOf(value: unknown): GuideGroup | null {
  return value === 'mineral' || value === 'geographical' || value === 'historical'
    ? value
    : null;
}

export function groupGuides(
  guides: readonly GuideIndexEntry[],
): GuideMenuSection[] {
  if (guides.length === 0) return [];
  if (guides.every((guide) => guide.group === null)) {
    return [{ id: null, label: '', guides }];
  }
  const sections: GuideMenuSection[] = GUIDE_GROUP_ORDER.map((group) => ({
    id: group,
    label: GUIDE_GROUP_LABELS[group],
    guides: guides.filter((guide) => guide.group === group),
  }));
  const other = guides.filter((guide) => guide.group === null);
  if (other.length > 0) {
    sections.push({ id: 'other', label: 'Other guides', guides: other });
  }
  return sections.filter((section) => section.guides.length > 0);
}

export function normaliseGuideIndex(value: unknown): GuideIndexEntry[] {
  const payload = record(value);
  const rows = payload?.guides;
  if (!Array.isArray(rows)) return [];
  const guides: GuideIndexEntry[] = [];
  for (const row of rows) {
    const source = record(row);
    if (!source) continue;
    const slug = text(source.slug);
    const title = text(source.title);
    const start = normaliseUrlState(source.start_state);
    if (!slug || !title || !start) continue;
    guides.push({
      slug,
      title,
      subtitle: text(source.subtitle),
      summary: text(source.summary),
      group: guideGroupOf(source.group),
      subject: text(source.subject),
      region: text(source.region),
      period: normalisePeriod(source.period),
      theme_slug: text(source.theme_slug),
      citation_ids: strings(source.citation_ids) ?? [],
      start_state: start,
      section_count: Math.max(0, Math.round(finite(source.section_count))),
      state_count: Math.max(0, Math.round(finite(source.state_count))),
      link_count: Math.max(0, Math.round(finite(source.link_count))),
      licence: text(source.licence, 'CC-BY-4.0'),
      attribution: text(source.attribution, 'GeoCymru contributors'),
    });
  }
  return guides;
}

export function normaliseGuide(value: unknown): GuideDetail | null {
  const source = record(value);
  if (!source) return null;
  const slug = text(source.slug);
  const title = text(source.title);
  const start = normaliseUrlState(source.start_state);
  const theme = record(source.theme);
  const themeSlug = text(theme?.slug);
  const themeId = text(theme?.id);
  const themeLabel = text(theme?.label);
  if (!slug || !title || !start || !themeSlug || !themeId || !themeLabel) {
    return null;
  }
  const stateRows = record(source.states);
  if (!stateRows) return null;
  const states: Record<string, GuideState> = {};
  for (const [id, stateValue] of Object.entries(stateRows)) {
    const state = record(stateValue);
    const model = normaliseUrlState(state?.model);
    if (!state || !model) continue;
    states[id] = { label: text(state.label, id), model };
  }
  const sections = Array.isArray(source.sections)
    ? source.sections
        .map(normaliseSection)
        .filter((section): section is GuideSection => section !== null)
    : [];
  const citations = Array.isArray(source.citations)
    ? source.citations.filter(
        (item): item is Citation =>
          record(item) !== null && typeof record(item)?.citation_id === 'string',
      )
    : [];
  return {
    slug,
    title,
    subtitle: text(source.subtitle),
    summary: text(source.summary),
    subject: text(source.subject),
    region: text(source.region),
    period: normalisePeriod(source.period),
    theme: { id: themeId, slug: themeSlug, label: themeLabel, image: normaliseImage(theme?.image) },
    citation_ids: strings(source.citation_ids) ?? [],
    start_state: start,
    states,
    sections,
    citations,
    licence: text(source.licence, 'CC-BY-4.0'),
    attribution: text(source.attribution, 'GeoCymru contributors'),
  };
}
