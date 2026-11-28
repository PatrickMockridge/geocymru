import { formatOz, type PreciousIndex } from '../lib/precious';

interface PreciousListProps {
  index: PreciousIndex | null;
  selectedProvince: string | null;
  preciousMode: boolean;
  onSelectProvince: (provinceId: string) => void;
  onToggle: () => void;
}

export function PreciousList({
  index,
  selectedProvince,
  preciousMode,
  onSelectProvince,
  onToggle,
}: PreciousListProps) {
  if (!index) return null;
  return (
    <section className="precious-list">
      <div className="section-head">
        <h2>Gold &amp; silver prospectivity</h2>
        <button className="link-button" onClick={onToggle}>
          {preciousMode ? 'Hide overlay' : 'Show overlay'}
        </button>
      </div>
      <p className="hint">
        Inferred deposit provinces and confidence fairways, with modelled historical output. Not a
        resource estimate.
      </p>
      <div className="precious-totals">
        {index.wales_totals.map((tier) => (
          <div key={tier.tier}>
            <span>{tier.tier.replace('_', ' ')}</span>
            <strong>{formatOz(tier.p50_oz)}</strong>
            <small>{formatOz(tier.p10_oz)}–{formatOz(tier.p90_oz)}</small>
          </div>
        ))}
      </div>
      <div className="precious-buttons">
        {index.provinces.map((province) => (
          <button
            key={province.id}
            className={`precious-button ${selectedProvince === province.id ? 'active' : ''}`}
            onClick={() => onSelectProvince(province.id)}
            aria-current={selectedProvince === province.id ? 'true' : undefined}
          >
            <span>{province.name}</span>
            <small>
              {province.deposit_model.replaceAll('_', ' ')} · {Math.round(province.confidence * 100)}%
              {province.total_tier === 'scenario'
                ? ' · scenarios'
                : province.p50_oz != null
                  ? ` · ${formatOz(province.p50_oz)}`
                  : ''}
            </small>
          </button>
        ))}
      </div>
    </section>
  );
}
