# Claims register — BGS datasets

Every public or code-level claim about a BGS source that this review can change.
Status is final after adjudication: `supported`, `supported_with_caveat`,
`different_source`, `partly_supported` or `unsupported`.

| ID | Claim | Where it appears | Why it matters | Evidence to check | Status |
|---|---|---|---|---|---|
| C-BGS-01 | BGS 1:50k is premium and excluded; the vector product is not used. | `config/sources.yaml:578-591` (`bgs_premium`); `docs/sources.md` excluded table; `web/public/data/llms.txt`; `Sidebar.tsx` footer; `src/geocymru/ingest/bgs.py:9-11` | A lane change would require a paid licence and a new publication path. | WMS `GetCapabilities` `AccessConstraints`/`Fees`; BGS product page; data.gov.uk record | supported_with_caveat |
| C-BGS-02 | The geology layer is BGS 1:625k, not site-scale. | `docs/methodology.md` known limits; `config/layers.yaml` bedrock/superficial/faults; `web/public/data/llms.txt` | Any 50k inference claim would change this limit. | Current source and tile metadata; 50k service scale | supported |
| C-BGS-03 | The inference uses no geochemistry or geophysics. | `docs/methodology.md` structural-model limits; `docs/precious-metals.md` precious limits | This is the gap the review is testing. | `src/geocymru/infer/`, `src/geocymru/precious/`, `config/` | supported |
| C-BGS-04 | BGS WMS services are delivered under the Open Government Licence. | BGS WMS landing page; service `GetCapabilities` | OGL would permit display and possibly derived publication; the product pages conflict. | `AccessConstraints` and `Fees` for each service; BGS product page; data.gov.uk metadata | different_source |
| C-BGS-05 | HiRes airborne geophysics covers Wales. | Owner's working assumption; not a current app claim | HiRes1 coverage may be only the north Midlands/Welsh Borderland; Anglesey is separate. | Service bbox; survey reports; coverage intersection | unsupported |
| C-BGS-06 | The radon atlas is OGL and downloadable. | BGS radon dataset page; `GetCapabilities` | OGL would permit a context layer; the scientific use is separate. | Dataset page; download terms; attribution | different_source |
| C-BGS-07 | GeoIndex is free and OGL. | BGS GeoIndex pages | GeoIndex themes have different licences; minerals metadata says "other restrictions". | Service `GetCapabilities`; per-theme metadata; data.gov.uk | unsupported |
| C-BGS-08 | Stream-sediment geochemistry 500 m grids are OGL and cover Wales. | BGS UK stream-sediment page | This is the leading open inference candidate. | Dataset page; download terms; element list; coverage | supported_with_caveat |
| C-BGS-09 | The soil geochemical atlas 1 km grid is OGL and covers England and Wales. | BGS advanced soil atlas page; UKSO | A second interpolated geochemical surface could double count. | Dataset page; UKSO record; download terms | supported_with_caveat |
| C-BGS-10 | The app surfaces per-layer BGS attribution. | `config/layers.yaml` has `licence`/`attribution`; `web/src/lib/legal.ts` is hardcoded | A new BGS layer needs visible, correct attribution. | `layers.json` emission; `legal.ts`; `Sidebar.tsx`; `licences.json` | partly_supported |
| C-BGS-11 | A WMS layer can be rendered by the current `raster` path. | `web/src/map/map.ts:addRasterLayer` only uses local `{z}/{x}/{y}.png` | A WMS overlay needs a new source type or a proxy. | `addRasterLayer`; `layerPlan.ts`; scratch render | unsupported |
| C-BGS-12 | GeoIndex mineral occurrences can reconcile the site register. | Not a current claim; proposed use | The database overlaps MINESCAN/NMRW/Wikidata; bulk copying would contaminate the register. | Layer metadata; record counts; reconciliation sample | supported_with_caveat |

## Service endpoints

- BGS 50k WMS:
  `https://map.bgs.ac.uk/arcgis/services/BGS_Detailed_Geology/MapServer/WMSServer`
- HiRes1 WMS:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics_midlands_hires/MapServer/WmsServer`
- Radon WMS:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/radon/MapServer/WmsServer`
- GeoIndex minerals:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/minerals_wms/MapServer/WMSServer`
- GeoIndex geophysics:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geophysics/MapServer/WMSServer`
- GeoIndex geochemistry:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/geochemistry/MapServer/WMSServer`
- GeoIndex boreholes:
  `https://map.bgs.ac.uk/arcgis/services/GeoIndex_Onshore/boreholes/MapServer/WmsServer`
- Soil atlas WMS:
  `http://map.bgs.ac.uk/arcgis/services/UKSO/UKSO_BGS_NSI/MapServer/WmsServer`

All URLs were checked live on 2026-11-29 for this review. Service metadata is
hashed under `reports/review/2026-11-29-bgs/audits/`.
