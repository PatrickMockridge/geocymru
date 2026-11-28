import { useEffect, useMemo, useRef, useState } from 'react';
import type { Map as MlMap } from 'maplibre-gl';
import { DetailPanel } from './components/DetailPanel';
import { DistrictPanel } from './components/DistrictPanel';
import { Sidebar, type SearchEntry } from './components/Sidebar';
import type { LegendItem, SiteFeature } from './lib/data';
import { siteMatches } from './lib/filters';
import { parseUrl, toSearchParams } from './lib/urlState';
import {
  applyFilters,
  createMap,
  flyToSite,
  setLayerVisibility as setMapLayerVisibility,
  setSiteColour,
  type LayerConfig,
} from './map/map';
import { useMapStore } from './store';

const BASE = import.meta.env.BASE_URL;

export default function App() {
  const initial = useRef(parseUrl(window.location.search)).current;
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MlMap | null>(null);
  const [index, setIndex] = useState<SearchEntry[]>([]);
  const [layers, setLayers] = useState<LayerConfig[]>([]);
  const [legend, setLegend] = useState<LegendItem[]>([]);
  const [view, setView] = useState({ z: initial.z, lat: initial.lat, lon: initial.lon });
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);

  const {
    filters,
    query,
    selected,
    selectedDistrict,
    colourBy,
    select,
    selectDistrict,
    hydrateFromUrl,
    layerVisibility,
    toggleLayer,
    setLayerDefaults,
    setColourBy,
  } = useMapStore();

  useEffect(() => {
    hydrateFromUrl({
      types: initial.types,
      commodities: initial.commodities,
      minSources: initial.minSources,
      query: initial.query,
      layers: initial.layers,
    });
    setHydrated(true);
    fetch(`${BASE}data/search-index.json`)
      .then((response) => response.json())
      .then((rows: SearchEntry[]) => setIndex(rows))
      .catch(() => setIndex([]));
    fetch(`${BASE}data/geology_legend.json`)
      .then((response) => (response.ok ? response.json() : []))
      .then((rows: LegendItem[]) => setLegend(rows))
      .catch(() => setLegend([]));
  }, [hydrateFromUrl, initial]);

  useEffect(() => {
    if (!container.current) return;
    let disposed = false;
    let created: MlMap | null = null;
    createMap(
      container.current,
      BASE,
      initial,
      (site) => {
        select(site);
        if (site) selectDistrict(null);
      },
      (districtId) => {
        select(null);
        selectDistrict(districtId);
      },
    ).then(({ map: instance, layers: configs }) => {
        if (disposed) {
          instance.remove();
          return;
        }
        created = instance;
        setMap(instance);
        setLayers(configs);
        setLayerDefaults(configs);
        const onMove = () => {
          const center = instance.getCenter();
          setView({ z: instance.getZoom(), lat: center.lat, lon: center.lng });
        };
        instance.on('moveend', onMove);
      },
    );
    return () => {
      disposed = true;
      created?.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initial]);

  useEffect(() => {
    if (map && hydrated) applyFilters(map, filters);
  }, [map, hydrated, filters]);

  useEffect(() => {
    if (map) setSiteColour(map, colourBy);
  }, [map, colourBy]);

  useEffect(() => {
    if (!map) return;
    for (const layer of layers) {
      const visible = layerVisibility[layer.id] ?? layer.default === true;
      setMapLayerVisibility(map, layer.id, visible);
    }
  }, [map, layers, layerVisibility]);

  useEffect(() => {
    if (!layers.length) return;
    const state = {
      z: view.z,
      lat: view.lat,
      lon: view.lon,
      types: filters.types,
      commodities: filters.commodities,
      minSources: filters.minSources,
      layers: layerVisibility,
      query,
      site: selected?.site_id ?? null,
    };
    const search = toSearchParams(state);
    window.history.replaceState(null, '', `${window.location.pathname}?${search}`);
  }, [view, filters, layerVisibility, layers, query, selected]);

  const visibleCount = useMemo(
    () =>
      index.filter((entry) =>
        siteMatches(
          {
            site_type: entry.t,
            commodities: entry.c,
            n_sources: entry.s ?? 1,
          },
          filters,
        ),
      ).length,
    [index, filters],
  );

  const entryToSite = useMemo(
    () => (entry: SearchEntry): SiteFeature => ({
      site_id: entry.i,
      name: entry.n,
      site_type: entry.t,
      status: entry.st ?? 'unknown',
      commodities: entry.c,
      aliases: entry.a,
      region: entry.r,
      county: '',
      geology: '',
      geologyCode: '',
      first_year: entry.y ?? 0,
      last_year: 0,
      n_sources: entry.s ?? 1,
      confidence: entry.s && entry.s > 1 ? 0.9 : 0.6,
      lat: entry.lat ?? initial.lat,
      lon: entry.lon ?? initial.lon,
    }),
    [initial.lat, initial.lon],
  );

  const onPick = (entry: SearchEntry) => {
    const site = entryToSite(entry);
    select(site);
    if (map && entry.lat != null && entry.lon != null) flyToSite(map, site);
    setSidebarOpen(false);
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">▲</span>
          <div>
            <strong>GeoCymru</strong>
            <span className="brand-sub">Mines, quarries and bedrock · open data</span>
          </div>
        </div>
        <div className="topbar-actions">
          <button className="ghost-button mobile-only" onClick={() => setSidebarOpen(true)}>
            Filters
          </button>
          <a className="ghost-button" href="data/llms.txt">
            For agents
          </a>
        </div>
      </header>

      <div className={`sidebar-shell ${sidebarOpen ? 'open' : ''}`}>
        <Sidebar
          total={index.length}
          visibleCount={visibleCount}
          index={index}
          onPick={onPick}
          onClose={() => setSidebarOpen(false)}
          layers={layers}
          legend={legend}
          visibility={layerVisibility}
          onToggleLayer={toggleLayer}
          colourBy={colourBy}
          onColourBy={setColourBy}
        />
      </div>

      <main className="map-wrap">
        <div ref={container} className="map" />
        {selected && (
          <DetailPanel
            site={selected}
            base={BASE}
            onClose={() => select(null)}
            onOpenDistrict={(districtId) => {
              select(null);
              selectDistrict(districtId);
            }}
          />
        )}
        {selectedDistrict && (
          <DistrictPanel
            districtId={selectedDistrict}
            base={BASE}
            onClose={() => selectDistrict(null)}
          />
        )}
      </main>
    </div>
  );
}
