// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import { classLabel, findReach, loadAlluvial, type AlluvialReach } from '../lib/alluvial';
import { loadPreciousCitations, type PreciousCitation } from '../lib/precious';

interface ReachPanelProps {
  wbid: string;
  base: string;
  onClose: () => void;
  onShow: (reach: AlluvialReach) => void;
}

function pct(value: number | null | undefined): number {
  if (value == null || !Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(1, value)) * 100;
}

function ScoreRow({
  label,
  value,
  note,
}: {
  label: string;
  value: number | null;
  note?: string;
}) {
  return (
    <div className="score-row">
      <div className="score-head">
        <span>{label}</span>
        <span>{value == null ? '—' : `${Math.round(pct(value))}%`}</span>
      </div>
      <div className="score-bar">
        <span style={{ width: `${pct(value)}%` }} />
      </div>
      {note && <small>{note}</small>}
    </div>
  );
}

export function ReachPanel({ wbid, base, onClose, onShow }: ReachPanelProps) {
  const [reach, setReach] = useState<AlluvialReach | null | undefined>(undefined);
  const [citations, setCitations] = useState<PreciousCitation[]>([]);

  useEffect(() => {
    let active = true;
    loadAlluvial(base).then((index) => {
      if (active) setReach(findReach(index, wbid));
    });
    loadPreciousCitations(base).then((rows) => {
      if (active) setCitations(rows);
    });
    return () => {
      active = false;
    };
  }, [base, wbid]);

  const citationById = new Map(citations.map((citation) => [citation.id, citation]));
  const cited = [...new Set(String(reach?.citation_ids ?? '').split(';').filter(Boolean))];

  return (
    <aside className="detail reach-panel">
      <button className="icon-button detail-close" onClick={onClose} aria-label="Close">
        ×
      </button>
      <p className="eyebrow">Alluvial gold estimate · uncalibrated</p>
      <h2>{reach ? reach.wb_name : 'Alluvial reach'}</h2>
      {reach === undefined && <p className="hint">Loading estimate…</p>}
      {reach === null && <p className="hint">This reach is not in the current estimate.</p>}
      {reach && (
        <>
          <button
            className="link-button locate-button"
            data-control="panel.show-reach"
            onClick={() => onShow(reach)}
          >
            Show this reach on map
          </button>
          <p className="hint">
            WFD waterbody {reach.wbid}
            {reach.op_catch ? ` · ${reach.op_catch}` : ''}
          </p>
          <div className="chip-row">
            <span className={`class-badge ${reach.class}`}>{classLabel(reach.class)}</span>
            <span className="chip">{reach.length_km.toFixed(1)} km</span>
            <span className="chip">rank {reach.rank_geology + 1} geology</span>
            <span className="chip">rank {reach.rank_evidence + 1} evidence</span>
          </div>

          <div className="precious-caveat alluvial-caveat">
            <strong>A screening estimate, not a resource.</strong> Direct deposit information is
            not public; this score is inferred from open data and is uncalibrated (one documented
            alluvial locality). Class thresholds are high ≥0.62, moderate 0.48–0.62 and low
            0.35–0.48; the class is set by the geology/terrain score and recorded evidence never
            changes it. Absence of a high class is not evidence of absence. Access needs the
            landowner&apos;s permission and protected sites and river rules apply.
          </div>

          <div className="model-section">
            <h3>Scores</h3>
            <ScoreRow label="Geology and terrain" value={reach.geology_score} />
            <ScoreRow label="Recorded evidence" value={reach.evidence_score} />
            <ScoreRow
              label="Data completeness"
              value={reach.confidence}
              note="Data completeness score, not a probability."
            />
          </div>

          <div className="model-section">
            <h3>Why this estimate</h3>
            <ScoreRow label="Host rock in catchment" value={reach.host_fraction} />
            <ScoreRow label="Alluvium within 250 m" value={reach.alluvium_fraction} />
            <ScoreRow label="Fault density" value={reach.fault_density} />
            <ScoreRow label="Concavity" value={reach.concavity} />
            <ScoreRow label="Confluence" value={reach.confluence} />
            <ScoreRow label="Au in catchment" value={reach.au_catchment_density} />
            <ScoreRow
              label="Workings within 1 km"
              value={1 - Math.exp(-Number(reach.workings_within_1km))}
              note={`${reach.workings_within_1km} recorded workings`}
            />
            <dl className="reach-facts">
              <div>
                <dt>Gradient</dt>
                <dd>{reach.gradient_m_per_km.toFixed(1)} m/km</dd>
              </div>
              <div>
                <dt>Nearest Au occurrence</dt>
                <dd>
                  {reach.au_source_distance_m == null
                    ? '—'
                    : `${(reach.au_source_distance_m / 1000).toFixed(1)} km`}
                </dd>
              </div>
              <div>
                <dt>Upstream area</dt>
                <dd>
                  {reach.upstream_area_km2 == null
                    ? '—'
                    : `${reach.upstream_area_km2.toFixed(0)} km²`}
                </dd>
              </div>
              <div>
                <dt>Calibration</dt>
                <dd>{reach.calibration_status.replaceAll('_', ' ')}</dd>
              </div>
            </dl>
            <details className="basis">
              <summary>Model weights</summary>
              <p className="hint">
                Geology/terrain: host 0.24, alluvium 0.22, gradient 0.18, concavity 0.10,
                faults 0.10, catchment 0.10, confluence 0.06. Evidence: Au catchment density
                0.40, source proximity 0.35, workings 0.25. Basis: {reach.basis}.
              </p>
            </details>
          </div>

          {cited.length > 0 && (
            <div className="model-section">
              <h3>Citations</h3>
              <ul className="citation-list">
                {cited.map((citationId) => {
                  const citation = citationById.get(citationId);
                  if (!citation) return null;
                  return (
                    <li key={citationId}>
                      <a href={citation.url} target="_blank" rel="noreferrer">
                        {citation.title}
                      </a>
                      <small>
                        {citation.publisher}
                        {citation.year ? `, ${citation.year}` : ''} · {citation.licence}
                      </small>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </>
      )}
    </aside>
  );
}
