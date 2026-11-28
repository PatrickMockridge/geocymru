// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  lensLabel,
  loadHistoryGraph,
  loadHistoryIndex,
  loadTheme,
  themeForId,
  type HistoryGraph,
  type HistoryThemeDetail,
  type HistoryThemeIndex,
} from '../lib/history';
import { siteTypeLabel } from '../interaction/labels';
import { useDispatch } from '../interaction/runtime';
import { stopsFromTheme, themeExtent } from '../interaction/selectors';
import { CitationList } from './CitationList';
import { EvidenceBadge } from './EvidenceBadge';

interface ThemePanelProps {
  themeId: string;
  base: string;
  activeStop: number;
  onClose: () => void;
  onChangeStop: (stop: number) => void;
  onOpenSite: (siteId: string) => void;
  onOpenEntity: (entityId: string) => void;
  onLocateSite: (siteId: string) => void;
}

export function ThemePanel({
  themeId,
  base,
  activeStop,
  onClose,
  onChangeStop,
  onOpenSite,
  onOpenEntity,
  onLocateSite,
}: ThemePanelProps) {
  const dispatch = useDispatch();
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
  const extent = themeExtent(detail);
  const stopViews = stopsFromTheme(detail);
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
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close theme"
        data-control="panel.close"
      >
        ×
      </button>
      <p className="eyebrow">
        {detail.theme.subject}
        {(detail.theme.lenses ?? []).map((lens) => ` · ${lensLabel(lens)}`).join('')}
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
              data-control="panel.stop-prev"
            >
              ← Previous stop
            </button>
            <span>
              {safeStop + 1} / {stops.length}
            </span>
            <button
              className="link-button"
              onClick={() => onChangeStop(Math.min(stops.length - 1, safeStop + 1))}
              disabled={safeStop >= stops.length - 1}
              data-control="panel.stop-next"
            >
              Next stop →
            </button>
          </div>
          <h3>{stop.title}</h3>
          {stop.text.split(/\n\n+/).map((paragraph, index) => (
            <p key={index}>{paragraph}</p>
          ))}
          <div className="chip-row">
            <button
              className="link-button"
              data-control="panel.show-theme-extent"
              disabled={!extent}
              onClick={() => {
                if (extent) dispatch({ type: 'showThemeExtent', extent });
              }}
            >
              Show theme extent
            </button>
            <button
              className="link-button"
              data-control="panel.show-stop"
              disabled={!stopViews.some((item) => item.index === safeStop)}
              onClick={() =>
                dispatch({
                  type: 'showStopOnMap',
                  themeId: detail.theme.id,
                  stops: stopViews,
                  stopIndex: safeStop,
                })
              }
            >
              Show stop on map
            </button>
          </div>
          <p className="hint">
            Theme extent highlights every documented and thematic site in this theme and fits their
            combined extent. A stop shows one point of the narrative.
          </p>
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
                  title={entityKinds.get(entityId)}
                >
                  {entityLabels.get(entityId) ?? 'History record'}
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
              <small>{siteTypeLabel(site.site_type ?? 'site')}</small>
              <button
                className="link-button locate-button"
                data-control="panel.show-site"
                onClick={() => onLocateSite(site.site_id)}
              >
                Show site on map
              </button>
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
        <CitationList citations={detail.citations} base={base} />
      </div>
      <p className="hint">
        Curated prose is GeoCymru synthesis with citations. Documented links are cited; thematic
        links are inferred and capped at 85%.
      </p>
    </section>
  );
}
