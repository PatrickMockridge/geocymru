// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useMemo, useRef, useState } from 'react';
import type { Map as MlMap } from 'maplibre-gl';
import { AssetPanel } from './components/AssetPanel';
import { DetailPanel } from './components/DetailPanel';
import { DistrictPanel } from './components/DistrictPanel';
import { EntityPanel } from './components/EntityPanel';
import { GuideMenu } from './components/GuideMenu';
import { GuidePanel } from './components/GuidePanel';
import { OrgPanel } from './components/OrgPanel';
import { PinChoicePanel } from './components/PinChoicePanel';
import { ReachPanel } from './components/ReachPanel';
import { Sidebar, type SearchEntry } from './components/Sidebar';
import { StopPanel } from './components/StopPanel';
import { ThemePanel } from './components/ThemePanel';
import { PreciousPanel } from './components/PreciousPanel';
import { loadAlluvial, type AlluvialIndex, type AlluvialReach } from './lib/alluvial';
import type { LegendItem } from './lib/data';
import { siteMatches } from './lib/filters';
import { loadGuideIndex, type GuideIndexEntry } from './lib/guides';
import { loadHistoryIndex, themeSlug, type HistoryThemeIndex } from './lib/history';
import {
  loadPreciousIndex,
  normalizeUnitId,
  preciousSlug,
  type PreciousIndex,
} from './lib/precious';
import {
  loadTenureIndex,
  tenureSlug,
  type TenureAsset,
  type TenureOrganisation,
} from './lib/tenure';
import { parseUrl } from './interaction/url';
import type { Bounds, Lookups } from './interaction/model';
import { layerVisible, siteFromSearchEntry } from './interaction/selectors';
import {
  browserUrlPort,
  setInteractionPorts,
  useDispatch,
  useUiStore,
} from './interaction/runtime';
import {
  createMap,
  preciousLayersReady,
  type LayerConfig,
  type MapController,
} from './map/map';

const BASE = import.meta.env.BASE_URL;

