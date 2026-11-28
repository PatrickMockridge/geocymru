// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useMemo, useState } from 'react';
import { loadCitations, type Citation } from '../lib/history';
import {
  formatAsOf,
  loadTenureOrg,
  type TenureOrganisationDetail,
} from '../lib/tenure';
import { statusLabel, titleCase } from '../interaction/labels';
import { useDispatch } from '../interaction/runtime';
import { CitationList } from './CitationList';

interface OrgPanelProps {
  orgId: string;
  base: string;
  onClose: () => void;
}

export function OrgPanel({ orgId, base, onClose }: OrgPanelProps) {
  const dispatch = useDispatch();
  const [detail, setDetail] = useState<TenureOrganisationDetail | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [citations, setCitations] = useState<Citation[]>([]);

  useEffect(() => {
    let cancelled = false;
    loadTenureOrg(base, orgId).then((value) => {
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
  }, [base, orgId]);

  const citationMap = useMemo(
    () => new Map(citations.map((citation) => [citation.citation_id, citation])),
    [citations],
  );
  const cited = (detail?.citation_ids ?? [])
    .map((id) => citationMap.get(id))
    .filter((citation): citation is Citation => Boolean(citation));

  return (
    <section className="detail org-panel">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close stewardship record"
        data-control="panel.close"
      >
        ×
      </button>
      {!detail && (
        <p className="hint">
          {loaded ? 'No stewardship record found for this id.' : 'Loading stewardship record…'}
        </p>
      )}
      {detail && (
        <>
          <p className="eyebrow">{titleCase(detail.organisation.kind)}</p>
          <h2>{detail.organisation.label}</h2>
          {detail.organisation.aliases.length > 0 && (
            <p className="aliases">
              Also known as {detail.organisation.aliases.join(', ')}
            </p>
          )}
          <dl className="facts">
            {detail.organisation.company_number && (
              <>
                <dt>Company number</dt>
                <dd>{detail.organisation.company_number}</dd>
              </>
            )}
            <dt>Jurisdiction</dt>
            <dd>{detail.organisation.jurisdiction || 'Not recorded'}</dd>
            {detail.organisation.company_status && (
              <>
                <dt>Company status</dt>
                <dd>{titleCase(detail.organisation.company_status)}</dd>
              </>
            )}
            <dt>Record as of</dt>
            <dd>{formatAsOf(detail.organisation.as_of)}</dd>
          </dl>

          <div className="model-section">
            <h3>Assets</h3>
            {detail.assets.length === 0 && (
              <p className="hint">No operated asset or held right recorded.</p>
            )}
            <ul className="rights-list">
              {detail.assets.map((asset) => {
                const status = asset.status?.operational;
                return (
                  <li key={asset.id}>
                    <button
                      className="link-button"
                      data-control="panel.open-asset"
                      onClick={() => dispatch({ type: 'openAsset', assetId: asset.id })}
                    >
                      {asset.label}
                    </button>
                    <small>
                      {status
                        ? ` · ${statusLabel(status.status)}${
                            status.is_stale ? ' (last recorded)' : ''
                          }`
                        : ' · no operating status recorded'}
                    </small>
                  </li>
                );
              })}
            </ul>
          </div>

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
