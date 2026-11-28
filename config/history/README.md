# Curated history

This directory is the editorial source for the GeoCymru history graph. It is
not generated; review changes here before rebuilding.

- `citation_ids` must resolve in `citations.yaml`. Every entity, relation, theme
  and stop needs at least one citation; themes need at least two.
- `curated` means project-authored synthesis. It is never promoted into the
  stated site tables. Use `stated` only when a source directly asserts the fact.
- `documented` links need a citation. `thematic` links are generated from
  `rules.yaml` and capped at 0.85 confidence. `structural` links are district
  context, not site-level history.
- Site references in `site_links.yaml` should use an explicit site id first,
  then a source record (Wikidata QID, Metal Mines ref, MINESCAN ref), then a
  unique exact name + district. Never add fuzzy matching.
- Do not copy Wikipedia article text. Wikipedia is cited and linked; Wikidata
  QIDs are used for metadata only.
- Do not add coal-tip geometry/attributes or Mindat content. Link out instead.
- Keep dates explicit: point, range, decade, century, circa or unknown.
  Negative years are BCE.
- Images are Wikimedia Commons file names. Only PD, CC0, CC BY and CC BY-SA are
  accepted; the build fetches per-file licence metadata and drops anything else.
- Province nodes (`prov:`) are generated from `config/precious/provinces.yaml`.
  They are screening areas, not districts or statutory boundaries.
