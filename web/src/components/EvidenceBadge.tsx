// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

interface EvidenceBadgeProps {
  kind: 'stated' | 'observed' | 'inferred' | 'curated' | 'thematic' | 'modelled';
  confidence?: number | null;
  basis?: string;
  label?: string;
}

const LABELS = {
  stated: 'source',
  observed: 'mapped',
  inferred: 'inferred',
  curated: 'curated',
  thematic: 'thematic',
  modelled: 'modelled',
};

export function EvidenceBadge({ kind, confidence, basis, label }: EvidenceBadgeProps) {
  const measure = label ?? LABELS[kind];
  return (
    <span className="evidence">
      <span
        className={`badge ${kind}`}
        title={`${measure} — a model score, not a probability`}
      >
        {measure}
        {confidence != null ? ` ${Math.round(confidence * 100)}%` : ''}
      </span>
      {basis && (
        <details className="basis">
          <summary>why</summary>
          <code>{basis}</code>
        </details>
      )}
    </span>
  );
}
