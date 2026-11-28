// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export interface CorpusPassage {
  passage_id: string;
  work_id: string;
  page_no: number;
  page_label: string;
  para_no: number;
  locator: string;
  text: string;
  text_norm: string;
  citation_id: string;
}

export interface CorpusWork {
  work_id: string;
  citation_id: string;
  title: string;
  authors: string;
  year: number | null;
  publisher: string;
  rights_status: string;
  licence: string;
  licence_url: string;
  source_url: string;
  attribution: string;
  provider: string;
  n_pages: number;
  n_passages: number;
  curation_status: string;
  tier: number;
  scope: string;
}

export interface CorpusWorkDetail {
  work: CorpusWork;
  passages: CorpusPassage[];
}

const cache = new Map<string, Promise<CorpusWorkDetail | null>>();

export function corpusSlug(workId: string): string {
  return workId.replace(/^work:/, '');
}

export function loadCorpusWork(
  base: string,
  workId: string,
): Promise<CorpusWorkDetail | null> {
  const url = `${base}data/corpus/works/${corpusSlug(workId)}.json`;
  const hit = cache.get(url);
  if (hit) return hit;
  const promise = fetch(url)
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null) as Promise<CorpusWorkDetail | null>;
  cache.set(url, promise);
  return promise;
}
