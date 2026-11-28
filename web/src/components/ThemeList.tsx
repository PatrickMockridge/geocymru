import { useState } from 'react';
import type { HistoryThemeIndex } from '../lib/history';

const GROUP_ORDER = [
  'Copper',
  'Gold',
  'Precious',
  'Lead–zinc–silver',
  'Coal',
  'Slate',
  'Iron',
  'Stone',
  'Deep time',
  'Work',
  'Legacy',
];

interface ThemeListProps {
  themes: HistoryThemeIndex[];
  selectedTheme: string | null;
  onSelectTheme: (themeId: string) => void;
}

export function ThemeList({ themes, selectedTheme, onSelectTheme }: ThemeListProps) {
  const [openGroups, setOpenGroups] = useState<Set<string>>(() => new Set(['Copper']));
  const groups = new Map<string, HistoryThemeIndex[]>();
  for (const theme of themes) {
    const list = groups.get(theme.group) ?? [];
    list.push(theme);
    groups.set(theme.group, list);
  }
  const ordered = [...groups.keys()].sort((left, right) => {
    const leftIndex = GROUP_ORDER.indexOf(left);
    const rightIndex = GROUP_ORDER.indexOf(right);
    return (leftIndex === -1 ? 99 : leftIndex) - (rightIndex === -1 ? 99 : rightIndex);
  });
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
