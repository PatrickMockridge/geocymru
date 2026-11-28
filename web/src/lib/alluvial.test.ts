// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { describe, expect, it } from 'vitest';
import { classLabel, findReach, type AlluvialIndex, type AlluvialReach } from './alluvial';

const reach: AlluvialReach = {
  reach_id: 'reach:GB1',
  wbid: 'GB1',
  wb_name: 'Afon Test',
  class: 'high',
  length_km: 12.3,
  upstream_area_km2: 40,
  mean_elevation_m: 120,
  gradient_m_per_km: 4.2,
  concavity: 0.3,
  host_fraction: 0.6,
  alluvium_fraction: 0.2,
  fault_density: 0.1,
  confluence: 0.4,
  au_catchment_density: 0.5,
  au_source_distance_m: 1200,
  workings_within_1km: 3,
  geology_score: 0.7,
  evidence_score: 0.55,
  confidence: 0.8,
  rank_geology: 0,
  rank_evidence: 2,
  op_catch: 'test',
  calibration_status: 'uncalibrated_insufficient_validation',
  basis: 'model:placer_gold:reach',
  citation_ids: 'cite-bgs-gold-in-britain',
  bounds: [-4, 52, -3.9, 52.1],
};

const index: AlluvialIndex = {
  method: 'test',
  calibration_status: 'uncalibrated_insufficient_validation',
  counts: { reaches: 1, high: 1, moderate: 0, low: 0, documented_localities: 1 },
  localities: [],
  caveats: [],
  reaches: [reach],
};

describe('alluvial estimate', () => {
  it('finds a reach by WFD id and returns null otherwise', () => {
    expect(findReach(index, 'GB1')).toBe(reach);
    expect(findReach(index, 'missing')).toBeNull();
    expect(findReach(null, 'GB1')).toBeNull();
  });

  it('labels the three screening classes', () => {
    expect(classLabel('high')).toBe('High');
    expect(classLabel('moderate')).toBe('Moderate');
    expect(classLabel('low')).toBe('Low');
  });
});
