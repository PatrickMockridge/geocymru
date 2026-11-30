# Guide content

Each `*.yaml` here is one guided tour. `src/geocymru/guides/` validates it,
expands its named map states and publishes the article to
`web/public/data/guides/`.

## Rules

- Every guide links to an existing history theme in `config/history/themes.yaml`.
  The theme supplies the hero image, subject, region, period and citations.
- Every guide declares one `group`: `mineral`, `geographical` or `historical`.
  The topbar menu groups by it; `order` still controls the order inside a group
  and the flat sidebar list.
- Every section has at least one citation. Every guide has at least one tier-1
  or tier-2 citation anchor.
- Prose is original GeoCymru synthesis. Wikipedia may be cited and linked, never
  copied. Quote only where the licence permits it; prefer paraphrase.
- A `cite:` link must be listed on the section that uses it.
- A named state is a complete map state once published. It may use section-level
  defaults, but the publisher expands `filters` and `layers` to the full
  universes. Never assume the browser merges a partial state.
- A state that focuses a site must keep the `sites` layer visible and must pass
  its own filters.
- Only the 18 real config layers may appear in `layers`. `synthesis` controls the
  gold/silver target overlay; it is not a layer.
- Use restricted Markdown-lite only: paragraphs, `###` subheads, `-` lists,
  `>` callouts, `!>` inference blocks, `**bold**`, `*italic*`, and the typed
  links documented in `docs/guides.md`. No raw HTML, no `http://`, no
  `javascript:`.
- An inference block is exactly three contiguous `!>` lines: `Basis`,
  `Confidence`, `Caveat`. `Basis` starts `Model —`, `Cited record —` or
  `Register —`; `Confidence` is editorial, not statistical; `Caveat` is
  required. Do not use it to introduce an uncited empirical fact.
- Guide prose is CC BY 4.0, “GeoCymru contributors”. Images keep their per-file
  Commons licence and attribution.

## Adding content

Run:

```bash
uv run geocymru publish
uv run geocymru validate
```

Fix every validation error. Do not edit `web/public/data/guides/` by hand.
