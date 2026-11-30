// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

/**
 * Legal chrome: the AGPL section 13 source offer and the data-licence links.
 *
 * This module is pure. The source URL is a constant, so the same attribution
 * is produced at build time and in tests.
 */

export const SOURCE_CODE_URL = 'https://github.com/PatrickMockridge/geocymru';
export const SOURCE_CODE_LABEL = 'Source code (AGPL-3.0-or-later)';
export const CODE_LICENCE = 'AGPL-3.0-or-later';
export const LICENCE_URL = `${SOURCE_CODE_URL}/blob/main/LICENSE`;
export const NOTICE_URL = `${SOURCE_CODE_URL}/blob/main/NOTICE`;

/** MapLibre customAttribution HTML. `base` is the Vite BASE_URL. */
export function attributionHtml(base: string): string {
  return [
    'Mines: Natural Resources Wales',
    'Geology: BGS © UKRI',
    'OSM contributors (ODbL 1.0)',
    'OHM contributors (CC0 1.0)',
    `<a href="${SOURCE_CODE_URL}">${SOURCE_CODE_LABEL}</a>`,
    `<a href="${base}data/licences.json">data licences</a>`,
    `<a href="${base}data/llms.txt">data notes</a>`,
  ].join(' · ');
}
