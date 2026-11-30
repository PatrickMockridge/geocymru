# Map state model

This is the formal statement of the map's layer and filter state. It exists
because the previous implementation overloaded the empty set to mean "no
constraint": with no site types checked, every site appeared; with all types
checked, every site appeared again. The reset action set the empty sets, so it
turned every checkbox off and every site on.

The model below makes the empty set the **bottom** element, not the top. The
end-to-end render law and the imperative boundary are in
[rendering-standard.md](rendering-standard.md); this document owns the filter
and layer algebra that the renderer consumes.

## 1. Universes

`LayerId` is exactly `LAYER_UNIVERSE` in `web/src/lib/filters.ts`; the current
set is:

```
LayerId     = {sites, bedrock, superficial, faults, gcr, rigs, districts,
               heritage, hillshade, hypsometric, contours, wfd_rivers,
               alluvial_gold, mine_structure, railways, railways_heritage,
               railways_historic, railways_historical, gold_targets,
               silver_targets, quarry_exposure}
TypeId      = {mine_underground, workings, quarry, opencast, mineralisation, unknown}
CommodityId = {AG, AS, AU, BA, CALCITE, CO, COAL, CU, FE, MN, NI, PB, SB, SLATE,
               STONE, ZN}                 # every code present in the published data
NONE        ∉ CommodityId
U_C         = CommodityId ∪ {NONE}
```

`TypeId` is exactly the set rendered by the sidebar. `CommodityId` is exactly the
set present in the published register; the completeness test fails if the data
gains a code that the UI cannot select. `NONE` represents a site for which no
commodity is recorded **after** inference.

## 2. State

```
S = ⟨L, T, C, m⟩

L ∈ LayerId → 𝟚
T ∈ 𝟚^TypeId
C ∈ 𝟚^U_C
m ∈ {1, 2, 3}
```

`L` is total: every layer id has a boolean. `T` and `C` are positive selections:
the checked set is the set of allowed values. There is no separate "no filter"
value.

For a site `s`, define

```
κ(s) = s.commodities        if s.commodities ≠ ∅
     = {NONE}               otherwise
```

## 3. Gates and visibility

```
typeGate_S(t)        = [t ∈ S.T]
commodityGate_S(k)   = [κ(k) ∩ S.C ≠ ∅]
corroborationGate_S(n) = [n ≥ S.m]
districtGate_S(d)    = [d ∈ S.D]
sourceGate_S(s)      = [s ∩ S.SRC ≠ ∅]
yearGate_S(a,b)      = [a ≥ S.y0] · [b ≤ S.y1]
confidenceGate_S(c)  = [c ≥ S.cmin]

visible_S(s)         = typeGate_S(s.type)
                       · commodityGate_S(s.commodities)
                       · corroborationGate_S(s.n_sources)
                       · districtGate_S(s.district_id)
                       · sourceGate_S(s.source_ids)
                       · yearGate_S(s.first_year, s.last_year)
                       · confidenceGate_S(s.confidence)
layerVisible_S(l)  = S.L(l)
```

`visible_S` is the JavaScript predicate `siteMatches` and, under the encoding in
§7, the MapLibre filter `buildSiteFilter`. They are tested against each other.

## 4. Transitions

```
toggleType(t)      = λS. S[T := S.T △ {t}]
allTypes           = λS. S[T := TypeId]
noTypes            = λS. S[T := ∅]

toggleCommodity(c) = λS. S[C := S.C △ {c}]
allCommodities     = λS. S[C := U_C]
noCommodities      = λS. S[C := ∅]

setMinSources(n)   = λS. S[m := clamp(n, 1, 3)]

toggleDistrict(d)  = λS. S[D := S.D △ {d}]
allDistricts       = λS. S[D := DistrictId]
noDistricts        = λS. S[D := ∅]

toggleSource(x)    = λS. S[SRC := S.SRC △ {x}]
allSources         = λS. S[SRC := SourceId]
noSources          = λS. S[SRC := ∅]

setYearRange(a,b)  = λS. S[y0 := min(a,b), y1 := max(a,b)]
setMinConfidence(c)= λS. S[cmin := clamp(c, 0, 1)]

toggleLayer(l)     = λS. S[L := S.L[l ↦ ¬S.L(l)]]
allLayers          = λS. S[L := λ_. 1]
noLayers           = λS. S[L := λ_. 0]

resetFilters       = λS. S[T := TypeId, C := U_C, m := 1, D := DistrictId,
                            SRC := SourceId, y0 := 0, y1 := 9999, cmin := 0]
```

