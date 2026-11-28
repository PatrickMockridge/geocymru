import { useEffect, useState } from 'react';
import {
  formatInterval,
  formatOz,
  loadPreciousCitations,
  loadPreciousDetail,
  type PreciousCitation,
  type PreciousDetail,
} from '../lib/precious';
import { PreciousEstimateBar } from './PreciousEstimateBar';

const CRITERION_LABELS: Record<string, string> = {
  host_match: 'Host rock',
  fault_proximity: 'Fault proximity',
  fault_density: 'Fault density',
  igneous: 'Igneous association',
  known_occurrence: 'Known occurrences',
  pathfinder: 'Pathfinder metals',
  workings: 'Recorded workings',
  surface_indicator: 'Surface indicators',
  terrain: 'Terrain setting',
};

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
}

export function PreciousPanel({
  provinceId,
  base,
  onClose,
  onOpenSite,
  onOpenTheme,
}: PreciousPanelProps) {
  const [detail, setDetail] = useState<PreciousDetail | null>(null);
  const [citations, setCitations] = useState<PreciousCitation[]>([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setError('');
    loadPreciousDetail(base, provinceId)
      .then((value) => {
        if (!cancelled) setDetail(value);
      })
      .catch(() => {
        if (!cancelled) setError('No prospectivity record for this province.');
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
        <button className="icon-button detail-close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <p>{error}</p>
      </aside>
    );
  }
  if (!detail) {
    return (
      <aside className="detail precious-panel">
        <p className="hint">Loading prospectivity…</p>
      </aside>
    );
  }

  const province = detail.province;
  const unit = detail.estimates.filter((row) => row.scope === 'accounting_unit');
  const provinceRows = detail.estimates.filter((row) => row.scope === 'province');
  const themes = [
    'hist:theme:precious-metals-and-the-crown',
    ...(MODEL_THEMES[province.deposit_model] ?? []),
  ];
  const citationById = new Map(citations.map((citation) => [citation.id, citation]));
  const cited = [
    ...new Set(
      [province.citation_ids, ...detail.estimates.map((row) => row.citation_ids)]
        .flatMap((value) => String(value ?? '').split(';'))
        .filter(Boolean),
    ),
  ];

  return (
    <aside className="detail precious-panel">
      <button className="icon-button detail-close" onClick={onClose} aria-label="Close">
        ×
      </button>
      <p className="eyebrow">Gold &amp; silver prospectivity</p>
      <h2>{province.name}</h2>
      <p className="hint">
        {province.deposit_model.replaceAll('_', ' ')} · targets {province.targets.replaceAll(';', ', ')}
      </p>
      <div className="chip-row">
        <span className="chip">confidence {Math.round(province.confidence * 100)}%</span>
        <span className="chip">{province.confidence_band.replace('_', ' ')}</span>
        <span className="chip">{province.n_candidate_sites} candidate sites</span>
        <span className="chip">{province.n_known_au} Au / {province.n_known_ag} Ag known</span>
      </div>

      <div className="precious-caveat">
        <strong>Not a resource estimate.</strong> Prospectivity is a screening judgement. The
        production bars are modelled historical output with 80% intervals, not remaining reserves.
      </div>

      <div className="model-section">
        <h3>Modelled production</h3>
        {unit.length === 0 && <p className="hint">No estimate for this province.</p>}
        {unit.map((row) => (
          <div key={row.estimate_id} className="estimate-row">
            <div className="estimate-head">
              <strong>{row.commodity}</strong>
              <span className={`badge ${row.total_tier}`}>{row.total_tier.replace('_', ' ')}</span>
              {row.prior_only && <span className="badge prior-only">prior only</span>}
            </div>
            {row.estimate_kind === 'scenario' ? (
              <p className="hint">
                Scenario: {formatOz(row.p50_oz)} {row.source_variants}
              </p>
            ) : (
              <>
                <PreciousEstimateBar
                  p10={row.p10_oz}
                  p50={row.p50_oz}
                  p90={row.p90_oz}
                  recorded={row.recorded_oz}
                />
                <p className="hint">
                  {formatInterval(row)} · {row.estimate_kind.replaceAll('_', ' ')} ·{' '}
                  {row.n_draws.toLocaleString()} draws
                </p>
              </>
            )}
          </div>
        ))}
        {provinceRows.length > 0 && (
          <details className="precious-details">
            <summary>Province allocation</summary>
            {provinceRows.map((row) => (
              <div key={row.estimate_id} className="estimate-row compact">
                <span>{formatOz(row.p50_oz)}</span>
                <small>{row.estimate_kind.replaceAll('_', ' ')}</small>
              </div>
            ))}
          </details>
        )}
      </div>

      <div className="model-section">
        <h3>Evidence</h3>
        <table className="precious-evidence">
          <thead>
            <tr>
              <th>Criterion</th>
              <th>Value</th>
              <th>Data</th>
            </tr>
          </thead>
          <tbody>
            {[...detail.evidence]
              .sort((left, right) => right.weight - left.weight)
              .map((row) => (
                <tr key={row.evidence_id}>
                  <td>{CRITERION_LABELS[row.criterion] ?? row.criterion}</td>
                  <td>{Math.round(row.value * 100)}%</td>
                  <td>{row.known ? 'known' : 'not known'}</td>
                </tr>
              ))}
          </tbody>
        </table>
        {detail.evidence.some((row) => !row.known) && (
          <p className="hint">
            “Not known” is not absent. Quartz veins are not mapped at 1:625k, and historical
            features are only recorded where they survive.
          </p>
        )}
      </div>

      <div className="model-section">
        <h3>Expert-lens panel</h3>
        <ul className="panel-list">
          {[...detail.panel]
            .sort((left, right) => right.vote - left.vote)
            .map((row) => (
              <li key={row.lens_id}>
                <span>{row.lens_name}</span>
                <strong>{Math.round(row.vote * 100)}%</strong>
                {row.dissent === 'yes' && <em>dissent</em>}
              </li>
            ))}
        </ul>
        <p className="hint">
          A structured set of published screening lenses, not named individuals.
        </p>
      </div>

      {detail.clusters.length > 0 && (
        <div className="model-section">
          <h3>Under-recorded clusters</h3>
          <ul className="cluster-list">
            {detail.clusters.map((cluster) => (
              <li key={cluster.cluster_id}>
                <span>{cluster.n_sites} sites · {cluster.n_small} small</span>
                <small>
                  sparsity {Math.round(cluster.cluster_sparsity * 100)}% · under-recording{' '}
                  {Math.round(cluster.underreporting_score * 100)}%
                </small>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="model-section">
        <h3>Surface indicators</h3>
        <ul className="indicator-list">
          {detail.indicators.slice(0, 12).map((indicator) => (
            <li key={indicator.indicator_id}>
              <span>{indicator.name}</span>
              <small>
                {indicator.kind.replaceAll('_', ' ')} · {Math.round(indicator.confidence * 100)}%
              </small>
            </li>
          ))}
        </ul>
        {detail.indicators.length === 0 && <p className="hint">No indicator recorded.</p>}
      </div>

      {detail.known_sites.length > 0 && (
        <div className="model-section">
          <h3>Known sites</h3>
          <div className="chip-row">
            {detail.known_sites.slice(0, 12).map((site) => (
              <button key={site.site_id} className="chip" onClick={() => onOpenSite(site.site_id)}>
                {site.name || site.site_id}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="model-section">
        <h3>History</h3>
        <div className="chip-row">
          {[...new Set(themes)].map((theme) => (
            <button key={theme} className="chip" onClick={() => onOpenTheme(theme)}>
              {theme.split(':').pop()?.replaceAll('-', ' ')}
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
    </aside>
  );
}
