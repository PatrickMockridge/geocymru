// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useState } from 'react';
import {
  COMMODITIES,
  COMMODITY_LABELS,
  SITE_TYPES,
  SOURCE_LABELS,
  loadSiteSources,
  sourceUrl,
  type SiteFeature,
  type SourceLink,
} from '../lib/data';
import {
  ACCESS_LABELS,
  DEPTH_LABELS,
  FEATURE_LABELS,
  STYLE_LABELS,
  SURFACE_LABELS,
  loadInference,
  loadSiteFeatures,
  type FeatureRow,
  type Inference,
} from '../lib/inference';
import { EvidenceBadge } from './EvidenceBadge';
import { SiteHistorySection } from './SiteHistorySection';
import { PreciousSection } from './PreciousSection';
import { StewardshipSection } from './StewardshipSection';

let sourcePromise: Promise<Map<string, SourceLink[]>> | null = null;

function sourcesFor(base: string, siteId: string): Promise<SourceLink[]> {
  sourcePromise ??= loadSiteSources(base);
  return sourcePromise.then((map) => map.get(siteId) ?? []);
}

interface DetailPanelProps {
  site: SiteFeature;
  base: string;
  onClose: () => void;
  onOpenDistrict: (districtId: string) => void;
  onOpenProvince: (provinceId: string) => void;
  onShowSite: () => void;
}

function commodityLabel(id: string): string {
  return COMMODITY_LABELS[id] ?? COMMODITIES.find((item) => item.id === id)?.label ?? id;
}

const COMPASS = [
  'N–S',
  'NNE–SSW',
  'NE–SW',
  'ENE–WSW',
  'E–W',
  'ESE–WNW',
  'SE–NW',
  'SSE–NNW',
] as const;

function strikeLabel(value: number | null | undefined): string {
  if (value == null) return 'No trend';
  const index = Math.round((((value % 180) + 180) % 180) / 22.5) % 8;
  return `${COMPASS[index]} (${value.toFixed(0)}°)`;
}

function scoreLabel(value: number | null | undefined): string {
  return value == null ? 'unknown' : value.toFixed(2);
}

