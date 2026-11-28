// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { AlluvialIndex } from '../lib/alluvial';

interface AlluvialCardProps {
  index: AlluvialIndex | null;
  enabled: boolean;
  available: boolean;
  onToggle: () => void;
}

export function AlluvialCard({ index, enabled, available, onToggle }: AlluvialCardProps) {
  return (
    <section className="alluvial-card">
      <p className="eyebrow">Model estimate</p>
      <h2>Alluvial gold</h2>
      <p className="lede">
        Direct alluvial gold deposit information is not available in the public domain. This
        layer estimates prospectivity from open geology, faults, LiDAR terrain, WFD catchments
        and recorded occurrences — a model, not a record.
      </p>
      {index && (
        <div className="alluvial-counts">
          <div>
            <strong>{index.counts.reaches.toLocaleString()}</strong>
            <span>reaches</span>
          </div>
          <div>
            <strong>{index.counts.high.toLocaleString()}</strong>
            <span>high</span>
          </div>
          <div>
            <strong>{index.counts.moderate.toLocaleString()}</strong>
            <span>moderate</span>
          </div>
          <div>
            <strong>{index.counts.low.toLocaleString()}</strong>
            <span>low</span>
          </div>
        </div>
      )}
      <p className="alluvial-note">
        A screening estimate, not a resource. Uncalibrated: one documented alluvial locality.
        Not a guide to panning; access needs the landowner&apos;s permission and protected sites
        and river rules apply.
      </p>
      <button
        className={enabled ? 'pill active alluvial-toggle' : 'pill alluvial-toggle'}
        type="button"
        aria-pressed={enabled}
        data-control="sidebar.alluvial"
        onClick={onToggle}
        disabled={!available}
      >
        {enabled ? 'Hide the estimate' : 'Show the estimate'}
      </button>
      {!available && (
        <p className="hint">The detail layer is not available in this build.</p>
      )}
    </section>
  );
}
