// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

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
import { historyNodeTarget } from '../interaction/labels';
import { useDispatch } from '../interaction/runtime';
import { EvidenceBadge } from './EvidenceBadge';

interface SiteHistorySectionProps {
  siteId: string;
  base: string;
}

export function SiteHistorySection({ siteId, base }: SiteHistorySectionProps) {
  const dispatch = useDispatch();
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
    if (row.theme_id) return themeForId(themes, row.theme_id)?.title ?? 'History theme';
    if (row.entity_id) {
      return graph ? historyNode(graph, row.entity_id)?.label ?? 'History record' : 'History record';
    }
    return row.relation.replaceAll('_', ' ');
  };

  const openRow = (row: SiteHistoryRow) => {
    if (row.theme_id) {
      dispatch({ type: 'openTheme', themeId: row.theme_id });
      return;
    }
    const node = graph ? historyNode(graph, row.entity_id) : null;
    dispatch(
      node
        ? historyNodeTarget(node)
        : { type: 'openEntity', entityId: row.entity_id },
    );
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
              <button className="link-button" onClick={() => openRow(row)}>
                {labelFor(row)}
              </button>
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
            {thematic.slice(0, 6).map((row, index) => (
              <button
                key={`${row.theme_id}:${row.entity_id}:${index}`}
                className="chip"
                onClick={() => openRow(row)}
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