export default function App() {
  const initial = useRef(parseUrl(window.location.search)).current;
  const state = useUiStore();
  const dispatch = useDispatch();
  const container = useRef<HTMLDivElement>(null);
  const [index, setIndex] = useState<SearchEntry[]>([]);
  const [layers, setLayers] = useState<LayerConfig[]>([]);
  const [legend, setLegend] = useState<LegendItem[]>([]);
  const [themes, setThemes] = useState<HistoryThemeIndex[]>([]);
  const [guides, setGuides] = useState<GuideIndexEntry[]>([]);
  const [guidesLoaded, setGuidesLoaded] = useState(false);
  const [precious, setPrecious] = useState<PreciousIndex | null>(null);
  const [preciousLoaded, setPreciousLoaded] = useState(false);
  const [alluvial, setAlluvial] = useState<AlluvialIndex | null>(null);
  const [alluvialLoaded, setAlluvialLoaded] = useState(false);
  const [tenure, setTenure] = useState<{
    organisations: TenureOrganisation[];
    assets: TenureAsset[];
  }>({ organisations: [], assets: [] });
  const [tenureLoaded, setTenureLoaded] = useState(false);
  const [controller, setController] = useState<MapController | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [preciousReady, setPreciousReady] = useState(0);
  const [ready, setReady] = useState(false);
  const hydrated = useRef(false);

  useEffect(() => {
    fetch(`${BASE}data/search-index.json`)
      .then((response) => response.json())
      .then((rows: SearchEntry[]) => setIndex(rows))
      .catch(() => setIndex([]));
    fetch(`${BASE}data/geology_legend.json`)
      .then((response) => (response.ok ? response.json() : []))
      .then((rows: LegendItem[]) => setLegend(rows))
      .catch(() => setLegend([]));
    loadHistoryIndex(BASE).then(setThemes).catch(() => setThemes([]));
    loadGuideIndex(BASE)
      .then(setGuides)
      .catch(() => setGuides([]))
      .finally(() => setGuidesLoaded(true));
    loadPreciousIndex(BASE)
      .then(setPrecious)
      .catch(() => setPrecious(null))
      .finally(() => setPreciousLoaded(true));
    loadAlluvial(BASE)
      .then(setAlluvial)
      .catch(() => setAlluvial(null))
      .finally(() => setAlluvialLoaded(true));
    loadTenureIndex(BASE)
      .then(setTenure)
      .catch(() => setTenure({ organisations: [], assets: [] }))
      .finally(() => setTenureLoaded(true));
  }, []);

  const lookups = useMemo<Lookups>(
    () => ({
      site: (siteId) => {
        const entry = index.find((item) => item.i === siteId);
        return entry
          ? siteFromSearchEntry(entry, initial.view.lat, initial.view.lon)
          : null;
      },
      unit: (value) => {
        if (!precious) return null;
        const candidates = new Set([value, `unit:${value}`, normalizeUnitId(value)]);
        const unit = precious.units.find(
          (item) =>
            candidates.has(item.id) ||
            preciousSlug(item.id) === value ||
            preciousSlug(item.id) === `unit:${value}`,
        );
        return unit?.id ?? null;
      },
      reach: (value) => {
        if (!alluvial) return null;
        return alluvial.reaches.some((item) => item.wbid === value) ? value : null;
      },
      theme: (value) =>
        themes.some((item) => item.id === value || themeSlug(item.id) === value),
      entity: (value) => value.startsWith('hist:'),
      district: (value) => value.trim().length > 0,
      org: (value) => {
        const slug = value.replace(/^tenure:org:/, '');
        const org = tenure.organisations.find(
          (item) => item.id === value || tenureSlug(item.id) === slug,
        );
        return org?.id ?? null;
      },
      asset: (value) => {
        const slug = value.replace(/^tenure:asset:/, '');
        const asset = tenure.assets.find(
          (item) => item.id === value || tenureSlug(item.id) === slug,
        );
        return asset?.id ?? null;
      },
      guide: (slug) => guides.some((item) => item.slug === slug),
    }),
    [index, precious, alluvial, themes, guides, tenure, initial.view.lat, initial.view.lon],
  );

  useEffect(() => {
    setInteractionPorts({ map: controller, lookups, url: browserUrlPort });
    if (controller) document.body.dataset.mapReady = 'true';
  }, [controller, lookups]);

  useEffect(() => {
    if (!controller) return;
    if (hydrated.current) return;
    if (
      !index.length ||
      !themes.length ||
      !guidesLoaded ||
      !preciousLoaded ||
      !alluvialLoaded ||
      !tenureLoaded
    )
      return;
    hydrated.current = true;
    dispatch({ type: 'hydrate', state: initial });
    setReady(true);
  }, [
    controller,
    index,
    themes,
    guidesLoaded,
    preciousLoaded,
    alluvialLoaded,
    tenureLoaded,
    initial,
    dispatch,
  ]);

  useEffect(() => {
    const onPop = () => dispatch({ type: 'hydrate', state: parseUrl(window.location.search) });
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, [dispatch]);

  useEffect(() => {
    if (!container.current) return;
    let disposed = false;
    let instanceRef: MlMap | null = null;
    createMap(
      container.current,
      BASE,
      initial.view,
      (hit, choices) => {
        if (choices && choices.length > 1) {
          dispatch({ type: 'openPinChoices', choices });
        } else {
          dispatch({ type: 'mapFeatureActivated', hit });
        }
      },
      () => dispatch({ type: 'mapBackgroundClicked' }),
    ).then(({ map, layers: configs, controller: mapController }) => {
      if (disposed) {
        map.remove();
        return;
      }
      instanceRef = map;
      dispatch({
        type: 'setLayerDefaults',
        layers: configs.map((layer) => ({ id: layer.id, default: layer.default })),
      });
      setController(mapController);
      setLayers(configs);
      map.on('moveend', () => {
        const center = map.getCenter();
        dispatch({
          type: 'viewChanged',
          view: { z: map.getZoom(), lat: center.lat, lon: center.lng },
        });
      });
      void preciousLayersReady.then(() => {
        setPreciousReady((value) => value + 1);
        mapController.applyPaint(useUiStore.getState());
      });
    });
    return () => {
      disposed = true;
      instanceRef?.remove();
    };
  }, [initial.view, dispatch]);

  useEffect(() => {
    if (controller) controller.applyPaint(state);
  }, [controller, state, preciousReady]);

  const visibleCount = useMemo(
    () =>
      index.filter((entry) =>
        siteMatches(
          {
            site_type: entry.t,
            commodities: entry.c,
            n_sources: entry.s ?? 1,
            district_id: entry.district_id,
            source_ids: entry.source_ids,
            first_year: entry.y ?? 0,
            last_year: entry.last_year ?? 9999,
            confidence: entry.confidence ?? 0,
          },
          state.filters,
        ),
      ).length,
    [index, state.filters],
  );

  const selected = state.focus.kind === 'site' ? state.focus.site : null;
  const selectedDistrict =
    state.focus.kind === 'district' ? state.focus.districtId : null;
  const selectedTheme = state.focus.kind === 'theme' ? state.focus.themeId : null;
  const selectedStop = state.focus.kind === 'stop' ? state.focus : null;
  const selectedPinChoice = state.focus.kind === 'pin-choice' ? state.focus.choices : null;
  const selectedEntity = state.focus.kind === 'entity' ? state.focus.entityId : null;
  const selectedUnit = state.focus.kind === 'unit' ? state.focus.unitId : null;
  const selectedReach = state.focus.kind === 'reach' ? state.focus.wbid : null;
  const selectedOrg = state.focus.kind === 'org' ? state.focus.orgId : null;
  const selectedAsset = state.focus.kind === 'asset' ? state.focus.assetId : null;
  const themeStop = state.focus.kind === 'theme' ? state.focus.stopIndex : 0;
  const preciousMode = state.precious.kind !== 'off';
  const alluvialLayer = layers.find((layer) => layer.id === 'alluvial_gold');
  const alluvialOn = layerVisible(
    state.layers.visibility,
    state.layers.defaults,
    'alluvial_gold',
    alluvialLayer?.default === true,
  );
  const alluvialAvailable = alluvialLayer !== undefined && alluvialLayer.available !== false;

  const openSite = (siteId: string) => dispatch({ type: 'openSiteRef', siteId });
  const openTheme = (themeId: string, stopIndex?: number) =>
    dispatch({ type: 'openTheme', themeId, stopIndex });
  const openDistrict = (districtId: string) =>
    dispatch({ type: 'openDistrict', districtId });
  const openEntity = (entityId: string) => dispatch({ type: 'openEntity', entityId });
  const openUnit = (unitId: string) => dispatch({ type: 'openUnit', unitId });
  const locateReach = (reach: AlluvialReach) =>
    dispatch({
      type: 'showReachOnMap',
      wbid: reach.wbid,
      label: reach.wb_name,
      bounds: reach.bounds,
    });

  const locateAsset = (assetId: string, label: string, siteIds: string[]) => {
    const points = siteIds
      .map((siteId) => index.find((entry) => entry.i === siteId))
      .filter(
        (entry): entry is SearchEntry & { lon: number; lat: number } =>
          entry !== undefined && entry.lon !== null && entry.lat !== null,
      )
      .map((entry) => [entry.lon, entry.lat] as const);
    if (points.length === 0) return;
    const lons = points.map((point) => point[0]);
    const lats = points.map((point) => point[1]);
    const bounds: Bounds = [
      Math.min(...lons),
      Math.min(...lats),
      Math.max(...lons),
      Math.max(...lats),
    ];
    dispatch({ type: 'showAssetOnMap', assetId, label, siteIds, bounds });
  };

  const locateSite = (siteId: string) => {
    const entry = index.find((item) => item.i === siteId);
    if (!entry) return;
    const site = siteFromSearchEntry(entry, initial.view.lat, initial.view.lon);
    dispatch({
      type: 'showSiteOnMap',
      siteId,
      point: [site.lon, site.lat],
      label: site.name,
    });
  };

  const locateUnit = (unitId: string) => {
    const unit = precious?.units.find(
      (item) => item.id === unitId || preciousSlug(item.id) === unitId,
    );
    dispatch({
      type: 'showUnitOnMap',
      unitId: unit?.id ?? unitId,
      label: unit?.name ?? 'Precious unit',
    });
  };

  const onPick = (entry: SearchEntry) => {
    dispatch({ type: 'openSiteRef', siteId: entry.i });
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
          <GuideMenu
            guides={guides}
            selectedGuide={state.guide?.slug ?? null}
            disabled={!ready}
          />
          <a
            className="ghost-button docs-link"
            href={`${BASE}docs/`}
            target="_blank"
            rel="noreferrer"
            aria-label="GeoCymru documentation (opens in a new tab)"
          >
            Docs
          </a>
          <button className="ghost-button mobile-only" onClick={() => setSidebarOpen(true)}>
            Filters
          </button>
          <a className="ghost-button agent-notes" href={`${BASE}data/llms.txt`}>
            Agent data notes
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
          themes={themes}
          guides={guides}
          guidesReady={ready}
          selectedGuide={state.guide?.slug ?? null}
          selectedTheme={selectedTheme}
          onSelectTheme={(themeId) => {
            openTheme(themeId);
            setSidebarOpen(false);
          }}
          precious={precious}
          selectedProvince={selectedUnit}
          preciousMode={preciousMode}
          onSelectProvince={(unitId) => {
            openUnit(unitId);
            setSidebarOpen(false);
          }}
          onTogglePrecious={() =>
            dispatch({
              type: 'setPreciousOverlay',
              value: preciousMode ? { kind: 'off' } : { kind: 'all' },
            })
          }
          alluvial={alluvial}
          alluvialOn={alluvialOn}
          alluvialAvailable={alluvialAvailable}
          onToggleAlluvial={() => dispatch({ type: 'toggleLayer', id: 'alluvial_gold' })}
        />
      </div>

      {state.guide && (
        <GuidePanel
          slug={state.guide.slug}
          section={state.guide.section}
          base={BASE}
          guides={guides}
        />
      )}

      <main className="map-wrap">
        <div ref={container} className="map" />
        {state.notice && (
          <div className="ui-notice" role="status">
            <span>{state.notice}</span>
            <button className="link-button" onClick={() => dispatch({ type: 'closeNotice' })}>
              Dismiss
            </button>
          </div>
        )}
        {selected && (
          <DetailPanel
            site={selected}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onOpenDistrict={openDistrict}
            onOpenProvince={openUnit}
            onShowSite={() => locateSite(selected.site_id)}
          />
        )}
        {selectedDistrict && (
          <DistrictPanel
            districtId={selectedDistrict}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onOpenTheme={openTheme}
          />
        )}
        {selectedTheme && (
          <ThemePanel
            themeId={selectedTheme}
            base={BASE}
            activeStop={themeStop}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onChangeStop={(stop) => dispatch({ type: 'selectThemeStop', stopIndex: stop })}
            onOpenSite={openSite}
            onOpenEntity={openEntity}
            onLocateSite={locateSite}
          />
        )}
        {selectedStop && (
          <StopPanel
            themeId={selectedStop.themeId}
            stopIndex={selectedStop.stopIndex}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onOpenTheme={openTheme}
            onOpenSite={openSite}
            onOpenEntity={openEntity}
          />
        )}
        {selectedPinChoice && (
          <PinChoicePanel
            choices={selectedPinChoice}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onChoose={(choice) => dispatch({ type: 'choosePin', choice })}
          />
        )}
        {selectedUnit && (
          <PreciousPanel
            provinceId={selectedUnit}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onOpenSite={openSite}
            onOpenTheme={openTheme}
            onLocateProvince={locateUnit}
          />
        )}
        {selectedReach && (
          <ReachPanel
            wbid={selectedReach}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onShow={locateReach}
          />
        )}
        {selectedEntity && (
          <EntityPanel
            entityId={selectedEntity}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onOpenSite={openSite}
            onLocateSite={locateSite}
            onOpenTheme={openTheme}
            onOpenEntity={openEntity}
            onOpenUnit={openUnit}
            onOpenDistrict={openDistrict}
          />
        )}
        {selectedOrg && (
          <OrgPanel
            orgId={selectedOrg}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
          />
        )}
        {selectedAsset && (
          <AssetPanel
            assetId={selectedAsset}
            base={BASE}
            onClose={() => dispatch({ type: 'closeFocus' })}
            onShowAsset={locateAsset}
          />
        )}
      </main>
    </div>
  );
}
