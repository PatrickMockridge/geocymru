import { useEffect, useMemo, useState } from 'react';
import {
  historyNode,
  loadCitations,
  loadHistoryGraph,
  neighbours,
  type Citation,
  type HistoryEdge,
  type HistoryGraph,
} from '../lib/history';
import { EvidenceBadge } from './EvidenceBadge';

interface EntityPanelProps {
  entityId: string;
  base: string;
  onClose: () => void;
  onOpenSite: (siteId: string) => void;
  onOpenTheme: (themeId: string) => void;
  onOpenEntity: (entityId: string) => void;
}

export function EntityPanel({
  entityId,
  base,
  onClose,
  onOpenSite,
  onOpenTheme,
  onOpenEntity,
}: EntityPanelProps) {
  const [graph, setGraph] = useState<HistoryGraph | null>(null);
  const [citations, setCitations] = useState<Citation[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadHistoryGraph(base).then((value) => {
      if (!cancelled) {
        setGraph(value);
        setLoaded(true);
      }
    });
    loadCitations(base).then((value) => {
      if (!cancelled) setCitations(value);
    });
    return () => {
      cancelled = true;
    };
  }, [base]);

  const node = graph ? historyNode(graph, entityId) : null;
  useEffect(() => {
    if (loaded && !node) onClose();
  }, [loaded, node, onClose]);
  const edges = useMemo(
    () => (graph ? neighbours(graph, entityId) : []),
    [graph, entityId],
  );
  const grouped = useMemo(() => {
    const map = new Map<string, HistoryEdge[]>();
    for (const edge of edges) {
      const list = map.get(edge.predicate) ?? [];
      list.push(edge);
      map.set(edge.predicate, list);
    }
    return [...map.entries()].sort(([left], [right]) => left.localeCompare(right));
  }, [edges]);

  const citationMap = new Map(citations.map((citation) => [citation.citation_id, citation]));
  const nodeCitations = (node?.citation_ids ?? [])
    .map((citationId) => citationMap.get(citationId))
    .filter((citation): citation is Citation => Boolean(citation));

  const openNeighbour = (neighbourId: string, kind?: string) => {
    if (kind === 'theme') onOpenTheme(neighbourId);
    else if (kind === 'site') onOpenSite(neighbourId);
    else onOpenEntity(neighbourId);
  };

  return (
    <section className="detail entity-panel">
      <button className="icon-button detail-close" onClick={onClose} aria-label="Close entity">
        ×
      </button>
      {!node && (
        <p className="hint">
          {loaded ? 'No history entity found for this id.' : 'Loading history entity…'}
        </p>
      )}
      {node && (
        <>
          <p className="eyebrow">
            {node.kind} {node.theme_kind ? `· ${node.theme_kind}` : ''}
          </p>
          <h2>{node.label}</h2>
          {node.aliases && node.aliases.length > 0 && (
            <p className="aliases">Also known as {node.aliases.join(', ')}</p>
          )}
          {node.description && <p className="narrative">{node.description}</p>}

          <dl className="facts">
            {node.date_display && (
              <>
                <dt>Date</dt>
                <dd>{node.date_display}</dd>
              </>
            )}
            {node.kind === 'site' && node.district_id && (
              <>
                <dt>District</dt>
                <dd>{node.district_id}</dd>
              </>
            )}
            {node.wikidata_qid && (
              <>
                <dt>Wikidata</dt>
                <dd>
                  <a
                    href={`https://www.wikidata.org/wiki/${node.wikidata_qid}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {node.wikidata_qid}
                  </a>
                </dd>
              </>
            )}
            {node.wikipedia_url && (
              <>
                <dt>Wikipedia</dt>
                <dd>
                  <a href={node.wikipedia_url} target="_blank" rel="noreferrer">
                    article
                  </a>
                </dd>
              </>
            )}
          </dl>

          {node.image_url && (
            <figure className="history-image">
              <img src={node.image_url} alt={node.image_title || node.label} loading="lazy" />
              <figcaption>
                {node.image_title || node.label}
                {node.image_licence ? ` · ${node.image_licence}` : ''}
                {node.image_attribution ? ` · ${node.image_attribution}` : ''}
                {node.image_page_url && (
                  <>
                    {' · '}
                    <a href={node.image_page_url} target="_blank" rel="noreferrer">
                      source
                    </a>
                  </>
                )}
              </figcaption>
            </figure>
          )}

          <div className="model-section">
            <h3>Connections</h3>
            {grouped.length === 0 && <p className="hint">No documented connections.</p>}
            {grouped.map(([predicate, rows]) => (
              <div className="entity-links" key={predicate}>
                <h4>{predicate.replaceAll('_', ' ')}</h4>
                <ul>
                  {rows.map((edge) => {
                    const outgoing = edge.subject === entityId;
                    const neighbourId = outgoing ? edge.object : edge.subject;
                    const neighbour = graph ? historyNode(graph, neighbourId) : null;
                    return (
                      <li key={edge.id}>
                        <span>{outgoing ? '→' : '←'}</span>
                        <button
                          className="link-button"
                          onClick={() => openNeighbour(neighbourId, neighbour?.kind)}
                        >
                          {neighbour?.label ?? neighbourId}
                        </button>
                        {neighbour && <small>{neighbour.kind}</small>}
                        <EvidenceBadge
                          kind={
                            edge.evidence_class === 'inferred'
                              ? 'thematic'
                              : edge.evidence_class === 'stated'
                                ? 'stated'
                                : 'curated'
                          }
                          confidence={edge.confidence}
                          basis={edge.basis}
                          label={edge.link_basis}
                        />
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </div>

          {nodeCitations.length > 0 && (
            <div className="model-section">
              <h3>Citations</h3>
              <ul className="citation-list">
                {nodeCitations.map((citation) => (
                  <li key={citation.citation_id}>
                    {citation.url ? (
                      <a href={citation.url} target="_blank" rel="noreferrer">
                        {citation.title}
                      </a>
                    ) : (
                      <span>{citation.title}</span>
                    )}
                    <small>{[citation.publisher, citation.year].filter(Boolean).join(', ')}</small>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
}
