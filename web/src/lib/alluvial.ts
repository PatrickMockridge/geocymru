// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export type AlluvialClass = 'high' | 'moderate' | 'low';

export interface AlluvialReach {
  reach_id: string;
  wbid: string;
  wb_name: string;
  class: AlluvialClass;
  length_km: number;
  upstream_area_km2: number | null;
  mean_elevation_m: number | null;
  gradient_m_per_km: number;
  concavity: number;
  host_fraction: number | null;
  alluvium_fraction: number | null;
  fault_density: number;
  confluence: number;
  au_catchment_density: number;
  au_source_distance_m: number | null;
  workings_within_1km: number;
  geology_score: number;
  evidence_score: number;
  confidence: number;
  rank_geology: number;
  rank_evidence: number;
  op_catch: string;
  calibration_status: string;
  basis: string;
  citation_ids: string;
  bounds: [number, number, number, number];
}

export interface AlluvialLocality {
  locality_id: string;
  name: string;
  wb_name: string;
  snap_distance_km: number | null;
  class: string;
  citation_ids: string;
}

export interface AlluvialIndex {
  method: string;
  calibration_status: string;
  counts: {
    reaches: number;
    high: number;
    moderate: number;
    low: number;
    documented_localities: number;
  };
  localities: AlluvialLocality[];
  caveats: string[];
  reaches: AlluvialReach[];
}

let indexPromise: Promise<AlluvialIndex | null> | null = null;

export function loadAlluvial(base: string): Promise<AlluvialIndex | null> {
  indexPromise ??= fetch(`${base}data/precious/alluvial.json`)
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null);
  return indexPromise;
}

export function findReach(index: AlluvialIndex | null, wbid: string): AlluvialReach | null {
  return index?.reaches.find((reach) => reach.wbid === wbid) ?? null;
}

export function classLabel(value: AlluvialClass): string {
  if (value === 'high') return 'High';
  if (value === 'moderate') return 'Moderate';
  return 'Low';
}
