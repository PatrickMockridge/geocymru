# Navigate the map

Open <https://patrickmockridge.github.io/geocymru/>. The application is one
page: a top bar, a left sidebar and the map. On a narrow screen the sidebar
becomes a drawer and the top bar offers a **Filters** button to open it.

## The top bar

- **Guides ▾** opens the guided-tour catalogue, grouped as Mineral,
  Geographical and Historical. See [Guided tours](guided-tours.md).
- **Docs** opens this handbook in a new tab.
- **Agent data notes** opens `data/llms.txt`, a short machine-readable summary
  for AI agents.

The **Filters** button is visible on mobile only. It opens the sidebar drawer;
the drawer's close button returns to the map.

## The sidebar

The sidebar holds the search box, the site count, the layer and legend
controls, the interpretive overlays, guided tours, mining history themes, the
3D terrain toggle, the site filters and the data downloads. The sections are
collapsible. [Layers and the legend](layers.md) and [Filtering sites](filters.md)
cover them in detail.

## Moving around

- Drag to pan and scroll or pinch to zoom. The navigation buttons at the
  bottom right zoom in and out; there is no compass.
- A metric scale bar sits at the bottom left.
- The map is bounded to Wales. You cannot pan into England or out to sea past
  the working extent.
- When 3D terrain is enabled, a small elevation readout appears. The toggle is
  in the sidebar's **Terrain** section; the pitch is a rendering effect, not a
  data claim.

The view is part of the URL. Panning or zooming updates the address bar, so a
copied address restores the camera. See [Sharing and URLs](sharing.md).

## What a click does

Clicks are prioritised so that a small mark is never swallowed by a large
polygon:

- **Site pins** and precious-metal occurrence pins open a record panel for that
  site.
- **District fills and precious-unit boundaries** open the area panel for that
  district or unit.
- **Heritage features, geology polygons, faults and railway lines** open an
  informational popover anchored to the feature. Railway popovers include the
  gauge, class, era, recorded dates, source and mapped length; OpenStreetMap
  and OpenHistoricalMap features link to their own records.
- **Co-located pins** open a short list, one entry per record, rather than
  choosing one arbitrarily.
- Clicking the map background dismisses a popover. It does not close a record
  panel; use the panel's close button.

Opening a record does not move the camera. When you want the camera to move,
use the explicit **Show site on map**, **Show theme extent** or **Show unit on
map** action in the panel. The full click-class and pin rules are in the
[UI interaction standard](../ui-interaction.md).
