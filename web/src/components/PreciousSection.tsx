import { useEffect, useState } from 'react';
import {
  formatInterval,
  formatOz,
  loadPreciousSites,
  type PreciousSiteEstimate,
} from '../lib/precious';
import { PreciousEstimateBar } from './PreciousEstimateBar';

interface PreciousSectionProps {
  siteId: string;
  base: string;
  onOpenProvince: (provinceId: string) => void;
}

export function PreciousSection({ siteId, base, onOpenProvince }: PreciousSectionProps) {
  const [row, setRow] = useState<PreciousSiteEstimate | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadPreciousSites(base).then((rows) => {
      if (cancelled) return;
      setRow(rows.get(siteId) ?? null);
      setLoaded(true);
    });
    return () => {
      cancelled = true;
    };
  }, [base, siteId]);

  if (!loaded) return null;
  if (!row) {
    return (
      <div className="model-section precious-section">
        <h3>Gold &amp; silver prospectivity</h3>
        <p className="hint">No precious-metal province link for this site.</p>
      </div>
    );
  }

  return (
    <div className="model-section precious-section">
      <h3>Gold &amp; silver prospectivity</h3>
      <div className="chip-row">
        <button className="chip" onClick={() => onOpenProvince(row.province_id)}>
          {row.province_id.split(':').pop()?.replaceAll('-', ' ')}
        </button>
        <span className="chip">{row.role.replaceAll('_', ' ')}</span>
        <span className="chip">{row.total_tier.replaceAll('_', ' ')}</span>
        {row.prior_only && <span className="badge prior-only">prior only</span>}
      </div>
      <PreciousEstimateBar
        p10={row.p10_oz}
        p50={row.p50_oz}
        p90={row.p90_oz}
        recorded={row.recorded_oz}
        label={`${row.commodity} modelled historical output`}
      />
      <p className="hint">
        {formatInterval(row)} · 80% interval · {row.estimate_kind.replaceAll('_', ' ')}
        {row.recorded_oz > 0 ? ` · recorded floor ${formatOz(row.recorded_oz)}` : ''}
      </p>
      <p className="hint">
        Modelled historical production, not a remaining resource. See the province for assumptions.
      </p>
    </div>
  );
}
