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
import type { HistoryFocusPoint } from '../map/map';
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
  onLocateStop: (
    points: HistoryFocusPoint[],
    siteIds: string[],
    activeIndex: number,
  ) => void;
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
  onLocateStop,
  onLocateSite,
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
  const focusPoints = stops
    .filter((item) => item.lat != null && item.lon != null)
    .map((item) => ({
      lon: item.lon as number,
      lat: item.lat as number,
      label: item.title,
      index: item.stop_index,
      zoom: item.zoom ?? 12,
    }));
  const documentedSiteIds = detail.documented_sites.map((site) => site.site_id);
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
          <button
            className="link-button locate-button"
            onClick={() => onLocateStop(focusPoints, documentedSiteIds, safeStop)}
          >
            Show on map
          </button>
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
              <button
                className="link-button locate-button"
                onClick={() => onLocateSite(site.site_id)}
              >
                Locate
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
        <CitationList citations={detail.citations} />
      </div>
      <p className="hint">
        Curated prose is GeoCymru synthesis with citations. Documented links are cited; thematic
        links are inferred and capped at 85%.
      </p>
    </section>
  );
}
