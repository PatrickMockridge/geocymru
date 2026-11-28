// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import { loadCorpusWork, type CorpusPassage, type CorpusWork } from '../lib/corpus';

interface PassageViewProps {
  base: string;
  workId: string;
  passageId: string;
  onClose: () => void;
}

export function PassageView({ base, workId, passageId, onClose }: PassageViewProps) {
  const [work, setWork] = useState<CorpusWork | null>(null);
  const [passage, setPassage] = useState<CorpusPassage | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadCorpusWork(base, workId).then((detail) => {
      if (cancelled) return;
      setWork(detail?.work ?? null);
      setPassage(
        detail?.passages.find((item) => item.passage_id === passageId) ?? null,
      );
      setLoaded(true);
    });
    return () => {
      cancelled = true;
    };
  }, [base, workId, passageId]);

  return (
    <aside className="passage-view">
      <button
        className="icon-button passage-close"
        onClick={onClose}
        aria-label="Close passage"
        data-control="panel.close-passage"
      >
        ×
      </button>
      <p className="eyebrow">OCR passage</p>
      {!loaded && <p className="hint">Loading passage…</p>}
      {loaded && !passage && <p className="hint">Passage not found in the published corpus.</p>}
      {passage && work && (
        <>
          <h4>{work.title}</h4>
          <p className="hint">
            {work.authors}
            {work.year ? ` · ${work.year}` : ''} · {passage.locator}
          </p>
          <p className="passage-text">{passage.text}</p>
          <p className="hint">
            OCR text is not a factual authority. {work.licence}
            {work.attribution ? ` · ${work.attribution}` : ''}
            {work.source_url && (
              <>
                {' · '}
                <a href={work.source_url} target="_blank" rel="noreferrer">
                  source
                </a>
              </>
            )}
          </p>
        </>
      )}
    </aside>
  );
}
