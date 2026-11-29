// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { useEffect, useRef, useState, type ReactNode } from 'react';
import {
  loadGuide,
  type GuideBlock,
  type GuideDetail,
  type GuideIndexEntry,
  type GuideLink,
  type GuideSpan,
  type GuideState,
} from '../lib/guides';
import { sortCitations } from '../lib/history';
import { useDispatch, useUiState } from '../interaction/runtime';
import { toSearchParams, urlModelOf } from '../interaction/url';
import { CitationList } from './CitationList';

interface GuidePanelProps {
  slug: string;
  section: string | null;
  base: string;
  guides: readonly GuideIndexEntry[];
}

function stateHref(
  guide: GuideDetail,
  state: GuideState,
  section: string | null,
): string {
  return `?${toSearchParams({
    ...state.model,
    guide: { slug: guide.slug, section },
  })}`;
}

function GuideLinkView({
  link,
  spans,
  guide,
  states,
  guides,
}: {
  link: GuideLink;
  spans: readonly GuideSpan[];
  guide: GuideDetail;
  states: Readonly<Record<string, GuideState>>;
  guides: readonly GuideIndexEntry[];
}) {
  const dispatch = useDispatch();
  const ui = useUiState((value) => value);
  const children = renderSpans(spans, guide, states, guides);
  if (link.kind === 'external') {
    return (
      <a href={link.href} target="_blank" rel="noreferrer">
        {children}
      </a>
    );
  }
  if (link.kind === 'citation') {
    return <a href={`#cite-${link.id}`}>{children}</a>;
  }
  if (link.kind === 'theme') {
    const href = `?${toSearchParams({
      ...urlModelOf(ui),
      focus: { kind: 'theme', id: link.id, stop: link.stop },
      guide: { slug: guide.slug, section: ui.guide?.section ?? null },
    })}`;
    return (
      <a
        href={href}
        data-control="guide.theme-link"
        onClick={(event) => {
          if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          dispatch({ type: 'openTheme', themeId: link.id, stopIndex: link.stop });
        }}
      >
        {children}
      </a>
    );
  }
  if (link.kind === 'guide') {
    const target = guides.find((item) => item.slug === link.id);
    if (!target) return <>{children}</>;
    const href = `?${toSearchParams({
      ...target.start_state,
      guide: { slug: target.slug, section: link.section || null },
    })}`;
    return (
      <a
        href={href}
        data-control="guide.open"
        onClick={(event) => {
          if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          dispatch({
            type: 'openGuide',
            slug: target.slug,
            section: link.section,
            model: target.start_state,
            label: target.title,
          });
        }}
      >
        {children}
      </a>
    );
  }
  const state = states[link.id];
  if (!state) return <>{children}</>;
  return (
    <a
      href={stateHref(guide, state, ui.guide?.section ?? null)}
      data-control="guide.state-link"
      data-guide-state={link.id}
      aria-label={`Show ${state.label} on the map`}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        dispatch({ type: 'applyGuideState', model: state.model, label: state.label });
      }}
    >
      {children}
    </a>
  );
}

function renderSpans(
  spans: readonly GuideSpan[],
  guide: GuideDetail,
  states: Readonly<Record<string, GuideState>>,
  guides: readonly GuideIndexEntry[],
): ReactNode[] {
  return spans.map((span, index) => {
    if (span.kind === 'text') {
      return <span key={index}>{span.text}</span>;
    }
    if (span.kind === 'strong') {
      return (
        <strong key={index}>
          {renderSpans(span.spans ?? [], guide, states, guides)}
        </strong>
      );
    }
    if (span.kind === 'em') {
      return (
        <em key={index}>{renderSpans(span.spans ?? [], guide, states, guides)}</em>
      );
    }
    if (span.link) {
      return (
        <GuideLinkView
          key={index}
          link={span.link}
          spans={span.spans ?? []}
          guide={guide}
          states={states}
          guides={guides}
        />
      );
    }
    return <span key={index}>{span.text}</span>;
  });
}

