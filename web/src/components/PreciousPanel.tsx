// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  formatInterval,
  formatOz,
  loadPreciousCitations,
  loadPreciousUnit,
  type PreciousCitation,
  type PreciousUnitDetail,
} from '../lib/precious';
import { themeSlug } from '../lib/history';
import { commodityLabel, humanise, recordLabel } from '../interaction/labels';
import { PreciousEstimateBar } from './PreciousEstimateBar';

const MODEL_THEMES: Record<string, string[]> = {
  orogenic_gold: ['hist:theme:welsh-gold'],
  stratabound_au_as: ['hist:theme:welsh-gold', 'hist:theme:roman-mining'],
  vms_cu_pb_zn_ag: ['hist:theme:conder-tokens'],
  mvt_pb_zn_ag: ['hist:theme:halkyn-minera'],
  polymetallic_vein_ag_au: ['hist:theme:rheidol-silver'],
  porphyry_cu_au_mo: ['hist:theme:welsh-gold'],
  epithermal_au_ag: ['hist:theme:welsh-gold'],
  carbonate_hosted_cu_ag: ['hist:theme:great-orme'],
};

interface PreciousPanelProps {
  provinceId: string;
  base: string;
  onClose: () => void;
  onOpenSite: (siteId: string) => void;
  onOpenTheme: (themeId: string) => void;
  onLocateProvince: (provinceId: string) => void;
}

