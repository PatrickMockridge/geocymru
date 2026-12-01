# Guides

A guide is a long-form, cited article that opens beside the live map. Its
inline links apply a **named canonical map state** or open a record panel. The
catalogue opens with the chronological series: *Neolithic Wales*, *Pre-Roman
Celtic Wales*, *Roman Wales*, *Post-Roman Wales*, *Medieval Wales*, *Early
Industrial Wales*, *Victorian Wales* and *Twentieth-Century Wales*. These are
followed by *Welsh Gold*, *Welsh Silver*, *Welsh Copper*, *Welsh Coal*,
*Welsh Slate*, *Anglesey*, *North East Wales*, *The Welsh Valleys*, *Mid Wales*,
*South Wales* and *Welsh Railways*. The menu groups the catalogue as
**Mineral**, **Geographical** and **Historical**; `order` still controls the
flat catalogue and the sidebar list. The four earliest period guides anchor to
the `neolithic-wales`, `iron-age-wales`, `post-roman-wales` and `medieval-wales`
themes; the later period guides reuse `roman-mining`, `iron-and-steel`,
`transport-and-ports` and `labour-and-community`. The copper guide anchors to
the `great-orme` history theme. The regional guides anchor to `conder-tokens`,
`halkyn-minera`, `iron-and-steel`, `rheidol-silver` and `swansea-smelting`;
*Mid Wales* defers the mine-level Rheidol and mint story to the silver guide,
and *South Wales* defers the valleys labour and disaster narrative to the
valleys, coal and twentieth-century guides. *Welsh Silver* anchors to
`precious-metals-and-the-crown`; *Welsh Railways* anchors to
`transport-and-ports` and cross-links the regional and commodity guides. All of
them cross-link the commodity guides. The reader's **Start the tour** button
applies the guide's `start_state`; on mobile the reader is a bottom sheet with a
Map/Guide toggle.

Guides are authored in `config/guides/*.yaml`, validated during
`geocymru publish`, and published as:

- `web/public/data/guides/index.json` — the catalogue and each guide's start
  state;
- `web/public/data/guides/<slug>.json` — article blocks, named states, the
  linked history theme and the resolved citations.

The browser loads the JSON through `web/src/lib/guides.ts`. Nothing under
`web/public/data/` is edited by hand.

## One state, one transition path

A guide does not have its own filter model. A named state is a complete
`UrlStateModel`: the same shape as `UrlModel` without the `guide` field. It
carries `view`, `filters`, `layers`, `query`, `colourBy`, `precious`,
`terrain3d`, `synthesis` and `focus`.

The publisher expands every authored state to that complete shape. At runtime a
link dispatches one action, `applyGuideState`, and `reduce.ts` applies it through
the same `applyUrlModel` helper used by `hydrate`. The map filter, sidebar
counts and URL are projections of the resulting `UiState`. There is no merge
step and no component-side filter assembly.

`openGuide` applies the guide's published `start_state` in the same transition;
`closeGuide` clears only the reading surface and leaves filters, focus and camera
untouched. `guide` and `section` live in `UiState`/`UrlModel`, beside `focus`, so
a guide can stay open while a site, theme, district, unit or reach panel is
selected.

Opening a guide is the one guide action that moves the camera. `applyGuideState`
also moves it, using an exact `flyTo` so a Wales-wide state can zoom out.
`hydrate` keeps the existing rule: it restores focus and filters but does not
move the camera.

## Source schema

```yaml
slug: welsh-gold
title: Welsh Gold
subtitle: Roman mines, the Dolgellau rush and the royal ring
order: 9                   # catalogue order, low first
group: mineral             # mineral | geographical | historical
summary: >
  One paragraph for the catalogue and the article header.
theme: welsh-gold          # existing history theme; supplies image and citations
subject: Gold              # optional override
region: Wales              # optional override
period: {start_year: 75, end_year: 1998, display: "Roman period–1998"}
review_status: draft       # draft | reviewed
citation_ids: [cite-bgs-gold-in-britain]
licence: CC-BY-4.0
attribution: GeoCymru contributors
start_state: wales-gold
default_layers: [sites, bedrock, faults, hillshade]

states:
  wales-gold:
    label: Gold sites across Wales
    view: {z: 7.1, lat: 52.45, lon: -3.6}
    filters:
      commodities: [AU]
    layers: [sites, bedrock, faults, hillshade, districts]
    synthesis: gold

sections:
  - id: overview
    title: Wales’s gold at a glance
    state: wales-gold
    citation_ids: [cite-bgs-gold-in-britain]
    body: |
      Welsh gold comes from a small number of deposits. The best-known are
      [Dolaucothi](state:dolaucothi-gold) and the
      [Dolgellau Gold Belt](state:dolgellau-gold).
```

### States

