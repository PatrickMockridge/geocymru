// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useMemo, useState } from 'react';
import { loadCitations, type Citation } from '../lib/history';
import {
  formatAsOf,
  loadTenureSites,
  parseRightSummary,
  tenureSlug,
  type TenureSiteSummary,
} from '../lib/tenure';
import { useDispatch } from '../interaction/runtime';
import { rightKindLabel, statusLabel } from '../interaction/labels';
import { CitationList } from './CitationList';

interface StewardshipSectionProps {
  siteId: string;
  base: string;
}

export function StewardshipSection({ siteId, base }: StewardshipSectionProps) {
  const dispatch = useDispatch();
  const [summary, setSummary] = useState<TenureSiteSummary | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [citations, setCitations] = useState<Citation[]>([]);

  useEffect(() => {
    let cancelled = false;
    loadTenureSites(base).then((all) => {
      if (!cancelled) {
        setSummary(all[siteId] ?? null);
        setLoaded(true);
      }
    });
    loadCitations(base).then((all) => {
      if (!cancelled) setCitations(all);
    });
    return () => {
      cancelled = true;
    };
  }, [base, siteId]);

  const citationMap = useMemo(
    () => new Map(citations.map((citation) => [citation.citation_id, citation])),
    [citations],
  );
  const cited = (summary?.citation_ids ?? [])
    .map((id) => citationMap.get(id))
    .filter((citation): citation is Citation => Boolean(citation));

  const statusText = (() => {
    if (!summary) return '';
    if (!summary.status) return 'No current operating status recorded.';
    const date = summary.status_event_display || formatAsOf(summary.status_as_of);
    const label = statusLabel(summary.status);
    if (summary.status_is_stale || !summary.status_is_current) {
      return `Last recorded: ${label}${date ? ` (${date})` : ''}.`;
    }
    return `${label}${date ? ` (as of ${date})` : ''}.`;
  })();

  return (
    <div className="model-section stewardship-section">
      <h3>Stewardship</h3>
      <p className="hint">
        Mineral rights and operating status recorded by cited sources. This is not a register
        of ownership.
      </p>
      {!loaded && <p className="hint">Loading stewardship record…</p>}
      {loaded && !summary && (
        <p className="hint">No stewardship record yet for this site.</p>
      )}
      {summary && (
        <>
          <dl className="facts">
            <dt>Operator</dt>
            <dd>
              {summary.operator_id ? (
                <button
                  className="link-button"
                  data-control="panel.open-org"
                  onClick={() => dispatch({ type: 'openOrg', orgId: summary.operator_id })}
                >
                  {summary.operator_label || 'Stewardship record'}
                </button>
              ) : (
                summary.operator_label || 'No operator recorded'
              )}
            </dd>
            <dt>Status</dt>
            <dd>{statusText}</dd>
            {summary.regulatory_status && (
              <>
                <dt>Regulatory</dt>
                <dd>{statusLabel(summary.regulatory_status)}</dd>
              </>
            )}
            {summary.use_status && (
              <>
                <dt>After-use</dt>
                <dd>{statusLabel(summary.use_status)}</dd>
              </>
            )}
          </dl>

          <h4>Rights recorded</h4>
          {summary.rights.length === 0 && (
            <p className="hint">No mineral right recorded for this asset.</p>
          )}
          {summary.rights.length > 0 && (
            <ul className="rights-list">
              {summary.rights.map((value) => {
                const right = parseRightSummary(value);
                return (
                  <li key={value}>
                    <strong>{rightKindLabel(right.kind)}</strong>
                    {right.holder ? ` · ${right.holder}` : ''}
                    {right.minerals ? ` · ${right.minerals.replaceAll(',', ', ')}` : ''}
                  </li>
                );
              })}
            </ul>
          )}

          <div className="stewardship-actions">
            <button
              className="link-button"
              data-control="panel.open-asset"
              onClick={() => dispatch({ type: 'openAsset', assetId: summary.asset_id })}
            >
              Open asset
            </button>
            {summary.operator_id && (
              <button
                className="link-button"
                data-control="panel.open-org"
                onClick={() => dispatch({ type: 'openOrg', orgId: summary.operator_id })}
              >
                Open stewardship record
              </button>
            )}
          </div>

          <p className="hint">
            Asset {tenureSlug(summary.asset_id)} · record as of {formatAsOf(summary.status_as_of)}
          </p>
          {cited.length > 0 && <CitationList citations={cited} base={base} />}
        </>
      )}
    </div>
  );
}
