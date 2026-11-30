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

## Pin standard

A **pin** is a rendered point feature in `PIN_LAYER_IDS`: site circles and
labels, precious occurrences, history stops, heritage points, and GCR/RIGS
symbols. Pins obey one rule, whatever their layer.

1. **Pins outrank areas.** The click queries pin layers in a 16 CSS px box. A
   pin within the 12 px hit radius wins over every district, unit, tract,
   geosite polygon, fault or geology polygon.
2. **Nearest pin wins.** Candidates are ranked by projected distance to the
   feature anchor, then declared kind priority, then stable record key. The
   result order of `queryRenderedFeatures` never decides.
3. **Coincident pins list their records.** Distinct records anchored within
   4 px of the winner open a record list; choosing one opens its normal
   surface. Circle, label and symbol features for one record deduplicate.
4. **Every pin has a stable key.** `site:<site_id>`,
   `history:<theme_id>:<stop_index>`, `heritage:<nprn>` and `geosite:<ref>`.
   The key is shown in the record list and in the site panel.
5. **Every pin opens a point-specific surface.** Site and precious pins open
   the site panel; history stops open the stop panel; heritage and geosite pins
   open their own popover. A pin never opens a district, unit or theme area.
6. **Areas need area geometry.** If no pin is within tolerance, a second
   exact-point query selects an area. A near miss outside a polygon does not
   open its panel.
7. **The cursor follows the click class.** Pointer for selectable pins and
   areas, help for informational pins, default for decorative layers.

## Click classes

| Class | Features | Result |
|---|---|---|
| Selectable pin | site, precious occurrence, history stop | one point-specific right-hand panel; never moves the camera |
| Informational pin | heritage, GCR/RIGS geosite | one anchored popover for that record |
| Selectable area | district, precious unit | one area panel, only from area geometry |
| Selectable line | alluvial gold estimate | one reach panel, only from reach geometry |
| Informational line | interpreted mine trend | one anchored popover with cluster facts |
| Informational line | railway line | one anchored popover with gauge, class, era, status, dates and the source-record link |
| Informational area | tract, bedrock, superficial, fault | one anchored popover |
| Decorative | hillshade, selection halos | no pointer cursor, no click |

Priority is point-first: history stop > precious site > site > heritage >
GCR > RIGS > fault > railway line > alluvial reach > mine trend > district >
precious unit > tract > superficial > bedrock.
Labels are in the same feature spec as their pins.

Clicking empty map closes a popover only. A detail panel closes via its × or
Escape. The record list is transient: it writes no focus into the URL.

## Map marks

| Feature | Mark | Click |
|---|---|---|
| Mine, quarry or working | filled circle | site panel |
| History stop | numbered diamond | history-stop panel |
| Precious occurrence | small diamond | site panel |
| Heritage feature | square | info popover |
| GCR/RIGS geosite | triangle over polygon | info popover |
| Mining district | dashed outline | district panel |
| Precious unit | dashed outline | precious-unit panel |
| Screening tract | capture-scaled fill | info popover |
| Interpreted mine trend | dashed commodity-coloured line | info popover |
| Railway line | gauge/class/era-coloured line, narrow gauge bold | info popover |
| Bedrock/superficial/fault | fill/line | info popover |
| Selected feature | amber halo | none |
| Co-located records | record list panel | one choice, then that record |

The sidebar legend is generated from the registry and the active colour mode,
so site-type, access-type and depth-class colours are always explained. It also
lists heritage colours, precious-metals marks and the current highlight with a
**Clear highlight** action.

## Themes and map extent

Opening a theme never moves the camera. **Show theme extent** highlights every
documented and thematic site and fits their combined bounds. **Show stop on map**
flies to one stop. This prevents a Wales-wide theme such as Welsh gold from
collapsing to a single Dolaucothi point.

## Guides

A guide is a reading surface, not a focus. It opens in a wide pane over the
sidebar and keeps the map interactive. `?guide=<slug>&section=<id>` selects it;
the guide can remain open while a site, theme, district, unit or reach panel is
selected.

- Inline map links are real `<a>` elements. Their `href` is the canonical state
  URL from `toSearchParams`; a normal click dispatches one `applyGuideState`
  action, while modifier/middle clicks open the deep link in a new tab.
- A named state is a complete `UrlStateModel`. The publisher expands it; the
  browser never merges a partial filter state.
- `openGuide` applies the guide's published start state. `applyGuideState`
  retains the current guide and section. Both use an exact `flyTo`; `hydrate`
  still does not move the camera.
- Theme links dispatch `openTheme`; cross-guide links dispatch `openGuide` with
  the target's start state; citation links scroll to the article bibliography.
- The reader never writes filters, the URL or the camera directly. All changes
  are actions interpreted by `effects.ts`.

Controls: `topbar.guide`, `sidebar.guide`, `guide.close`, `guide.section`,
`guide.explore`, `guide.state-link`, `guide.theme-link`, `guide.open`.

## URL and history

- One focus key is emitted: `site`, `district`, `theme` (+`stop`), `entity`,
  `unit`, `org` or `asset`. `province` is accepted as a legacy alias only.
- `guide` and `section` are a separate reading surface, not a focus. Opening or
  closing a guide, changing section and applying a guide state use
  `pushState`; the guide remains in the URL while focus and filters change.
- A history stop pin emits `?theme=<slug>&stop=<n>&view=stop`; the same URL
  without `view=stop` keeps the theme-at-stop panel. The record list is
  state-only and emits no focus key.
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
**Open site**, **Open theme**, **Open history stop**, **Open precious unit**,
**Open alluvial estimate**, **Show site on map**, **Show theme extent**,
**Show stop on map**, **Show precious unit on map**, **Show alluvial reach on map**,
**Open stewardship record**, **Open asset**,
**Show asset on map**, **Choose record**, **Clear highlight**,
**View record / View dataset**, **View passage**, **Open guide**,
**Close guide**, **Start the tour**, **Show this on the map**. "Locate" is not
used.

## Gates

- `npm run gate:ui` — TypeScript, all unit/property tests, and
  `scripts/ui-gate.mjs`.
- `scripts/ui-gate.mjs` statically bans camera/URL writes outside the
  interpreter, `addLayer`/`addSource` outside the map builder, string-prefix
  routing and `split(':')` in components, `any`/non-null assertions in the
  interaction core, undocumented `data-control` ids, and the literal "Locate".
- `npm run gate:e2e` — builds and drives headless Chromium over CDP. It asserts
  the pin standard (an offset pin click opens the site, a co-located group lists
  records, an empty area opens the district), that theme/site selection does not
  move the camera, theme extent and show-site do, and Back/Forward restore focus.
  The guide flow opens a tour, applies a state link, keeps the guide beside a
  site panel, restores it on Back and closes without changing filters.
- `make web-check` runs `gate:ui`; `make web-e2e` runs `gate:e2e`;
  `make check-all` runs both.

The registry and contract tests require every feature kind to have a spec, every
map layer to map to a kind or `decorative`, every select spec to have an action,
every info spec to have a popover and record link, and every legend entry to be
present.
