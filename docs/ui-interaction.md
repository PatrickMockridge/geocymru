# UI interaction standard

The map and sidebar share one interaction algebra. Components and map handlers
do not mutate selection or move the camera directly; they emit an `Action`.
The end-to-end render law, the MapLibre boundary and the conformance gates are
in [rendering-standard.md](rendering-standard.md).

## Algebra

```
State × Action  ->  State × Effect*
Effect          ->  interpreted by effects.ts

Effect = flyTo | fitBounds | fitUnit | terrainPitch | writeUrl | notice
```

- `web/src/interaction/model.ts` defines the closed `Focus`, `Action`, `Effect`
  and `UiState` sums/products.
- `reduce.ts` is pure and exhaustive: every action is handled, and
  `assertNever` makes a new action a compile error.
- `effects.ts` is the only interpreter of camera motion, terrain pitch, URL
  writes and notices. No component calls `flyTo`, `fitBounds`, `pushState` or
  `replaceState`. `applyPaint` applies a `Scene` and never moves the camera.
- `runtime.tsx` exposes `useDispatch`; the Zustand store holds `UiState`, not
  five nullable selection fields.
- `match.ts` provides the expression form of exhaustive elimination.

This is a small lambda-calculus-style discipline: algebraic data types,
total eliminators, composition over ambient effects. Effects are values, not
hidden side effects inside event handlers.

## Two click classes

| Class | Features | Result |
|---|---|---|
| Selectable | site, district, precious unit, history stop, tenure asset/org link | opens exactly one right-hand panel; never moves the camera |
| Informational | heritage, GCR/RIGS geosite, bedrock, superficial, fault, tract | opens one anchored popover with a record/dataset link |
| Decorative | hillshade, selection halos | no pointer cursor, no click |

One `queryRenderedFeatures` call and one arbitration function pick a single
feature by declared priority: history stop > precious site > site > district >
precious unit > tract > heritage > geosite > fault > superficial > bedrock.
Labels are in the same feature spec as their pins.

Clicking empty map closes a popover only. A detail panel closes via its × or
Escape.

## Map marks

| Feature | Mark | Click |
|---|---|---|
| Mine, quarry or working | filled circle | site panel |
| History stop | numbered diamond | theme panel at that stop |
| Precious occurrence | small diamond | site panel |
| Heritage feature | square | info popover |
| GCR/RIGS geosite | triangle over polygon | info popover |
| Mining district | dashed outline | district panel |
| Precious unit | dashed outline | precious-unit panel |
| Screening tract | capture-scaled fill | info popover |
| Bedrock/superficial/fault | fill/line | info popover |
| Selected feature | amber halo | none |

The sidebar legend is generated from the registry and the active colour mode,
so site-type, access-type and depth-class colours are always explained. It also
lists heritage colours, precious-metals marks and the current highlight with a
**Clear highlight** action.

## Themes and map extent

Opening a theme never moves the camera. **Show theme extent** highlights every
documented and thematic site and fits their combined bounds. **Show stop on map**
flies to one stop. This prevents a Wales-wide theme such as Welsh gold from
collapsing to a single Dolaucothi point.

## URL and history

- One focus key is emitted: `site`, `district`, `theme` (+`stop`), `entity`,
  `unit`, `org` or `asset`. `province` is accepted as a legacy alias only.
- Tenure links accept full ids and emit slugs: `?org=anglesey-mining-plc`,
  `?asset=parys-mountain`.
- `colour=` and `precious=` carry the colour mode and overlay.
- Focus changes use `pushState`; map view, filters, layers, colour and overlay
  use `replaceState`; `popstate` hydrates focus and filters without moving the
  camera.
- `?unit=harlech-gold` is canonical; `?province=dolgellau-gold-belt` resolves
  through the legacy unit map.

## Labels

Visible labels come from `interaction/labels.ts` and `lib/*_LABELS` tables.
Raw ids, slugs and snake_case are not used as button text. Verbs are explicit:
**Open site**, **Open theme**, **Open precious unit**, **Show site on map**,
**Show theme extent**, **Show stop on map**, **Show precious unit on map**,
**Open stewardship record**, **Open asset**, **Show asset on map**,
**Clear highlight**, **View record / View dataset**, **View passage**. "Locate"
is not used.

## Gates

- `npm run gate:ui` — TypeScript, all unit/property tests, and
  `scripts/ui-gate.mjs`.
- `scripts/ui-gate.mjs` statically bans camera/URL writes outside the
  interpreter, `addLayer`/`addSource` outside the map builder, string-prefix
  routing and `split(':')` in components, `any`/non-null assertions in the
  interaction core, undocumented `data-control` ids, and the literal "Locate".
- `npm run gate:e2e` — builds and drives headless Chromium over CDP. It asserts
  that theme/site selection does not move the camera, theme extent and show-site
  do, and Back/Forward restore focus.
- `make web-check` runs `gate:ui`; `make web-e2e` runs `gate:e2e`;
  `make check-all` runs both.

The registry and contract tests require every feature kind to have a spec, every
map layer to map to a kind or `decorative`, every select spec to have an action,
every info spec to have a popover and record link, and every legend entry to be
present.
