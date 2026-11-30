// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { SITE_TYPES } from '../lib/data';
import { ACCESS_HEX, DEPTH_HEX, HERITAGE_HEX, PRECIOUS_HEX } from '../lib/colours';
import { ACCESS_LABELS, DEPTH_LABELS, FEATURE_LABELS } from '../lib/inference';
import type {
  ColourMode,
  FeatureKind,
  Highlight,
  PreciousOverlay,
  SynthesisMode,
} from './model';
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
  'precious-target',
  'fault',
  'railway-line',
  'alluvial-reach',
  'mine-trend',
  'bedrock',
  'superficial',
];

export function legendSections(state: {
  readonly colourBy: ColourMode;
  readonly precious: PreciousOverlay;
  readonly synthesis?: SynthesisMode;
  readonly visibleLayers?: readonly string[];
}): LegendSection[] {
  const marks: LegendItem[] = [];
  for (const kind of MARK_KINDS) {
    if (kind === 'precious-target' && (state.synthesis ?? 'off') === 'off') continue;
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

  if (state.visibleLayers?.includes('alluvial_gold')) {
    sections.push({
      id: 'alluvial-class',
      title: 'Alluvial gold class',
      items: [
        { id: 'alluvial:high', label: 'High', shape: 'line', colour: '#7a5c00' },
        { id: 'alluvial:moderate', label: 'Moderate', shape: 'line', colour: '#9a6b0f' },
        { id: 'alluvial:low', label: 'Low', shape: 'line', colour: '#6f6248' },
      ],
    });
  }
  if (
    state.visibleLayers?.includes('railways') ||
    state.visibleLayers?.includes('railways_heritage')
  ) {
    sections.push({
      id: 'railway-gauge',
      title: 'Railway gauge and current use',
      items: [
        {
          id: 'railway:current-narrow',
          label: 'Current — narrow',
          shape: 'line',
          colour: '#c2410c',
        },
        {
          id: 'railway:current-standard',
          label: 'Current — standard',
          shape: 'line',
          colour: '#334155',
        },
        {
          id: 'railway:current-industrial',
          label: 'Current — industrial',
          shape: 'line',
          colour: '#b45309',
        },
        {
          id: 'railway:current-incline',
          label: 'Current — incline',
          shape: 'line',
          colour: '#be123c',
        },
        {
          id: 'railway:current-tramroad',
          label: 'Current — tramroad',
          shape: 'line',
          colour: '#6d28d9',
        },
        {
          id: 'railway:heritage-narrow',
          label: 'Preserved — narrow',
          shape: 'line',
          colour: '#0d9488',
        },
        {
          id: 'railway:heritage-standard',
          label: 'Preserved — standard',
          shape: 'line',
          colour: '#475569',
        },
        { id: 'railway:mixed', label: 'Mixed / dual gauge', shape: 'line', colour: '#a16207' },
        {
          id: 'railway:unknown',
          label: 'Gauge not recorded',
          shape: 'line',
          colour: '#94a3b8',
        },
      ],
    });
  }
  if (state.visibleLayers?.includes('railways_historic')) {
    sections.push({
      id: 'railway-class',
      title: 'Former railway class',
      items: [
        { id: 'railway:mainline', label: 'Mainline / branch', shape: 'line', colour: '#475569' },
        { id: 'railway:industrial', label: 'Industrial / mineral', shape: 'line', colour: '#b45309' },
        { id: 'railway:incline', label: 'Incline', shape: 'line', colour: '#be123c' },
        { id: 'railway:tramroad', label: 'Tramroad', shape: 'line', colour: '#6d28d9' },
        { id: 'railway:class-unknown', label: 'Class not recorded', shape: 'line', colour: '#a8a29e' },
      ],
    });
  }
  if (state.visibleLayers?.includes('railways_historical')) {
    sections.push({
      id: 'railway-era',
      title: 'Historical railway era',
      items: [
        { id: 'railway:pre-1850', label: 'Before 1850', shape: 'line', colour: '#7c2d12' },
        { id: 'railway:1850-1900', label: '1850–1900', shape: 'line', colour: '#b45309' },
        { id: 'railway:1900-1950', label: '1900–1950', shape: 'line', colour: '#0f766e' },
        { id: 'railway:post-1950', label: '1950 onwards', shape: 'line', colour: '#4338ca' },
        { id: 'railway:era-unknown', label: 'Era not recorded', shape: 'line', colour: '#94a3b8' },
      ],
    });
  }
  if (state.visibleLayers?.includes('mine_structure')) {
    sections.push({
      id: 'trend-commodity',
      title: 'Interpreted trend commodity',
      items: [
        { id: 'trend:AU', label: 'Gold', shape: 'line', colour: '#b8860b' },
        { id: 'trend:AG', label: 'Silver', shape: 'line', colour: '#6b7280' },
        { id: 'trend:PB', label: 'Lead', shape: 'line', colour: '#4b5563' },
        { id: 'trend:ZN', label: 'Zinc', shape: 'line', colour: '#7c6f64' },
        { id: 'trend:CU', label: 'Copper', shape: 'line', colour: '#b45309' },
      ],
    });
  }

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
