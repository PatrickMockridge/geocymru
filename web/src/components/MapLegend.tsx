// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import type { CSSProperties } from 'react';
import type { LegendItem, LegendSection } from '../interaction/legend';

interface MapLegendProps {
  sections: LegendSection[];
  geology: { period: string; colour: string; count: number }[];
  highlightLabel: string | null;
  onClearHighlight: () => void;
}

function swatchStyle(item: LegendItem): CSSProperties {
  if (item.shape === 'outline') {
    return { borderColor: item.colour, color: item.colour, background: 'transparent' };
  }
  return { background: item.colour };
}

function Swatch({ item }: { item: LegendItem }) {
  return <span className={`legend-swatch ${item.shape}`} style={swatchStyle(item)} />;
}

export function MapLegend({
  sections,
  geology,
  highlightLabel,
  onClearHighlight,
}: MapLegendProps) {
  return (
    <section className="map-legend">
      <h2>Map legend</h2>
      {sections.map((section) => (
        <div className="legend-section" key={section.id}>
          <h3>{section.title}</h3>
          <ul>
            {section.items.map((item) => (
              <li key={item.id}>
                <Swatch item={item} />
                {item.label}
              </li>
            ))}
          </ul>
        </div>
      ))}
      {geology.length > 0 && (
        <div className="legend-section">
          <h3>Geology — BGS 1:625k</h3>
          <ul>
            {geology.map((item) => (
              <li key={item.period}>
                <span className="legend-swatch dot" style={{ background: item.colour }} />
                {item.period}
              </li>
            ))}
          </ul>
        </div>
      )}
      {highlightLabel && (
        <div className="legend-highlight">
          <span>{highlightLabel}</span>
          <button
            className="link-button"
            data-control="panel.clear-highlight"
            onClick={onClearHighlight}
          >
            Clear highlight
          </button>
        </div>
      )}
    </section>
  );
}
