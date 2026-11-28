// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export type HistoryKind =
  | 'site'
  | 'district'
  | 'commodity'
  | 'theme'
  | 'person'
  | 'organisation'
  | 'event'
  | 'artefact'
  | 'place'
  | 'province';

export interface HistoryPeriod {
  start_year: number | null;
  end_year: number | null;
  precision: string;
  display: string;
}

export const LENS_LABELS: Record<string, string> = {
  resource: 'Resource story',
  place: 'Place story',
  period: 'Period story',
  money: 'Money and coinage',
  labour: 'Labour history',
  transport: 'Transport and trade',
  environment: 'Environment and legacy',
  science: 'Science and survey',
  law: 'Law and Crown',
};

export function lensLabel(lens: string): string {
  return LENS_LABELS[lens] ?? lens;
}

export interface HistoryThemeIndex {
  id: string;
  title: string;
  subtitle: string;
  summary: string;
  subject: string;
  lenses: string[];
  region: string;
  period: HistoryPeriod;
  citation_ids: string[];
  image_url: string;
  image_page_url: string;
  image_title: string;
  image_licence: string;
  image_licence_url: string;
  image_attribution: string;
  stops: number;
  documented_sites: number;
  thematic_sites: number;
  context_sites: number;
  focus_districts: string[];
}

export interface HistoryNode {
  id: string;
  kind: HistoryKind;
  label: string;
  subtitle?: string;
  description?: string;
  aliases?: string[];
  lat?: number | null;
  lon?: number | null;
  date_start?: number | null;
  date_end?: number | null;
  date_display?: string;
  district_id?: string;
  site_type?: string;
  commodities?: string[];
  subject?: string;
  lenses?: string[];
  region?: string;
  wikidata_qid?: string;
  wikipedia_url?: string;
  image_url?: string;
  image_page_url?: string;
  image_title?: string;
  image_licence?: string;
  image_licence_url?: string;
  image_attribution?: string;
  evidence_class: string;
  confidence?: number | null;
  citation_ids?: string[];
}

export interface HistoryEdge {
  id: string;
  subject: string;
  predicate: string;
  object: string;
  label?: string;
  evidence_class: string;
  link_basis: string;
  confidence?: number | null;
  basis?: string;
  commodity?: string;
  date_start?: number | null;
  date_end?: number | null;
  date_display?: string;
  citation_ids?: string[];
}

export interface HistoryGraph {
  generated_at: string;
  nodes: HistoryNode[];
  edges: HistoryEdge[];
}

export interface HistoryStop {
  theme_id: string;
  stop_index: number;
  node_id: string;
  title: string;
  text: string;
  lat: number | null;
  lon: number | null;
  zoom: number | null;
  site_ids: string[];
  entity_ids: string[];
  citation_ids: string[];
}

export interface HistorySiteLink {
  site_id: string;
  name: string;
  lat: number | null;
  lon: number | null;
  site_type: string | null;
  confidence: number;
  basis: string;
  citation_ids: string[];
}

export type CitationTier = 1 | 2 | 3;
export type CitationScope = 'national' | 'regional' | 'site';

export const CITATION_TIER_HEADINGS: Record<CitationTier, string> = {
  1: 'Foundational sources',
  2: 'Specialist studies',
  3: 'General reference',
};

const SCOPE_RANK: Record<CitationScope, number> = {
  national: 0,
  regional: 1,
  site: 2,
};

export function citationScopeLabel(scope: CitationScope | undefined): string {
  if (scope === 'regional') return 'Regional';
  if (scope === 'site') return 'Site';
  return 'National';
}

export function citationSortKey(citation: Citation): [number, number, number, string] {
  const tier = citation.tier ?? 3;
  const scope = citation.scope ?? 'national';
  return [tier, SCOPE_RANK[scope], citation.year ?? 9999, citation.citation_id];
}

export function sortCitations(citations: Citation[]): Citation[] {
  return [...citations].sort((left, right) => {
    const a = citationSortKey(left);
    const b = citationSortKey(right);
    if (a[0] !== b[0]) return a[0] - b[0];
    if (a[1] !== b[1]) return a[1] - b[1];
    if (a[2] !== b[2]) return a[2] - b[2];
    return a[3].localeCompare(b[3]);
  });
}

export function groupCitations(
  citations: Citation[],
): { tier: CitationTier; heading: string; citations: Citation[] }[] {
  const sorted = sortCitations(citations);
  return ([1, 2, 3] as CitationTier[])
    .map((tier) => ({
      tier,
      heading: CITATION_TIER_HEADINGS[tier],
      citations: sorted.filter((citation) => (citation.tier ?? 3) === tier),
    }))
    .filter((group) => group.citations.length > 0);
}

export interface Citation {
  citation_id: string;
  tier?: CitationTier;
  scope?: CitationScope;
  title: string;
  authors: string;
  year: number | null;
  publisher: string;
  url: string;
  doi: string;
  isbn: string;
  licence: string;
  licence_url: string;
  source_id: string;
  accessed: string;
  quote: string;
  note: string;
  work_id: string;
  locator: string;
  passage_id: string;
}

