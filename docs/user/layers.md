# Layers and the legend

The **Layers** section of the sidebar controls what the map draws. **All** and
**None** set the whole group. Layer visibility is separate from the site
filters: hiding a layer stops it drawing, while a filter changes which sites
the register selects. A hidden layer is still selected in the data.

## Layer families

The layer list follows `config/layers.yaml`:

- **Mine, quarry and working sites** — the site register itself.
- **Bedrock geology (BGS 1:625k)**, **Superficial deposits (BGS 1:625k)** and
  **Faults** — the regional geological base. Faults are thin solid charcoal
  lines, distinct from the coloured and dashed railway layers.
- **Geological Conservation Review sites** and **Regionally Important
  Geodiversity Sites** — statutory and regionally important geosites.
- **Mining districts (approximate)** — the interpreted district boundaries.
- **Recorded mine and quarry features** — NMRW heritage features such as adits,
  shafts, levels, spoil, leats, inclines, engine houses and water wheels.
- **Terrain hillshade** and **Elevation tint** — relief context.
- **Named rivers (WFD)** and **Contours (50 m, index 250 m)** — hydrography and
  topography.
- **Alluvial gold screening (estimate)** — modelled reaches, not a resource.
- **Interpreted mine trends** — structural clusters and trend lines.
- **Railways — current**, **Preserved / tourist railways**, **Former railway
  lines (OSM)** and **Historical network (OpenHistoricalMap)** — four separate
  railway toggles. The OSM current and preserved layers show what operates
  today; the former layer shows closed trackbeds, industrial spurs, inclines
  and tramroads where OSM records them, coloured by class; the OHM layer shows
  dated historical routes, coloured by era.

The three OpenStreetMap railway layers are a separate ODbL collection. The
OpenHistoricalMap layer is a separate CC0 collection. Neither is a complete
railway history: OSM carries the surviving and mapped industrial detail, while
OHM is strongest on dated main and branch lines. See
[Sources and licences](../sources.md).

## The legend

**Colour sites by** changes the site symbol and the legend:

- **Site type** — mine, quarry, working and the other register types.
- **Access type** — the inferred access class.
- **Depth class** — the inferred depth band, never a point measurement.

The legend below the selector follows that choice. It also includes the
geological unit key when a geology layer is visible, and a gauge, class or era
key when the relevant railway layer is visible. Clicking a legend entry
highlights the corresponding map features where the layer supports it;
**Clear highlight** removes the highlight.

A layer's colour and symbol are a cartographic aid, not an additional evidence
class. Read the record panel for the stated and inferred values. The rendering
contract is in the [rendering standard](../rendering-standard.md).
