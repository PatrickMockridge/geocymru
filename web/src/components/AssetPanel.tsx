// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useMemo, useState } from 'react';
import { loadCitations, type Citation } from '../lib/history';
import {
  formatAsOf,
  loadTenureAsset,
  type TenureAssetDetail,
} from '../lib/tenure';
import { rightKindLabel, statusLabel, titleCase } from '../interaction/labels';
import { useDispatch } from '../interaction/runtime';
import { CitationList } from './CitationList';

interface AssetPanelProps {
  assetId: string;
  base: string;
  onClose: () => void;
  onShowAsset: (assetId: string, label: string, siteIds: string[]) => void;
}

interface StatusHistoryRow {
  id: string;
  dimension: string;
  status: string;
  status_detail: string;
  event_from_display: string;
  event_to_year: number | null;
  evidence_rank: string;
  citation_ids: string[];
}

export function AssetPanel({ assetId, base, onClose, onShowAsset }: AssetPanelProps) {
  const dispatch = useDispatch();
  const [detail, setDetail] = useState<TenureAssetDetail | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [citations, setCitations] = useState<Citation[]>([]);

  useEffect(() => {
    let cancelled = false;
    loadTenureAsset(base, assetId).then((value) => {
      if (!cancelled) {
        setDetail(value);
        setLoaded(true);
      }
    });
    loadCitations(base).then((all) => {
      if (!cancelled) setCitations(all);
    });
    return () => {
      cancelled = true;
    };
  }, [assetId, base]);

  const citationMap = useMemo(
    () => new Map(citations.map((citation) => [citation.citation_id, citation])),
    [citations],
  );
  const cited = (detail?.citation_ids ?? [])
    .map((id) => citationMap.get(id))
    .filter((citation): citation is Citation => Boolean(citation));
  const history = (detail?.status_history ?? []) as unknown as StatusHistoryRow[];

  return (
    <section className="detail asset-panel">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close asset"
        data-control="panel.close"
      >
        ×
      </button>
      {!detail && (
        <p className="hint">{loaded ? 'No asset found for this id.' : 'Loading asset…'}</p>
      )}
      {detail && (
        <>
          <p className="eyebrow">{titleCase(detail.asset.asset_type)}</p>
          <h2>{detail.asset.label}</h2>
          <dl className="facts">
            <dt>Operator</dt>
            <dd>
              {detail.asset.operator_id ? (
                <button
                  className="link-button"
                  data-control="panel.open-org"
                  onClick={() =>
                    dispatch({ type: 'openOrg', orgId: detail.asset.operator_id })
                  }
                >
                  {detail.asset.operator_label || 'Stewardship record'}
                </button>
              ) : (
                detail.asset.operator_label || 'No operator recorded'
              )}
            </dd>
            <dt>Record as of</dt>
            <dd>{formatAsOf(detail.asset.as_of)}</dd>
          </dl>
          <button
            className="link-button"
            data-control="panel.show-asset"
            disabled={detail.asset.site_ids.length === 0}
            onClick={() =>
              onShowAsset(detail.asset.id, detail.asset.label, detail.asset.site_ids)
            }
          >
            Show asset on map
          </button>

          <div className="model-section">
            <h3>Current status</h3>
            {detail.status.length === 0 && (
              <p className="hint">No current operational, regulatory or after-use status.</p>
            )}
            <ul className="status-list">
              {detail.status.map((row) => (
                <li key={`${row.dimension}:${row.status}`}>
                  <strong>{titleCase(row.dimension)}</strong> · {statusLabel(row.status)}
                  <small>
                    {' '}
                    {row.is_stale || !row.is_current
                      ? `last recorded (${row.event_display || formatAsOf(row.as_of)})`
                      : `as of ${row.event_display || formatAsOf(row.as_of)}`}
                    {row.conflict ? ' · sources conflict' : ''}
                  </small>
                  {row.status_detail && <p>{row.status_detail}</p>}
                </li>
              ))}
            </ul>
          </div>

          <div className="model-section">
            <h3>Rights recorded</h3>
            {detail.rights.length === 0 && (
              <p className="hint">No mineral right recorded for this asset.</p>
            )}
            <ul className="rights-list">
              {detail.rights.map((right) => (
                <li key={right.id}>
                  <strong>{rightKindLabel(right.right_kind)}</strong>
                  {right.holder_label ? ` · ${right.holder_label}` : ''}
                  {right.minerals.length > 0 ? ` · ${right.minerals.join(', ')}` : ''}
                  {right.instrument_reference && (
                    <small> · {right.instrument_reference}</small>
                  )}
                  {right.note && <p>{right.note}</p>}
                </li>
              ))}
            </ul>
          </div>

          {detail.permits.length > 0 && (
            <div className="model-section">
              <h3>Permits</h3>
              <ul className="rights-list">
                {detail.permits.map((permit) => (
                  <li key={permit.id}>
                    <strong>{titleCase(permit.permit_kind)}</strong> · {permit.regulator}
                    <small>
                      {' '}
                      · {permit.status}
                      {permit.permit_reference ? ` · ${permit.permit_reference}` : ''}
                    </small>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {history.length > 0 && (
            <div className="model-section">
              <h3>Status history</h3>
              <ul className="status-list">
                {history.map((row) => (
                  <li key={row.id}>
                    <strong>{titleCase(row.dimension)}</strong> · {statusLabel(row.status)}
                    <small>
                      {' '}
                      {row.event_from_display}
                      {row.event_to_year ? `–${row.event_to_year}` : ''} ·{' '}
                      {titleCase(row.evidence_rank)}
                    </small>
                    {row.status_detail && <p>{row.status_detail}</p>}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {detail.filings.length > 0 && (
            <div className="model-section">
              <h3>Filings</h3>
              <ul>
                {detail.filings.map((filing) => (
                  <li key={filing.id}>
                    {filing.url ? (
                      <a href={filing.url} target="_blank" rel="noreferrer">
                        {filing.title}
                      </a>
                    ) : (
                      <span>{filing.title}</span>
                    )}
                    <small> · {filing.filed_at}</small>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {cited.length > 0 && (
            <div className="model-section">
              <h3>Citations</h3>
              <CitationList citations={cited} base={base} />
            </div>
          )}
        </>
      )}
    </section>
  );
}
