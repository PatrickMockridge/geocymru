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
  return (
    <span className="evidence">
      <span className={`badge ${kind}`}>
        {label ?? LABELS[kind]}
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