`resetFilters` deliberately leaves `L` unchanged. Resetting filters and resetting
layers are separate planes and separate controls.

Initial state:

```
S₀ = ⟨L_cfg, TypeId, U_C, 1⟩
L_cfg(l) = default(l) from config/layers.yaml
```

## 5. Invariants

```
I1  allTypes(S)          ⇒ ∀s. typeGate_S(s.type) = 1
I2  noTypes(S)           ⇒ ∀s. visible_S(s) = 0
I3  toggleType(t) ∘ toggleType(t) = id
I4  allCommodities(S)    ⇒ ∀s. commodityGate_S(s.commodities) = 1
I5  noCommodities(S)     ⇒ ∀s. commodityGate_S(s.commodities) = 0
I6  toggleCommodity(c) ∘ toggleCommodity(c) = id
I7  visible_S(s) = mapFilter(S)(s)
I8  S.L(l) = layerVisibleOnMap(l)
I9  decode(encode(S)) = S for canonical S
I10 setLayerDefaults(D) is idempotent and preserves explicit overrides
```

### Why `∅ ≠ U`

The old implementation was, in effect,

```
typeGate_old(s) = (T = ∅) ∨ type(s) ∈ T
```

which makes `∅` the top element. Both `∅` and `TypeId` map to "all sites". The
new gate is direct membership, so:

```
T = ∅     ⇒ typeGate = λs. false
T = TypeId ⇒ typeGate = λs. true
```

The same argument applies to `C`.

### Why `NONE` makes `C = U_C` equal every site

`κ` partitions the site set:

- if `s.commodities ≠ ∅`, then `κ(s)` is a non-empty subset of `CommodityId` and
  `NONE ∉ κ(s)`;
- if `s.commodities = ∅`, then `κ(s) = {NONE}`.

Therefore

```
⋃_{c ∈ U_C} {s | c ∈ κ(s)} = U_site
```

so `C = U_C` passes every site, including unresolved ones. `C = CommodityId`
(excluding `NONE`) excludes unresolved sites. This is why the commodity universe
must include `NONE` and every code present in the data.

## 6. Transition table

| Control | Transition | Observable |
|---|---|---|
| All site types | `T := TypeId` | every type passes |
| None site types | `T := ∅` | no site passes |
| Toggle a type | `T △ {t}` | exactly that type flips |
| All commodities | `C := U_C` | every site, including unresolved |
| None commodities | `C := ∅` | no site passes |
| Coal only | `C := {COAL}` | only sites with coal evidence |
| No commodity only | `C := {NONE}` | only the residual |
| All layers | `L := λ_. 1` | every layer visible |
| No layers | `L := λ_. 0` | only the basemap |
| Reset filters | filters to `S₀` | all types, all commodities, m=1; layers unchanged |

## 7. MapLibre encoding

The tile property `commodities_key` is a delimited token written by
`tiles/build.py` and `publish.py`:

```
commodities_key(s) = "|" + join(sorted(κ(s) \ {NONE}), "|") + "|"   if non-empty
                   = "|NONE|"                                      otherwise
```

The filter is:

```
typeExpr      = T = ∅ ? ['boolean', false]
                       : ['in', ['get','site_type'], ['literal', T]]

commodityExpr = C = ∅ ? ['boolean', false]
                       : ['any', ...C.map(c =>
                           ['in', `|${c}|`,
                             ['coalesce', ['get','commodities_key'], '|NONE|']])]

filter = ['all',
          ['>=', ['get','n_sources'], m],
          ['>=', ['coalesce', ['get','confidence'], 0], cmin],
          ['>=', ['coalesce', ['get','p_start'], 0], y0],
          ['<=', ['coalesce', ['get','p_end'], 9999], y1],
          typeExpr, commodityExpr,
          districtExpr, sourceExpr]
```

