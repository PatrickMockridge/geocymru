import { useMemo, useState } from 'react';
import {
  COMMODITIES,
  COMMODITY_LABELS,
  NO_COMMODITY,
  SITE_TYPES,
} from '../lib/data';
import { COMMODITY_UNIVERSE, SITE_TYPE_UNIVERSE } from '../lib/filters';
import type { HistoryThemeIndex } from '../lib/history';
import type { PreciousIndex } from '../lib/precious';
import type { LayerConfig } from '../map/map';
import { useMapStore } from '../store';
import { ThemeList } from './ThemeList';
import { PreciousList } from './PreciousList';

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
}

interface SidebarProps {
  total: number;
  visibleCount: number;
  index: SearchEntry[];
  onPick: (entry: SearchEntry) => void;
  onClose: () => void;
  layers: LayerConfig[];
  legend: { period: string; colour: string; count: number }[];
  visibility: Record<string, boolean>;
  onToggleLayer: (id: string) => void;
  colourBy: 'site_type' | 'access_type' | 'depth_class';
  onColourBy: (value: 'site_type' | 'access_type' | 'depth_class') => void;
  themes: HistoryThemeIndex[];
  selectedTheme: string | null;
  onSelectTheme: (themeId: string) => void;
  precious: PreciousIndex | null;
  selectedProvince: string | null;
  preciousMode: boolean;
  onSelectProvince: (provinceId: string) => void;
  onTogglePrecious: () => void;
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
  visibility,
  onToggleLayer,
  colourBy,
  onColourBy,
  themes,
  selectedTheme,
  onSelectTheme,
  precious,
  selectedProvince,
  preciousMode,
  onSelectProvince,
  onTogglePrecious,
}: SidebarProps) {
  const {
    filters,
    query,
    toggleType,
    allTypes,
    noTypes,
    toggleCommodity,
    allCommodities,
    noCommodities,
    setMinSources,
    setQuery,
    resetFilters,
    allLayers,
    noLayers,
  } = useMapStore();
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
  const layersOn = layers.filter(
    (layer) => visibility[layer.id] ?? layer.default === true,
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
          onChange={(event) => setQuery(event.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => window.setTimeout(() => setFocused(false), 150)}
        />
        {focused && results.length > 0 && (
          <ul className="search-results">
            {results.map((entry) => (
              <li key={entry.i}>
                <button
                  onClick={() => {
                    onPick(entry);
                    setQuery('');
                  }}
                >
                  <span>{entry.n}</span>
                  <small>
                    {entry.c.join(', ') || entry.t}
                    {entry.r ? ` · ${entry.r}` : ''}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <button className="filter-reset" onClick={resetFilters}>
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

      <section>
        <SectionHead
          title="Layers"
          onAll={allLayers}
          onNone={noLayers}
          summary={`${layersOn}/${layers.length}`}
        />
        <div className="check-list">
          {layers.map((layer) => (
            <label key={layer.id} className="check">
              <input
                type="checkbox"
                checked={visibility[layer.id] ?? layer.default === true}
                onChange={() => onToggleLayer(layer.id)}
              />
              {layer.title}
            </label>
          ))}
        </div>
        {legend.length > 0 && (visibility.bedrock ?? true) && (
          <ul className="legend">
            {legend.map((item) => (
              <li key={item.period}>
                <span className="swatch" style={{ background: item.colour }} />
                {item.period}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>Colour sites by</h2>
        <select
          className="select-input"
          value={colourBy}
          onChange={(event) =>
            onColourBy(event.target.value as 'site_type' | 'access_type' | 'depth_class')
          }
        >
          <option value="site_type">Site type</option>
          <option value="access_type">Access type</option>
          <option value="depth_class">Depth class</option>
        </select>
      </section>

      <section>
        <SectionHead
          title="Site type"
          onAll={allTypes}
          onNone={noTypes}
          summary={`${filters.types.length}/${SITE_TYPE_UNIVERSE.length}`}
        />
        <div className="check-list">
          {SITE_TYPES.map((type) => (
            <label key={type.id} className="check">
              <input
                type="checkbox"
                checked={filters.types.includes(type.id)}
                onChange={() => toggleType(type.id)}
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
          onAll={allCommodities}
          onNone={noCommodities}
          summary={`${filters.commodities.length}/${COMMODITY_UNIVERSE.length}`}
        />
        <div className="chip-group">
          <h3>Metals</h3>
          <div className="chips">
            {metals.map((commodity) => (
              <button
                key={commodity.id}
                className={`chip ${filters.commodities.includes(commodity.id) ? 'active' : ''}`}
                onClick={() => toggleCommodity(commodity.id)}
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
                onClick={() => toggleCommodity(commodity.id)}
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
              onClick={() => toggleCommodity(NO_COMMODITY)}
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
            onChange={(event) => setMinSources(Number(event.target.value))}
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
            <a href="data/sites.geojson">GeoJSON</a>
          </li>
          <li>
            <a href="data/sites.csv">CSV</a>
          </li>
          <li>
            <a href="data/sites.parquet">Parquet</a>
          </li>
          <li>
            <a href="data/sqlite/geocymru.sqlite">SQLite</a>
          </li>
          <li>
            <a href="data/datapackage.json">Data package</a>
          </li>
          <li>
            <a href="data/history/graph.json">History graph</a>
          </li>
          <li>
            <a href="data/history_edges.csv">History edges</a>
          </li>
          <li>
            <a href="data/site_history.csv">Site history</a>
          </li>
          <li>
            <a href="data/precious/index.json">Precious-metals index</a>
          </li>
          <li>
            <a href="data/precious_provinces.csv">Prospectivity provinces</a>
          </li>
          <li>
            <a href="data/precious_estimates.csv">Modelled production</a>
          </li>
          <li>
            <a href="data/llms.txt">Agent notes</a>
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
      </footer>
    </aside>
  );
}
