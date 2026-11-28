# UI interaction audit

This is the adversarial audit that motivated the interaction standard in
[ui-interaction.md](ui-interaction.md). It records the failures found and what
was changed. The normative render law is in
[rendering-standard.md](rendering-standard.md); the previously recorded
imperative layer gap (D2) is closed by the Stage 2 `Scene` refactor.

## State and navigation

| Finding | Status |
|---|---|
| Five nullable selection fields (`selected`, `selectedDistrict`, `selectedTheme`, `selectedEntity`, `selectedProvince`) encoded at most six meaningful states as 2^5 combinations | Fixed: one tagged `Focus` union |
| Focus priority implemented in three places, with URL writer and hydration using different orders | Fixed: one codec and one focus by construction |
| Browser Back/Forward did nothing (`replaceState` only, no `popstate`) | Fixed: push for focus, replace for view/filters, popstate hydrates |
| `colourBy` and overlay-only precious state were absent from the URL | Fixed: `colour=` and `precious=` |
| `/province=` links used a slug that did not resolve; legacy mapping was ad hoc | Fixed: canonical `unit=`, legacy `province=` resolved through the unit map |
| Opening a precious unit always fit the map, and “Show unit on map” fit again | Fixed: selection is panel-only; only the explicit show action fits |
| Opening a theme zoomed to one stop (Welsh gold → Dolaucothi) | Fixed: theme opens the panel; “Show theme extent” fits all theme sites; each stop has its own show action |
| “Locate” selected a site and closed the panel being read | Fixed: “Show site on map” keeps the panel; the Locate verb is gone |
| Search result pick flew the map while every other site-open path did not | Fixed: search opens the panel; an explicit show action moves the camera |
| Hiding the precious overlay also closed the unit panel | Fixed: overlay and focus are independent |
| Map background click closed every panel | Fixed: it dismisses a map popover only |
| Invalid `?entity=` / `?province=` flashed a panel or silently dropped the focus | Fixed: hydration resolves focus and reports a notice when the record is missing |

## Map features and pins

| Finding | Status |
|---|---|
| One click could open a district panel and a bedrock popup, and heritage popups were overwritten by bedrock | Fixed: one click handler, one arbitration by feature priority, one popover |
| Heritage was the only point layer opening a popover; sites/districts/units opened panels | Fixed: two explicit click classes |
| Precious occurrence pins looked like site pins but were inert | Fixed: small diamonds with a real site action |
| History focus markers were inert and clicking one closed the theme | Fixed: numbered diamonds that open the theme stop |
| Screening tracts and unit borders were dead zones | Fixed: tracts open an info popover; unit borders are selectable |
| Site labels were not clickable and clicking one closed the panel | Fixed: labels share the parent feature spec |
| Bedrock fill set a pointer cursor everywhere, so the cursor meant nothing | Fixed: pointer = selectable, help = informational, default = decorative |
| No legend for access/depth/heritage/precious/district colours; site-type legend stayed wrong in other modes | Fixed: registry-generated legend with the active colour mode |
| District fill was nearly invisible but fully clickable | Fixed: visible outline and a selected halo |

## Pin standard (2026-11-28)

| Finding | Status |
|---|---|
| A click a few pixels off a site circle returned a district/unit polygon and opened an area panel | Fixed: a 16 px pin query selects the nearest pin within 12 px before any area query |
| Same-kind ties depended on `queryRenderedFeatures` order | Fixed: ties are ordered by stable `recordKey`; pinned by tests |
| 116 coordinate groups held 2–3 distinct site records but only one was reachable | Fixed: distinct records within 4 px open a record list with one entry per record |
| A site and its precious overlay mark could act as different records | Fixed: both share `site:<site_id>` and deduplicate |
| History stop pins opened the theme/area panel | Fixed: stop pins open a stop-specific panel with stop citations and an explicit theme link |
| Heritage pins had no stable identity | Fixed: NPRN (or the Coflein URL) is the record key and appears in the popover |
| Precious-site pins dropped county, source geology, last year and confidence | Fixed: the search index carries these fields for every site entry |
| A declared `precious-sites-circles` layer did not exist | Fixed: a 12 px hit circle now backs the diamond |
| Every hit set a pointer cursor, including informational features | Fixed: cursor follows the click class |

## Labels and accessibility

| Finding | Status |
|---|---|
| Raw IDs, slugs and snake_case appeared as visible labels | Fixed: `interaction/labels.ts` and shared label tables; raw ids are fallbacks only |
| The same `.chip` class styled static and clickable chips identically | Partly fixed: interactive chips are buttons with `aria-pressed`; static chips remain spans |
| Search dropdown unmounted on blur after 150 ms, so Tab could not reach results | Fixed: focus-within blur handling, listbox roles, Escape |
| Close buttons used inconsistent aria labels (“Close”, “Close site”, etc.) | Fixed where touched: descriptive labels and `data-control` |
| No keyboard equivalent for map canvas features | Open: map canvas access is out of scope for this pass; search, panels and popovers are keyboard-accessible |

## Standard and gates

The replacement is a pure interaction core:

- `web/src/interaction/model.ts` — `Focus`, `Action`, `Effect`, `UiState`.
- `reduce.ts` — pure, exhaustive `(state, action) -> (state, effects)`.
- `effects.ts` — the only camera/URL interpreter.
- `registry.ts` — feature kinds, marks, click classes, priority, legend refs.
- `contracts.ts` — executable control table.
- `guards.ts`/`scripts/ui-gate.mjs` — static boundary rules.
- `scripts/cdp-smoke.mjs` — end-to-end click/URL/camera checks.

Gates: `npm run gate:ui`, `npm run gate:e2e`, `make check-all`.

## Remaining limits

- `?tract=` is not yet a focus deep link; tracts are informational popovers.
- The map layer builders still construct layers imperatively in `map.ts`; the
  click/cursor/legend registry is centralised, but a fully pure layer plan is
  the next step.
- Full keyboard access to individual map canvas features is out of scope for
  this pass.

## Tenure and corpus additions (2026-11-28)

| Control | Result |
|---|---|
| `?asset=` / `?org=` deep links | Open the asset or stewardship panel; no camera move |
| `panel.show-asset` | Fits the asset's sites; panel stays open |
| `panel.open-asset` / `panel.open-org` | Opens the linked tenure panel |
| `panel.open-passage` / `panel.close-passage` | Opens or closes an OCR passage inline; no camera effect |

The Stewardship section is panel-only and shows an as-of date, never an
unqualified present-tense owner. The corpus passage view is labelled as OCR and
never appears for citation-only works.