function renderBlock(
  block: GuideBlock,
  guide: GuideDetail,
  states: Readonly<Record<string, GuideState>>,
  guides: readonly GuideIndexEntry[],
): ReactNode {
  if (block.kind === 'list') {
    return (
      <ul className="guide-list">
        {block.items.map((item, index) => (
          <li key={index}>{renderSpans(item, guide, states, guides)}</li>
        ))}
      </ul>
    );
  }
  if (block.kind === 'subhead') {
    return <h3>{renderSpans(block.spans, guide, states, guides)}</h3>;
  }
  if (block.kind === 'callout') {
    return (
      <aside className="guide-callout">
        {renderSpans(block.spans, guide, states, guides)}
      </aside>
    );
  }
  if (block.kind === 'inference') {
    return (
      <aside
        className="guide-inference"
        data-guide-inference="true"
        aria-label={block.label}
      >
        <p className="guide-inference-label">{block.label}</p>
        <dl>
          <dt>Basis</dt>
          <dd>{renderSpans(block.basis, guide, states, guides)}</dd>
          <dt>Confidence</dt>
          <dd>{renderSpans(block.confidence, guide, states, guides)}</dd>
          <dt>Caveat</dt>
          <dd>{renderSpans(block.caveat, guide, states, guides)}</dd>
        </dl>
      </aside>
    );
  }
  return <p>{renderSpans(block.spans, guide, states, guides)}</p>;
}

