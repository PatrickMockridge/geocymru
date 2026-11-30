// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useMemo, useState, type ReactNode } from 'react';
import {
  COMMODITIES,
  COMMODITY_LABELS,
  NO_COMMODITY,
  SITE_TYPES,
  SOURCE_LABELS,
} from '../lib/data';
import {
  COMMODITY_UNIVERSE,
  DISTRICT_UNIVERSE,
  SITE_SOURCE_UNIVERSE,
  SITE_TYPE_UNIVERSE,
} from '../lib/filters';
import type { AlluvialIndex } from '../lib/alluvial';
import type { GuideIndexEntry } from '../lib/guides';
import type { HistoryThemeIndex } from '../lib/history';
import type { PreciousIndex } from '../lib/precious';
import type { LayerConfig } from '../map/map';
import { commodityLabel, humanise, siteTypeLabel } from '../interaction/labels';
import { highlightLabel, legendSections } from '../interaction/legend';
import { useDispatch, useUiState } from '../interaction/runtime';
import { layerVisible } from '../interaction/selectors';
import { LICENCE_URL, SOURCE_CODE_LABEL, SOURCE_CODE_URL } from '../lib/legal';
import { AlluvialCard } from './AlluvialCard';
import { MapLegend } from './MapLegend';
import { GuideList } from './GuideList';
import { ThemeList } from './ThemeList';
import { PreciousList } from './PreciousList';

const BASE = import.meta.env.BASE_URL;

export interface SearchEntry {
  i: string;
  n: string;
  a: string[];
  t: string;
  c: string[];
  cs?: string[];
  co?: string[];
  ci?: string[];
  r: string;
  y: number | null;
  lat: number | null;
  lon: number | null;
  s?: number;
  st?: string;
  county?: string;
  district_id?: string;
  source_ids?: string[];
  geology?: string;
  geology_code?: string;
  last_year?: number | null;
  confidence?: number | null;
}

interface SidebarProps {
  total: number;
  visibleCount: number;
  index: SearchEntry[];
  onPick: (entry: SearchEntry) => void;
  onClose: () => void;
  layers: LayerConfig[];
  legend: { period: string; colour: string; count: number }[];
  themes: HistoryThemeIndex[];
  guides: readonly GuideIndexEntry[];
  guidesReady: boolean;
  selectedGuide: string | null;
  selectedTheme: string | null;
  onSelectTheme: (themeId: string) => void;
  precious: PreciousIndex | null;
  selectedProvince: string | null;
  preciousMode: boolean;
  onSelectProvince: (provinceId: string) => void;
  onTogglePrecious: () => void;
  alluvial: AlluvialIndex | null;
  alluvialOn: boolean;
  alluvialAvailable: boolean;
  onToggleAlluvial: () => void;
}

function searchCommodityText(entry: SearchEntry): string {
  const stated = (entry.cs ?? []).map(commodityLabel);
  const observed = (entry.co ?? []).map((code) => `${commodityLabel(code)} · observed`);
  const inferred = (entry.ci ?? []).map((code) => `${commodityLabel(code)} · inferred`);
  const all = [...stated, ...observed, ...inferred];
  return all.length > 0 ? all.join(', ') : siteTypeLabel(entry.t);
}

function SidebarSection({
  title,
  summary,
  onAll,
  onNone,
  defaultOpen = false,
  children,
}: {
  title: string;
  summary?: string;
  onAll?: () => void;
  onNone?: () => void;
  defaultOpen?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="sidebar-section" open={defaultOpen}>
      <summary>
        <span className="sidebar-section-title">{title}</span>
        {summary && <span className="section-count">{summary}</span>}
        {(onAll || onNone) && (
          <span className="section-actions" onClick={(event) => event.stopPropagation()}>
            {onAll && (
              <button
                className="link-button"
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  onAll();
                }}
              >
                All
              </button>
            )}
            {onNone && (
              <button
                className="link-button"
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  onNone();
                }}
              >
                None
              </button>
            )}
          </span>
        )}
      </summary>
      <div className="sidebar-section-body">{children}</div>
    </details>
  );
}

