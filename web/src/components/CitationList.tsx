// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useState } from 'react';
import {
  citationScopeLabel,
  groupCitations,
  type Citation,
} from '../lib/history';
import { PassageView } from './PassageView';

export function CitationList({
  citations,
  base,
  anchorIds = false,
}: {
  citations: Citation[];
  base?: string;
  anchorIds?: boolean;
}) {
  const [active, setActive] = useState<{ workId: string; passageId: string } | null>(
    null,
  );
  const groups = groupCitations(citations);
  if (groups.length === 0) return null;
  return (
    <div className="citation-groups">
      {groups.map((group) => (
        <section key={group.tier} className={`citation-group tier-${group.tier}`}>
          <h4>{group.heading}</h4>
          <ul className="citation-list">
            {group.citations.map((citation) => (
              <li
                key={citation.citation_id}
                id={anchorIds ? `cite-${citation.citation_id}` : undefined}
              >
                {citation.url ? (
                  <a href={citation.url} target="_blank" rel="noreferrer">
                    {citation.title}
                  </a>
                ) : (
                  <span>{citation.title}</span>
                )}
                <small>
                  {[citation.publisher, citation.year].filter(Boolean).join(', ')}
                  {' · '}
                  {citationScopeLabel(citation.scope)}
                </small>
                {citation.passage_id && citation.work_id && base && (
                  <button
                    className="link-button"
                    data-control="panel.open-passage"
                    onClick={() =>
                      setActive({
                        workId: citation.work_id,
                        passageId: citation.passage_id,
                      })
                    }
                  >
                    View passage
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {active && base && (
        <PassageView
          base={base}
          workId={active.workId}
          passageId={active.passageId}
          onClose={() => setActive(null)}
        />
      )}
    </div>
  );
}