export function GuidePanel({ slug, section, base, guides }: GuidePanelProps) {
  const dispatch = useDispatch();
  const ui = useUiState((value) => value);
  const [detail, setDetail] = useState<GuideDetail | null>(null);
  const [error, setError] = useState(false);
  const [sheetHidden, setSheetHidden] = useState(false);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    setSheetHidden(false);
  }, [slug]);

  useEffect(() => {
    let cancelled = false;
    setError(false);
    setDetail(null);
    loadGuide(base, slug)
      .then((value) => {
        if (!cancelled) setDetail(value);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
    };
  }, [base, slug]);

  useEffect(() => {
    if (!detail) return;
    if (section) {
      document
        .getElementById(`guide-section-${section}`)
        ?.scrollIntoView({ block: 'start', behavior: 'smooth' });
      return;
    }
    panel.current?.scrollTo({ top: 0 });
  }, [detail, section]);

  const toggle = (
    <button
      className={`guide-sheet-toggle${sheetHidden ? ' raised' : ''}`}
      type="button"
      onClick={() => setSheetHidden((value) => !value)}
    >
      {sheetHidden ? 'Show guide' : 'Show map'}
    </button>
  );

  if (error) {
    return (
      <>
        {toggle}
        <aside className={`guide-panel${sheetHidden ? ' sheet-hidden' : ''}`}>
          <button
            className="icon-button detail-close"
            onClick={() => dispatch({ type: 'closeGuide' })}
            aria-label="Close guide"
            data-control="guide.close"
          >
            ×
          </button>
          <p className="hint">This guide could not be loaded.</p>
        </aside>
      </>
    );
  }

  if (!detail) {
    return (
      <>
        {toggle}
        <aside className={`guide-panel${sheetHidden ? ' sheet-hidden' : ''}`}>
          <button
            className="icon-button detail-close"
            onClick={() => dispatch({ type: 'closeGuide' })}
            aria-label="Close guide"
            data-control="guide.close"
          >
            ×
          </button>
          <p className="hint">Loading guide…</p>
        </aside>
      </>
    );
  }

  const image = detail.theme.image;
  const orderedCitations = sortCitations([...detail.citations]);
  const citationNumber = (id: string) =>
    orderedCitations.findIndex((citation) => citation.citation_id === id) + 1;
  return (
    <>
      {toggle}
      <aside
        className={`guide-panel${sheetHidden ? ' sheet-hidden' : ''}`}
        ref={panel}
        aria-label={`Guided tour: ${detail.title}`}
      >
        <button
          className="icon-button detail-close"
          onClick={() => dispatch({ type: 'closeGuide' })}
          aria-label="Close guide"
          data-control="guide.close"
        >
          ×
        </button>
        <p className="eyebrow">Guided tour · {detail.subject}</p>
        <h1>{detail.title}</h1>
        {detail.subtitle && <p className="guide-subtitle">{detail.subtitle}</p>}
        <p className="narrative">{detail.summary}</p>
        <p className="hint">
          Dotted links apply a named map state. The map, the filters and the URL
          stay in one state.
        </p>

        <div className="chip-row">
          <a
            className="guide-explore"
            href={stateHref(
              detail,
              { label: 'Start the tour', model: detail.start_state },
              section,
            )}
            data-control="guide.explore"
            onClick={(event) => {
              if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
                return;
              }
              event.preventDefault();
              dispatch({
                type: 'applyGuideState',
                model: detail.start_state,
                label: 'Start the tour',
              });
            }}
          >
            Start the tour
          </a>
        </div>

        {image.url && (
          <figure className="history-image">
            <img src={image.url} alt={image.title || detail.title} loading="lazy" />
            <figcaption>
              {image.title || detail.title}
              {image.licence ? ` · ${image.licence}` : ''}
              {image.attribution ? ` · ${image.attribution}` : ''}
              {image.page_url && (
                <>
                  {' · '}
                  <a href={image.page_url} target="_blank" rel="noreferrer">
                    source
                  </a>
                </>
              )}
            </figcaption>
          </figure>
        )}

        <p className="guide-theme-link">
          <a
            href={`?${toSearchParams({
              ...urlModelOf(ui),
              focus: { kind: 'theme', id: detail.theme.slug, stop: 0 },
              guide: { slug: detail.slug, section: section },
            })}`}
            data-control="guide.theme-link"
            onClick={(event) => {
              if (
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.altKey
              ) {
                return;
              }
              event.preventDefault();
              dispatch({ type: 'openTheme', themeId: detail.theme.slug, stopIndex: 0 });
            }}
          >
            Open the {detail.theme.label} history theme
          </a>
        </p>

        <nav className="guide-toc" aria-label="On this page">
          <h2>On this page</h2>
          <ol>
            {detail.sections.map((item) => (
              <li key={item.id}>
                <a
                  href={`?${toSearchParams({
                    ...urlModelOf(ui),
                    guide: { slug: detail.slug, section: item.id },
                  })}`}
                  data-control="guide.section"
                  aria-current={section === item.id ? 'location' : undefined}
                  onClick={(event) => {
                    if (
                      event.metaKey ||
                      event.ctrlKey ||
                      event.shiftKey ||
                      event.altKey
                    ) {
                      return;
                    }
                    event.preventDefault();
                    dispatch({ type: 'setGuideSection', section: item.id });
                  }}
                >
                  {item.title}
                </a>
              </li>
            ))}
          </ol>
        </nav>

        {detail.sections.map((item) => {
          const state = item.state_id ? detail.states[item.state_id] : null;
          const numbers = item.citation_ids
            .map(citationNumber)
            .filter((value) => value > 0);
          return (
            <section
              key={item.id}
              id={`guide-section-${item.id}`}
              className="guide-section"
            >
              <h2>{item.title}</h2>
              {item.blocks.map((block, index) => (
                <div key={index}>{renderBlock(block, detail, detail.states, guides)}</div>
              ))}
              <div className="chip-row">
                {state && (
                  <a
                    className="guide-explore"
                    href={stateHref(detail, state, section)}
                    data-control="guide.explore"
                    aria-label={`Show ${state.label} on the map`}
                    onClick={(event) => {
                      if (
                        event.metaKey ||
                        event.ctrlKey ||
                        event.shiftKey ||
                        event.altKey
                      ) {
                        return;
                      }
                      event.preventDefault();
                      dispatch({
                        type: 'applyGuideState',
                        model: state.model,
                        label: state.label,
                      });
                    }}
                  >
                    Show this on the map
                  </a>
                )}
                {numbers.length > 0 && (
                  <span className="guide-sources">
                    Sources:{' '}
                    {item.citation_ids.map((id) => {
                      const number = citationNumber(id);
                      return number > 0 ? (
                        <a key={id} href={`#cite-${id}`}>
                          {number}
                        </a>
                      ) : null;
                    })}
                  </span>
                )}
              </div>
            </section>
          );
        })}

        <div className="model-section">
          <h3>Sources</h3>
          <CitationList citations={[...detail.citations]} base={base} anchorIds />
        </div>
        <p className="hint">
          {detail.attribution} · {detail.licence}. Prose is original GeoCymru
          synthesis; every section cites its sources. Images keep their per-file
          Commons licence.
        </p>
      </aside>
    </>
  );
}
