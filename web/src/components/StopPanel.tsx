// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  loadHistoryGraph,
  loadTheme,
  type HistoryGraph,
  type HistoryThemeDetail,
} from '../lib/history';
import { siteTypeLabel } from '../interaction/labels';
import { useDispatch } from '../interaction/runtime';
import { stopsFromTheme } from '../interaction/selectors';
import { CitationList } from './CitationList';

interface StopPanelProps {
  themeId: string;
  stopIndex: number;
  base: string;
  onClose: () => void;
  onOpenTheme: (themeId: string, stopIndex: number) => void;
  onOpenSite: (siteId: string) => void;
  onOpenEntity: (entityId: string) => void;
}

export function StopPanel({
  themeId,
  stopIndex,
  base,
  onClose,
  onOpenTheme,
  onOpenSite,
  onOpenEntity,
}: StopPanelProps) {
  const dispatch = useDispatch();
  const [detail, setDetail] = useState<HistoryThemeDetail | null>(null);
  const [graph, setGraph] = useState<HistoryGraph | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setError(false);
    loadTheme(base, themeId)
      .then((value) => {
        if (!cancelled) setDetail(value);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    loadHistoryGraph(base).then((value) => {
      if (!cancelled) setGraph(value);
    });
    return () => {
      cancelled = true;
    };
  }, [base, themeId]);

  if (error) {
    return (
      <section className="detail stop-panel">
        <button
          className="icon-button detail-close"
          onClick={onClose}
          aria-label="Close history stop"
          data-control="panel.close"
        >
          ×
        </button>
        <p className="hint">This history stop could not be loaded.</p>
      </section>
    );
  }

  if (!detail) {
    return (
      <section className="detail stop-panel">
        <button
          className="icon-button detail-close"
          onClick={onClose}
          aria-label="Close history stop"
          data-control="panel.close"
        >
          ×
        </button>
        <p className="hint">Loading history stop…</p>
      </section>
    );
  }

  const stops = detail.stops;
  const stop =
    stops.find((item) => item.stop_index === stopIndex) ??
    stops[0] ??
    null;

  if (!stop) {
    return (
      <section className="detail stop-panel">
        <button
          className="icon-button detail-close"
          onClick={onClose}
          aria-label="Close history stop"
          data-control="panel.close"
        >
          ×
        </button>
        <p className="hint">No stop is recorded for this theme.</p>
        <button
          className="link-button"
          data-control="panel.open-theme"
          onClick={() => onOpenTheme(detail.theme.id, 0)}
        >
          Open theme
        </button>
      </section>
    );
  }

  const siteTypes = new Map(
    [...detail.documented_sites, ...detail.thematic_sites].map((site) => [
      site.site_id,
      site.site_type ?? 'site',
    ]),
  );
  const siteLabels = new Map(
    [...detail.documented_sites, ...detail.thematic_sites].map((site) => [
      site.site_id,
      site.name,
    ]),
  );
  for (const node of graph?.nodes ?? []) {
    if (node.kind === 'site' && !siteLabels.has(node.id)) {
      siteLabels.set(node.id, node.label);
      siteTypes.set(node.id, node.site_type ?? 'site');
    }
  }
  const entityLabels = new Map(
    (graph?.nodes ?? [])
      .filter((node) => node.kind !== 'site')
      .map((node) => [node.id, node.label]),
  );
  const stopViews = stopsFromTheme(detail);
  const stopCitationIds = new Set(stop.citation_ids);
  const citations = detail.citations.filter((citation) =>
    stopCitationIds.has(citation.citation_id),
  );

  return (
    <section className="detail stop-panel">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close history stop"
        data-control="panel.close"
      >
        ×
      </button>
      <p className="eyebrow">
        History stop {stop.stop_index + 1} of {stops.length} · {detail.theme.label}
      </p>
      <h2>{stop.title}</h2>
      {detail.theme.date_display && <p className="aliases">{detail.theme.date_display}</p>}

      <div className="theme-stop">
        <div className="stop-nav">
          <button
            className="link-button"
            onClick={() => dispatch({ type: 'selectThemeStop', stopIndex: stop.stop_index - 1 })}
            disabled={stop.stop_index <= 0}
            data-control="panel.stop-prev"
          >
            ← Previous stop
          </button>
          <span>
            {stop.stop_index + 1} / {stops.length}
          </span>
          <button
            className="link-button"
            onClick={() => dispatch({ type: 'selectThemeStop', stopIndex: stop.stop_index + 1 })}
            disabled={stop.stop_index >= stops.length - 1}
            data-control="panel.stop-next"
          >
            Next stop →
          </button>
        </div>
        {stop.text.split(/\n\n+/).map((paragraph, index) => (
          <p key={index}>{paragraph}</p>
        ))}
        <div className="chip-row">
          <button
            className="link-button"
            data-control="panel.show-stop"
            disabled={!stopViews.some((item) => item.index === stop.stop_index)}
            onClick={() =>
              dispatch({
                type: 'showStopOnMap',
                themeId: detail.theme.id,
                stops: stopViews,
                stopIndex: stop.stop_index,
              })
            }
          >
            Show stop on map
          </button>
          <button
            className="link-button"
            data-control="panel.open-theme"
            onClick={() => onOpenTheme(detail.theme.id, stop.stop_index)}
          >
            Open theme
          </button>
        </div>
      </div>

      {(stop.site_ids.length > 0 || stop.entity_ids.length > 0) && (
        <div className="chip-row">
          {stop.site_ids.map((siteId) => (
            <button
              key={siteId}
              className="chip"
              onClick={() => onOpenSite(siteId)}
              title="Mine site"
            >
              {siteTypeLabel(siteTypes.get(siteId) ?? 'site')} ·{' '}
              {siteLabels.get(siteId) ?? 'Site record'}
            </button>
          ))}
          {stop.entity_ids.map((entityId) => (
            <button
              key={entityId}
              className="chip"
              onClick={() => onOpenEntity(entityId)}
              title="History record"
            >
              {entityLabels.get(entityId) ?? 'History record'}
            </button>
          ))}
        </div>
      )}

      <div className="model-section">
        <h3>Citations</h3>
        {citations.length > 0 ? (
          <CitationList citations={citations} base={base} />
        ) : (
          <p className="hint">This stop is cited through its theme and linked records.</p>
        )}
      </div>
      <p className="hint">
        This is the stop record. The theme panel holds the full narrative and its wider context.
      </p>
    </section>
  );
}
