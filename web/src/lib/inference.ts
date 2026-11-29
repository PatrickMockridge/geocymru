// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

export interface StructureAssociation {
  probe_name: string;
  rule_id: string;
  distance_m: number | null;
  same_unit: boolean;
  probe_host_class: string;
  confidence: number | null;
}

export interface SiteStructure {
  cluster_id: string;
  cluster_name: string;
  role: string;
  n_sites: number | null;
  n_anchors: number | null;
  dominant_commodity: string;
  strike_deg: number | null;
  linearity: number | null;
  fault_alignment: number | null;
  cluster_confidence: number | null;
  trend_confidence: number | null;
  length_km: number | null;
  width_km: number | null;
  valley_share: number | null;
  fault_distance_m: number | null;
  distance_to_axis_m: number | null;
  along_axis_km: number | null;
  probe_count: number;
  probe_host_class: string;
  convergence_score: number | null;
  convergence_components: string;
  associations: StructureAssociation[];
  basis: string;
  confidence: number | null;
}

export interface CommodityEvidence {
  commodity: string;
  evidence_class: string;
  basis: string;
  confidence: number | null;
  model_ref: string;
}

export interface Inference {
  district_id: string;
  district_name: string;
  access_type: string;
  depth_class: string;
  depth_min_m: number | null;
  depth_max_m: number | null;
  style_id: string;
  landform: string;
  surface_expression: string;
  surface_confidence?: number | null;
  surface_basis?: string;
  host_period: string;
  host_lithology: string;
  host_process?: string;
  host_environment?: string;
  feature_period?: string;
  feature_period_precision?: string;
  heritage_evidence?: string;
  host_unit: string;
  host_code: string;
  host_distance_m: number | null;
  host_confidence: number | null;
  host_source?: string;
  host_basis?: string;
  host_system_match: boolean;
  cover: boolean;
  cover_description: string;
  commodities_stated: string[];
  commodities_observed: string[];
  commodities_inferred: string[];
  commodities_all?: string[];
  commodity_evidence?: CommodityEvidence[];
  elevation_m: number | null;
  slope_deg: number | null;
  aspect_class?: string;
  tpi_500m?: number | null;
  relative_elev_1km?: number | null;
  confidence: number;
  basis: string;
  structure?: SiteStructure | null;
}

export interface FeatureRow {
  site_id: string;
  feature_type: string;
  source_id: string;
  source_record_id: string;
  name: string;
  url: string;
  distance_m: number;
  match_method: string;
  confidence: number;
}

export interface DistrictProfile {
  district_id: string;
  name: string;
  kind: string;
  n_sites: number;
  commodities: string;
  inferred_commodities: string;
  styles: string;
  access_mix: string;
  depth_mix: string;
  surface_mix: string;
  elevation_min: number | null;
  elevation_median: number | null;
  elevation_max: number | null;
  first_year: number | null;
  last_year: number | null;
  confidence: number;
  model_ref: string;
  citation: string;
  narrative: string;
}

let inferencePromise: Promise<Record<string, Inference>> | null = null;
let featuresPromise: Promise<Map<string, FeatureRow[]>> | null = null;
let profilesPromise: Promise<DistrictProfile[]> | null = null;

export function loadInference(base: string): Promise<Record<string, Inference>> {
  inferencePromise ??= fetch(`${base}data/site_inference.json`).then((response) =>
    response.json(),
  );
  return inferencePromise;
}

function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = '';
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        cell += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ',') {
      row.push(cell);
      cell = '';
    } else if (char === '\n') {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = '';
    } else if (char !== '\r') {
      cell += char;
    }
  }
  if (cell || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows;
}

