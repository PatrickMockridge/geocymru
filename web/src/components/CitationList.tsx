import {
  citationScopeLabel,
  groupCitations,
  type Citation,
} from '../lib/history';

export function CitationList({ citations }: { citations: Citation[] }) {
  const groups = groupCitations(citations);
  if (groups.length === 0) return null;
  return (
    <div className="citation-groups">
      {groups.map((group) => (
        <section key={group.tier} className={`citation-group tier-${group.tier}`}>
          <h4>{group.heading}</h4>
          <ul className="citation-list">
            {group.citations.map((citation) => (
              <li key={citation.citation_id}>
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
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
