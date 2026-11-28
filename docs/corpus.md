# Source corpus

The corpus is a rights-gated set of public-domain and openly licensed books,
memoirs and reports. Only those works are fetched; in-copyright works remain
bibliography entries and are never downloaded.

Current output (2026-11-28): 16 works, 12 indexed, 5,232 pages, 13,790 passages.
Rights: 10 public domain, 2 OGL, 4 in copyright (citation only).

## Rights policy

| Status | Fetched? | Published text? |
|---|---|---|
| Public domain, CC0, CC BY, CC BY-SA, OGL | yes, if `curation_status: indexed` | yes, with attribution |
| In copyright, permission, unknown | no | no; citation and metadata only |

`config/corpus/works.yaml` records the determination, jurisdiction, basis,
licence, evidence URL, reviewer and date. A work with `citation_only` must have
`access_mode: citation_only`. The source registry uses a `per_item` lane because
a repository can hold both public-domain and restricted items.

Repository coverage:

- Internet Archive OCR (`_djvu.xml`, falling back to `_djvu.txt`) for the
  nineteenth-century surveys and industrial histories.
- BGS Earthwise `action=raw` for the OGL regional geology text.
- Cadw PDFs through `pdftotext`.
- HathiTrust, BHL, Google Books and Wikisource are registered but are metadata
  or citation sources until a verified open download path exists.

Excluded or citation-only: O. T. Jones 1922 (UK copyright to 2038), Bassett 1963
(lending), Gwyn 2015, Burnham & Burnham 2004, Brenchley & Rawson 2006, the Lyell
Collection back-run, the Royal Society archive, NLW bulk OCR and Google Books
previews.

## Pipeline

`geocymru corpus-fetch [--work <slug>]` downloads allowed works into
`data/raw/corpus/<provider>/<work>/objects/<sha256>` with an append-only
snapshot manifest. Raw objects are gitignored and never edited.

`geocymru corpus-index` extracts pages, segments passages and writes
`corpus_works`, `corpus_pages`, `corpus_passages` and `corpus_gazetteer`.
Passages are 300–1,200 characters (hard maximum 2,000), carry original text and
a normalised search text, and have stable ids `work:<slug>:p<page>:<para>` and
locators such as `p. 123 para 2`.

Welsh and OCR normalisation folds ligatures, long s, line-break hyphenation and
diacritics in the search text only; the original OCR text is retained. A
gazetteer built from published site names and aliases supports exact matching.
Fuzzy matching is never used to assert a fact.

## Citations and consumers

Citations may carry `work_id`, `locator` and `passage_id`. Existing citations
without them are unchanged, and citation ordering is unchanged. A citation-only
work can be cited but offers no passage link.

MCP: `corpus_search`, `corpus_passage`, `corpus_work`, `corpus_citations`;
resources `geocymru://corpus/{schema,works,rights}`. The citation list offers
**View passage** when a published passage exists; the passage view labels the
text as OCR and shows the locator, licence, attribution and source.

Publication writes `web/public/data/corpus/` and a SQLite FTS5 table
`corpus_passages_fts`. If FTS5 is unavailable the publish fails; it never
silently publishes an unsearchable corpus.

## Takedown

`config/corpus/takedowns.yaml` records a request and one action: `remove_text`,
`remove_work` or `citation_only`. The build removes passages, keeps the
bibliographic record, publishes `corpus/takedowns.json` and fails validation if
any removed work still has passages. Raw snapshots are retained privately for
audit and are not republished.

## Limits

OCR is not a factual authority. Welsh place names, mutated forms and
nineteenth-century spellings are normalised for search, not corrected in the
text. A corpus match never writes a graph claim; facts remain human-curated with
a work id and page locator.


## Indexed works

| Work | Provider | Rights |
|---|---|---|
| Murchison, *The Silurian System* (1839) | Internet Archive `b33521839` | public domain |
| Ramsay & Salter, *Geology of North Wales* (1866) | Internet Archive `geologynorthwal00saltgoog` | public domain |
| De la Beche & Ramsay, *Memoirs of the Geological Survey*, Vol. I (1846) | Internet Archive `memoirsofgeologi2218geol` | public domain |
| Woodward, *Geology of England and Wales* (1887) | Internet Archive `thegeologyengla00woodgoog` | public domain |
| Strahan et al., *Geology of the South Wales Coalfield*, part 10 (1909) | Internet Archive `geologyofsouthwa10geolrich` | public domain |
| Howells, *British Regional Geology: Wales* (2007) | BGS Earthwise | OGL |
| Francis, *Smelting of Copper in the Swansea District* (1881) | Internet Archive `smeltingofcopper00franuoft` | public domain |
| Wilkins, *Iron, Steel, Tinplate trades of Wales* (1903) | Internet Archive `historyofironste00wilkrich` | public domain |
| Strahan et al., *The Coals of South Wales* (1908) | Internet Archive `coalssouthwales00radlgoog` | public domain |
| Geikie, *Text-book of Geology* (1882) | Internet Archive `textbookgeology04geikgoog` | public domain |
| Murchison, *Siluria* (1872) | Internet Archive `in.ernet.dli.2015.222653` | public domain |
| Cadw, *Blaenau Ffestiniog: Understanding Urban Character* (2016) | Cadw PDF | OGL |

Citation-only: O. T. Jones, *Lead and Zinc* (1922); Bassett, *Bibliography* (1963);
Gwyn, *Welsh Slate* (2015); Burnham & Burnham, *Dolaucothi-Pumsaint* (2004).
