#!/usr/bin/env node
// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

// Capture a fixed set of review screenshots over the Chrome DevTools Protocol.
// Requires a built app (web/dist) and Chromium. Skips clearly when Chromium is
// unavailable. Output is gitignored under reports/review/<run>/shots.

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..', '..');
const RUN = '2026-11-29';
const PORT = 4174;
const DEBUG_PORT = 9223;
const URL = `http://127.0.0.1:${PORT}/`;
const OUT = path.join(ROOT, 'reports', 'review', RUN, 'shots');
const CHROMIUM = '/snap/bin/chromium';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

if (!fs.existsSync(CHROMIUM)) {
  console.log(`Review capture skipped: ${CHROMIUM} is not installed.`);
  process.exit(0);
}

async function waitFor(url, attempts = 120) {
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

async function published(pathname) {
  const response = await fetch(`${URL}data/${pathname}`);
  if (!response.ok) throw new Error(`fixture missing: ${pathname}`);
  return response.json();
}

function firstSiteWith(predicate) {
  return published('site_inference.json').then((all) => {
    for (const [siteId, value] of Object.entries(all)) {
      if (predicate(value)) return siteId;
    }
    return null;
  });
}

fs.mkdirSync(OUT, { recursive: true });
const preview = spawn(
  'npm',
  ['run', 'preview', '--', '--host', '127.0.0.1', '--port', String(PORT)],
  { cwd: path.join(ROOT, 'web'), stdio: 'ignore' },
);
const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'geocymru-review-chrome-'));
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
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${userDir}`,
      '--window-size=1440,900',
      'about:blank',
    ],
    { stdio: 'ignore' },
  );
  await waitFor(`http://127.0.0.1:${DEBUG_PORT}/json`);
  const targets = await (await fetch(`http://127.0.0.1:${DEBUG_PORT}/json`)).json();
  const page = targets.find((target) => target.type === 'page');
  if (!page) throw new Error('no Chromium page target');

  socket = new WebSocket(page.webSocketDebuggerUrl);
  let sequence = 0;
  const pending = new Map();
  const consoleErrors = [];
  socket.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    }
    if (message.method === 'Runtime.exceptionThrown') {
      consoleErrors.push(message.params?.exceptionDetails?.text ?? 'runtime exception');
    }
    if (message.method === 'Log.entryAdded' && message.params?.entry?.level === 'error') {
      consoleErrors.push(message.params.entry.text);
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const id = ++sequence;
      pending.set(id, resolve);
      socket.send(JSON.stringify({ id, method, params }));
    });
  await new Promise((resolve) => (socket.onopen = resolve));
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Log.enable');
  await send('Network.enable');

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

  const setViewport = async (width, height, mobile = false) => {
    await send('Emulation.setDeviceMetricsOverride', {
      width,
      height,
      deviceScaleFactor: 1,
      mobile,
    });
  };

  const waitForMap = async (selector = 'body[data-map-ready="true"]') => {
    for (let index = 0; index < 120; index += 1) {
      if (await evaluate(`!!document.querySelector(${JSON.stringify(selector)})`)) return;
      await sleep(250);
    }
    throw new Error(`selector not found: ${selector}`);
  };

  const waitForSelector = async (selector) => {
    for (let index = 0; index < 120; index += 1) {
      if (await evaluate(`!!document.querySelector(${JSON.stringify(selector)})`)) return;
      await sleep(250);
    }
    throw new Error(`selector not found: ${selector}`);
  };

  const navigate = async (pathname, selector = 'body[data-map-ready="true"]') => {
    await send('Page.navigate', { url: `${URL}${pathname}` });
    await waitForMap(selector);
    await sleep(1200);
  };

  const capture = async (name, pathname, viewport) => {
    const search = await evaluate('location.search');
    const response = await send('Page.captureScreenshot', { format: 'png', fromSurface: true });
    const data = response.result?.data;
    if (!data) throw new Error(`screenshot failed: ${name}`);
    fs.writeFileSync(path.join(OUT, `${name}.png`), Buffer.from(data, 'base64'));
    fs.writeFileSync(
      path.join(OUT, `${name}.json`),
      JSON.stringify(
        {
          name,
          url: `${URL}${pathname}`,
          search,
          viewport,
          captured_at: new Date().toISOString(),
          console_errors: [...consoleErrors],
        },
        null,
        2,
      ),
    );
    console.log(`captured ${name}`);
  };

  await setViewport(1440, 900, false);
  await navigate('/');
  await capture('01-default-desktop', '/', '1440x900');

  await setViewport(390, 844, true);
  await navigate('/');
  await capture('02-default-mobile', '/', '390x844');

  await setViewport(1440, 900, false);
  await navigate('/?layers=alluvial_gold,sites&z=9&lat=52.7&lon=-3.9');
  await capture(
    '03-alluvial-on',
    '/?layers=alluvial_gold,sites&z=9&lat=52.7&lon=-3.9',
    '1440x900',
  );

  const clusters = await published('mine_clusters.json');
  const trend = clusters.find((cluster) => cluster.trend_mid_lon != null);
  if (!trend) throw new Error('no published trend fixture');
  const trendPath = `/?layers=mine_structure,sites&z=10&lat=${trend.trend_mid_lat}&lon=${trend.trend_mid_lon}`;
  await navigate(trendPath);
  await capture('04-structure-on', trendPath, '1440x900');

  const structured = await firstSiteWith((value) => Boolean(value.structure));
  if (!structured) throw new Error('no site with structure');
  const structuredPath = `/?site=${encodeURIComponent(structured)}`;
  await navigate(structuredPath);
  await waitForSelector('.structure-section');
  await capture('05-site-structure', structuredPath, '1440x900');

  const probe = await firstSiteWith((value) => value.host_source === 'probe');
  if (probe) {
    const probePath = `/?site=${encodeURIComponent(probe)}`;
    await navigate(probePath);
    await waitForSelector('.detail');
    await capture('06-site-probe-host', probePath, '1440x900');
  }

  const precious = await published('precious/index.json');
  const unit = precious.units?.[0];
  if (unit) {
    const unitPath = `/?unit=${encodeURIComponent(unit.id)}`;
    await navigate(unitPath);
    await capture('07-precious-unit', unitPath, '1440x900');
  }

  const candidate = await firstSiteWith((value) => !value.structure);
  if (candidate) {
    await send('Network.setBlockedURLs', { urls: ['*site_sources.json*'] });
    const blockedPath = `/?site=${encodeURIComponent(candidate)}`;
    await navigate(blockedPath);
    await waitForSelector('.detail');
    await sleep(1800);
    await capture('08-site-no-sources', blockedPath, '1440x900');
    await send('Network.setBlockedURLs', { urls: [] });
  }

  if (consoleErrors.length > 0) {
    console.warn(`captured console errors: ${consoleErrors.join(' | ')}`);
  }
  console.log(`Review capture complete: ${OUT}`);
} finally {
  try {
    socket?.close();
  } catch {
    /* ignore */
  }
  chromium?.kill('SIGTERM');
  preview.kill('SIGTERM');
  fs.rmSync(userDir, { recursive: true, force: true });
}
