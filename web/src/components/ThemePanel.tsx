import { useEffect, useState } from 'react';
import {
  loadHistoryGraph,
  loadHistoryIndex,
  loadTheme,
  themeForId,
  type HistoryGraph,
  type HistoryThemeDetail,
  type HistoryThemeIndex,
} from '../lib/history';
import type { HistoryFocusPoint } from '../map/map';
import { EvidenceBadge } from './EvidenceBadge';

interface ThemePanelProps {
  themeId: string;
  base: string;
  activeStop: number;
  onClose: () => void;
  onChangeStop: (stop: number) => void;
  onOpenSite: (siteId: string) => void;
  onOpenEntity: (entityId: string) => void;
  onFocusStop: (
    points: HistoryFocusPoint[],
    siteIds: string[],
    activeIndex: number,
  ) => void;
}

export function ThemePanel({
  themeId,
  base,
  activeStop,
  onClose,
  onChangeStop,
  onOpenSite,
  onOpenEntity,
  onFocusStop,
}: ThemePanelProps) {
  const [detail, setDetail] = useState<HistoryThemeDetail | null>(null);
  const [indexTheme, setIndexTheme] = useState<HistoryThemeIndex | null>(null);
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
    loadHistoryIndex(base).then((themes) => {
      if (!cancelled) setIndexTheme(themeForId(themes, themeId));
    });
    loadHistoryGraph(base).then((value) => {
      if (!cancelled) setGraph(value);
    });
    return () => {
      cancelled = true;
    };
  }, [base, themeId]);

  useEffect(() => {
    if (!detail || detail.stops.length === 0) return;
    const safeStop = Math.min(activeStop, detail.stops.length - 1);
    const points = detail.stops
      .filter((stop) => stop.lat != null && stop.lon != null)
      .map((stop) => ({
        lon: stop.lon as number,
        lat: stop.lat as number,
        label: stop.title,
        index: stop.stop_index,
        zoom: stop.zoom ?? 12,
      }));
    const siteIds = detail.documented_sites.map((site) => site.site_id);
    onFocusStop(points, siteIds, safeStop);
  }, [detail, activeStop, onFocusStop]);

  if (error) {
    return (
      <section className="detail theme-panel">
        <button className="icon-button detail-close" onClick={onClose} aria-label="Close theme">
          ×
        </button>
        <p className="hint">This theme could not be loaded.</p>
      </section>
    );
  }

  if (!detail) {
    return (
      <section className="detail theme-panel">
        <button className="icon-button detail-close" onClick={onClose} aria-label="Close theme">
          ×
        </button>
        <p className="hint">Loading theme…</p>
      </section>
    );
  }

  const stops = detail.stops;
  const safeStop = Math.min(activeStop, Math.max(0, stops.length - 1));
  const stop = stops[safeStop];
  const entityLabels = new Map(
    (graph?.nodes ?? [])
      .filter((node) => node.kind !== 'site')
      .map((node) => [node.id, node.label]),
  );
  const siteLabels = new Map(
    (graph?.nodes ?? [])
      .filter((node) => node.kind === 'site')
      .map((node) => [node.id, node.label]),
  );
  const siteTypes = new Map(
    (graph?.nodes ?? [])
      .filter((node) => node.kind === 'site')
      .map((node) => [node.id, node.site_type ?? 'site']),
  );
  const entityKinds = new Map(
    (graph?.nodes ?? [])
      .filter((node) => node.kind !== 'site')
      .map((node) => [node.id, node.kind]),
  );

  return (
    <section className="detail theme-panel">
      <button className="icon-button detail-close" onClick={onClose} aria-label="Close theme">
        ×
      </button>
      <p className="eyebrow">
        {detail.theme.theme_kind} · {detail.theme.theme_group}
        {detail.theme.region ? ` · ${detail.theme.region}` : ''}
      </p>
      <h2>{detail.theme.label}</h2>
      {(detail.theme.subtitle || indexTheme?.subtitle) && (
        <p className="aliases">{detail.theme.subtitle || indexTheme?.subtitle}</p>
      )}
      <p className="narrative">{detail.theme.description}</p>

      {detail.theme.date_display && (
        <p className="hint">
          {detail.theme.date_display}
          {indexTheme ? ` · ${indexTheme.documented_sites} documented sites` : ''}
        </p>
      )}

      {detail.theme.image_url && (
        <figure className="history-image">
          <img src={detail.theme.image_url} alt={detail.theme.image_title || detail.theme.label} loading="lazy" />
          <figcaption>
            {detail.theme.image_title || detail.theme.label}
            {detail.theme.image_licence ? ` · ${detail.theme.image_licence}` : ''}
            {detail.theme.image_attribution ? ` · ${detail.theme.image_attribution}` : ''}
            {detail.theme.image_page_url && (
              <>
                {' · '}
                <a href={detail.theme.image_page_url} target="_blank" rel="noreferrer">
                  source
                </a>
              </>
            )}
          </figcaption>
        </figure>
      )}

      {stop && (
        <div className="theme-stop">
          <div className="stop-nav">
            <button
              className="link-button"
              onClick={() => onChangeStop(Math.max(0, safeStop - 1))}
              disabled={safeStop <= 0}
            >
              ← Previous
            </button>
            <span>
              {safeStop + 1} / {stops.length}
            </span>
            <button
              className="link-button"
              onClick={() => onChangeStop(Math.min(stops.length - 1, safeStop + 1))}
              disabled={safeStop >= stops.length - 1}
            >
              Next →
            </button>
          </div>
          <h3>{stop.title}</h3>
          {stop.text.split(/\n\n+/).map((paragraph, index) => (
            <p key={index}>{paragraph}</p>
          ))}
          {(stop.site_ids.length > 0 || stop.entity_ids.length > 0) && (
            <div className="chip-row">
              {stop.site_ids.map((siteId) => (
                <button
                  key={siteId}
                  className="chip"
                  onClick={() => onOpenSite(siteId)}
                  title="Mine site"
                >
                  {(siteTypes.get(siteId) ?? 'site').replaceAll('_', ' ')} ·{' '}
                  {siteLabels.get(siteId) ?? siteId}
                </button>
              ))}
              {stop.entity_ids.map((entityId) => (
                <button
                  key={entityId}
                  className="chip"
                  onClick={() => onOpenEntity(entityId)}
                  title={entityKinds.get(entityId)}
                >
                  {entityLabels.get(entityId) ?? entityId}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="model-section">
        <h3>
          Documented sites <EvidenceBadge kind="curated" />
        </h3>
        {detail.documented_sites.length === 0 && (
          <p className="hint">No site is named in this theme's curated stops.</p>
        )}
        <ul className="history-links">
          {detail.documented_sites.slice(0, 12).map((site) => (
            <li key={site.site_id}>
              <button className="link-button" onClick={() => onOpenSite(site.site_id)}>
                {site.name}
              </button>
              <small>{site.site_type?.replaceAll('_', ' ')}</small>
            </li>
          ))}
        </ul>
        {detail.documented_sites.length > 12 && (
          <p className="hint">+{detail.documented_sites.length - 12} more in the dataset.</p>
        )}
      </div>

      <div className="model-section">
        <h3>Context</h3>
        <p className="hint">
          {indexTheme?.thematic_sites ?? detail.thematic_sites.length} rule-based thematic links and{' '}
          {indexTheme?.context_sites ?? 0} sites in the theme's focus districts. These are
          interpretive context, not documented site history.
        </p>
      </div>

      <div className="model-section">
        <h3>Citations</h3>
        <ul className="citation-list">
          {detail.citations.map((citation) => (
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
              </small>
            </li>
          ))}
        </ul>
      </div>
      <p className="hint">
        Curated prose is GeoCymru synthesis with citations. Documented links are cited; thematic
        links are inferred and capped at 85%.
      </p>
    </section>
  );
}
