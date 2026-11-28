// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import type { HistoryThemeIndex } from '../lib/history';

interface ThemeListProps {
  themes: HistoryThemeIndex[];
  selectedTheme: string | null;
  onSelectTheme: (themeId: string) => void;
}

export function ThemeList({ themes, selectedTheme, onSelectTheme }: ThemeListProps) {
  const [openGroups, setOpenGroups] = useState<Set<string>>(new Set());
  useEffect(() => {
    if (themes.length > 0) {
      setOpenGroups((current) => (current.size > 0 ? current : new Set([themes[0].subject])));
    }
  }, [themes]);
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
    <section className="theme-list">
      <h2>Mining history</h2>
      <p className="hint">
        Curated stories across Welsh mining. Documented links are cited; district context is not a
        site-level claim.
      </p>
      {ordered.map((group) => (
        <details
          key={group}
          className="theme-group"
          open={openGroups.has(group)}
          onToggle={(event) => {
            const open = event.currentTarget.open;
            setOpenGroups((current) => {
              const next = new Set(current);
              if (open) next.add(group);
              else next.delete(group);
              return next;
            });
          }}
        >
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
                  {theme.documented_sites} documented · {theme.thematic_sites} thematic
                </small>
              </button>
            ))}
          </div>
        </details>
      ))}
    </section>
  );
}
