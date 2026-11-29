// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { formatOz } from '../lib/precious';

interface PreciousEstimateBarProps {
  p10: number;
  p50: number;
  p90: number;
  recorded?: number;
  label?: string;
}

export function PreciousEstimateBar({ p10, p50, p90, recorded = 0, label }: PreciousEstimateBarProps) {
  const max = Math.max(p90, recorded, 1);
  const left = Math.max(0, Math.min(100, (p10 / max) * 100));
  const middle = Math.max(0, Math.min(100, (p50 / max) * 100));
  const right = Math.max(0, Math.min(100, (p90 / max) * 100));
  const floor = Math.max(0, Math.min(100, (recorded / max) * 100));
  return (
    <div className="estimate-bar-block">
      {label && <div className="estimate-label">{label}</div>}
      <div className="estimate-interval-label">
        80% interval (P10–P90) · modelled historical output, not reserves or resources
      </div>
      <div
        className="estimate-bar"
        title={`${formatOz(p10)} – ${formatOz(p90)} (80% interval, P10–P90)`}
      >
        <span className="estimate-range" style={{ left: `${left}%`, width: `${Math.max(right - left, 1)}%` }} />
        <span className="estimate-median" style={{ left: `${middle}%` }} />
        {recorded > 0 && <span className="estimate-floor" style={{ left: `${floor}%` }} />}
      </div>
      <div className="estimate-values">
        <span><small>P10</small> {formatOz(p10)}</span>
        <strong><small>P50</small> {formatOz(p50)}</strong>
        <span><small>P90</small> {formatOz(p90)}</span>
      </div>
      {recorded > 0 && <div className="estimate-recorded">recorded floor: {formatOz(recorded)}</div>}
    </div>
  );
}
