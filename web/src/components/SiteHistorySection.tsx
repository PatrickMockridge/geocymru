import { useEffect, useMemo, useState } from 'react';
import {
  documentedFirst,
  historyNode,
  loadHistoryGraph,
  loadHistoryIndex,
  loadSiteHistory,
  themeForId,
  type HistoryGraph,
  type HistoryThemeIndex,
  type SiteHistoryRow,
} from '../lib/history';
import { EvidenceBadge } from './EvidenceBadge';

interface SiteHistorySectionProps {
  siteId: string;
  base: string;
  onOpenTheme: (themeId: string) => void;
  onOpenEntity: (entityId: string) => void;
  onOpenProvince: (provinceId: string) => void;
}

export function SiteHistorySection({
  siteId,
  base,
  onOpenTheme,
  onOpenEntity,
  onOpenProvince,
}: SiteHistorySectionProps) {
  const [rows, setRows] = useState<SiteHistoryRow[]>([]);
  const [themes, setThemes] = useState<HistoryThemeIndex[]>([]);
  const [graph, setGraph] = useState<HistoryGraph | null>(null);

  useEffect(() => {
    let cancelled = false;
    loadSiteHistory(base).then((all) => {
      if (cancelled) return;
      const siteRows = all.get(siteId) ?? [];
      setRows(siteRows);
      if (siteRows.some((row) => row.entity_id)) {
        loadHistoryGraph(base).then((value) => {
          if (!cancelled) setGraph(value);
        });
      }
    });
    loadHistoryIndex(base).then((value) => {
      if (!cancelled) setThemes(value);
    });
    return () => {
      cancelled = true;
    };
  }, [base, siteId]);

  const sorted = useMemo(() => documentedFirst(rows), [rows]);
  const documented = sorted.filter((row) => row.link_basis === 'documented');
  const thematic = sorted.filter((row) => row.link_basis === 'thematic');

  const labelFor = (row: SiteHistoryRow): string => {
    if (row.theme_id) return themeForId(themes, row.theme_id)?.title ?? row.theme_id;
    if (row.entity_id) return graph ? historyNode(graph, row.entity_id)?.label ?? row.entity_id : row.entity_id;
    return row.relation;
  };

  return (
    <div className="model-section history-section">
      <h3>
        History &amp; connections <EvidenceBadge kind="curated" />
      </h3>
      {documented.length === 0 && thematic.length === 0 && (
        <p className="hint">No curated history link yet.</p>
      )}
      {documented.length > 0 && (
        <ul className="history-links">
          {documented.slice(0, 8).map((row) => (
            <li key={`${row.theme_id}:${row.entity_id}:${row.relation}`}>
              {row.theme_id ? (
                <button className="link-button" onClick={() => onOpenTheme(row.theme_id)}>
                  {labelFor(row)}
                </button>
              ) : (
                <button
                  className="link-button"
                  onClick={() =>
                    row.entity_id.startsWith('prov:') || row.entity_id.startsWith('unit:')
                      ? onOpenProvince(row.entity_id)
                      : onOpenEntity(row.entity_id)
                  }
                >
                  {labelFor(row)}
                </button>
              )}
              {row.entity_id && <small>{row.relation.replaceAll('_', ' ')}</small>}
              <EvidenceBadge
                kind="curated"
                confidence={null}
                basis={row.basis}
                label="documented"
              />
              {row.note && <small className="history-note">{row.note}</small>}
            </li>
          ))}
        </ul>
      )}
      {thematic.length > 0 && (
        <>
          <p className="hint">
            Also in {thematic.length} thematic {thematic.length === 1 ? 'lens' : 'lenses'}; these
            are rule-based, not documented site history.
          </p>
          <div className="chip-row">
            {thematic.slice(0, 6).map((row) => (
              <button
                key={row.theme_id}
                className="chip"
                onClick={() => onOpenTheme(row.theme_id)}
                title={row.note ? `${row.basis} · ${row.note}` : row.basis}
              >
                {labelFor(row)} · {Math.round(row.confidence * 100)}%
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