`districtExpr` is an `in` test over `district_id`; `sourceExpr` is an `any` of
`['in', '|source|', ['coalesce', ['get','source_ids'], '||']]`. Empty district,
source or commodity sets emit `['boolean', false]`.

The delimiters make `|CO|` distinct from `|COAL|`; the previous substring test
matched cobalt when the user asked for coal. An empty set emits
`['boolean', false]`, so it matches nothing rather than omitting the clause.

The JavaScript `siteMatches` reads `cs`/`co`/`ci` and `source_ids` from the
search index, so the count in the sidebar and the map filter agree. `cs` is
stated-only; observed and inferred commodities remain separate.

## 8. Layers

`L` is initialised from `config/layers.yaml`. `setLayerDefaults` keeps the
defaults and merges explicit overrides:

```
defaults   = { l ↦ default(l) }
overrides  = { (l, v) ∈ layerVisibility | l ∈ defaults }
defaults'  = defaults
visibility = defaults ∪ overrides
```

Applying the defaults twice is therefore idempotent, and a user toggle is not
wiped when the map reloads its config. The checkbox reads `L(l)`; the map effect
applies `L` to the corresponding MapLibre layer ids. The total visibility chain
is

```
visible(l) = visibility[l] ?? defaults[l] ?? config.default(l) ?? false
```

and is implemented once as `layerVisible` in
`web/src/interaction/selectors.ts`, used by both the renderer and the sidebar.
`config.default` is the terminal fallback for the first paint before
`setLayerDefaults` has landed; `!undefined` is never used.

## 9. URL grammar

```
?z=&lat=&lon=
&types=all|none|mine_underground,workings
&commodities=all|none|AU,PB,NONE
&districts=all|none|central_wales,anglesey
&sources=all|none|minescan,wikidata
&year_min=0..9999&year_max=0..9999
&conf=0..1
&layers=all|none|sites,bedrock
&min=1|2|3
&q=<search text>
&site=<id>
&district=<district_id>
&theme=<theme_slug>&stop=<0..20>&view=stop
&entity=hist:<kind>:<slug>
&unit=<unit_slug>
&reach=<wbid>
&org=<organisation_slug>
&asset=<asset_slug>
&colour=site_type|access_type|depth_class
&precious=all|unit:<slug>
&guide=<slug>&section=<section-id>
```

`province=<slug>` is accepted as a legacy alias for `unit` and is never
emitted. Tenure deep links accept a full `tenure:org:`/`tenure:asset:` id and
emit only the slug. Focus priority is site > theme/stop > entity > district >
unit > reach > org > asset, so a malformed multi-focus URL still resolves to one
focus.
The canonical URL grammar and one-focus codec live in
`web/src/interaction/url.ts`.

Decoding:

```
missing types         → TypeId
types=all             → TypeId
types=none or types=  → ∅
types=a,b             → {a,b} ∩ TypeId
missing commodities   → U_C
commodities=all       → U_C
commodities=none / =  → ∅
missing layers        → config defaults (null)
layers=all            → every layer true
layers=none           → every layer false
layers=a,b            → exactly those true
```

A list whose ids are all unknown falls back to the universe (a stale link, not a
request for none). `types=` is explicit none. The encoder writes `none` and
`true` lists explicitly, and omits a filter when it equals the universe.

Focus is one tagged union (`Focus` in `web/src/interaction/model.ts`), not five
independent nullable fields:

```
site=<id>                          → site detail panel
district=<district_id>             → district panel
theme=<theme_slug>&stop=n          → history theme panel at stop n
theme=<theme_slug>&stop=n&view=stop → history stop panel
entity=hist:<kind>:<slug>          → history entity panel
unit=<slug>                        → precious-metal reporting-unit panel
reach=<wbid>                       → alluvial gold estimate panel
```

A transient `pin-choice` focus lists records at one point. It is state-only,
encodes as no focus, and is cleared when a record is chosen or the list is
closed.

### Guide reading surface

`guide=<slug>` opens the guide reader and is not a focus key. It can coexist
with exactly one focus, so a guide stays open while a site, theme, district,
unit or reach panel is selected. `section=<section-id>` is the reading anchor
and is ignored without `guide`.

