# Sharing and URLs

The address bar is the application state. Copy it to share exactly what you
see.

## What the URL carries

The codec is in `web/src/interaction/url.ts`; the formal grammar is in the
[map state model](../state-model.md).

| Parameter | Meaning |
|---|---|
| `z`, `lat`, `lon` | Camera zoom, latitude and longitude |
| `types`, `commodities`, `districts`, `sources` | Selected filter values |
| `year_min`, `year_max`, `conf` | Period range and minimum confidence |
| `min` | Minimum number of sources |
| `layers` | Layer visibility |
| `q` | Search text |
| `colour` | Site colour mode |
| `precious` | Precious-metal overlay or unit |
| `dem3d` | 3D terrain on |
| `synthesis` | Gold or silver target synthesis |
| `site`, `theme`, `stop`, `view=stop` | Focused site, theme or theme stop |
| `entity`, `district`, `unit` (legacy `province`), `reach`, `org`, `asset` | Focused record |
| `guide`, `section` | Open guided tour and section |

Only non-default values are written, so a plain map URL stays short.

## History

Opening a record pushes a history entry; changing the camera, filters or layers
replaces the current one. Browser **Back** and **Forward** therefore move
between records rather than between every pan.

## Missing records

If a record in a URL no longer exists, the application reports a notice instead
of opening an empty panel. The rest of the state is retained.

## Examples

- `?theme=welsh-gold` opens the Welsh gold theme.
- `?guide=victorian` opens the Victorian tour at its start state.
- `?site=<site_id>` opens a site record if that id is in the register.

A guided-tour inline link is just a URL like these; it applies the same named
state through the same transition.
