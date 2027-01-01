// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Every term defined in the courses, in plain words. Each entry keeps its id as its anchor:
// <Term> links here as /glossary#<id>.
import React, {useDeferredValue, useMemo} from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import {Rich} from '@site/src/components/Exercise';
import {CourseSelect, FilterBar, Found, LessonLink, PageHead, SearchBox} from '@site/src/components/reference';
import {norm, score, useFilters, words} from '@site/src/components/reference/lib';
import {TERMS, type Entry} from '@site/src/components/reference/terms';
import styles from '@site/src/components/reference/glossary.module.css';

const LETTERS = [...new Set(TERMS.map((t) => t.letter))];
const COURSES = TERMS.map((t) => t.course);
const SHARED: [string, string][] =
  COURSES.some((c) => !c) && COURSES.some(Boolean) ? [['shared', `Shared by every course (${COURSES.filter((c) => !c).length})`]] : [];
const DEFAULTS = {q: '', course: ''};

const Item = React.memo(function Item({t}: {t: Entry}): React.ReactElement {
  return (
    <div className={styles.item} id={t.id}>
      <dt>
        {t.term}
        {t.also.length > 0 && <span className={styles.also}>also {t.also.join(', ')}</span>}
      </dt>
      <dd>
        <Rich>{t.short}</Rich>
        {t.more && (
          <span className={styles.extra}>
            <Rich>{t.more}</Rich>
          </span>
        )}
        <span className={styles.foot}>
          {t.see.length > 0 && (
            <span>
              See also{' '}
              {t.see.map((s, i) => (
                <React.Fragment key={s.id}>
                  {i > 0 && ', '}
                  <a href={`#${s.id}`}>{s.term}</a>
                </React.Fragment>
              ))}
            </span>
          )}
          {t.taught.length + t.used.length > 0 ? (
            <span>
              {t.taught.length ? 'Taught in' : 'Used in'}{' '}
              {[...t.taught, ...t.used].map((id, i) => (
                <React.Fragment key={id}>
                  {i > 0 && ', '}
                  <LessonLink id={id} />
                </React.Fragment>
              ))}
            </span>
          ) : (
            <Link to={`/search?q=${encodeURIComponent(t.term)}`} rel="nofollow">
              Find it in the lessons
            </Link>
          )}
        </span>
      </dd>
    </div>
  );
});

export default function Glossary(): React.ReactElement {
  const [f, setF] = useFilters(DEFAULTS);
  const anchors = useBrokenLinks();
  TERMS.forEach((t) => anchors.collectAnchor(t.id));
  const q = useDeferredValue(f.q);
  const found = useMemo(() => {
    const w = words(q);
    const hits = TERMS.filter((t) => !f.course || (f.course === 'shared' ? !t.course : t.course === f.course));
    if (!w.length) return hits;
    return hits
      .map((t) => ({t, s: score(t.fields, w) + (t.fields[0] === norm(q) ? 100 : 0)}))
      .filter((h) => h.s > 0)
      .sort((a, b) => b.s - a.s)
      .map((h) => h.t);
  }, [q, f.course]);
  const searching = words(q).length > 0;
  const groups = useMemo(() => {
    if (searching) return [{letter: '', terms: found}];
    const g: {letter: string; terms: Entry[]}[] = [];
    for (const t of found) {
      if (g[g.length - 1]?.letter !== t.letter) g.push({letter: t.letter, terms: []});
      g[g.length - 1].terms.push(t);
    }
    return g;
  }, [found, searching]);
  const live = new Set(groups.map((g) => g.letter));

  return (
    <Layout title="Glossary" description="RFSoC, FPGA, RF and DSP terms in plain words, with where each one is taught.">
      <main className="container margin-vert--lg">
        <PageHead title="Glossary">
          <p>The words of this field in plain language. Every dotted word in a lesson leads here.</p>
        </PageHead>
        <FilterBar label="Find a term">
          <SearchBox label="Find a term" placeholder="SYSREF, clock enable, dBFS" value={f.q} onChange={(q2) => setF({q: q2})} />
          <CourseSelect ids={COURSES} extra={SHARED} value={f.course} onChange={(course) => setF({course})} />
        </FilterBar>
        {!searching && (
          <nav className={styles.letters} aria-label="Jump to a letter">
            {LETTERS.map((l) =>
              live.has(l) ? (
                <a key={l} href={`#letter-${l === '#' ? 'other' : l.toLowerCase()}`}>
                  {l}
                </a>
              ) : (
                <span key={l}>{l}</span>
              ),
            )}
          </nav>
        )}
        <Found shown={found.length} total={TERMS.length} what="terms" onClear={() => setF(DEFAULTS)} />
        {groups.map((g) => (
          <section key={g.letter || 'found'} className={styles.group}>
            {g.letter && (
              <h2 id={`letter-${g.letter === '#' ? 'other' : g.letter.toLowerCase()}`} className={styles.letter}>
                {g.letter === '#' ? '0 to 9' : g.letter}
              </h2>
            )}
            <dl>
              {g.terms.map((t) => (
                <Item key={t.id} t={t} />
              ))}
            </dl>
          </section>
        ))}
        {found.length === 0 && (
          <p>
            No term matches. <Link to={`/search?q=${encodeURIComponent(f.q)}`}>Search the lessons for it</Link>.
          </p>
        )}
      </main>
    </Layout>
  );
}
