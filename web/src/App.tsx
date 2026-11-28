import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { Map as MlMap } from 'maplibre-gl';
import { DetailPanel } from './components/DetailPanel';
import { DistrictPanel } from './components/DistrictPanel';
import { EntityPanel } from './components/EntityPanel';
import { Sidebar, type SearchEntry } from './components/Sidebar';
import { ThemePanel } from './components/ThemePanel';
import { PreciousPanel } from './components/PreciousPanel';
import type { LegendItem, SiteFeature } from './lib/data';
import { siteMatches } from './lib/filters';
import { loadHistoryIndex, themeSlug, type HistoryThemeIndex } from './lib/history';
import { loadPreciousIndex, normalizeUnitId, preciousSlug, type PreciousIndex } from './lib/precious';
import { parseUrl, toSearchParams } from './lib/urlState';
import {
  applyFilters,
  clearHistoryFocus,
  clearPreciousFocus,
  createMap,
  flyToHistoryStop,
  flyToSite,
  focusPreciousProvince,
  focusSiteOnMap,
  preciousLayersReady,
  setHistoryFocus,
  setPreciousVisibility,
  setLayerVisibility as setMapLayerVisibility,
  setSiteColour,
  type HistoryFocusPoint,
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
  const [themes, setThemes] = useState<HistoryThemeIndex[]>([]);
  const [precious, setPrecious] = useState<PreciousIndex | null>(null);
  const [view, setView] = useState({ z: initial.z, lat: initial.lat, lon: initial.lon });
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const [preciousReady, setPreciousReady] = useState(0);
  const focusHydrated = useRef(false);
  const locating = useRef(false);

  const {
    filters,
    query,
    selected,
    selectedDistrict,
    selectedTheme,
    selectedEntity,
    selectedProvince,
    preciousMode,
    themeStop,
    colourBy,
    select,
    selectDistrict,
    selectTheme,
    selectEntity,
    selectProvince,
    setPreciousMode,
    setThemeStop,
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
    loadHistoryIndex(BASE).then(setThemes).catch(() => setThemes([]));
    loadPreciousIndex(BASE).then(setPrecious).catch(() => setPrecious(null));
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
      (provinceId) => {
        selectProvince(provinceId);
        setSidebarOpen(false);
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
      district: selectedDistrict,
      theme: selectedTheme ? themeSlug(selectedTheme) : null,
      entity: selectedEntity,
      province: selectedProvince ? preciousSlug(selectedProvince) : null,
      stop: selectedTheme ? themeStop : null,
    };
    const search = toSearchParams(state);
    window.history.replaceState(null, '', `${window.location.pathname}?${search}`);
  }, [
    view,
    filters,
    layerVisibility,
    layers,
    query,
    selected,
    selectedDistrict,
    selectedTheme,
    selectedEntity,
    selectedProvince,
    preciousMode,
    themeStop,
  ]);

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

  useEffect(() => {
    if (focusHydrated.current) return;
    if (initial.theme) {
      if (!themes.length) return;
      const theme = themes.find(
        (item) => item.id === initial.theme || themeSlug(item.id) === initial.theme,
      );
      if (theme) selectTheme(theme.id, initial.stop ?? 0);
      focusHydrated.current = true;
      return;
    }
    if (initial.entity) {
      selectEntity(initial.entity);
      focusHydrated.current = true;
      return;
    }
    if (initial.province) {
      if (!precious) return;
      const wanted = normalizeUnitId(initial.province);
      const province = precious.units.find(
        (item) => normalizeUnitId(item.id) === wanted || preciousSlug(item.id) === initial.province,
      );
      if (province) {
        selectProvince(province.id);
        focusHydrated.current = true;
      }
      return;
    }
    if (!index.length) return;
    if (initial.site) {
      const entry = index.find((item) => item.i === initial.site);
      if (entry) select(entryToSite(entry));
      focusHydrated.current = true;
      return;
    }
    if (initial.district) selectDistrict(initial.district);
    focusHydrated.current = true;
  }, [
    index,
    themes,
    precious,
    initial,
    entryToSite,
    select,
    selectDistrict,
    selectTheme,
    selectEntity,
  ]);

  const openSiteById = useCallback(
    (siteId: string) => {
      const entry = index.find((item) => item.i === siteId);
      if (!entry) return;
      select(entryToSite(entry));
    },
    [index, entryToSite, select],
  );

  const locateSiteById = useCallback(
    (siteId: string) => {
      const entry = index.find((item) => item.i === siteId);
      if (!entry) return;
      const site = entryToSite(entry);
      locating.current = true;
      select(site);
      if (map) focusSiteOnMap(map, site);
    },
    [index, entryToSite, map, select],
  );

  const locateHistoryStop = useCallback(
    (points: HistoryFocusPoint[], siteIds: string[], activeIndex: number) => {
      if (!map) return;
      const point = points.find((item) => item.index === activeIndex) ?? points[0];
      if (!point) return;
      setHistoryFocus(map, points, siteIds, activeIndex);
      flyToHistoryStop(map, point, point.zoom ?? 12);
    },
    [map],
  );

  const locateProvince = useCallback(
    (provinceId: string) => {
      if (map) focusPreciousProvince(map, provinceId);
    },
    [map],
  );

  useEffect(() => {
    if (!map) return;
    if (locating.current) {
      locating.current = false;
      return;
    }
    clearHistoryFocus(map);
  }, [map, selected, selectedDistrict, selectedTheme, selectedEntity, selectedProvince]);

  useEffect(() => {
    if (!map) return;
    void preciousLayersReady.then(() => setPreciousReady((value) => value + 1));
  }, [map]);

  useEffect(() => {
    if (!map) return;
    if (!preciousMode) {
      clearPreciousFocus(map);
      return;
    }
    setPreciousVisibility(map, true, selectedProvince);
  }, [map, preciousMode, selectedProvince, preciousReady]);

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
          themes={themes}
          selectedTheme={selectedTheme}
          onSelectTheme={(themeId) => {
            selectTheme(themeId, 0);
            setSidebarOpen(false);
          }}
          precious={precious}
          selectedProvince={selectedProvince}
          preciousMode={preciousMode}
          onSelectProvince={(provinceId) => {
            selectProvince(provinceId);
            setSidebarOpen(false);
          }}
          onTogglePrecious={() => setPreciousMode(!preciousMode)}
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
            onOpenTheme={(themeId) => selectTheme(themeId, 0)}
            onOpenEntity={selectEntity}
            onOpenProvince={(provinceId) => selectProvince(provinceId)}
          />
        )}
        {selectedDistrict && (
          <DistrictPanel
            districtId={selectedDistrict}
            base={BASE}
            onClose={() => selectDistrict(null)}
            onOpenTheme={(themeId) => selectTheme(themeId, 0)}
          />
        )}
        {selectedTheme && (
          <ThemePanel
            themeId={selectedTheme}
            base={BASE}
            activeStop={themeStop}
            onClose={() => selectTheme(null)}
            onChangeStop={setThemeStop}
            onOpenSite={openSiteById}
            onOpenEntity={selectEntity}
            onLocateStop={locateHistoryStop}
            onLocateSite={locateSiteById}
          />
        )}
        {selectedProvince && (
          <PreciousPanel
            provinceId={selectedProvince}
            base={BASE}
            onClose={() => selectProvince(null)}
            onOpenSite={openSiteById}
            onOpenTheme={(themeId) => selectTheme(themeId, 0)}
            onLocateProvince={locateProvince}
          />
        )}
        {selectedEntity && (
          <EntityPanel
            entityId={selectedEntity}
            base={BASE}
            onClose={() => selectEntity(null)}
            onOpenSite={openSiteById}
            onLocateSite={locateSiteById}
            onOpenTheme={(themeId) => selectTheme(themeId, 0)}
            onOpenEntity={selectEntity}
          />
        )}
      </main>
    </div>
  );
}
