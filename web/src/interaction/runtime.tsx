// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  type ReactNode,
} from 'react';
import { create } from 'zustand';
import { runTransition, type MapPort, type UrlPort } from './effects';
import type { Action, Lookups, UiState } from './model';
import { INITIAL_STATE, reduce } from './reduce';

export const useUiStore = create<UiState>(() => INITIAL_STATE);

export function useUiState<T>(selector: (state: UiState) => T): T {
  return useUiStore(selector);
}

const noopMap: MapPort = {
  applyPaint: () => undefined,
  terrainPitch: () => undefined,
  flyTo: () => undefined,
  fitBounds: () => undefined,
  fitUnit: () => undefined,
  notice: () => undefined,
};

export const browserUrlPort: UrlPort = {
  write: (mode, search) => {
    const url = `${window.location.pathname}?${search}`;
    if (url === `${window.location.pathname}${window.location.search}`) return;
    if (mode === 'push') window.history.pushState(null, '', url);
    else window.history.replaceState(null, '', url);
  },
};

export interface InteractionPorts {
  readonly map: MapPort | null;
  readonly lookups: Lookups;
  readonly url: UrlPort;
}

const EMPTY_LOOKUPS: Lookups = {
  site: () => null,
  unit: () => null,
  reach: () => null,
  theme: () => false,
  entity: () => false,
  district: () => false,
  org: () => null,
  asset: () => null,
  guide: () => false,
};

const InteractionContext = createContext<InteractionPorts>({
  map: null,
  lookups: EMPTY_LOOKUPS,
  url: browserUrlPort,
});

export function InteractionProvider({
  map,
  lookups,
  url = browserUrlPort,
  children,
}: {
  readonly map: MapPort | null;
  readonly lookups: Lookups;
  readonly url?: UrlPort;
  readonly children: ReactNode;
}) {
  const value = useMemo(() => ({ map, lookups, url }), [map, lookups, url]);
  return <InteractionContext.Provider value={value}>{children}</InteractionContext.Provider>;
}

export function useInteractionPorts(): InteractionPorts {
  return useContext(InteractionContext);
}

let activePorts: InteractionPorts = {
  map: null,
  lookups: EMPTY_LOOKUPS,
  url: browserUrlPort,
};

/** App installs the live map/lookups here once the map and data are ready. */
export function setInteractionPorts(ports: InteractionPorts): void {
  activePorts = ports;
}

export function useDispatch(): (action: Action) => void {
  return useCallback((action: Action) => {
    const transition = reduce(useUiStore.getState(), action, activePorts.lookups);
    useUiStore.setState(transition.state, true);
    runTransition(transition, {
      map: activePorts.map ?? noopMap,
      url: activePorts.url,
    });
  }, []);
}
