// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { HistoryThemeIndex } from '../lib/history';

interface ThemeListProps {
  themes: HistoryThemeIndex[];
  selectedTheme: string | null;
  onSelectTheme: (themeId: string) => void;
}

export function ThemeList({ themes, selectedTheme, onSelectTheme }: ThemeListProps) {
  const groups = new Map<string, HistoryThemeIndex[]>();
  for (const theme of themes) {
    const list = groups.get(theme.subject) ?? [];
    list.push(theme);
    groups.set(theme.subject, list);
  }
  // The published index is ordered by subject, so encounter order is the
  // canonical sidebar order. Do not duplicate that order here.
  const ordered = [...groups.keys()];
  if (themes.length === 0) return null;
  return (
    <div className="theme-list">
      <p className="hint">
        Curated stories across Welsh mining. Documented links are cited; district context is not a
        site-level claim.
      </p>
      {ordered.map((group) => (
        <details key={group} className="theme-group">
          <summary>{group}</summary>
          <div className="theme-buttons">
            {(groups.get(group) ?? []).map((theme) => (
              <button
                key={theme.id}
                className={`theme-button ${selectedTheme === theme.id ? 'active' : ''}`}
                onClick={() => onSelectTheme(theme.id)}
                aria-current={selectedTheme === theme.id ? 'true' : undefined}
                data-control="sidebar.theme"
              >
                <span>{theme.title}</span>
                <small>
                  {theme.documented_sites + theme.thematic_sites === 0
                    ? `${theme.stops} stops · curated narrative`
                    : `${theme.documented_sites} documented · ${theme.thematic_sites} thematic`}
                </small>
              </button>
            ))}
          </div>
        </details>
      ))}
    </div>
  );
}
