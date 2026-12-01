#!/usr/bin/env node
// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

// End-to-end interaction smoke test over the Chrome DevTools Protocol.
// Requires a built app (dist/) and Chromium. Skips clearly when Chromium is
// unavailable; otherwise fails on a broken interaction contract.

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const CHROMIUM = '/snap/bin/chromium';
const URL = 'http://127.0.0.1:4173/';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

if (!fs.existsSync(CHROMIUM)) {
  console.log(`CDP smoke skipped: ${CHROMIUM} is not installed.`);
  process.exit(0);
}

async function waitFor(url, attempts = 80) {
  for (let index = 0; index < attempts; index += 1) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      /* retry */
    }
    await sleep(250);
  }
  throw new Error(`timed out waiting for ${url}`);
}

function params(search) {
  return Object.fromEntries(new URLSearchParams(search));
}

const preview = spawn(
  'npm',
  ['run', 'preview', '--', '--host', '127.0.0.1', '--port', '4173', '--strictPort'],
  { stdio: 'ignore', detached: true },
);
const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'geocymru-chrome-'));
let chromium;
let socket;

try {
  await waitFor(URL);
  chromium = spawn(
    CHROMIUM,
    [
      '--headless=new',
      '--no-sandbox',
      '--disable-gpu',
      '--remote-debugging-port=9222',
      `--user-data-dir=${userDir}`,
      '--window-size=1440,900',
      'about:blank',
    ],
    { stdio: 'ignore' },
  );
  await waitFor('http://127.0.0.1:9222/json');
  const targets = await (await fetch('http://127.0.0.1:9222/json')).json();
  const page = targets.find((target) => target.type === 'page');
  if (!page) throw new Error('no Chromium page target');

  socket = new WebSocket(page.webSocketDebuggerUrl);
  let sequence = 0;
  const pending = new Map();
  const errors = [];
  socket.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    }
    if (message.method === 'Runtime.exceptionThrown') {
      errors.push(message.params?.exceptionDetails?.text ?? 'runtime exception');
    }
    if (message.method === 'Log.entryAdded' && message.params?.entry?.level === 'error') {
      // Missing raster tiles outside the source coverage are expected; the
      // explicit /data/* contract check below covers download 404s.
      if (!String(message.params.entry.text).includes('Failed to load resource')) {
        errors.push(message.params.entry.text);
      }
    }
  };
  const send = (method, paramsPayload = {}) =>
    new Promise((resolve) => {
      const id = ++sequence;
      pending.set(id, resolve);
      socket.send(JSON.stringify({ id, method, params: paramsPayload }));
    });
  await new Promise((resolve) => (socket.onopen = resolve));
  const missingData = await fetch(`${URL}data/__definitely_missing__.csv`);
  if (missingData.status !== 404) {
    throw new Error(`missing /data path returned ${missingData.status}, not 404`);
  }
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Log.enable');

  const evaluate = async (expression) => {
    const response = await send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (response.result?.exceptionDetails) {
      throw new Error(response.result.exceptionDetails.text);
    }
    return response.result?.result?.value;
  };
  const waitForSelector = async (selector) => {
    for (let index = 0; index < 80; index += 1) {
      if (await evaluate(`!!document.querySelector(${JSON.stringify(selector)})`)) return;
      await sleep(250);
    }
    throw new Error(`selector not found: ${selector}`);
  };
  const search = async () => params(await evaluate('location.search'));
  const waitForMapData = async () => {
    for (let index = 0; index < 80; index += 1) {
      const ready = await evaluate(`(() => {
        const map = window.__geocymruMap;
        if (!map || !map.loaded() || !map.isSourceLoaded('sites')) return false;
        const districts = map.getSource('districts');
        return !districts || map.isSourceLoaded('districts');
      })()`);
      if (ready) return;
      await sleep(250);
    }
    throw new Error('map data did not load');
  };
  const projectPoint = async (lon, lat) =>
    evaluate(`(() => {
      const map = window.__geocymruMap;
      const point = map.project([${lon}, ${lat}]);
      const rect = map.getCanvas().getBoundingClientRect();
      return { x: rect.left + point.x, y: rect.top + point.y };
    })()`);
  const clickAt = async (x, y) => {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    await send('Input.dispatchMouseEvent', {
      type: 'mousePressed',
      x,
      y,
      button: 'left',
      buttons: 1,
      clickCount: 1,
    });
    await send('Input.dispatchMouseEvent', {
      type: 'mouseReleased',
      x,
      y,
      button: 'left',
      buttons: 0,
      clickCount: 1,
    });
    await sleep(400);
  };
  const openGuide = async (slug) =>
    evaluate(`(() => {
      const menu = document.querySelector('details.guide-menu');
      if (!menu) return false;
      if (!menu.open) menu.querySelector(':scope > summary')?.click();
      const link = menu.querySelector('[data-guide-slug="${slug}"]');
      if (!link) return false;
      const group = link.closest('details.guide-group');
      if (group) group.open = true;
      link.click();
      return true;
    })()`);

  await send('Page.navigate', { url: URL });
  await waitForSelector('#site-search');
  await waitForSelector('.theme-group');
  await waitForSelector('body[data-map-ready="true"]');

  const docsLink = await evaluate(`(() => {
    const link = document.querySelector('a.docs-link');
    if (!link) return null;
    return {
      href: link.getAttribute('href'),
      target: link.getAttribute('target'),
      rel: link.getAttribute('rel'),
    };
  })()`);
  if (
    !docsLink ||
    !docsLink.href.endsWith('/docs/') ||
    docsLink.target !== '_blank' ||
    !String(docsLink.rel).includes('noreferrer')
  ) {
    throw new Error(`docs topbar link contract broken: ${JSON.stringify(docsLink)}`);
  }

  const layout = await evaluate(`(() => {
    const summaries = [...document.querySelectorAll('.sidebar-section > summary')];
    const heading = summaries.find((item) => item.textContent?.includes('Layers'));
    const legend = summaries.find((item) => item.textContent?.includes('Map legend'));
    const sidebar = document.querySelector('.sidebar');
    const box = (element) => {
      if (!element) return null;
      const rect = element.getBoundingClientRect();
      return { top: rect.top, bottom: rect.bottom, height: rect.height };
    };
    return {
      layers: box(heading),
      legend: box(legend),
      openSections: document.querySelectorAll('.sidebar-section[open]').length,
      viewport: window.innerHeight,
      sidebarTop: sidebar?.scrollTop ?? 0,
    };
  })()`);
  const alluvialGrouping = await evaluate(`(() => {
    const section = [...document.querySelectorAll('.sidebar-section')].find((item) =>
      item.querySelector('summary')?.textContent?.includes('Gold & silver'),
    );
    if (!section) return null;
    return {
      headings: [...section.querySelectorAll('.sidebar-subsection h3')].map(
        (heading) => heading.textContent ?? '',
      ),
    };
  })()`);
  if (!alluvialGrouping?.headings.some((heading) => heading.includes('Alluvial gold'))) {
    throw new Error(
      `Alluvial gold is not a Gold & silver subheading: ${JSON.stringify(alluvialGrouping)}`,
    );
  }

  if (!layout.layers || layout.layers.top > layout.viewport) {
    throw new Error(`Layers is not in the first viewport: ${JSON.stringify(layout)}`);
  }
  if (!layout.legend || layout.legend.top > layout.viewport * 1.5) {
    throw new Error(`Map legend is more than one scroll away: ${JSON.stringify(layout)}`);
  }
  if (layout.openSections !== 1) {
    throw new Error(`only Layers should start open: ${JSON.stringify(layout)}`);
  }
  const openCatalogues = await evaluate(
    `document.querySelectorAll('.theme-group[open], .precious-region[open]').length`,
  );
  if (openCatalogues !== 0) {
    throw new Error(`long catalogues should start collapsed; ${openCatalogues} are open`);
  }

  const sourceHref = await evaluate(
    `document.querySelector('[data-control="footer.source-code"]')?.getAttribute('href')`,
  );
  if (
    !sourceHref ||
    !sourceHref.startsWith('https://github.com/PatrickMockridge/geocymru')
  ) {
    throw new Error('AGPL source-code link missing or wrong');
  }

  const initial = await search();
  const openedGroup = await evaluate(
    `(() => { const group = [...document.querySelectorAll('.theme-group')].find((item) => item.querySelector('summary')?.textContent === 'Gold'); if (group) group.open = true; return Boolean(group); })()`,
  );
  if (!openedGroup) throw new Error('Gold theme group not found');
  const clickedTheme = await evaluate(
    `(() => { const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim().includes('Welsh gold')); if (!button) return false; button.click(); return true; })()`,
  );
  if (!clickedTheme) throw new Error('Welsh gold theme button not found');
  await waitForSelector('.theme-panel h2');
  await waitForSelector('[data-control="panel.show-theme-extent"]:not([disabled])');
  const theme = await search();
  if (theme.theme !== 'welsh-gold') throw new Error(`theme not opened: ${JSON.stringify(theme)}`);
  if (initial.z && theme.z !== initial.z) throw new Error('theme selection moved the camera');
  const beforeExtent = theme;
  await evaluate(
    `document.querySelector('[data-control="panel.show-theme-extent"]')?.click()`,
  );
  await sleep(1400);
  const afterExtent = await search();
  if (afterExtent.theme !== 'welsh-gold') throw new Error('theme panel closed after extent');
  if (
    afterExtent.z === beforeExtent.z &&
    afterExtent.lat === beforeExtent.lat &&
    afterExtent.lon === beforeExtent.lon
  ) {
    throw new Error('Show theme extent did not move the camera');
  }
  const panelHeading = await evaluate(
    `document.querySelector('.theme-panel h2')?.textContent ?? ''`,
  );
  if (!panelHeading.includes('Welsh gold')) throw new Error('theme panel not retained');

  await evaluate(
    `(() => {
      const input = document.querySelector('#site-search');
      input.focus();
      input.dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
      const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
      setter.call(input, 'Dolaucothi');
      input.dispatchEvent(new Event('input', { bubbles: true }));
      return true;
    })()`,
  );
  await waitForSelector('.search-results button');
  const beforeSite = await search();
  await evaluate(`document.querySelector('.search-results button')?.click()`);
  await sleep(700);
  const site = await search();
  if (!site.site) throw new Error('search result did not open a site');
  if (site.z !== beforeSite.z || site.lat !== beforeSite.lat || site.lon !== beforeSite.lon) {
    throw new Error('search result moved the camera');
  }
  await waitForSelector('[data-control="panel.show-site"]');
  await evaluate(`document.querySelector('[data-control="panel.show-site"]')?.click()`);
  await sleep(1200);
  const afterSite = await search();
  if (!afterSite.site) throw new Error('site panel closed after Show site on map');
  if (
    afterSite.z === site.z &&
    afterSite.lat === site.lat &&
    afterSite.lon === site.lon
  ) {
    throw new Error('Show site on map did not move the camera');
  }

  await evaluate('history.back()');
  await sleep(800);
  const back = await search();
  if (!back.theme || back.site) throw new Error(`Back did not restore the theme: ${JSON.stringify(back)}`);
  await evaluate('history.forward()');
  await sleep(800);
  const forward = await search();
  if (!forward.site) throw new Error('Forward did not restore the site');

  await send('Page.navigate', {
    url: `${URL}?unit=harlech-gold&z=8&lat=52.4&lon=-3.8`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.precious-panel h2');
  await waitForSelector('[data-control="panel.show-unit"]');
  const preciousText = await evaluate(
    `document.querySelector('.precious-panel')?.textContent ?? ''`,
  );
  if (!preciousText.includes('80% interval (P10–P90)')) {
    throw new Error(`precious interval label missing: ${preciousText.slice(0, 160)}`);
  }
  if (!preciousText.includes('not reserves or resources')) {
    throw new Error(`precious reserves caveat missing: ${preciousText.slice(0, 160)}`);
  }
  const beforeUnit = await search();
  await evaluate(`document.querySelector('[data-control="panel.show-unit"]')?.click()`);
  await sleep(1400);
  const afterUnit = await search();
  if (!afterUnit.unit) throw new Error('precious unit panel did not stay open');
  if (
    afterUnit.z === beforeUnit.z &&
    afterUnit.lat === beforeUnit.lat &&
    afterUnit.lon === beforeUnit.lon
  ) {
    throw new Error('Show precious unit on map did not move the camera');
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&reach=GB109054044840&layers=alluvial_gold&z=9&lat=52.51&lon=-3.447`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.reach-panel h2');
  await waitForSelector('[data-control="panel.show-reach"]');
  const reachTitle = await evaluate(
    'document.querySelector(".reach-panel h2")?.textContent ?? ""',
  );
  if (!reachTitle.includes('Afon Cerist')) {
    throw new Error(`alluvial reach panel did not open: ${reachTitle}`);
  }
  const alluvialPressed = await evaluate(
    'document.querySelector(\'[data-control="sidebar.alluvial"]\')?.getAttribute("aria-pressed")',
  );
  if (alluvialPressed !== 'true') {
    throw new Error('alluvial estimate did not start visible from the URL');
  }
  const alluvialVisibility = await evaluate(`(() => {
    const map = window.__geocymruMap;
    if (!map || !map.getLayer('geo-alluvial_gold-line')) return 'missing';
    return map.getLayoutProperty('geo-alluvial_gold-line', 'visibility');
  })()`);
  if (alluvialVisibility !== 'visible') {
    throw new Error(`alluvial estimate layer is not visible: ${alluvialVisibility}`);
  }
  const beforeReach = await search();
  await evaluate(`document.querySelector('[data-control="panel.show-reach"]')?.click()`);
  await sleep(1200);
  const afterReach = await search();
  if (afterReach.reach !== 'GB109054044840') {
    throw new Error('alluvial reach panel did not stay open');
  }
  if (
    afterReach.z === beforeReach.z &&
    afterReach.lat === beforeReach.lat &&
    afterReach.lon === beforeReach.lon
  ) {
    throw new Error('Show alluvial reach on map did not move the camera');
  }
  await evaluate(`document.querySelector('[data-control="sidebar.alluvial"]')?.click()`);
  await sleep(600);
  const toggledReach = await search();
  if (String(toggledReach.layers ?? '').includes('alluvial_gold')) {
    throw new Error('alluvial estimate did not toggle off');
  }

  const clusters = await (await fetch(`${URL}data/mine_clusters.json`)).json();
  const trend = clusters.find(
    (item) => item.trend_mid_lon != null && item.trend_mid_lat != null,
  );
  if (!trend) throw new Error('no mine trend fixture');
  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=mine_structure&z=12&lat=${trend.trend_mid_lat}&lon=${trend.trend_mid_lon}`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  for (let index = 0; index < 80; index += 1) {
    if (await evaluate(`!!window.__geocymruMap?.getLayer('geo-mine_structure-line')`)) break;
    await sleep(250);
  }
  let renderedTrend = [];
  for (let index = 0; index < 80; index += 1) {
    renderedTrend = await evaluate(`(() => {
      const map = window.__geocymruMap;
      const point = map.project([${trend.trend_mid_lon}, ${trend.trend_mid_lat}]);
      return map.queryRenderedFeatures(point).map((item) => item.layer.id);
    })()`);
    if (renderedTrend.includes('geo-mine_structure-line')) break;
    await sleep(250);
  }
  if (!renderedTrend.includes('geo-mine_structure-line')) {
    throw new Error(`mine trend line is not rendered: ${renderedTrend}`);
  }
  const trendPoint = await projectPoint(trend.trend_mid_lon, trend.trend_mid_lat);
  await clickAt(trendPoint.x, trendPoint.y);
  await waitForSelector('.map-popover');
  const trendText = await evaluate(
    `document.querySelector('.map-popover')?.textContent ?? ''`,
  );
  if (!trendText.includes(trend.name)) {
    throw new Error(`mine trend popover did not open: ${trendText.slice(0, 120)}`);
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=railways&z=13&lat=52.9307&lon=-4.1283`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  for (let index = 0; index < 80; index += 1) {
    if (await evaluate(`!!window.__geocymruMap?.getLayer('geo-railways-line')`)) break;
    await sleep(250);
  }
  let railwayPoint = null;
  for (let index = 0; index < 80; index += 1) {
    railwayPoint = await evaluate(`(() => {
      const map = window.__geocymruMap;
      const center = map.project(map.getCenter());
      const features = map.queryRenderedFeatures({ layers: ['geo-railways-line'] });
      let best = null;
      let bestDistance = Infinity;
      for (const feature of features) {
        const geometry = feature.geometry;
        const coordinates = geometry.type === 'LineString'
          ? geometry.coordinates
          : geometry.type === 'MultiLineString'
            ? geometry.coordinates.flat()
            : [];
        for (const point of coordinates) {
          const screen = map.project(point);
          if (
            screen.x < 0 ||
            screen.y < 0 ||
            screen.x > innerWidth ||
            screen.y > innerHeight
          ) {
            continue;
          }
          const distance = (screen.x - center.x) ** 2 + (screen.y - center.y) ** 2;
          if (distance < bestDistance) {
            bestDistance = distance;
            best = { lon: point[0], lat: point[1] };
          }
        }
      }
      return best;
    })()`);
    if (railwayPoint) break;
    await sleep(250);
  }
  if (!railwayPoint) {
    const diagnostic = await evaluate(`(() => {
      const map = window.__geocymruMap;
      if (!map) return { map: false };
      const layer = map.getLayer('geo-railways-line');
      const source = map.getSource('geo-railways');
      return {
        map: true,
        layer: !!layer,
        visibility: layer ? map.getLayoutProperty('geo-railways-line', 'visibility') : null,
        source: !!source,
        railLayers: map.getStyle().layers
          .map((item) => item.id)
          .filter((id) => id.includes('rail')),
        zoom: map.getZoom(),
        center: map.getCenter(),
        rendered: layer
          ? map.queryRenderedFeatures({ layers: ['geo-railways-line'] }).length
          : null,
      };
    })()`);
    throw new Error(
      `no rendered railway line to click: ${JSON.stringify(diagnostic)}; errors: ${errors.join(' | ')}`,
    );
  }
  const railwayScreen = await projectPoint(railwayPoint.lon, railwayPoint.lat);
  await clickAt(railwayScreen.x, railwayScreen.y);
  await waitForSelector('.map-popover');
  const railwayText = await evaluate(
    `document.querySelector('.map-popover')?.textContent ?? ''`,
  );
  if (!railwayText.includes('Gauge') || !railwayText.includes('OpenStreetMap')) {
    throw new Error(`railway popover did not open: ${railwayText.slice(0, 160)}`);
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=railways_heritage&z=13&lat=52.9307&lon=-4.1283`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  for (let index = 0; index < 80; index += 1) {
    if (await evaluate(`!!window.__geocymruMap?.getLayer('geo-railways_heritage-line')`)) break;
    await sleep(250);
  }
  let heritageCount = 0;
  for (let index = 0; index < 80; index += 1) {
    heritageCount = await evaluate(
      `window.__geocymruMap?.queryRenderedFeatures({ layers: ['geo-railways_heritage-line'] }).length ?? 0`,
    );
    if (heritageCount > 0) break;
    await sleep(250);
  }
  if (heritageCount === 0) {
    throw new Error('heritage railway layer rendered no features');
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=railways_historical&z=12&lat=51.6894&lon=-3.4048`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  for (let index = 0; index < 80; index += 1) {
    if (await evaluate(`!!window.__geocymruMap?.getLayer('geo-railways_historical-line')`)) break;
    await sleep(250);
  }
  let ohmPoint = null;
  for (let index = 0; index < 80; index += 1) {
    ohmPoint = await evaluate(`(() => {
      const map = window.__geocymruMap;
      const center = map.project(map.getCenter());
      const features = map.queryRenderedFeatures({ layers: ['geo-railways_historical-line'] });
      let best = null;
      let bestDistance = Infinity;
      for (const feature of features) {
        const geometry = feature.geometry;
        const coordinates = geometry.type === 'LineString'
          ? geometry.coordinates
          : geometry.type === 'MultiLineString'
            ? geometry.coordinates.flat()
            : [];
        for (const point of coordinates) {
          const screen = map.project(point);
          if (
            screen.x < 0 ||
            screen.y < 0 ||
            screen.x > innerWidth ||
            screen.y > innerHeight
          ) {
            continue;
          }
          const distance = (screen.x - center.x) ** 2 + (screen.y - center.y) ** 2;
          if (distance < bestDistance) {
            bestDistance = distance;
            best = { lon: point[0], lat: point[1] };
          }
        }
      }
      return best;
    })()`);
    if (ohmPoint) break;
    await sleep(250);
  }
  if (!ohmPoint) throw new Error('no rendered OHM railway line to click');
  const ohmScreen = await projectPoint(ohmPoint.lon, ohmPoint.lat);
  await clickAt(ohmScreen.x, ohmScreen.y);
  await waitForSelector('.map-popover');
  const ohmText = await evaluate(
    `document.querySelector('.map-popover')?.textContent ?? ''`,
  );
  if (!ohmText.includes('OpenHistoricalMap') || !ohmText.includes('CC0')) {
    throw new Error(`OHM railway popover did not open: ${ohmText.slice(0, 160)}`);
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=railways_historic&z=13&lat=51.786&lon=-4.014`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  let industrialRendered = false;
  for (let index = 0; index < 80; index += 1) {
    industrialRendered = await evaluate(`(() => {
      const map = window.__geocymruMap;
      if (!map?.getLayer('geo-railways_historic-line')) return false;
      return map.queryRenderedFeatures({ layers: ['geo-railways_historic-line'] })
        .some((feature) => feature.properties.railway_class === 'industrial');
    })()`);
    if (industrialRendered) break;
    await sleep(250);
  }
  if (!industrialRendered) {
    throw new Error('former railway layer rendered no industrial lines at Rhos Colliery');
  }

  const targetFeatures = await (await fetch(`${URL}data/precious/targets.geojson`)).json();
  const goldTarget = targetFeatures.features.find(
    (item) => item.properties?.synthesis === 'gold',
  );
  if (!goldTarget) throw new Error('no gold target fixture');
  const targetRing =
    goldTarget.geometry.type === 'Polygon'
      ? goldTarget.geometry.coordinates[0]
      : goldTarget.geometry.coordinates;
  const targetLon = targetRing[0][0];
  const targetLat = targetRing[0][1];
  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=sites&synthesis=gold&z=9&lat=${targetLat}&lon=${targetLon}`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  for (let index = 0; index < 80; index += 1) {
    const ready = await evaluate(`(() => {
      const map = window.__geocymruMap;
      if (!map?.getLayer('precious-targets-fill')) return false;
      if (map.getLayoutProperty('precious-targets-fill', 'visibility') === 'none') return false;
      return map.isSourceLoaded('precious-targets');
    })()`);
    if (ready) break;
    await sleep(250);
  }
  const targetState = await evaluate(`(() => {
    const map = window.__geocymruMap;
    return {
      layer: !!map?.getLayer('precious-targets-fill'),
      visible: map?.getLayoutProperty('precious-targets-fill', 'visibility'),
      filter: map?.getFilter('precious-targets-fill'),
      sourceFeatures: map ? map.querySourceFeatures('precious-targets').length : 0,
    };
  })()`);
  if (!targetState.layer || targetState.visible === 'none') {
    throw new Error(`target synthesis layer is not visible: ${JSON.stringify(targetState)}`);
  }
  if (targetState.sourceFeatures < 1) {
    throw new Error(`target synthesis source is empty: ${JSON.stringify(targetState)}`);
  }
  await evaluate(`document.querySelector('[data-control="sidebar.synthesis-silver"]')?.click()`);
  await sleep(600);
  const silverSearch = await search();
  if (silverSearch.synthesis !== 'silver') {
    throw new Error(`silver synthesis did not set the URL: ${JSON.stringify(silverSearch)}`);
  }
  const silverFilter = await evaluate(
    `window.__geocymruMap?.getFilter('precious-targets-fill')`,
  );
  if (!JSON.stringify(silverFilter).includes('silver')) {
    throw new Error(`silver synthesis did not change the target filter: ${silverFilter}`);
  }

  await send('Page.navigate', {
    url: `${URL}?e2e=1&districts=central_wales&sources=minescan&year_min=1800&year_max=1900&conf=0.5`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  const filterState = await search();
  if (
    filterState.districts !== 'central_wales' ||
    filterState.sources !== 'minescan' ||
    filterState.year_min !== '1800' ||
    filterState.year_max !== '1900' ||
    filterState.conf !== '0.5'
  ) {
    throw new Error(`filter URL did not round-trip: ${JSON.stringify(filterState)}`);
  }
  const siteFilter = await evaluate(
    `JSON.stringify(window.__geocymruMap?.getFilter('sites-circles'))`,
  );
  if (
    !siteFilter.includes('central_wales') ||
    !siteFilter.includes('minescan') ||
    !siteFilter.includes('p_start')
  ) {
    throw new Error(`site filter did not include the new gates: ${siteFilter}`);
  }

  const inference = await (await fetch(`${URL}data/site_inference.json`)).json();
  const structureSite = Object.entries(inference).find(
    ([, value]) => value.structure && value.structure.cluster_id,
  );
  if (!structureSite) throw new Error('no site structure fixture');
  await send('Page.navigate', {
    url: `${URL}?site=${encodeURIComponent(structureSite[0])}`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.structure-section');
  const structureText = await evaluate(
    `document.querySelector('.structure-section')?.textContent ?? ''`,
  );
  if (!structureText.includes('Structural setting')) {
    throw new Error(`site structure section missing: ${structureText.slice(0, 120)}`);
  }

  await send('Page.navigate', {
    url: `${URL}?asset=parys-mountain&z=8&lat=52.4&lon=-3.8`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.asset-panel h2');
  await waitForSelector('[data-control="panel.show-asset"]');
  const assetOpen = await search();
  if (assetOpen.asset !== 'parys-mountain') {
    throw new Error(`asset not opened: ${JSON.stringify(assetOpen)}`);
  }
  const beforeAsset = await search();
  await evaluate(`document.querySelector('[data-control="panel.show-asset"]')?.click()`);
  await sleep(1400);
  const afterAsset = await search();
  if (afterAsset.asset !== 'parys-mountain') {
    throw new Error('asset panel closed after Show asset on map');
  }
  if (
    afterAsset.z === beforeAsset.z &&
    afterAsset.lat === beforeAsset.lat &&
    afterAsset.lon === beforeAsset.lon
  ) {
    throw new Error('Show asset on map did not move the camera');
  }

  await send('Page.navigate', { url: `${URL}?org=anglesey-mining-plc` });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.org-panel h2');
  const orgOpen = await search();
  if (orgOpen.org !== 'anglesey-mining-plc') {
    throw new Error(`organisation not opened: ${JSON.stringify(orgOpen)}`);
  }

  await send('Page.navigate', { url: `${URL}?site=wls:parys-mountain-393517` });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.stewardship-section');
  const stewardship = await evaluate(
    `document.querySelector('.stewardship-section')?.textContent ?? ''`,
  );
  if (!stewardship.includes('Stewardship')) {
    throw new Error('stewardship section missing');
  }
  if (!/Development|Last recorded/.test(stewardship)) {
    throw new Error(`stewardship status missing: ${stewardship.slice(0, 120)}`);
  }

  const siteIndex = await (await fetch(`${URL}data/search-index.json`)).json();
  const cwmDar = siteIndex.find((entry) => entry.i === 'wls:cwm-dar-36c0c7');
  if (!cwmDar) throw new Error('pin fixture wls:cwm-dar-36c0c7 missing');
  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=sites,districts&z=10&lat=${cwmDar.lat}&lon=${cwmDar.lon}`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForMapData();
  const cwmDarPoint = await projectPoint(cwmDar.lon, cwmDar.lat);
  await clickAt(cwmDarPoint.x + 9, cwmDarPoint.y);
  await waitForSelector('.detail h2');
  const pinTitle = await evaluate(`document.querySelector('.detail h2')?.textContent ?? ''`);
  if (pinTitle !== 'Cwm Dar') {
    throw new Error(`offset pin click opened ${JSON.stringify(pinTitle)}`);
  }
  const pinFocus = await search();
  if (pinFocus.site !== 'wls:cwm-dar-36c0c7') {
    throw new Error(`offset pin click did not focus the site: ${JSON.stringify(pinFocus)}`);
  }
  if (await evaluate(`!!document.querySelector('.district-panel')`)) {
    throw new Error('offset pin click opened the district panel');
  }

  const byCoordinate = new Map();
  for (const entry of siteIndex) {
    if (entry.lat === null || entry.lon === null) continue;
    const key = `${entry.lat}|${entry.lon}`;
    const group = byCoordinate.get(key) ?? [];
    group.push(entry);
    byCoordinate.set(key, group);
  }
  const duplicate = [...byCoordinate.values()].find((group) => group.length >= 2);
  if (!duplicate) throw new Error('no co-located site fixture');
  const duplicateAt = duplicate[0];
  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=sites&z=13&lat=${duplicateAt.lat}&lon=${duplicateAt.lon}`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForMapData();
  const duplicatePoint = await projectPoint(duplicateAt.lon, duplicateAt.lat);
  await clickAt(duplicatePoint.x, duplicatePoint.y);
  await waitForSelector('.pin-choice-panel');
  const choiceCount = await evaluate(
    `document.querySelectorAll('[data-control="panel.choose-pin"]').length`,
  );
  if (choiceCount < 2) {
    throw new Error(`co-located pins listed ${choiceCount} records`);
  }
  await evaluate(`document.querySelector('[data-control="panel.choose-pin"]')?.click()`);
  await sleep(500);
  if (await evaluate(`!!document.querySelector('.pin-choice-panel')`)) {
    throw new Error('record list stayed open after choosing a record');
  }
  await waitForSelector('.detail h2');
  const chosen = await search();
  if (!chosen.site) throw new Error('chosen record did not open a site');

  await send('Page.navigate', {
    url: `${URL}?e2e=1&layers=sites,districts&z=10&lat=52.0414046415569&lon=-4.060772332439369`,
  });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForMapData();
  const districtPoint = await projectPoint(-4.060772332439369, 52.0414046415569);
  await clickAt(districtPoint.x, districtPoint.y);
  await waitForSelector('.district-panel h2');
  const districtFocus = await search();
  if (districtFocus.district !== 'dolaucothi') {
    throw new Error(`area click did not open the district: ${JSON.stringify(districtFocus)}`);
  }

  await send('Page.navigate', { url: `${URL}?e2e=1` });
  await waitForSelector('body[data-map-ready="true"]');
  await waitForSelector('.guide-menu');
  const openedGuide = await openGuide('welsh-gold');
  if (!openedGuide) throw new Error('Welsh Gold guide link not found');
  await waitForSelector('.guide-panel h1');
  await waitForSelector('[data-guide-state="dolgellau-gold"]');
  const guideOpen = await search();
  if (guideOpen.guide !== 'welsh-gold') {
    throw new Error(`guide did not open: ${JSON.stringify(guideOpen)}`);
  }
  if (guideOpen.commodities !== 'AU' || guideOpen.synthesis !== 'gold') {
    throw new Error(`guide start state not applied: ${JSON.stringify(guideOpen)}`);
  }
  if (Number(guideOpen.z) !== 7.1) {
    throw new Error(`guide start state did not set the camera: ${JSON.stringify(guideOpen)}`);
  }
  await waitForSelector('[data-guide-inference]');
  const inferenceText = await evaluate(
    `document.querySelector('[data-guide-inference]')?.textContent ?? ''`,
  );
  if (!String(inferenceText).includes('Basis') || !String(inferenceText).includes('Caveat')) {
    throw new Error('GeoCymru inference block was not rendered');
  }

  await evaluate(`document.querySelector('.guide-menu > summary')?.click()`);
  await sleep(200);
  const activeGroupOpen = await evaluate(
    `document.querySelector('[data-guide-group="mineral"]')?.open ?? false`,
  );
  if (!activeGroupOpen) throw new Error('active guide group did not open');
  await evaluate(`document.querySelector('.guide-menu > summary')?.click()`);
  await sleep(150);

  await evaluate(
    `(() => {
      const link = [...document.querySelectorAll('[data-control="guide.section"]')]
        .find((item) => item.textContent?.includes('Clogau St David'));
      if (!link) return false;
      link.click();
      return true;
    })()`,
  );
  await sleep(300);
  const toc = await search();
  if (toc.section !== 'clogau') {
    throw new Error(`guide section did not update: ${JSON.stringify(toc)}`);
  }

  await evaluate(
    `document.querySelector('[data-guide-state="dolgellau-gold"]')?.click()`,
  );
  await sleep(1500);
  const dolgellau = await search();
  if (dolgellau.guide !== 'welsh-gold') {
    throw new Error(`guide closed on a state link: ${JSON.stringify(dolgellau)}`);
  }
  if (
    dolgellau.commodities !== 'AU' ||
    !String(dolgellau.districts ?? '').includes('dolgellau_gold_belt')
  ) {
    throw new Error(`guide state filters not applied: ${JSON.stringify(dolgellau)}`);
  }
  if (Number(dolgellau.z) !== 9.2) {
    throw new Error(`guide state camera not applied: ${JSON.stringify(dolgellau)}`);
  }
  if (dolgellau.section !== 'clogau') {
    throw new Error(`guide state dropped the reading section: ${JSON.stringify(dolgellau)}`);
  }

  await evaluate(`document.querySelector('[data-guide-state="clogau"]')?.click()`);
  await sleep(1500);
  const clogau = await search();
  if (!clogau.site || clogau.guide !== 'welsh-gold') {
    throw new Error(`site state did not keep the guide: ${JSON.stringify(clogau)}`);
  }
  if (
    !(await evaluate(
      `!!document.querySelector('.guide-panel') && !!document.querySelector('.detail')`,
    ))
  ) {
    throw new Error('guide and site panel did not coexist');
  }

  await evaluate('history.back()');
  await sleep(1000);
  const guideBack = await search();
  if (guideBack.site || guideBack.guide !== 'welsh-gold') {
    throw new Error(`Back did not restore the guide: ${JSON.stringify(guideBack)}`);
  }
  if (!String(guideBack.districts ?? '').includes('dolgellau_gold_belt')) {
    throw new Error(`Back did not restore the guide filters: ${JSON.stringify(guideBack)}`);
  }

  await evaluate(`document.querySelector('[data-control="guide.close"]')?.click()`);
  await sleep(600);
  if (await evaluate(`!!document.querySelector('.guide-panel')`)) {
    throw new Error('guide panel stayed open after close');
  }
  const closed = await search();
  if (closed.guide) throw new Error(`close kept guide= in the URL: ${JSON.stringify(closed)}`);
  if (closed.commodities !== 'AU') {
    throw new Error(`close changed the filters: ${JSON.stringify(closed)}`);
  }

  await evaluate(`document.querySelector('.guide-menu > summary')?.click()`);
  await waitForSelector('[data-control="topbar.guide"]');
  const guideSlugs = await evaluate(
    `[...document.querySelectorAll('[data-control="topbar.guide"]')].map(
      (item) => item.getAttribute('data-guide-slug') ?? '',
    )`,
  );
  for (const slug of [
    'neolithic',
    'pre-roman',
    'roman',
    'post-roman',
    'medieval',
    'early-industrial',
    'victorian',
    'twentieth-century',
    'welsh-gold',
    'welsh-silver',
    'welsh-copper',
    'welsh-coal',
    'welsh-slate',
    'anglesey',
    'north-east-wales',
    'welsh-valleys',
    'mid-wales',
    'south-wales',
    'welsh-railways',
  ]) {
    if (!guideSlugs.includes(slug)) {
      throw new Error(`Guides menu is missing ${slug}: ${JSON.stringify(guideSlugs)}`);
    }
  }
  const guideGroups = await evaluate(
    `[...document.querySelectorAll('.guide-group')].map((item) => ({
      id: item.getAttribute('data-guide-group'),
      count: item.querySelector('.guide-group-count')?.textContent ?? '',
    }))`,
  );
  const expectedGroups = [
    { id: 'mineral', count: '5' },
    { id: 'geographical', count: '5' },
    { id: 'historical', count: '9' },
  ];
  if (JSON.stringify(guideGroups) !== JSON.stringify(expectedGroups)) {
    throw new Error(`Guides menu groups are wrong: ${JSON.stringify(guideGroups)}`);
  }
  for (const [slug, zoom] of [
    ['welsh-silver', 7.2],
    ['mid-wales', 8.4],
    ['south-wales', 8.6],
    ['welsh-railways', 7.5],
  ]) {
    const opened = await openGuide(slug);
    if (!opened) throw new Error(`${slug} guide link not found`);
    await waitForSelector('.guide-panel h1');
    const state = await search();
    if (state.guide !== slug || Number(state.z) !== zoom) {
      throw new Error(`${slug} guide start state not applied: ${JSON.stringify(state)}`);
    }
    await evaluate(`document.querySelector('[data-control="guide.close"]')?.click()`);
    await sleep(600);
  }
  const openedCoal = await openGuide('welsh-coal');
  if (!openedCoal) throw new Error('Welsh Coal guide link not found');
  await waitForSelector('.guide-panel h1');
  await waitForSelector('[data-guide-state="big-pit"]');
  const coalOpen = await search();
  if (coalOpen.guide !== 'welsh-coal' || coalOpen.commodities !== 'COAL') {
    throw new Error(`coal guide did not open: ${JSON.stringify(coalOpen)}`);
  }
  if (Number(coalOpen.z) !== 7.2) {
    throw new Error(
      `coal guide start state did not set the camera: ${JSON.stringify(coalOpen)}`,
    );
  }

  await evaluate(`document.querySelector('[data-guide-state="big-pit"]')?.click()`);
  await sleep(1500);
  const bigPit = await search();
  if (bigPit.guide !== 'welsh-coal') {
    throw new Error(`coal guide closed on a state link: ${JSON.stringify(bigPit)}`);
  }
  if (bigPit.site !== 'wls:big-pit-coal-mine-4cc13b' || bigPit.commodities !== 'COAL') {
    throw new Error(`Big Pit state not applied: ${JSON.stringify(bigPit)}`);
  }
  if (
    !(await evaluate(
      `!!document.querySelector('.guide-panel') && !!document.querySelector('.detail')`,
    ))
  ) {
    throw new Error('coal guide and Big Pit panel did not coexist');
  }

  await evaluate(`document.querySelector('[data-control="guide.close"]')?.click()`);
  await sleep(600);
  const coalClosed = await search();
  if (coalClosed.guide) {
    throw new Error(`coal close kept guide= in the URL: ${JSON.stringify(coalClosed)}`);
  }
  if (coalClosed.commodities !== 'COAL') {
    throw new Error(`coal close changed the filters: ${JSON.stringify(coalClosed)}`);
  }

  const openedAnglesey = await openGuide('anglesey');
  if (!openedAnglesey) throw new Error('Anglesey guide link not found');
  await waitForSelector('.guide-panel h1');
  await waitForSelector('[data-guide-state="parys"]');
  const angleseyOpen = await search();
  if (
    angleseyOpen.guide !== 'anglesey' ||
    angleseyOpen.districts !== 'anglesey'
  ) {
    throw new Error(`Anglesey guide did not open: ${JSON.stringify(angleseyOpen)}`);
  }
  if (Number(angleseyOpen.z) !== 9.8) {
    throw new Error(
      `Anglesey start state did not set the camera: ${JSON.stringify(angleseyOpen)}`,
    );
  }

  await evaluate(`document.querySelector('[data-guide-state="parys"]')?.click()`);
  await sleep(1500);
  const parys = await search();
  if (parys.guide !== 'anglesey') {
    throw new Error(`Anglesey guide closed on a state link: ${JSON.stringify(parys)}`);
  }
  if (
    parys.site !== 'wls:parys-mountain-393517' ||
    parys.commodities !== 'CU' ||
    parys.districts !== 'anglesey'
  ) {
    throw new Error(`Parys state not applied: ${JSON.stringify(parys)}`);
  }
  if (
    !(await evaluate(
      `!!document.querySelector('.guide-panel') && !!document.querySelector('.detail')`,
    ))
  ) {
    throw new Error('Anglesey guide and Parys panel did not coexist');
  }

  await evaluate(`document.querySelector('[data-control="guide.close"]')?.click()`);
  await sleep(600);
  const angleseyClosed = await search();
  if (angleseyClosed.guide) {
    throw new Error(
      `Anglesey close kept guide= in the URL: ${JSON.stringify(angleseyClosed)}`,
    );
  }
  if (angleseyClosed.commodities !== 'CU' || angleseyClosed.districts !== 'anglesey') {
    throw new Error(
      `Anglesey close changed the filters: ${JSON.stringify(angleseyClosed)}`,
    );
  }

  const openedNeolithic = await openGuide('neolithic');
  if (!openedNeolithic) throw new Error('Neolithic guide link not found');
  await waitForSelector('.guide-panel h1');
  await waitForSelector('[data-guide-state="graig-lwyd"]');
  await sleep(1500);
  const neolithicOpen = await search();
  if (neolithicOpen.guide !== 'neolithic') {
    throw new Error(`Neolithic guide did not open: ${JSON.stringify(neolithicOpen)}`);
  }
  if (Number(neolithicOpen.z) !== 7.6) {
    throw new Error(
      `Neolithic start state did not set the camera: ${JSON.stringify(neolithicOpen)}`,
    );
  }
  if (String(neolithicOpen.layers ?? '').split(',').includes('sites')) {
    throw new Error(
      `Neolithic start state shows sites: ${JSON.stringify(neolithicOpen)}`,
    );
  }

  await evaluate(`document.querySelector('[data-guide-state="graig-lwyd"]')?.click()`);
  await sleep(1200);
  const graigLwyd = await search();
  if (
    graigLwyd.guide !== 'neolithic' ||
    graigLwyd.theme !== 'neolithic-wales' ||
    graigLwyd.stop !== '0' ||
    graigLwyd.view !== 'stop'
  ) {
    throw new Error(`Graig Lwyd stop not applied: ${JSON.stringify(graigLwyd)}`);
  }
  if (String(graigLwyd.layers ?? '').split(',').includes('sites')) {
    throw new Error(`Graig Lwyd state shows sites: ${JSON.stringify(graigLwyd)}`);
  }

  const openedTwentieth = await openGuide('twentieth-century');
  if (!openedTwentieth) throw new Error('Twentieth-century guide link not found');
  await waitForSelector('.guide-panel h1');
  await waitForSelector('[data-guide-state="senghenydd"]');
  const twentiethOpen = await search();
  if (twentiethOpen.guide !== 'twentieth-century') {
    throw new Error(
      `Twentieth-century guide did not open: ${JSON.stringify(twentiethOpen)}`,
    );
  }
  await evaluate(`document.querySelector('[data-guide-state="senghenydd"]')?.click()`);
  await sleep(1200);
  const senghenydd = await search();
  if (
    senghenydd.guide !== 'twentieth-century' ||
    senghenydd.site !== 'wls:universal-colliery-senghenydd-ea0f8d' ||
    senghenydd.commodities !== 'COAL' ||
    senghenydd.districts !== 'unassigned'
  ) {
    throw new Error(`Senghenydd state not applied: ${JSON.stringify(senghenydd)}`);
  }

  await evaluate(`document.querySelector('[data-control="guide.close"]')?.click()`);
  await sleep(600);
  const twentiethClosed = await search();
  if (twentiethClosed.guide) {
    throw new Error(
      `Twentieth-century close kept guide= in the URL: ${JSON.stringify(twentiethClosed)}`,
    );
  }

  await send('Emulation.setDeviceMetricsOverride', {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  await send('Page.navigate', { url: `${URL}?guide=welsh-gold&e2e=1` });
  await waitForSelector('.guide-panel h1');
  const actionsOverflow = await evaluate(
    `document.querySelector('.topbar-actions').getBoundingClientRect().right > innerWidth + 1`,
  );
  if (actionsOverflow) {
    throw new Error('topbar actions overflow at 390px');
  }
  const bottomSheet = await evaluate(
    `getComputedStyle(document.querySelector('.guide-panel')).position`,
  );
  if (bottomSheet !== 'fixed') {
    throw new Error(`mobile guide is not a fixed sheet: ${bottomSheet}`);
  }
  await evaluate(`document.querySelector('.guide-sheet-toggle')?.click()`);
  await sleep(300);
  if (!(await evaluate(`document.querySelector('.guide-panel')?.classList.contains('sheet-hidden')`))) {
    throw new Error('mobile guide did not collapse');
  }
  await evaluate(`document.querySelector('.guide-sheet-toggle')?.click()`);
  await sleep(300);
  if (await evaluate(`document.querySelector('.guide-panel')?.classList.contains('sheet-hidden')`)) {
    throw new Error('mobile guide did not reopen');
  }
  await send('Emulation.clearDeviceMetricsOverride');

  if (errors.length > 0) {
    throw new Error(`console errors: ${errors.join(' | ')}`);
  }
  console.log('CDP smoke passed.');
} finally {
  try {
    socket?.close();
  } catch {
    /* ignore */
  }
  chromium?.kill('SIGTERM');
  try {
    process.kill(-preview.pid, 'SIGTERM');
  } catch {
    preview.kill('SIGTERM');
  }
  fs.rmSync(userDir, { recursive: true, force: true });
}
