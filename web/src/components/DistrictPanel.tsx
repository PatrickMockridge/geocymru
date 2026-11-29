// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  ACCESS_LABELS,
  DEPTH_LABELS,
  STYLE_LABELS,
  SURFACE_LABELS,
  loadDistrictProfiles,
  type DistrictProfile,
} from '../lib/inference';
import { COMMODITY_LABELS } from '../lib/data';
import { loadHistoryIndex, type HistoryThemeIndex } from '../lib/history';
import { humanise } from '../interaction/labels';
import { EvidenceBadge } from './EvidenceBadge';

interface DistrictPanelProps {
  districtId: string;
  base: string;
  onClose: () => void;
  onOpenTheme: (themeId: string) => void;
}

function parseMix(text: string): [string, number][] {
  try {
    return Object.entries(JSON.parse(text) as Record<string, number>).sort(
      (a, b) => b[1] - a[1],
    );
  } catch {
    return [];
  }
}

function Mix({
  title,
  entries,
  labels,
}: {
  title: string;
  entries: [string, number][];
  labels?: Record<string, string>;
}) {
  const total = entries.reduce((sum, [, count]) => sum + count, 0) || 1;
  return (
    <div className="mix">
      <h4>{title}</h4>
      {entries.map(([key, count]) => (
        <div className="bar-row" key={key}>
          <span>{labels?.[key] ?? key}</span>
          <div className="bar">
            <i style={{ width: `${Math.max(4, (count / total) * 100)}%` }} />
          </div>
          <b>{count}</b>
        </div>
      ))}
    </div>
  );
}

export function DistrictPanel({
  districtId,
  base,
  onClose,
  onOpenTheme,
}: DistrictPanelProps) {
  const [profile, setProfile] = useState<DistrictProfile | null>(null);
  const [themes, setThemes] = useState<HistoryThemeIndex[]>([]);

  useEffect(() => {
    let cancelled = false;
    loadDistrictProfiles(base).then((profiles) => {
      if (!cancelled) setProfile(profiles.find((item) => item.district_id === districtId) ?? null);
    });
    loadHistoryIndex(base).then((value) => {
      if (!cancelled) {
        setThemes(value.filter((theme) => theme.focus_districts.includes(districtId)));
      }
    });
    return () => {
      cancelled = true;
    };
  }, [base, districtId]);

  return (
    <section className="detail district-panel">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close district"
        data-control="panel.close"
      >
        ×
      </button>
      {!profile && <p className="hint">Loading district profile…</p>}
      {profile && (
        <>
          <p className="eyebrow">{humanise(profile.kind)} · {profile.n_sites} sites</p>
          <h2>{profile.name}</h2>
          <p className="narrative">{profile.narrative}</p>

          <div className="model-section">
            <h3>
              Measured profile{' '}
              <EvidenceBadge
                kind="stated"
                label="profile strength"
                confidence={profile.confidence}
              />
            </h3>
            <Mix
              title="Commodities"
              entries={parseMix(profile.commodities)}
              labels={COMMODITY_LABELS}
            />
            {parseMix(profile.inferred_commodities).length > 0 && (
              <Mix
                title="Inferred commodities"
                entries={parseMix(profile.inferred_commodities)}
                labels={COMMODITY_LABELS}
              />
            )}
          </div>

          <div className="model-section">
            <h3>
              Inferred underground and surface model{' '}
              <EvidenceBadge
                kind="inferred"
                label="district model"
                confidence={profile.confidence}
              />
            </h3>
            <Mix title="Access" entries={parseMix(profile.access_mix)} labels={ACCESS_LABELS} />
            <Mix title="Depth class" entries={parseMix(profile.depth_mix)} labels={DEPTH_LABELS} />
            <Mix
              title="Surface expression"
              entries={parseMix(profile.surface_mix)}
              labels={SURFACE_LABELS}
            />
          </div>

          {themes.length > 0 && (
            <div className="model-section">
              <h3>History themes</h3>
              <ul className="history-links">
                {themes.map((theme) => (
                  <li key={theme.id}>
                    <button className="link-button" onClick={() => onOpenTheme(theme.id)}>
                      {theme.title}
                    </button>
                    <small>
                      {theme.documented_sites} documented · {theme.thematic_sites} thematic
                    </small>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <dl className="facts">
            <dt>Elevation</dt>
            <dd>
              {profile.elevation_min ?? '?'}–{profile.elevation_max ?? '?'} m
              {profile.elevation_median != null ? ` (median ${profile.elevation_median} m)` : ''}
            </dd>
            <dt>Recorded dates</dt>
            <dd>
              {profile.first_year ?? '?'}–{profile.last_year ?? '?'}
            </dd>
            <dt>Model</dt>
            <dd>{STYLE_LABELS[profile.model_ref] ?? humanise(profile.model_ref)}</dd>
          </dl>

          <p className="hint">
            {profile.citation}. District boundaries are approximate and used only for
            interpretation.
          </p>
        </>
      )}
    </section>
  );
}
