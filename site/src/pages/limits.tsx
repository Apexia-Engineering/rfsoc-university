// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Every limit in the course on one page, made to be used at a bench: find the quantity, type the
// number, read the verdict. Prints as a set of cards.
import React, {useCallback, useDeferredValue, useEffect, useMemo, useState} from 'react';
import {flushSync} from 'react-dom';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import limitsJson from '@site/src/data/limits.json';
import {courseById} from '@site/src/lib/catalog';
import type {LimitEntry} from '@site/src/components/Limits';
import {CourseSelect, FilterBar, Found, PageHead, SearchBox, Select, Toggle} from '@site/src/components/reference';
import {codeOf, lessonById, norm, orderOf, score, useFilters, useGrow, words} from '@site/src/components/reference/lib';
import {LimitRow, PrintCard} from '@site/src/components/reference/LimitRow';
import {kindOf, KINDS} from '@site/src/components/reference/zones';
import styles from '@site/src/components/reference/limits.module.css';

const ALL = (Object.values(limitsJson) as unknown as LimitEntry[]).map((entry, i) => ({
  entry,
  i,
  kind: kindOf(entry.unit),
  fields: [
    norm(entry.quantity),
    norm(`${entry.context ?? ''} ${entry.unit ?? ''}`),
    norm(`${codeOf(entry.course)} ${courseById(entry.course ?? '')?.title ?? ''} ${lessonById(entry.lesson)?.title ?? ''}`),
    norm(`${entry.zones.map((z) => z.says).join(' ')} ${entry.why}`),
  ],
}));
ALL.sort((a, b) => orderOf(a.entry.course) - orderOf(b.entry.course) || a.i - b.i);
const COURSES = ALL.map((x) => x.entry.course);
const DEFAULTS = {q: '', course: '', kind: ''};

export default function LimitsPage(): React.ReactElement {
  const [f, setF] = useFilters(DEFAULTS);
  const [printing, setPrinting] = useState(false);
  const [target, setTarget] = useState('');
  const anchors = useBrokenLinks();
  ALL.forEach((x) => anchors.collectAnchor(`limit-${x.entry.id}`));

  const q = useDeferredValue(f.q);
  const found = useMemo(() => {
    const w = words(q);
    const hits = ALL.filter((x) => (!f.course || x.entry.course === f.course) && (!f.kind || x.kind === f.kind));
    if (!w.length) return hits;
    return hits
      .map((x) => ({x, s: score(x.fields, w)}))
      .filter((h) => h.s > 0)
      .sort((a, b) => b.s - a.s)
      .map((h) => h.x);
  }, [q, f.course, f.kind]);
  const [shown, end, showTo] = useGrow(found.length, 40, `${q}|${f.course}|${f.kind}`);

  // A link to one limit: clear the filters, grow the list to it, open it, scroll to it.
  useEffect(() => {
    const go = () => {
      const m = /^#limit-(.+)$/.exec(window.location.hash);
      const i = m ? ALL.findIndex((x) => x.entry.id === m[1]) : -1;
      if (i < 0) return;
      setF(DEFAULTS);
      setTarget(m![1]);
    };
    go();
    window.addEventListener('hashchange', go);
    return () => window.removeEventListener('hashchange', go);
  }, [setF]);
  useEffect(() => {
    if (!target) return;
    const el = document.getElementById(`limit-${target}`);
    if (el) el.scrollIntoView();
    else showTo(ALL.findIndex((x) => x.entry.id === target) + 5);
  }, [target, shown]); // eslint-disable-line react-hooks/exhaustive-deps

  // The cards for paper are built only when something asks to print, whichever way it asks.
  useEffect(() => {
    const before = () => flushSync(() => setPrinting(true));
    const after = () => setPrinting(false);
    window.addEventListener('beforeprint', before);
    window.addEventListener('afterprint', after);
    return () => {
      window.removeEventListener('beforeprint', before);
      window.removeEventListener('afterprint', after);
    };
  }, []);
  const print = useCallback(() => {
    flushSync(() => setPrinting(true));
    window.print();
  }, []);

  const filtered = Boolean(f.q || f.course || f.kind);
  const sheetName = [f.course && `${codeOf(f.course)} ${courseById(f.course)?.title}`, KINDS.find(([k]) => k === f.kind)?.[1], f.q && `"${f.q}"`]
    .filter(Boolean)
    .join(', ');
  return (
    <Layout
      title="Left and right limits"
      description="What a normal, a suspicious and an impossible result look like, for every number in the course. Type yours and see where it lands.">
      <main className="container margin-vert--lg">
        <div className={styles.screen}>
          <PageHead title="Left and right limits">
            <p>
              Every result has a left limit and a right limit. Find what you measured, type your number, and see whether it is normal, suspicious or
              impossible.
            </p>
          </PageHead>
          <FilterBar label="Find a limit">
            <SearchBox label="What did you measure?" placeholder="noise floor, WNS, throughput" value={f.q} onChange={(q2) => setF({q: q2})} />
            <Select
              label="Kind of number"
              value={f.kind}
              onChange={(kind) => setF({kind})}
              options={[['', 'Any unit'], ...KINDS.filter(([k]) => ALL.some((x) => x.kind === k))]}
            />
            <CourseSelect ids={COURSES} value={f.course} onChange={(course) => setF({course})} />
          </FilterBar>
          <div className={styles.tools}>
            <Found shown={found.length} total={ALL.length} what="limits" onClear={() => setF(DEFAULTS)} />
            {found.length > 0 && (
              <Toggle on={false} onClick={print}>
                Print {filtered ? `these ${found.length}` : 'all'} as bench cards
              </Toggle>
            )}
          </div>
          {found.slice(0, shown).map((x, i) => {
            const head = !q && found[i - 1]?.entry.course !== x.entry.course ? courseById(x.entry.course ?? '') : undefined;
            return (
              <React.Fragment key={x.entry.id}>
                {head && (
                  <h2 className={styles.group}>
                    <span className={styles.code}>{head.code}</span> {head.title}
                  </h2>
                )}
                <LimitRow entry={x.entry} showCourse={Boolean(q)} startOpen={x.entry.id === target} />
              </React.Fragment>
            );
          })}
          <div ref={end} className={styles.end} />
          {found.length === 0 && ALL.length > 0 && (
            <p className={styles.none}>
              No limit matches. Try fewer words, or the unit on its own. If the course has no limit for what you measured, work one out first: see{' '}
              <Link to="/judging-results">how to judge a result</Link>.
            </p>
          )}
          {ALL.length === 0 && <p className={styles.none}>The limits are added with each lesson. None are on the site yet.</p>}
        </div>
        {printing && (
          <div>
            <p className={styles.printTitle}>
              <strong>RFSoC University: left and right limits.</strong> {sheetName || 'The whole course'}. {found.length} cards.
              university.apexia-us.com/limits
            </p>
            <div className={styles.sheet}>
              {found.map((x) => (
                <PrintCard key={x.entry.id} entry={x.entry} />
              ))}
            </div>
          </div>
        )}
      </main>
    </Layout>
  );
}
