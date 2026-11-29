// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { GuideIndexEntry } from '../lib/guides';
import { useDispatch } from '../interaction/runtime';

interface GuideMenuProps {
  guides: readonly GuideIndexEntry[];
  selectedGuide: string | null;
  disabled?: boolean;
}

export function GuideMenu({ guides, selectedGuide, disabled = false }: GuideMenuProps) {
  const dispatch = useDispatch();
  if (guides.length === 0) return null;
  return (
    <details className="guide-menu">
      <summary className="ghost-button" aria-disabled={disabled}>
        Guides ▾
      </summary>
      <div className="guide-menu-panel">
        {guides.map((guide) => (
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
              event.currentTarget.closest('details')?.removeAttribute('open');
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
        ))}
      </div>
    </details>
  );
}