export function DetailPanel({
  site,
  base,
  onClose,
  onOpenDistrict,
  onOpenProvince,
  onShowSite,
}: DetailPanelProps) {
  const [sources, setSources] = useState<SourceLink[]>([]);
  const [inference, setInference] = useState<Inference | null>(null);
  const [features, setFeatures] = useState<FeatureRow[]>([]);

  useEffect(() => {
    let cancelled = false;
    sourcesFor(base, site.site_id).then((rows) => {
      if (!cancelled) setSources(rows);
    });
    loadInference(base).then((all) => {
      if (!cancelled) setInference(all[site.site_id] ?? null);
    });
    loadSiteFeatures(base).then((all) => {
      if (!cancelled) setFeatures(all.get(site.site_id) ?? []);
    });
    return () => {
      cancelled = true;
    };
  }, [base, site.site_id]);

  const type = SITE_TYPES.find((item) => item.id === site.site_type);
  const stated = inference?.commodities_stated?.length
    ? inference.commodities_stated
    : site.commodities;
  const inferred = inference?.commodities_inferred ?? [];
  const period = [site.first_year || null, site.last_year || null].filter(Boolean);
  const depthRange =
    inference?.depth_min_m != null && inference?.depth_max_m != null
      ? `${inference.depth_min_m}–${inference.depth_max_m} m`
      : null;

  return (
    <section className="detail">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close site"
        data-control="panel.close"
      >
        ×
      </button>
      <p className="eyebrow">
        {type?.label ?? site.site_type}
        {site.region ? ` · ${site.region}` : ''}
        {site.county ? ` · ${site.county}` : ''}
      </p>
      <h2>{site.name}</h2>
      <button className="link-button" data-control="panel.show-site" onClick={onShowSite}>
        Show site on map
      </button>
      {site.aliases.length > 0 && <p className="aliases">Also known as {site.aliases.join(', ')}</p>}

      <div className="chip-row">
        {stated.map((commodity) => (
          <span key={commodity} className="chip active">
            {commodityLabel(commodity)}
          </span>
        ))}
        {inferred.map((commodity) => (
          <span key={commodity} className="chip inferred" title="Inferred, not stated by a source">
            {commodityLabel(commodity)} · inferred
          </span>
        ))}
        {stated.length === 0 && inferred.length === 0 && (
          <span className="hint">No commodity recorded or inferred.</span>
        )}
      </div>

      <dl className="facts">
        {period.length > 0 && (
          <>
            <dt>Period</dt>
            <dd>
              {period[0]}
              {period.length > 1 && period[1] !== period[0] ? `–${period[1]}` : ''}
            </dd>
          </>
        )}
        <dt>Status</dt>
        <dd>{site.status}</dd>
        <dt>Sources</dt>
        <dd>
          {site.n_sources} · confidence {site.confidence.toFixed(2)}
        </dd>
        <dt>Coordinates</dt>
        <dd>
          {site.lat.toFixed(5)}, {site.lon.toFixed(5)}
        </dd>
        <dt>Record</dt>
        <dd>
          <code>{site.site_id}</code>
        </dd>
        {site.geology && (
          <>
            <dt>Source geology</dt>
            <dd>
              {site.geology}
              {site.geologyCode ? ` · ${site.geologyCode}` : ''}
            </dd>
          </>
        )}
      </dl>
      <p className="hint">
        Recorded by {site.n_sources} independent source{site.n_sources === 1 ? '' : 's'}. Source
        geology is the register's description; the 1:625k host rock below is not site-scale
        mapping.
      </p>

      {inference && (
        <>
          <div className="model-section">
            <h3>
              {inference.host_source === 'probe'
                ? 'Host rock (quarry exposure)'
                : 'Host rock'}{' '}
              <EvidenceBadge
                kind={inference.host_source === 'probe' ? 'inferred' : 'observed'}
                confidence={inference.host_confidence}
                basis={inference.host_basis}
              />
            </h3>
            <p>
              {inference.host_period || 'Unknown period'} ·{' '}
              {inference.host_lithology || 'lithology not recorded'}
            </p>
            {inference.host_source === 'probe' ? (
              <p className="hint">
                {inference.host_code ? `Unit ${inference.host_code}` : ''}
                {inference.host_unit ? ` · ${inference.host_unit}` : ''} Supplied by a
                quarry in the same mapped bedrock unit; the site's own BGS point was
                missing or only a nearest match. Regional 1:625k, not site-scale.
              </p>
            ) : (
              <p className="hint">
                {inference.host_code ? `BGS unit ${inference.host_code}` : ''}
                {inference.host_unit ? ` · ${inference.host_unit}` : ''}
                {inference.host_period || inference.host_code
                  ? inference.host_distance_m
                    ? `Nearest BGS unit ${Math.round(inference.host_distance_m)} m away.`
                    : 'Point inside the BGS bedrock polygon.'
                  : 'No BGS host within 500 m.'}
                {inference.cover
                  ? ` Under superficial cover: ${inference.cover_description}.`
                  : ''}
              </p>
            )}
            {!inference.host_system_match && (
              <p className="warn">
                The 1:625k host rock does not match the district model. Treat the style below as
                district-level, not site-level.
              </p>
            )}
          </div>

          {inference.structure && (
            <div className="model-section structure-section">
              <h3>
                Structural setting{' '}
                <EvidenceBadge
                  kind="inferred"
                  confidence={inference.structure.confidence}
                  basis={inference.structure.basis}
                />
              </h3>
              <dl className="facts">
                <dt>Cluster</dt>
                <dd>
                  {inference.structure.cluster_name || 'No cluster'}
                  {inference.structure.n_sites != null
                    ? ` · ${inference.structure.n_sites} sites`
                    : ''}
                </dd>
                <dt>Role</dt>
                <dd>{inference.structure.role.replaceAll('_', ' ')}</dd>
                <dt>Trend</dt>
                <dd>{strikeLabel(inference.structure.strike_deg)}</dd>
                <dt>Linearity</dt>
                <dd>{scoreLabel(inference.structure.linearity)}</dd>
                <dt>Fault alignment</dt>
                <dd>{scoreLabel(inference.structure.fault_alignment)}</dd>
                <dt>Convergence</dt>
                <dd>{scoreLabel(inference.structure.convergence_score)}</dd>
              </dl>
              {inference.structure.associations.length > 0 && (
                <ul className="feature-list">
                  {inference.structure.associations.map((association) => (
                    <li key={`${association.rule_id}-${association.probe_name}`}>
                      <span>{association.probe_name}</span>
                      <span>{association.rule_id.replaceAll('_', ' ')}</span>
                      <code>
                        {association.distance_m != null
                          ? `${Math.round(association.distance_m)} m`
                          : ''}
                        {association.same_unit ? ' · same unit' : ''}
                      </code>
                    </li>
                  ))}
                </ul>
              )}
              <p className="hint">
                Interpreted from the distribution of recorded workings and 1:625k
                faults. A trend is an alignment of sites, not a mapped vein; quarry-host
                evidence is an outcrop proxy, not a site investigation. This is not a
                resource estimate.
              </p>
            </div>
          )}

          <div className="model-section">
            <h3>
              Underground model <EvidenceBadge kind="inferred" confidence={inference.confidence} />
            </h3>
            <dl className="facts">
              <dt>Access</dt>
              <dd>{ACCESS_LABELS[inference.access_type] ?? inference.access_type}</dd>
              <dt>Depth</dt>
              <dd>
                {DEPTH_LABELS[inference.depth_class] ?? inference.depth_class}
                {inference.depth_class !== 'unknown' && depthRange ? ` · ${depthRange}` : ''}
              </dd>
              <dt>Style</dt>
              <dd>{STYLE_LABELS[inference.style_id] ?? inference.style_id}</dd>
            </dl>
            <p className="hint">
              Depth is a class inferred from access evidence and district, not a measured depth.
            </p>
          </div>

          <div className="model-section">
            <h3>
              Surface expression{' '}
              <EvidenceBadge kind="inferred" confidence={inference.confidence} />
            </h3>
            <dl className="facts">
              <dt>Landform</dt>
              <dd>{inference.landform.replaceAll('_', ' ')}</dd>
              <dt>Expression</dt>
              <dd>
                {SURFACE_LABELS[inference.surface_expression] ?? inference.surface_expression}
              </dd>
              <dt>Elevation</dt>
              <dd>
                {inference.elevation_m != null ? `${inference.elevation_m} m` : 'unknown'}
                {inference.slope_deg != null ? ` · slope ${inference.slope_deg.toFixed(1)}°` : ''}
              </dd>
            </dl>
            {features.length > 0 ? (
              <ul className="feature-list">
                {features.slice(0, 8).map((feature) => (
                  <li key={`${feature.source_record_id}-${feature.feature_type}`}>
                    <a href={feature.url} target="_blank" rel="noreferrer">
                      {FEATURE_LABELS[feature.feature_type] ?? feature.feature_type}
                    </a>
                    <span>{feature.name}</span>
                    <code>{Math.round(feature.distance_m)} m</code>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="hint">
                No heritage feature recorded within 150 m. That is “not recorded”, not proof of
                absence.
              </p>
            )}
          </div>

          <button className="district-open" onClick={() => onOpenDistrict(inference.district_id)}>
            District: {inference.district_name || inference.district_id} →
          </button>
        </>
      )}

      <PreciousSection siteId={site.site_id} base={base} onOpenProvince={onOpenProvince} />

      <SiteHistorySection siteId={site.site_id} base={base} />

      <StewardshipSection siteId={site.site_id} base={base} />

      <div className="source-block">
        <h3>Source records</h3>
        {sources.length === 0 && <p className="hint">Loading source records…</p>}
        <ul>
          {sources.map((link) => (
            <li key={`${link.source_id}:${link.source_record_id}`}>
              <a href={sourceUrl(link)} target="_blank" rel="noreferrer">
                {SOURCE_LABELS[link.source_id] ?? link.source_id}
              </a>
              <code>{link.source_record_id}</code>
            </li>
          ))}
        </ul>
      </div>

      <p className="hint">
        Measured and inferred fields are labelled. See the data notes for the confidence rules.
      </p>
    </section>
  );
}