export function loadSiteFeatures(base: string): Promise<Map<string, FeatureRow[]>> {
  featuresPromise ??= fetch(`${base}data/site_features.csv`)
    .then((response) => response.text())
    .then((text) => {
      const [header, ...rows] = parseCsv(text);
      const index = Object.fromEntries(header.map((name, position) => [name, position]));
      const map = new Map<string, FeatureRow[]>();
      for (const row of rows) {
        const siteId = row[index.site_id];
        if (!siteId) continue;
        const list = map.get(siteId) ?? [];
        list.push({
          site_id: siteId,
          feature_type: row[index.feature_type],
          source_id: row[index.source_id],
          source_record_id: row[index.source_record_id],
          name: row[index.name],
          url: row[index.url],
          distance_m: Number(row[index.distance_m] ?? 0),
          match_method: row[index.match_method],
          confidence: Number(row[index.confidence] ?? 0),
        });
        map.set(siteId, list);
      }
      return map;
    });
  return featuresPromise;
}

export function loadDistrictProfiles(base: string): Promise<DistrictProfile[]> {
  profilesPromise ??= fetch(`${base}data/district_profiles.json`).then((response) =>
    response.json(),
  );
  return profilesPromise;
}

export const ACCESS_LABELS: Record<string, string> = {
  adit_drainage: 'Adit / drainage level',
  shaft: 'Shaft',
  incline: 'Incline',
  mixed: 'Mixed adit and shaft',
  adit_or_shaft: 'Adit or shaft (modelled)',
  shaft_or_drift: 'Shaft or drift',
  quarry_bench: 'Quarry bench',
  opencast: 'Opencast',
  unknown: 'Unknown',
};

export const DEPTH_LABELS: Record<string, string> = {
  surface_0_30m: 'Surface, 0–30 m',
  shallow_0_100m: 'Shallow, 0–100 m',
  moderate_30_300m: 'Moderate, 30–300 m',
  deep_100_500m: 'Deep, 100–500 m',
  unknown: 'Unknown',
};

export const SURFACE_LABELS: Record<string, string> = {
  valley_side_adit: 'Valley-side adit',
  ridge_shaft_field: 'Ridge shaft field',
  quarry_terrace: 'Quarry terrace',
  opencast_bench: 'Opencast bench',
  spoil_mound: 'Spoil mound',
  processing_floor: 'Processing floor',
  hillside_workings: 'Hillside workings',
  ridge_workings: 'Ridge workings',
  valley_workings: 'Valley workings',
  plateau_workings: 'Plateau workings',
  mixed: 'Mixed surface features',
  unknown: 'Unknown',
};

export const STYLE_LABELS: Record<string, string> = {
  central_wales_quartz_sulphide: 'Central Wales polymetallic veins',
  dolgellau_mesothermal_gold: 'Dolgellau mesothermal gold belt',
  harlech_dome_polymetallic: 'Harlech Dome polymetallic veins',
  snowdonia_caradoc_veins: 'Caradoc igneous-associated veins',
  anglesey_vms: 'Parys Mountain VMS',
  coed_y_brenin_porphyry: 'Coed y Brenin porphyry copper',
  halkyn_minera_mvt: 'Halkyn–Minera MVT lead-zinc',
  great_orme_cu_dolomite: 'Great Orme copper-dolomite',
  south_wales_coal_seam: 'South Wales Coal Measures seams',
  pembrokeshire_anthracite: 'Pembrokeshire anthracite',
  welsh_borderland_veins: 'Welsh Borderland veins',
  llanharry_iron: 'Llanharry iron ore',
  slate_quarry: 'North Wales slate quarrying',
  south_wales_limestone_quarry: 'South Wales limestone quarrying',
  dolaucothi_stratabound_au_as: 'Dolaucothi stratabound gold-arsenic',
  generic_metal_veins: 'Undifferentiated metal veins',
  generic_quarry: 'Quarry',
  generic_coal: 'Coal workings',
  unknown: 'Unclassified',
};

export const FEATURE_LABELS: Record<string, string> = {
  adit: 'Adit',
  shaft: 'Shaft',
  incline: 'Incline',
  leat: 'Leat',
  spoil: 'Spoil heap',
  hushing: 'Hushing',
  tramway: 'Tramway',
  engine_house: 'Engine house',
  water_wheel: 'Water wheel',
  quarry: 'Quarry',
  mine: 'Mine record',
  pit: 'Pit',
  other: 'Other feature',
};
