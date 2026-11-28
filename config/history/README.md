# Curated history

This directory is the editorial source for the GeoCymru history graph. It is
not generated; review changes here before rebuilding.

- `citation_ids` must resolve in `citations.yaml`. Every entity, relation, theme
  and stop needs at least one citation; themes need at least two.
- Every theme declares one controlled `subject` (the sidebar grouping) and at
  least one `lens` (the angle). Lenses are not mutually exclusive. The
  vocabularies are in `src/geocymru/history/models.py` and
  `docs/history-vocabulary.md`.
- Every citation declares `tier` (1 foundational, 2 specialist, 3 general) and
  `scope` (national, regional, site). A missing tier is treated as general
  reference.
- Every theme, entity, relation, stop, site link and rule needs at least one
  tier-1/2 citation. Every theme needs a national or regional tier-1 anchor.
  Tier 3 is supporting only and never the sole basis for a curated claim.
- Do not invent a record. Verify the ISBN, DOI or URL; mark print/paywalled
  works `citation-only` and record the access in `note`. If a claim has no
  tier-1/2 source, soften or remove it.
- Structural site→district context, generated `has_resource` provenance and
  image/Commons metadata are exempt from the strength rule. They are not
  curated historical claims.
- `curated` means project-authored synthesis. It is never promoted into the
  stated site tables. Use `stated` only when a source directly asserts the fact.
- `documented` links need a citation. `thematic` links are generated from
  `rules.yaml` and capped at 0.85 confidence. `structural` links are district
  context, not site-level history.
- Source evaluation and the foundational corpus are recorded in
  `docs/history-sources.md`.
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
- Reporting-unit nodes (`unit:`) are generated from `config/precious/reporting_units.yaml`
  and `data/normalized/precious_reporting_units.parquet`.
  They are screening areas, not districts or statutory boundaries.
