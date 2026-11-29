// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  formatInterval,
  formatOz,
  loadPreciousSites,
  type PreciousSiteEstimate,
} from '../lib/precious';
import { commodityLabel, humanise, unitLabel } from '../interaction/labels';
import { PreciousEstimateBar } from './PreciousEstimateBar';

interface PreciousSectionProps {
  siteId: string;
  base: string;
  onOpenProvince: (unitId: string) => void;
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
        <h3>Gold &amp; silver</h3>
        <p className="hint">No precious-metal unit link for this site.</p>
      </div>
    );
  }

  return (
    <div className="model-section precious-section">
      <h3>Gold &amp; silver</h3>
      <div className="chip-row">
        <button className="chip" onClick={() => onOpenProvince(row.unit_id)}>
          {row.unit_name || unitLabel(row.unit_id, 'Precious unit')}
        </button>
        <span className="chip">{commodityLabel(row.commodity)}</span>
        <span className="chip">{humanise(row.tier)}</span>
        {row.prior_only && <span className="badge prior-only">prior only</span>}
      </div>
      {row.unit_p50_oz != null && (
        <PreciousEstimateBar
          p10={row.unit_p10_oz ?? 0}
          p50={row.unit_p50_oz}
          p90={row.unit_p90_oz ?? row.unit_p50_oz}
          recorded={row.recorded_oz}
          label={`${commodityLabel(row.commodity)} unit-level modelled output`}
        />
      )}
      <p className="hint">
        {row.unit_p50_oz != null
          ? `${formatInterval({ p10_oz: row.unit_p10_oz ?? 0, p50_oz: row.unit_p50_oz, p90_oz: row.unit_p90_oz ?? row.unit_p50_oz })} · unit estimate, not a site measurement, not reserves or resources`
          : 'No unit interval.'}
        {row.recorded_oz > 0 ? ` · this mine's cited floor ${formatOz(row.recorded_oz)}` : ''}
      </p>
    </div>
  );
}