export function Sidebar({
  total,
  visibleCount,
  index,
  onPick,
  onClose,
  layers,
  legend,
  themes,
  guides,
  guidesReady,
  selectedGuide,
  selectedTheme,
  onSelectTheme,
  precious,
  selectedProvince,
  preciousMode,
  onSelectProvince,
  onTogglePrecious,
  alluvial,
  alluvialOn,
  alluvialAvailable,
  onToggleAlluvial,
}: SidebarProps) {
  const filters = useUiState((value) => value.filters);
  const query = useUiState((value) => value.query);
  const visibility = useUiState((value) => value.layers.visibility);
  const defaults = useUiState((value) => value.layers.defaults);
  const colourBy = useUiState((value) => value.colourBy);
  const preciousState = useUiState((value) => value.precious);
  const terrain3d = useUiState((value) => value.terrain3d);
  const synthesis = useUiState((value) => value.synthesis);
  const highlight = useUiState((value) => value.highlight);
  const dispatch = useDispatch();
  const [focused, setFocused] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);

  const results = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return [];
    return index
      .filter((entry) => {
        const haystack = [entry.n, ...entry.a, entry.r, ...entry.c];
        return haystack.some((value) => String(value ?? '').toLowerCase().includes(needle));
      })
      .slice(0, 8);
  }, [index, query]);

  const metals = COMMODITIES.filter((commodity) => commodity.group === 'metal');
  const industrial = COMMODITIES.filter((commodity) => commodity.group === 'industrial');
  const genericLayers = layers.filter((layer) => layer.id !== 'alluvial_gold');
  const layersOn = genericLayers.filter((layer) =>
    layerVisible(visibility, defaults, layer.id, layer.default === true),
  ).length;
  const activeFilters: string[] = [];
  if (filters.types.length < SITE_TYPE_UNIVERSE.length) {
    activeFilters.push(`${filters.types.length} site type${filters.types.length === 1 ? '' : 's'}`);
  }
  if (filters.commodities.length < COMMODITY_UNIVERSE.length) {
    activeFilters.push(
      `${filters.commodities.length} commodit${filters.commodities.length === 1 ? 'y' : 'ies'}`,
    );
  }
  if (filters.minSources > 1) activeFilters.push(`${filters.minSources}+ sources`);
  if (filters.districts.length < DISTRICT_UNIVERSE.length) {
    activeFilters.push(`${filters.districts.length} district${filters.districts.length === 1 ? '' : 's'}`);
  }
  if (filters.sources.length < SITE_SOURCE_UNIVERSE.length) {
    activeFilters.push(`${filters.sources.length} source${filters.sources.length === 1 ? '' : 's'}`);
  }
  if (filters.yearMin > 0 || filters.yearMax < 9999) {
    activeFilters.push(`${filters.yearMin || '…'}–${filters.yearMax === 9999 ? '…' : filters.yearMax}`);
  }
  if (filters.minConfidence > 0) {
    activeFilters.push(`confidence ≥ ${Math.round(filters.minConfidence * 100)}%`);
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-head">
        <div>
          <p className="eyebrow">Wales · open geodata</p>
          <h1>Mines &amp; geology</h1>
        </div>
        <button className="icon-button mobile-only" onClick={onClose} aria-label="Close filters">
          ×
        </button>
      </div>

      <p className="lede">
        One register of {total.toLocaleString()} mine, quarry and working sites, with per-site
        host rock, inferred underground and structural models, alluvial gold screening and
        gold/silver reporting units. Every statement keeps its source record.
      </p>

      <p className="showing">
        Showing <strong>{visibleCount.toLocaleString()}</strong> of{' '}
        {total.toLocaleString()} sites
      </p>
      {activeFilters.length > 0 && (
        <p className="active-filters">Active: {activeFilters.join(' · ')}</p>
      )}

      <div className="search-wrap">
        <label className="field-label" htmlFor="site-search">
          Search
        </label>
        <input
          id="site-search"
          className="search-input"
          placeholder="Dolaucothi, slate, Dolgellau…"
          value={query}
          role="combobox"
          aria-expanded={focused}
          aria-controls="search-results"
          aria-autocomplete="list"
          aria-activedescendant={
            activeIndex >= 0 && results[activeIndex]
              ? `search-result-${activeIndex}`
              : undefined
          }
          onChange={(event) => {
            setActiveIndex(-1);
            dispatch({ type: 'setQuery', value: event.target.value });
          }}
          onFocus={() => setFocused(true)}
          onBlur={(event) => {
            if (!event.currentTarget.parentElement?.contains(event.relatedTarget as Node | null)) {
              setFocused(false);
            }
          }}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              setFocused(false);
              setActiveIndex(-1);
              return;
            }
            if (event.key === 'ArrowDown' && results.length > 0) {
              event.preventDefault();
              setActiveIndex((current) => (current + 1) % results.length);
              return;
            }
            if (event.key === 'ArrowUp' && results.length > 0) {
              event.preventDefault();
              setActiveIndex(
                (current) => (current <= 0 ? results.length - 1 : current - 1),
              );
              return;
            }
            if (event.key === 'Enter' && activeIndex >= 0 && results[activeIndex]) {
              event.preventDefault();
              onPick(results[activeIndex]);
              dispatch({ type: 'setQuery', value: '' });
              setActiveIndex(-1);
            }
          }}
        />
        {focused && results.length > 0 && (
          <ul className="search-results" id="search-results" role="listbox">
            {results.map((entry) => (
              <li key={entry.i}>
                <button
                  id={`search-result-${results.indexOf(entry)}`}
                  role="option"
                  aria-selected={results.indexOf(entry) === activeIndex}
                  data-control="sidebar.search-result"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    onPick(entry);
                    dispatch({ type: 'setQuery', value: '' });
                  }}
                >
                  <span>{entry.n}</span>
                  <small>
                    {searchCommodityText(entry)}
                    {entry.r ? ` · ${entry.r}` : ''}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <button
        className="filter-reset"
        onClick={() => dispatch({ type: 'resetFilters' })}
      >
        Reset filters · show all
      </button>

      <SidebarSection
        title="Layers"
        onAll={() => dispatch({ type: 'allLayers' })}
        onNone={() => dispatch({ type: 'noLayers' })}
        summary={`${layersOn}/${genericLayers.length}`}
        defaultOpen
      >
        <div className="check-list">
          {genericLayers.map((layer) => (
            <label key={layer.id} className="check">
              <input
                type="checkbox"
                checked={layerVisible(
                  visibility,
                  defaults,
                  layer.id,
                  layer.default === true,
                )}
                data-control="sidebar.layer"
                onChange={() => dispatch({ type: 'toggleLayer', id: layer.id })}
              />
              {layer.title}
            </label>
          ))}
        </div>
      </SidebarSection>

      <SidebarSection
        title="Map legend"
        summary={`Colour: ${colourBy.replaceAll('_', ' ')}`}
      >
        <label className="field-label" htmlFor="colour-by">
          Colour sites by
        </label>
        <select
          id="colour-by"
          className="select-input"
          data-control="sidebar.colour"
          value={colourBy}
          onChange={(event) =>
            dispatch({
              type: 'setColourBy',
              value: event.target.value as 'site_type' | 'access_type' | 'depth_class',
            })
          }
        >
          <option value="site_type">Site type</option>
          <option value="access_type">Access type</option>
          <option value="depth_class">Depth class</option>
        </select>
        <p className="hint">The legend below follows this choice.</p>
        <MapLegend
          sections={legendSections({
            colourBy,
            precious: preciousState,
            synthesis,
            visibleLayers: genericLayers
              .filter((layer) =>
                layerVisible(visibility, defaults, layer.id, layer.default === true),
              )
              .map((layer) => layer.id),
          })}
          geology={legend}
          highlightLabel={highlightLabel(highlight)}
          onClearHighlight={() => dispatch({ type: 'clearHighlight' })}
        />
      </SidebarSection>

      <SidebarSection
        title="Gold & silver"
        summary={precious ? `${precious.counts.units} units` : undefined}
      >
        <PreciousList
          index={precious}
          selectedProvince={selectedProvince}
          preciousMode={preciousMode}
          onSelectProvince={onSelectProvince}
          onToggle={onTogglePrecious}
        />
        <div className="sidebar-subsection">
          <h3>
            Alluvial gold
            {alluvial && (
              <span className="section-count">{alluvial.counts.reaches} reaches</span>
            )}
          </h3>
          <AlluvialCard
            index={alluvial}
            enabled={alluvialOn}
            available={alluvialAvailable}
            onToggle={onToggleAlluvial}
          />
        </div>
      </SidebarSection>

      <SidebarSection title="Guided tours" summary={`${guides.length} guides`}>
        <GuideList
          guides={guides}
          selectedGuide={selectedGuide}
          disabled={!guidesReady}
          onOpen={onClose}
        />
      </SidebarSection>

      <SidebarSection title="Mining history" summary={`${themes.length} themes`}>
        <ThemeList
          themes={themes}
          selectedTheme={selectedTheme}
          onSelectTheme={onSelectTheme}
        />
      </SidebarSection>

      <SidebarSection title="Terrain">
        <label className="check">
          <input
            type="checkbox"
            checked={terrain3d}
            data-control="sidebar.terrain3d"
            onChange={() => dispatch({ type: 'setTerrain3d', value: !terrain3d })}
          />
          3D terrain
        </label>
      </SidebarSection>

      <SidebarSection title="Target synthesis">
        <div className="button-row">
          <button
            className={synthesis === 'gold' ? 'pill active' : 'pill'}
            data-control="sidebar.synthesis-gold"
            onClick={() =>
              dispatch({ type: 'setSynthesis', value: synthesis === 'gold' ? 'off' : 'gold' })
            }
          >
            Gold
          </button>
          <button
            className={synthesis === 'silver' ? 'pill active' : 'pill'}
            data-control="sidebar.synthesis-silver"
            onClick={() =>
              dispatch({ type: 'setSynthesis', value: synthesis === 'silver' ? 'off' : 'silver' })
            }
          >
            Silver
          </button>
        </div>
      </SidebarSection>

      <SidebarSection
        title="Site type"
        onAll={() => dispatch({ type: 'allTypes' })}
        onNone={() => dispatch({ type: 'noTypes' })}
        summary={`${filters.types.length}/${SITE_TYPE_UNIVERSE.length}`}
      >
        <div className="check-list">
          {SITE_TYPES.map((type) => (
            <label key={type.id} className="check">
              <input
                type="checkbox"
                checked={filters.types.includes(type.id)}
                data-control="sidebar.filter-type"
                onChange={() => dispatch({ type: 'toggleType', value: type.id })}
              />
              <span className="dot" style={{ background: type.colour }} />
              {type.label}
            </label>
          ))}
        </div>
      </SidebarSection>

      <SidebarSection
        title="Commodity"
        onAll={() => dispatch({ type: 'allCommodities' })}
        onNone={() => dispatch({ type: 'noCommodities' })}
        summary={`${filters.commodities.length}/${COMMODITY_UNIVERSE.length}`}
      >
        <div className="chip-group">
          <h3>Metals</h3>
          <div className="chips">
            {metals.map((commodity) => (
              <button
                key={commodity.id}
                className={`chip ${filters.commodities.includes(commodity.id) ? 'active' : ''}`}
                aria-pressed={filters.commodities.includes(commodity.id)}
                data-control="sidebar.filter-commodity"
                onClick={() => dispatch({ type: 'toggleCommodity', value: commodity.id })}
              >
                {commodity.label}
              </button>
            ))}
          </div>
        </div>
        <div className="chip-group">
          <h3>Industrial minerals</h3>
          <div className="chips">
            {industrial.map((commodity) => (
              <button
                key={commodity.id}
                className={`chip ${filters.commodities.includes(commodity.id) ? 'active' : ''}`}
                aria-pressed={filters.commodities.includes(commodity.id)}
                data-control="sidebar.filter-commodity"
                onClick={() => dispatch({ type: 'toggleCommodity', value: commodity.id })}
              >
                {commodity.label}
              </button>
            ))}
          </div>
        </div>
        <div className="chip-group">
          <h3>Unresolved</h3>
          <div className="chips">
            <button
              className={`chip chip-none ${
                filters.commodities.includes(NO_COMMODITY) ? 'active' : ''
              }`}
              aria-pressed={filters.commodities.includes(NO_COMMODITY)}
              onClick={() => dispatch({ type: 'toggleCommodity', value: NO_COMMODITY })}
            >
              {COMMODITY_LABELS[NO_COMMODITY]}
            </button>
          </div>
        </div>
      </SidebarSection>

      <SidebarSection title="Corroboration">
        <label className="range-row">
          <input
            type="range"
            min={1}
            max={3}
            step={1}
            value={filters.minSources}
            data-control="sidebar.min-sources"
            onChange={(event) =>
              dispatch({ type: 'setMinSources', value: Number(event.target.value) })
            }
          />
          <span>{filters.minSources === 1 ? 'any source' : `${filters.minSources}+ sources`}</span>
        </label>
        <p className="hint">
          Two or more independent sources is a strong signal that a site is real and correctly
          placed.
        </p>
      </SidebarSection>

      <SidebarSection
        title="District"
        onAll={() => dispatch({ type: 'allDistricts' })}
        onNone={() => dispatch({ type: 'noDistricts' })}
        summary={`${filters.districts.length}/${DISTRICT_UNIVERSE.length}`}
      >
        <details className="filter-details">
          <summary>Choose districts</summary>
          <div className="check-list">
            {DISTRICT_UNIVERSE.map((district) => (
              <label key={district} className="check">
                <input
                  type="checkbox"
                  checked={filters.districts.includes(district)}
                  data-control="sidebar.filter-district"
                  onChange={() => dispatch({ type: 'toggleDistrict', value: district })}
                />
                {humanise(district)}
              </label>
            ))}
          </div>
        </details>
      </SidebarSection>

      <SidebarSection title="Period">
        <div className="range-row">
          <input
            type="number"
            className="select-input"
            aria-label="Earliest year"
            data-control="sidebar.year-min"
            min={0}
            max={9999}
            value={filters.yearMin}
            onChange={(event) =>
              dispatch({
                type: 'setYearRange',
                min: Number(event.target.value),
                max: filters.yearMax,
              })
            }
          />
          <span>to</span>
          <input
            type="number"
            className="select-input"
            aria-label="Latest year"
            data-control="sidebar.year-max"
            min={0}
            max={9999}
            value={filters.yearMax}
            onChange={(event) =>
              dispatch({
                type: 'setYearRange',
                min: filters.yearMin,
                max: Number(event.target.value),
              })
            }
          />
        </div>
        <p className="hint">Sites with no recorded date pass only while the range is open.</p>
      </SidebarSection>

      <SidebarSection
        title="Sources"
        onAll={() => dispatch({ type: 'allSources' })}
        onNone={() => dispatch({ type: 'noSources' })}
        summary={`${filters.sources.length}/${SITE_SOURCE_UNIVERSE.length}`}
      >
        <div className="check-list">
          {SITE_SOURCE_UNIVERSE.map((source) => (
            <label key={source} className="check">
              <input
                type="checkbox"
                checked={filters.sources.includes(source)}
                data-control="sidebar.filter-source"
                onChange={() => dispatch({ type: 'toggleSource', value: source })}
              />
              {SOURCE_LABELS[source] ?? humanise(source)}
            </label>
          ))}
        </div>
      </SidebarSection>

      <SidebarSection title="Minimum confidence">
        <label className="range-row">
          <input
            type="range"
            min={0}
            max={0.8}
            step={0.05}
            value={filters.minConfidence}
            data-control="sidebar.min-confidence"
            onChange={(event) =>
              dispatch({ type: 'setMinConfidence', value: Number(event.target.value) })
            }
          />
          <span>{Math.round(filters.minConfidence * 100)}%</span>
        </label>
      </SidebarSection>

      <SidebarSection title="Data" summary="Downloads">
        <ul className="data-links">
          <li>
            <a href={`${BASE}data/sites.geojson`}>Download GeoJSON</a>
          </li>
          <li>
            <a href={`${BASE}data/sites.csv`}>Download CSV</a>
          </li>
          <li>
            <a href={`${BASE}data/sites.parquet`}>Download Parquet</a>
          </li>
          <li>
            <a href={`${BASE}data/sqlite/geocymru.sqlite`}>Download SQLite</a>
          </li>
          <li>
            <a href={`${BASE}data/datapackage.json`}>Download data package</a>
          </li>
          <li>
            <a href={`${BASE}data/history/graph.json`}>Download history graph</a>
          </li>
          <li>
            <a href={`${BASE}data/history_edges.csv`}>Download history edges</a>
          </li>
          <li>
            <a href={`${BASE}data/site_history.csv`}>Download site history</a>
          </li>
          <li>
            <a href={`${BASE}data/precious/index.json`}>Download precious-metals index</a>
          </li>
          <li>
            <a href={`${BASE}data/precious/targets.geojson`}>Download synthesis targets</a>
          </li>
          <li>
            <a href={`${BASE}data/precious_estimates.csv`}>Download modelled production</a>
          </li>
          <li>
            <a href={`${BASE}data/llms.txt`}>Agent data notes</a>
          </li>
        </ul>
      </SidebarSection>

      <footer className="sidebar-footer">
        <p>
          Mines: Natural Resources Wales (OGL). Coordinates WGS84. National Grid references are
          retained in the downloads.
        </p>
        <p>
          Not included: disused coal tips (restricted to personal viewing), Mindat localities, BGS
          1:50k and BritPits (premium).
        </p>
        <p>
          Code:{' '}
          <a href={SOURCE_CODE_URL} data-control="footer.source-code">
            {SOURCE_CODE_LABEL}
          </a>{' '}
          · <a href={LICENCE_URL}>Licence</a> ·{' '}
          <a href={`${BASE}data/licences.json`}>Data licences</a>
        </p>
      </footer>
    </aside>
  );
}
