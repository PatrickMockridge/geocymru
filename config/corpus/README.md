# Source corpus

Only public-domain, OGL, CC0, CC BY or CC BY-SA works are fetched and indexed.
`citation_only` works stay in the bibliography and are never downloaded.

- A work must name a citation that exists in `config/history/citations.yaml`.
- `curation_status: indexed` requires open rights and full text/page images.
- `in_copyright`, `permission` and `unknown` must be `citation_only`.
- Raw objects are content-addressed under `data/raw/corpus/` and never committed.
- OCR text is labelled as OCR. Facts remain human-curated with a work id and
  page locator; a corpus match never writes a graph claim.
- Takedowns remove text but keep the bibliographic record.