A guide link carries a complete `UrlStateModel` (the `UrlModel` shape without
`guide`) and dispatches one `applyGuideState` action. The reducer applies it
through the same `applyUrlModel` helper as `hydrate`; there is no partial merge
and no second filter path. `openGuide` applies the published start state in the
same transition; `applyGuideState` retains `guide` and `section`. Both use an
exact `flyTo`, so a Wales-wide state can zoom out. `hydrate` keeps its
no-camera rule.

`urlModelOf` always copies `guide`, so opening a site, theme or filter change
keeps the article open and leaves `guide=` in the URL.

`theme` uses the slug form (`conder-tokens`), not the full graph id
(`hist:theme:conder-tokens`). `unit` uses the slug form (`harlech-gold`), not
`unit:...`; `province` is accepted only as a legacy alias. `reach` uses the WFD
waterbody id unchanged (`GB109054044840`). The encoder writes
exactly one focus key, because the state has exactly one focus. A missing `stop`
is 0; values are clamped to 0..20. A theme without a `theme` parameter ignores
`stop`. `view=stop` selects the stop panel; without it, a theme-at-stop link
opens the theme panel at that stop. Selecting a history theme never changes the
site filters or layer visibility.

Focus changes use `pushState`; map view, filters, query, layers, colour and
overlay changes use `replaceState`; `popstate` hydrates focus and filters but
never moves the camera. See [ui-interaction.md](ui-interaction.md).

## 10. Commodity inference semantics

The filter's `NONE` group is the residual after inference, not the whole set of
sites with no source commodity. The inference has two layers:

1. **Host and district.** Coal Measures host → `COAL`; quarry lithology → `SLATE`
   or `STONE`; otherwise the district mineral system's metals, at confidence
   0.35–0.5 depending on the site type.
2. **Neighbours.** For a still-unresolved site, use sites with stated or observed
   commodities within 2 km (3 km only if the 2 km pass has fewer than three
   candidates). Rewards:

   ```
   weight = 1.0 if the host period or lithology matches
          = 0.5 otherwise
          × 0.8 if the candidate is outside the same district
   support(c) = Σ weight of candidates with c
   share(c)   = support(c) / Σ weight
   ```

   Require at least three candidates and total support ≥ 2.0. Primary commodity:
   share ≥ 0.5, or the argmax when share ≥ 0.4. Associated commodities: share
   ≥ 0.35 and at least two candidates; at most two commodities total. Confidence
   is `min(0.55, 0.30 + 0.05 × support_count)`, multiplied by 0.8 when no
   candidate host matches. Quarry targets are restricted to
   `{SLATE, STONE, SAND_GRAVEL, CALCITE}`. Coalfield targets prefer `COAL`.
   Every row is `is_inferred = true` with
   `basis = rule:commodity.neighbour_<2|3>km:<district>;support=<n>`.

Inference is never fed back into the candidate index: only stated and observed
rows are used, so repeated builds do not amplify. The coverage report is
`reports/commodity_coverage.csv`; the current build reduces unresolved sites
from 836 before inference to 34, leaving 23 published sites in the `NONE`
group.

## 11. Test map

| Property | File | Command |
|---|---|---|
| Truth tables, universes, delimiter | `web/src/lib/filters.test.ts` | `npm run gate:ui` |
| JS predicate = MapLibre expression (I7) | `web/src/lib/filterEquivalence.test.ts` | `npm run gate:ui` |
| Toggle involution, top/bottom, URL (I3/I9) | `web/src/lib/property.test.ts` | `npm run gate:ui` |
| Focus/action transitions, layer defaults | `web/src/interaction/reduce.test.ts` | `npm run gate:ui` |
| Guide state, hydrate parity, exact flyTo, URL codec | `web/src/interaction/guide.test.ts` | `npm run gate:ui` |
| URL all/none/subset/layers/focus | `web/src/interaction/url.test.ts` | `npm run gate:ui` |
| Feature registry, arbitration, legend coverage | `web/src/interaction/registry.test.ts` | `npm run gate:ui` |
| Boundary rules and banned escape hatches | `web/scripts/ui-gate.mjs` | `npm run gate:ui` |
| End-to-end click/URL/camera contract | `web/scripts/cdp-smoke.mjs` | `npm run gate:e2e` |
| Neighbour support, domain rules | `tests/test_infer.py` | `uv run pytest` |
