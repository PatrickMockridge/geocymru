// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import maplibregl from 'maplibre-gl';

export const TERRAIN_MIN_ZOOM = 6;
export const TERRAIN_MAX_ZOOM = 11;

export interface TilePoint {
  readonly x: number;
  readonly y: number;
}

export function lonLatToTile(lon: number, lat: number, zoom: number): TilePoint {
  const n = 2 ** zoom;
  const x = ((lon + 180) / 360) * n;
  const clamped = Math.max(-85.05112878, Math.min(85.05112878, lat));
  const radians = (clamped * Math.PI) / 180;
  const y =
    (1 -
      Math.log(Math.tan(radians) + 1 / Math.cos(radians)) / Math.PI) /
    2 *
    n;
  return { x, y };
}

export function decodeTerrainRgb(red: number, green: number, blue: number): number {
  return -10000 + (red * 65536 + green * 256 + blue) * 0.1;
}

const tileCache = new Map<string, ImageData>();

async function loadTile(
  base: string,
  zoom: number,
  x: number,
  y: number,
): Promise<ImageData | null> {
  const key = `${zoom}/${x}/${y}`;
  const cached = tileCache.get(key);
  if (cached) return cached;
  try {
    const response = await fetch(`${base}data/terrain_rgb_tiles/${key}.png`);
    if (!response.ok) return null;
    const blob = await response.blob();
    const bitmap = await createImageBitmap(blob);
    const canvas = document.createElement('canvas');
    canvas.width = bitmap.width;
    canvas.height = bitmap.height;
    const context = canvas.getContext('2d');
    if (!context) return null;
    context.drawImage(bitmap, 0, 0);
    const data = context.getImageData(0, 0, bitmap.width, bitmap.height);
    tileCache.set(key, data);
    if (tileCache.size > 32) {
      const oldest = tileCache.keys().next().value;
      if (oldest !== undefined) tileCache.delete(oldest);
    }
    return data;
  } catch {
    return null;
  }
}

export async function sampleElevation(
  base: string,
  lon: number,
  lat: number,
  zoom = TERRAIN_MAX_ZOOM,
): Promise<number | null> {
  const tile = lonLatToTile(lon, lat, zoom);
  const x = Math.floor(tile.x);
  const y = Math.floor(tile.y);
  const data = await loadTile(base, zoom, x, y);
  if (!data) return null;
  const px = Math.min(data.width - 1, Math.max(0, Math.floor((tile.x - x) * data.width)));
  const py = Math.min(data.height - 1, Math.max(0, Math.floor((tile.y - y) * data.height)));
  const offset = (py * data.width + px) * 4;
  if (data.data[offset + 3] === 0) return null;
  return decodeTerrainRgb(data.data[offset], data.data[offset + 1], data.data[offset + 2]);
}

export class ElevationReadout implements maplibregl.IControl {
  private container: HTMLDivElement | null = null;
  private timer: number | null = null;

  constructor(private readonly base: string) {}

  onAdd(map: maplibregl.Map): HTMLElement {
    const container = document.createElement('div');
    container.className = 'elevation-readout';
    container.dataset.control = 'map.elevation';
    container.textContent = '—';
    this.container = container;
    map.on('mousemove', (event) => {
      if (this.timer !== null) return;
      this.timer = window.setTimeout(() => {
        this.timer = null;
      }, 120);
      const zoom = Math.min(
        TERRAIN_MAX_ZOOM,
        Math.max(TERRAIN_MIN_ZOOM, Math.round(map.getZoom() + 2)),
      );
      void sampleElevation(this.base, event.lngLat.lng, event.lngLat.lat, zoom).then((value) => {
        container.textContent = value === null ? '—' : `${Math.round(value)} m`;
      });
    });
    map.on('mouseout', () => {
      container.textContent = '—';
    });
    return container;
  }

  onRemove(): void {
    if (this.timer !== null) window.clearTimeout(this.timer);
    this.container?.remove();
    this.container = null;
  }
}