- `view` is required: `z`, `lat`, `lon`, within Wales.
- `filters` may name `types`, `commodities`, `districts`, `sources`,
  `minSources`, `yearMin`, `yearMax`, `minConfidence`. Omitted dimensions are
  expanded once, at publish time, to the full universe.
- `layers` is the visible list. It may only name the 18 real config layers;
  omitted layers are `false`. The publisher emits all 21 URL layer ids and keeps
  `gold_targets`, `silver_targets` and `quarry_exposure` false.
- `precious` is `off`, `all` or `unit:<slug>`.
- `synthesis` is `off`, `gold` or `silver`.
- `focus` is `none`, `site`, `district`, `theme`, `stop`, `entity`, `unit`,
  `reach`, `org` or `asset`, with an `id` and, for themes/stops, a `stop`.

A state that focuses a site must keep the `sites` layer visible and must pass its
own filters; the publisher rejects a link that selects a hidden record.

### Body syntax

The body is restricted Markdown-lite. Supported blocks:

- paragraphs separated by blank lines;
- `###` subheads;
- `-` unordered list items;
- `>` callouts;
- `!>` GeoCymru inference blocks (three lines: `Basis`, `Confidence`,
  `Caveat`, in that order);
- `**bold**` and `*italic*`.

Supported links:

| Target | Result |
|---|---|
| `state:<id>` | Apply a named map state. |
| `theme:<slug>?stop=n` | Open the history theme at a stop. |
| `guide:<slug>?section=<id>` | Open another guide at a section. |
| `cite:<citation-id>` | Jump to the article bibliography. |
| `https://…` | External source. |

Raw HTML, `http://`, protocol-relative URLs, `javascript:` and unknown schemes
are rejected. React renders typed spans as text nodes; no HTML is produced.

### Fact, model and inference

A guide separates three claim classes:

- **Cited fact** — ordinary prose, supported by the section's citations. Tier-3
  sources, including Wikipedia, may support but never carry a claim alone.
- **Model output** — a sentence naming the model and interval, or an inference
  block whose `Basis` begins `Model —`. Recorded output is a floor; modelled
  output is not a reserve or resource.
- **GeoCymru interpretation** — an inference block whose `Basis` begins
  `Cited record —` or `Register —`. It must state the basis, an editorial
  confidence and a caveat. `Confidence` is editorial, not statistical.

An inference block is a single contiguous run of three `!>` lines:

```text
!> **Basis:** Cited record — 1891 Hansard (447 leases, 5 royalties, £1,578); Mineral Statistics did not record silver at 3 oz/t or less.
!> **Confidence:** Medium — direction supported; magnitude modelled, not measured.
!> **Caveat:** GeoCymru has no lead–zinc output audit; "over-reported" is not quantified.
```

Do not use an inference block to introduce a new empirical fact. If the claim
needs evidence, cite it in normal prose or soften it.

## Publication and validation

`src/geocymru/guides/` contains the pydantic models, parser, config loader,
cross-domain validator and publisher.

`geocymru publish` calls `publish_guides` after the history and precious tables
are published. It builds reference sets from the warehouse:

- published sites, their type, stated commodities, district and sources;
- districts from `reference/districts.yaml` and `site_districts`;
- precious reporting units and alluvial reaches;
- history themes, stops, entities and citations;
- tenure organisations and assets when present;
- the 18 config layers.

It then validates every state focus, layer, commodity, district, source, unit,
reach, theme, stop, entity, org, asset, citation and cross-guide link. Every
section needs at least one citation; every guide needs a tier-1/2 anchor. A
`cite:` link must be listed on its section.

`geocymru validate` re-runs the same checks against the normalised parquet and
also checks that `index.json` and each `<slug>.json` are present and current.
Stale output fails deliberately; run `geocymru publish`, never hand-edit.

## Editorial rules

- Guide prose is original GeoCymru synthesis. Wikipedia may be cited and linked,
  never copied.
- Every section cites its sources; every guide has a tier-1/2 anchor.
- Do not overclaim: recorded production is a floor, modelled output is not a
  reserve/resource, inferred commodities stay capped at 0.85, alluvial screening
  is uncalibrated and is not a panning guide.
- Reuse the history theme's Commons image. Guide images keep their per-file
  licence and attribution; add no new image sources.
- The guide licence is CC BY 4.0 with “GeoCymru contributors”; see
  `DATA_LICENSE.md`.

## Adding a guide

1. Add `config/guides/<slug>.yaml` with a `theme` that already exists in
   `config/history/themes.yaml` and a `group` of `mineral`, `geographical` or
   `historical`.
2. Add a state for each map view the article needs, including at least one
   `start_state`.
3. Write the sections and cite each one.
4. Use `state:` links for anything that should change the map; use `theme:` and
   `guide:` links for reading navigation.
5. Run `uv run geocymru publish` and `uv run geocymru validate`.
6. Run `make check`, `make web-check` and `make web-e2e`.
