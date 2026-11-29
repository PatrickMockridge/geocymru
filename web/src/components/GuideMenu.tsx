// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { SyntheticEvent } from 'react';
import { groupGuides, type GuideIndexEntry } from '../lib/guides';
import { useDispatch } from '../interaction/runtime';

interface GuideMenuProps {
  guides: readonly GuideIndexEntry[];
  selectedGuide: string | null;
  disabled?: boolean;
}

export function GuideMenu({ guides, selectedGuide, disabled = false }: GuideMenuProps) {
  const dispatch = useDispatch();
  if (guides.length === 0) return null;

  const sections = groupGuides(guides);
  const activeGroup =
    guides.find((guide) => guide.slug === selectedGuide)?.group ?? null;

  const revealActiveGroup = (event: SyntheticEvent<HTMLDetailsElement>) => {
    if (event.target !== event.currentTarget || !event.currentTarget.open) return;
    if (!activeGroup) return;
    const group = event.currentTarget.querySelector<HTMLDetailsElement>(
      `details[data-guide-group="${activeGroup}"]`,
    );
    if (group) group.open = true;
  };

  const renderGuide = (guide: GuideIndexEntry) => (
    <a
      key={guide.slug}
      className={`guide-menu-item ${selectedGuide === guide.slug ? 'active' : ''}`}
      href={`?guide=${guide.slug}`}
      data-control="topbar.guide"
      data-guide-slug={guide.slug}
      aria-current={selectedGuide === guide.slug ? 'true' : undefined}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        const menu = event.currentTarget.closest('details.guide-menu');
        if (menu instanceof HTMLDetailsElement) {
          menu.querySelectorAll<HTMLDetailsElement>('details[open]').forEach((detail) => {
            detail.open = false;
          });
          menu.open = false;
        }
        if (disabled) return;
        dispatch({
          type: 'openGuide',
          slug: guide.slug,
          model: guide.start_state,
          label: guide.title,
        });
      }}
    >
      <strong>{guide.title}</strong>
      <small>{guide.subtitle}</small>
    </a>
  );

  return (
    <details className="guide-menu" onToggle={revealActiveGroup}>
      <summary className="ghost-button" aria-disabled={disabled}>
        Guides ▾
      </summary>
      <div className="guide-menu-panel">
        {sections.map((section) =>
          section.id === null ? (
            <div key="flat" className="guide-group-items">
              {section.guides.map(renderGuide)}
            </div>
          ) : (
            <details
              key={section.id}
              className="guide-group"
              data-guide-group={section.id}
            >
              <summary>
                {section.label}
                <span className="guide-group-count">{section.guides.length}</span>
              </summary>
              <div className="guide-group-items">
                {section.guides.map(renderGuide)}
              </div>
            </details>
          ),
        )}
      </div>
    </details>
  );
}
