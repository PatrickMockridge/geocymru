// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useMemo, useState } from 'react';
import {
  COMMODITIES,
  COMMODITY_LABELS,
  NO_COMMODITY,
  SITE_TYPES,
} from '../lib/data';
import { COMMODITY_UNIVERSE, SITE_TYPE_UNIVERSE } from '../lib/filters';
import type { AlluvialIndex } from '../lib/alluvial';
import type { HistoryThemeIndex } from '../lib/history';
import type { PreciousIndex } from '../lib/precious';
import type { LayerConfig } from '../map/map';
import { commodityLabel, siteTypeLabel } from '../interaction/labels';
import { highlightLabel, legendSections } from '../interaction/legend';
import { useDispatch, useUiState } from '../interaction/runtime';
import { layerVisible } from '../interaction/selectors';
import { LICENCE_URL, SOURCE_CODE_LABEL, SOURCE_CODE_URL } from '../lib/legal';
import { AlluvialCard } from './AlluvialCard';
import { MapLegend } from './MapLegend';
import { ThemeList } from './ThemeList';
import { PreciousList } from './PreciousList';

const BASE = import.meta.env.BASE_URL;

export interface SearchEntry {
  i: string;
  n: string;
  a: string[];
  t: string;
  c: string[];
  r: string;
  y: number | null;
  lat: number | null;
  lon: number | null;
  s?: number;
  st?: string;
  county?: string;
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

function SectionHead({
  title,
  onAll,
  onNone,
  summary,
}: {
  title: string;
  onAll: () => void;
  onNone: () => void;
  summary?: string;
}) {
  return (
    <div className="section-head">
      <h2>{title}</h2>
      <div className="section-actions">
        <button className="link-button" onClick={onAll}>
          All
        </button>
        <button className="link-button" onClick={onNone}>
          None
        </button>
        {summary && <span className="section-count">{summary}</span>}
      </div>
    </div>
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
        {total.toLocaleString()} sites consolidated from MINESCAN, NRW Metal Mines and Wikidata.
        Every site keeps its source records.
      </p>

      <p className="showing">
        Showing <strong>{visibleCount.toLocaleString()}</strong> of{' '}
        {total.toLocaleString()} sites
      </p>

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
          onChange={(event) => dispatch({ type: 'setQuery', value: event.target.value })}
          onFocus={() => setFocused(true)}
          onBlur={(event) => {
            if (!event.currentTarget.parentElement?.contains(event.relatedTarget as Node | null)) {
              setFocused(false);
            }
          }}
          onKeyDown={(event) => {
            if (event.key === 'Escape') setFocused(false);
          }}
        />
        {focused && results.length > 0 && (
          <ul className="search-results" id="search-results" role="listbox">
            {results.map((entry) => (
              <li key={entry.i}>
                <button
                  role="option"
                  aria-selected={false}
                  data-control="sidebar.search-result"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    onPick(entry);
                    dispatch({ type: 'setQuery', value: '' });
                  }}
                >
                  <span>{entry.n}</span>
                  <small>
                    {entry.c.map(commodityLabel).join(', ') || siteTypeLabel(entry.t)}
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

      <ThemeList
        themes={themes}
        selectedTheme={selectedTheme}
        onSelectTheme={onSelectTheme}
      />

      <PreciousList
        index={precious}
        selectedProvince={selectedProvince}
        preciousMode={preciousMode}
        onSelectProvince={onSelectProvince}
        onToggle={onTogglePrecious}
      />

      <AlluvialCard
        index={alluvial}
        enabled={alluvialOn}
        available={alluvialAvailable}
        onToggle={onToggleAlluvial}
      />

      <section>
        <SectionHead
          title="Layers"
          onAll={() => dispatch({ type: 'allLayers' })}
          onNone={() => dispatch({ type: 'noLayers' })}
          summary={`${layersOn}/${genericLayers.length}`}
        />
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
      </section>

      <section>
        <h2>Terrain</h2>
        <label className="check">
          <input
            type="checkbox"
            checked={terrain3d}
            data-control="sidebar.terrain3d"
            onChange={() => dispatch({ type: 'setTerrain3d', value: !terrain3d })}
          />
          3D terrain
        </label>
      </section>

      <section>
        <h2>Target synthesis</h2>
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
      </section>

      <section>
        <h2>Colour sites by</h2>
        <select
          className="select-input"
          aria-label="Colour sites by"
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
      </section>

      <MapLegend
        sections={legendSections({ colourBy, precious: preciousState })}
        geology={legend}
        highlightLabel={highlightLabel(highlight)}
        onClearHighlight={() => dispatch({ type: 'clearHighlight' })}
      />

      <section>
        <SectionHead
          title="Site type"
          onAll={() => dispatch({ type: 'allTypes' })}
          onNone={() => dispatch({ type: 'noTypes' })}
          summary={`${filters.types.length}/${SITE_TYPE_UNIVERSE.length}`}
        />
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
      </section>

      <section>
        <SectionHead
          title="Commodity"
          onAll={() => dispatch({ type: 'allCommodities' })}
          onNone={() => dispatch({ type: 'noCommodities' })}
          summary={`${filters.commodities.length}/${COMMODITY_UNIVERSE.length}`}
        />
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
      </section>

      <section>
        <h2>Corroboration</h2>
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
      </section>

      <section>
        <h2>Data</h2>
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
            <a href={`${BASE}data/precious_provinces.csv`}>Download prospectivity provinces</a>
          </li>
          <li>
            <a href={`${BASE}data/precious_estimates.csv`}>Download modelled production</a>
          </li>
          <li>
            <a href={`${BASE}data/llms.txt`}>Agent data notes</a>
          </li>
        </ul>
      </section>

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
