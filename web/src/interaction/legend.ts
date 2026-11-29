// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { SITE_TYPES } from '../lib/data';
import { ACCESS_HEX, DEPTH_HEX, HERITAGE_HEX, PRECIOUS_HEX } from '../lib/colours';
import { ACCESS_LABELS, DEPTH_LABELS, FEATURE_LABELS } from '../lib/inference';
import type { ColourMode, FeatureKind, Highlight, PreciousOverlay } from './model';
import { FEATURE_SPECS } from './registry';

export type LegendShape = 'circle' | 'diamond' | 'square' | 'triangle' | 'outline' | 'line';

export interface LegendItem {
  readonly id: string;
  readonly label: string;
  readonly shape: LegendShape;
  readonly colour: string;
}

export interface LegendSection {
  readonly id: string;
  readonly title: string;
  readonly items: readonly LegendItem[];
}

const MARK_KINDS: readonly FeatureKind[] = [
  'site',
  'history-stop',
  'precious-site',
  'heritage',
  'geosite-gcr',
  'geosite-rigs',
  'district',
  'precious-unit',
  'tract',
  'fault',
  'alluvial-reach',
  'mine-trend',
  'bedrock',
  'superficial',
];

export function legendSections(state: {
  readonly colourBy: ColourMode;
  readonly precious: PreciousOverlay;
}): LegendSection[] {
  const marks: LegendItem[] = [];
  for (const kind of MARK_KINDS) {
    const legend = FEATURE_SPECS[kind].legend;
    if (legend) {
      marks.push({
        id: `mark:${kind}`,
        label: legend.label,
        shape: legend.shape,
        colour: legend.colour,
      });
    }
  }

  const siteItems: LegendItem[] =
    state.colourBy === 'site_type'
      ? SITE_TYPES.map((type) => ({
          id: `site:${type.id}`,
          label: type.label,
          shape: 'circle',
          colour: type.colour,
        }))
      : state.colourBy === 'access_type'
        ? Object.entries(ACCESS_LABELS).map(([key, label]) => ({
            id: `access:${key}`,
            label,
            shape: 'circle',
            colour: ACCESS_HEX[key] ?? '#9ca3af',
          }))
        : Object.entries(DEPTH_LABELS).map(([key, label]) => ({
            id: `depth:${key}`,
            label,
            shape: 'circle',
            colour: DEPTH_HEX[key] ?? '#9ca3af',
          }));

  const sections: LegendSection[] = [
    { id: 'marks', title: 'Map marks', items: marks },
    {
      id: 'site-colour',
      title: `Site colour — ${state.colourBy.replaceAll('_', ' ')}`,
      items: siteItems,
    },
    {
      id: 'heritage',
      title: 'Heritage feature colour',
      items: Object.entries(FEATURE_LABELS).map(([key, label]) => ({
        id: `heritage:${key}`,
        label,
        shape: 'square',
        colour: HERITAGE_HEX[key] ?? '#6b7280',
      })),
    },
  ];

  if (state.precious.kind !== 'off') {
    sections.push({
      id: 'precious',
      title: 'Precious-metal overlay',
      items: [
        { id: 'precious:au', label: 'Gold unit / occurrence', shape: 'diamond', colour: PRECIOUS_HEX.AU },
        { id: 'precious:ag', label: 'Silver unit / occurrence', shape: 'diamond', colour: PRECIOUS_HEX.AG },
        {
          id: 'precious:geology',
          label: 'Geology screening tract',
          shape: 'outline',
          colour: PRECIOUS_HEX.tract_geology,
        },
        {
          id: 'precious:brownfield',
          label: 'Brownfield screening tract',
          shape: 'outline',
          colour: PRECIOUS_HEX.tract_brownfield,
        },
      ],
    });
  }

  return sections;
}

export function highlightLabel(highlight: Highlight): string | null {
  switch (highlight.kind) {
    case 'none':
      return null;
    case 'site':
      return `Showing site: ${highlight.label}`;
    case 'theme-sites':
      return `Showing theme extent: ${highlight.label}`;
    case 'theme-stops': {
      const active = highlight.stops[highlight.activeIndex];
      return active ? `Showing stop: ${active.title}` : 'Showing theme stops';
    }
    case 'unit':
      return `Showing precious unit: ${highlight.label}`;
    case 'asset':
      return `Showing asset: ${highlight.label}`;
  }
}