export function PreciousPanel({
  provinceId,
  base,
  onClose,
  onOpenSite,
  onOpenTheme,
  onLocateProvince,
}: PreciousPanelProps) {
  const [detail, setDetail] = useState<PreciousUnitDetail | null>(null);
  const [citations, setCitations] = useState<PreciousCitation[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setError('');
    loadPreciousUnit(base, provinceId)
      .then((value) => {
        if (!cancelled) setDetail(value);
      })
      .catch(() => {
        if (!cancelled) setError('No record for this unit.');
      });
    loadPreciousCitations(base).then((value) => {
      if (!cancelled) setCitations(value);
    });
    return () => {
      cancelled = true;
    };
  }, [base, provinceId]);

  if (error) {
    return (
      <aside className="detail precious-panel">
        <button
          className="icon-button detail-close"
          onClick={onClose}
          aria-label="Close precious unit"
          data-control="panel.close"
        >
          ×
        </button>
        <p>{error}</p>
      </aside>
    );
  }
  if (!detail) {
    return (
      <aside className="detail precious-panel">
        <p className="hint">Loading unit…</p>
      </aside>
    );
  }

  const unit = detail.unit;
  const unitEstimates = detail.estimates.filter((row) => row.scope !== 'parent_record');
  const parent = detail.estimates.find((row) => row.scope === 'parent_record');
  const themes = [
    'hist:theme:precious-metals-and-the-crown',
    ...(MODEL_THEMES[unit.deposit_model] ?? []),
  ];
  const citationById = new Map(citations.map((citation) => [citation.id, citation]));
  const cited = [
    ...new Set(
      [detail.unit.citation_ids, detail.region?.citation_ids, ...detail.estimates.map((row) => row.citation_ids)]
        .flatMap((value) => String(value ?? '').split(';'))
        .filter(Boolean),
    ),
  ];

  return (
    <aside className="detail precious-panel">
      <button className="icon-button detail-close" onClick={onClose} aria-label="Close">
        ×
      </button>
      <p className="eyebrow">Gold &amp; silver · {detail.region?.name ?? unit.parent_region}</p>
      <h2>{unit.name}</h2>
      <button
        className="link-button locate-button"
        data-control="panel.show-unit"
        onClick={() => onLocateProvince(provinceId)}
      >
        Show precious unit on map
      </button>
      <p className="hint">
        {humanise(unit.deposit_model)} · {commodityLabel(unit.commodity)} ·{' '}
        {humanise(unit.boundary_source)}
      </p>
      <div className="chip-row">
        <span className="chip">{unit.area_km2.toLocaleString()} km²</span>
        <span className="chip">{humanise(unit.boundary_basis)}</span>
      </div>

      <div className="precious-caveat">
        <strong>Production is historical and modelled.</strong> Intervals are 80% P10–P90 for
        modelled historical output, not reserves or resources. The unit is a reporting boundary,
        not a geological claim. Parent records are not summed with child units; an explicit
        unallocated residual is kept where the record cannot be split.
      </div>

      <div className="model-section">
        <h3>Production</h3>
        {parent && parent.scope === 'parent_record' && (
          <div className="estimate-row">
            <div className="estimate-head">
              <strong>Parent record</strong>
              <span className={`badge ${parent.tier}`}>{humanise(parent.tier)}</span>
            </div>
            <PreciousEstimateBar
              p10={parent.p10_oz}
              p50={parent.p50_oz}
              p90={parent.p90_oz}
              recorded={parent.recorded_oz}
            />
            <p className="hint">{formatInterval(parent)} · {parent.n_draws.toLocaleString()} draws</p>
          </div>
        )}
        {unitEstimates.length === 0 && <p className="hint">No unit estimate.</p>}
        {unitEstimates.map((row) => (
          <div key={row.estimate_id} className="estimate-row">
            <div className="estimate-head">
              <strong>
                {row.scope === 'unallocated' ? 'Unallocated residual' : commodityLabel(row.commodity)}
              </strong>
              <span className={`badge ${row.tier}`}>{humanise(row.tier)}</span>
              {row.prior_only && <span className="badge prior-only">prior only</span>}
              {row.anchors === 0 && <span className="badge prior-only">no anchor</span>}
              {row.anchors > 0 && (
                <span className="chip">
                  {row.anchors} anchor{row.anchors === 1 ? '' : 's'}
                </span>
              )}
            </div>
            {row.scope === 'scenario' ? (
              <p className="hint">Scenario: {formatOz(row.p50_oz)} {row.source_variants}</p>
            ) : (
              <>
                <PreciousEstimateBar
                  p10={row.p10_oz}
                  p50={row.p50_oz}
                  p90={row.p90_oz}
                  recorded={row.recorded_oz}
                />
                <p className="hint">
                  {formatInterval(row)} · share {Math.round(row.allocation_share * 100)}% ·{' '}
                  {row.n_draws.toLocaleString()} draws
                </p>
              </>
            )}
          </div>
        ))}
      </div>

      {detail.model_evidence && detail.model_evidence.length > 0 && (
        <div className="model-section">
          <h3>Model evidence</h3>
          <details>
            <summary>
              Mean screening-grid scores for {detail.model_evidence.length} deposit models in
              this unit
            </summary>
            <table className="model-evidence">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Geology</th>
                  <th>Brownfield</th>
                  <th>Support</th>
                  <th>Confidence</th>
                </tr>
              </thead>
              <tbody>
                {detail.model_evidence.map((row) => (
                  <tr key={row.model}>
                    <td>{humanise(row.model)}</td>
                    <td>{row.mean_geology.toFixed(2)}</td>
                    <td>{row.mean_brownfield.toFixed(2)}</td>
                    <td>{row.mean_support.toFixed(2)}</td>
                    <td>{row.mean_confidence.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="hint">
              Screening scores, not probabilities or resources. The geology column is the
              geology-only screen; brownfield adds recorded-site evidence; support adds quarry
              and structural evidence.
            </p>
          </details>
        </div>
      )}

      <div className="model-section">
        <h3>Recorded anchors</h3>
        {detail.anchors.length === 0 && <p className="hint">No cited per-mine anchor.</p>}
        <ul className="history-links">
          {detail.anchors.slice(0, 12).map((anchor) => (
            <li key={anchor.site_id}>
              <button className="link-button" onClick={() => onOpenSite(anchor.site_id)}>
                {recordLabel(anchor.site_id, 'Site record')}
              </button>
              <small>{formatOz(anchor.recorded_oz)} recorded · {anchor.quality}</small>
            </li>
          ))}
        </ul>
      </div>

      <div className="model-section">
        <h3>Screening tracts</h3>
        {detail.tracts.length === 0 && <p className="hint">No named tract overlaps this unit.</p>}
        <ul className="cluster-list">
          {detail.tracts.slice(0, 10).map((tract) => (
            <li key={tract.tract_id}>
              <span>{humanise(tract.layer)} · {humanise(tract.model_id)}</span>
              <small>
                {tract.area_km2.toLocaleString()} km² · capture {Math.round(tract.capture * 100)}% ·
                lift {tract.lift} · {humanise(tract.calibration_status)}
              </small>
            </li>
          ))}
        </ul>
        <p className="hint">
          {unit.commodity === 'AU'
            ? 'Geology-only gold tract; known-site density is a separate brownfield layer.'
            : 'Geology-only silver tract; known-site density is a separate brownfield layer.'}
        </p>
      </div>

      <div className="model-section">
        <h3>History</h3>
        <div className="chip-row">
          {[...new Set(themes)].map((theme) => (
            <button key={theme} className="chip" onClick={() => onOpenTheme(theme)}>
              {humanise(themeSlug(theme))}
            </button>
          ))}
        </div>
      </div>

      <div className="model-section">
        <h3>Citations</h3>
        <ul className="citation-list">
          {cited.map((citationId) => {
            const citation = citationById.get(citationId);
            if (!citation) return null;
            return (
              <li key={citationId}>
                <a href={citation.url} target="_blank" rel="noreferrer">{citation.title}</a>
                <small>{citation.publisher}{citation.year ? `, ${citation.year}` : ''} · {citation.licence}</small>
              </li>
            );
          })}
        </ul>
      </div>
    </aside>
  );
}
