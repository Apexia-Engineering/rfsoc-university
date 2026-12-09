// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Every course, filterable by hardware and phase. Pointing at a course lights
// up everything it needs first. Lessons marked done in this browser show as progress.
import React, {useMemo, useState} from 'react';
import Link from '@docusaurus/Link';
import {useAllDocsData} from '@docusaurus/plugin-content-docs/client';
import {catalog, courseById, STATUS, type Course} from '@site/src/lib/catalog';
import {useProgress} from '@site/src/lib/progress';
import styles from './styles.module.css';

type HwFilter = 'all' | 'none' | 'rfsoc4x2' | 'zcu';

const HW_FILTERS: {value: HwFilter; label: string}[] = [
  {value: 'all', label: 'All hardware'},
  {value: 'none', label: 'No board'},
  {value: 'rfsoc4x2', label: 'RFSoC 4x2'},
  {value: 'zcu', label: 'ZCU208 or ZCU216'},
];

function matchesHw(c: Course, f: HwFilter): boolean {
  if (f === 'all') return true;
  if (f === 'none') return c.hardware === 'none' || Boolean(c.board_optional);
  if (f === 'rfsoc4x2') return c.hardware === 'rfsoc4x2' || c.hardware === 'rfsoc4x2-or-zcu216';
  return c.hardware === 'zcu208-216' || c.hardware === 'rfsoc4x2-or-zcu216';
}

function ancestors(id: string, acc = new Set<string>()): Set<string> {
  const c = courseById(id);
  c?.needs.forEach((n) => {
    if (!acc.has(n)) {
      acc.add(n);
      ancestors(n, acc);
    }
  });
  return acc;
}

function StatusMark({status}: {status: Course['status']}) {
  return (
    <span className={`${styles.status} ${styles[`status_${status}`]}`}>
      <span className={styles.statusForm} aria-hidden="true" />
      {STATUS[status]}
    </span>
  );
}

// "take S1 and S2 first." for a short list, a count for a long one.
function needsSentence(lit: Set<string> | null): string {
  const codes = catalog.courses.filter((c) => lit?.has(c.id)).map((c) => c.code);
  if (codes.length > 4) return `take the ${codes.length} highlighted courses first.`;
  const list = codes.length < 3 ? codes.join(' and ') : `${codes.slice(0, -1).join(', ')} and ${codes[codes.length - 1]}`;
  return `take ${list} first.`;
}

export default function CourseMap(): React.ReactElement {
  const [hw, setHw] = useState<HwFilter>('all');
  const [phase1, setPhase1] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  const progress = useProgress();
  const docs = useAllDocsData().default?.versions[0]?.docs ?? [];

  const lessons = useMemo(() => {
    const m: Record<string, string[]> = {};
    for (const d of docs) {
      const [course, ...rest] = d.id.split('/');
      if (!rest.length || rest.join('/') === 'index') continue;
      (m[course] ??= []).push(d.id);
    }
    return m;
  }, [docs]);

  const lit = useMemo(() => (focus ? ancestors(focus) : null), [focus]);
  const focused = focus ? courseById(focus) : undefined;
  const visible = catalog.courses.filter((c) => matchesHw(c, hw) && (!phase1 || c.phase === 1));

  return (
    <section className={styles.map} aria-labelledby="cm-title">
      <div className={styles.head}>
        <h2 id="cm-title" className={styles.title}>
          All {catalog.courses.length} courses
        </h2>
        <div className={styles.filters}>
          <div role="radiogroup" aria-label="Filter by hardware" className={styles.filterGroup}>
            {HW_FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                role="radio"
                aria-checked={hw === f.value}
                className={styles.filter}
                onClick={() => setHw(f.value)}>
                {f.label}
              </button>
            ))}
          </div>
          <label className={styles.toggle}>
            <input type="checkbox" checked={phase1} onChange={(e) => setPhase1(e.target.checked)} />
            Phase 1 only
          </label>
        </div>
        <p className={styles.hint} aria-live="polite">
          {focused
            ? focused.needs.length
              ? `${focused.code} ${focused.title}: ${needsSentence(lit)}`
              : `${focused.code} ${focused.title} needs nothing first.`
            : `Showing ${visible.length} of ${catalog.courses.length}. Point at a course to see what it needs first.`}
        </p>
      </div>

      <div className={styles.columns}>
        {catalog.groups.map((g) => {
          const items = visible.filter((c) => c.group === g.id);
          return (
            <div key={g.id} className={styles.column}>
              <h3 className={styles.columnTitle}>{g.title}</h3>
              <p className={styles.columnBlurb}>{g.blurb}</p>
              {items.length === 0 && <p className={styles.empty}>No courses match these filters.</p>}
              {items.map((c) => {
                const ids = lessons[c.id] ?? [];
                const done = ids.filter((id) => progress.done[id]).length;
                const state = !lit ? '' : c.id === focus ? styles.isFocus : lit.has(c.id) ? styles.isNeeded : styles.isDim;
                return (
                  <Link
                    key={c.id}
                    to={`/courses/${c.id}`}
                    className={`${styles.card} ${state}`}
                    onPointerEnter={() => setFocus(c.id)}
                    onPointerLeave={() => setFocus(null)}
                    onFocus={() => setFocus(c.id)}
                    onBlur={() => setFocus(null)}>
                    <span className={styles.code}>{c.code}</span>
                    <span className={styles.cardTitle}>{c.title}</span>
                    <span className={styles.foot}>
                      <StatusMark status={c.status} />
                      <span className={styles.phase}>Phase {c.phase}</span>
                    </span>
                    {ids.length > 0 && done > 0 && (
                      <span className={styles.progress}>
                        <span className={styles.bar}>
                          <span style={{width: `${(100 * done) / ids.length}%`}} />
                        </span>
                        {done} of {ids.length} lessons done
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          );
        })}
      </div>
    </section>
  );
}
