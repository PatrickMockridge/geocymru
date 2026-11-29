// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { ACTION_DOMAIN, CAMERA_ACTIONS, CONTROL_CONTRACTS } from './contracts';
import { legendSections } from './legend';
import { FEATURE_SPECS } from './registry';

describe('interaction contracts', () => {
  it('classifies only show actions as camera actions', () => {
    for (const action of CAMERA_ACTIONS) {
      expect(ACTION_DOMAIN[action]).toBe('show');
    }
  });

  it('distinguishes map pins from their area records', () => {
    const byId = new Map(CONTROL_CONTRACTS.map((contract) => [contract.id, contract]));
    expect(byId.get('map.history-stop')?.actionType).toBe('openStop');
    expect(byId.get('sidebar.theme')?.actionType).toBe('openTheme');
    expect(byId.get('map.unit')?.actionType).toBe('openUnit');
    expect(byId.get('sidebar.unit')?.actionType).toBe('openUnit');
    expect(byId.get('map.site')?.actionType).toBe('openSite');
    expect(byId.get('sidebar.search-result')?.actionType).toBe('openSiteRef');
    expect(byId.get('panel.choose-pin')?.actionType).toBe('choosePin');
    expect(byId.get('panel.open-theme')?.actionType).toBe('openTheme');
    expect(byId.get('sidebar.alluvial')?.actionType).toBe('toggleLayer');
    expect(byId.get('panel.show-reach')?.actionType).toBe('showReachOnMap');
  });

  it('registers the guide controls', () => {
    const byId = new Map(CONTROL_CONTRACTS.map((contract) => [contract.id, contract]));
    expect(byId.get('topbar.guide')?.actionType).toBe('openGuide');
    expect(byId.get('sidebar.guide')?.actionType).toBe('openGuide');
    expect(byId.get('guide.close')?.actionType).toBe('closeGuide');
    expect(byId.get('guide.section')?.actionType).toBe('setGuideSection');
    expect(byId.get('guide.explore')?.actionType).toBe('applyGuideState');
    expect(byId.get('guide.state-link')?.actionType).toBe('applyGuideState');
    expect(byId.get('guide.theme-link')?.actionType).toBe('openTheme');
    expect(byId.get('guide.open')?.actionType).toBe('openGuide');
  });

  it('does not use the ambiguous Locate verb', () => {
    expect(CONTROL_CONTRACTS.every((contract) => contract.label !== 'Locate')).toBe(true);
  });

  it('includes every registry mark in the legend', () => {
    const sections = legendSections({
      colourBy: 'site_type',
      precious: { kind: 'off' },
      synthesis: 'gold',
    });
    const markLabels = new Set(
      sections.find((section) => section.id === 'marks')?.items.map((item) => item.label) ?? [],
    );
    for (const spec of Object.values(FEATURE_SPECS)) {
      if (spec.legend) expect(markLabels.has(spec.legend.label)).toBe(true);
    }
  });

  it('changes the site-colour legend with the colour mode', () => {
    const types = legendSections({ colourBy: 'site_type', precious: { kind: 'off' } });
    const depth = legendSections({ colourBy: 'depth_class', precious: { kind: 'off' } });
    expect(types.find((section) => section.id === 'site-colour')?.title).toContain('site type');
    expect(depth.find((section) => section.id === 'site-colour')?.title).toContain('depth class');
    expect(
      types
        .find((section) => section.id === 'site-colour')
        ?.items.some((item) => item.label === 'Underground mine'),
    ).toBe(true);
    expect(
      depth
        .find((section) => section.id === 'site-colour')
        ?.items.some((item) => item.label === 'Underground mine'),
    ).toBe(false);
  });
});
