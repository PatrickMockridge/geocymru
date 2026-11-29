// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { GuideIndexEntry } from '../lib/guides';
import { useDispatch } from '../interaction/runtime';

interface GuideListProps {
  guides: readonly GuideIndexEntry[];
  selectedGuide: string | null;
  disabled?: boolean;
  onOpen?: () => void;
}

export function GuideList({
  guides,
  selectedGuide,
  disabled = false,
  onOpen,
}: GuideListProps) {
  const dispatch = useDispatch();
  if (guides.length === 0) return null;
  return (
    <div className="guide-list-buttons">
      <p className="hint">
        Interactive articles whose links apply a named map state. Every section
        cites its sources.
      </p>
      {guides.map((guide) => (
        <a
          key={guide.slug}
          className={`guide-button ${selectedGuide === guide.slug ? 'active' : ''}`}
          href={`?guide=${guide.slug}`}
          data-control="sidebar.guide"
          aria-current={selectedGuide === guide.slug ? 'true' : undefined}
          aria-disabled={disabled}
          onClick={(event) => {
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            if (disabled) return;
            dispatch({
              type: 'openGuide',
              slug: guide.slug,
              model: guide.start_state,
              label: guide.title,
            });
            onOpen?.();
          }}
        >
          <span>{guide.title}</span>
          <small>
            {guide.section_count} sections · {guide.link_count} map links
          </small>
        </a>
      ))}
    </div>
  );
}