export interface HistoryThemeDetail {
  theme: HistoryNode;
  stops: HistoryStop[];
  documented_sites: HistorySiteLink[];
  thematic_sites: HistorySiteLink[];
  context_sites: HistorySiteLink[];
  citations: Citation[];
}

export interface SiteHistoryRow {
  site_id: string;
  theme_id: string;
  entity_id: string;
  relation: string;
  evidence_class: string;
  link_basis: string;
  confidence: number;
  basis: string;
  citation_ids: string[];
  source_id: string;
  note: string;
}

let indexPromise: Promise<HistoryThemeIndex[]> | null = null;
let graphPromise: Promise<HistoryGraph> | null = null;
let siteHistoryPromise: Promise<Map<string, SiteHistoryRow[]>> | null = null;
let citationsPromise: Promise<Citation[]> | null = null;

export function themeSlug(themeId: string): string {
  return themeId.replace(/^hist:theme:/, '');
}

export function loadHistoryIndex(base: string): Promise<HistoryThemeIndex[]> {
  indexPromise ??= fetch(`${base}data/history/index.json`)
    .then((response) => (response.ok ? response.json() : { themes: [] }))
    .then((payload: { themes?: HistoryThemeIndex[] }) => payload.themes ?? [])
    .catch(() => []);
  return indexPromise;
}

export function loadHistoryGraph(base: string): Promise<HistoryGraph> {
  if (!graphPromise) {
    graphPromise = fetch(`${base}data/history/graph.json`)
      .then((response) =>
        response.ok ? response.json() : { generated_at: '', nodes: [], edges: [] },
      )
      .then((payload: HistoryGraph) => payload)
      .catch(() => ({ generated_at: '', nodes: [], edges: [] }));
  }
  return graphPromise;
}

export function loadTheme(base: string, themeId: string): Promise<HistoryThemeDetail> {
  return fetch(`${base}data/history/themes/${themeSlug(themeId)}.json`)
    .then((response) => {
      if (!response.ok) throw new Error('theme not found');
      return response.json() as Promise<HistoryThemeDetail>;
    });
}

export function loadCitations(base: string): Promise<Citation[]> {
  citationsPromise ??= fetch(`${base}data/history/citations.json`)
    .then((response) => (response.ok ? response.json() : []))
    .catch(() => []);
  return citationsPromise;
}

function parseCsvLine(line: string): string[] {
  const cells: string[] = [];
  let cell = '';
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    if (quoted) {
      if (char === '"' && line[index + 1] === '"') {
        cell += '"';
        index += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        cell += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ',') {
      cells.push(cell);
      cell = '';
    } else {
      cell += char;
    }
  }
  cells.push(cell);
  return cells;
}

export function loadSiteHistory(base: string): Promise<Map<string, SiteHistoryRow[]>> {
  siteHistoryPromise ??= fetch(`${base}data/site_history.csv`)
    .then((response) => (response.ok ? response.text() : ''))
    .then((text) => {
      const [header, ...rows] = text.trim().split(/\r?\n/);
      if (!header) return new Map<string, SiteHistoryRow[]>();
      const columns = parseCsvLine(header);
      const index = Object.fromEntries(columns.map((name, position) => [name, position]));
      const bySite = new Map<string, SiteHistoryRow[]>();
      for (const line of rows) {
        if (!line) continue;
        const cells = parseCsvLine(line);
        const siteId = cells[index.site_id];
        if (!siteId) continue;
        const list = bySite.get(siteId) ?? [];
        list.push({
          site_id: siteId,
          theme_id: cells[index.theme_id] ?? '',
          entity_id: cells[index.entity_id] ?? '',
          relation: cells[index.relation] ?? '',
          evidence_class: cells[index.evidence_class] ?? '',
          link_basis: cells[index.link_basis] ?? '',
          confidence: Number(cells[index.confidence] ?? 0),
          basis: cells[index.basis] ?? '',
          citation_ids: (cells[index.citation_ids] ?? '').split(';').filter(Boolean),
          source_id: cells[index.source_id] ?? '',
          note: cells[index.note] ?? '',
        });
        bySite.set(siteId, list);
      }
      return bySite;
    })
    .catch(() => new Map<string, SiteHistoryRow[]>());
  return siteHistoryPromise;
}

export function historyNode(graph: HistoryGraph, id: string): HistoryNode | null {
  return graph.nodes.find((node) => node.id === id) ?? null;
}

export function neighbours(
  graph: HistoryGraph,
  id: string,
  predicate?: string,
  direction: 'in' | 'out' | 'both' = 'both',
): HistoryEdge[] {
  return graph.edges.filter((edge) => {
    if (predicate && edge.predicate !== predicate) return false;
    if (direction === 'out') return edge.subject === id;
    if (direction === 'in') return edge.object === id;
    return edge.subject === id || edge.object === id;
  });
}

export function documentedFirst(rows: SiteHistoryRow[]): SiteHistoryRow[] {
  return [...rows].sort((left, right) => {
    const documented = Number(right.link_basis === 'documented') - Number(left.link_basis === 'documented');
    if (documented !== 0) return documented;
    return right.confidence - left.confidence;
  });
}

export function themeForId(
  themes: HistoryThemeIndex[],
  id: string,
): HistoryThemeIndex | null {
  return themes.find((theme) => theme.id === id) ?? null;
}
