// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Building blocks for the reference pages: the page head with links to its neighbours, the filter
// bar, and links that name a module.
import React, {useEffect, useId, useRef} from 'react';
import Link from '@docusaurus/Link';
import {useLocation} from '@docusaurus/router';
import useBaseUrl from '@docusaurus/useBaseUrl';
import {courseById} from '@site/src/lib/catalog';
import {WEIGHT, type Weight} from '@site/src/components/LessonFoot';
import {codeOf, courseCounts, hasLessons, lessonById, lessonOfModule, useLessonPath} from './lib';
import styles from './styles.module.css';

export const PAGES: {to: string; label: string}[] = [
  {to: '/limits', label: 'Limits'},
  {to: '/judging-results', label: 'Judging a result'},
  {to: '/glossary', label: 'Glossary'},
  {to: '/interview', label: 'Interview questions'},
  {to: '/rfsoc-book', label: 'RFSoC Book'},
  {to: '/what-matters', label: 'What matters'},
  {to: '/without-a-board', label: 'Without a board'},
];

/** The strip of links between the reference pages. */
export function RefNav(): React.ReactElement {
  const {pathname} = useLocation();
  const base = useBaseUrl('/');
  const here = `/${pathname.slice(base.length)}`.replace(/\/$/, '');
  const list = useRef<HTMLUListElement>(null);
  // On a phone the strip is wider than the screen: start with this page's link in view.
  useEffect(() => {
    const ul = list.current;
    const a = ul?.querySelector<HTMLElement>('[aria-current]');
    if (ul && a) ul.scrollLeft = a.offsetLeft - ul.offsetLeft - 24;
  }, [here]);
  return (
    <nav className={styles.nav} aria-label="Reference pages">
      <ul ref={list}>
        {PAGES.map((p) => (
          <li key={p.to}>
            <Link to={p.to} aria-current={here === p.to ? 'page' : undefined}>
              {p.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function PageHead({title, children}: {title: string; children?: React.ReactNode}): React.ReactElement {
  return (
    <header className={styles.head}>
      <RefNav />
      <h1>{title}</h1>
      {children && <div className={styles.lede}>{children}</div>}
    </header>
  );
}

/** Keeps the on-screen keyboard's "search" key from submitting anything. */
export function FilterBar({children, label}: {children: React.ReactNode; label: string}): React.ReactElement {
  return (
    <form className={styles.bar} role="search" aria-label={label} onSubmit={(e) => e.preventDefault()}>
      {children}
    </form>
  );
}

export function SearchBox({
  value,
  onChange,
  label,
  placeholder,
}: {
  value: string;
  onChange: (s: string) => void;
  label: string;
  placeholder?: string;
}): React.ReactElement {
  const id = useId();
  return (
    <div className={styles.search}>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="search"
        enterKeyHint="search"
        autoComplete="off"
        autoCapitalize="off"
        spellCheck={false}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}

export function Select({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (s: string) => void;
  options: [value: string, text: string][];
}): React.ReactElement {
  const id = useId();
  return (
    <div className={styles.select}>
      <label htmlFor={id}>{label}</label>
      <select id={id} value={options.some(([v]) => v === value) ? value : ''} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, t]) => (
          <option key={v} value={v}>
            {t}
          </option>
        ))}
      </select>
    </div>
  );
}

/** A course filter that lists only the courses that have entries, with how many. */
export function CourseSelect({
  ids,
  value,
  onChange,
  extra = [],
}: {
  ids: (string | undefined)[];
  value: string;
  onChange: (s: string) => void;
  extra?: [string, string][];
}): React.ReactElement {
  const options = React.useMemo<[string, string][]>(
    () => [['', 'All courses'], ...extra, ...courseCounts(ids).map(([c, n]): [string, string] => [c.id, `${c.code} ${c.title} (${n})`])],
    [ids, extra],
  );
  return <Select label="Course" value={value} onChange={onChange} options={options} />;
}

export function Toggle({on, onClick, children}: {on: boolean; onClick: () => void; children: React.ReactNode}): React.ReactElement {
  return (
    <button type="button" className={styles.toggle} aria-pressed={on} onClick={onClick}>
      {children}
    </button>
  );
}

/** What the filters left, and a way back to everything. */
export function Found({shown, total, what, onClear}: {shown: number; total: number; what: string; onClear?: () => void}): React.ReactElement {
  return (
    <p className={styles.found} role="status">
      {shown === total ? `${total.toLocaleString('en-US')} ${what}` : `${shown.toLocaleString('en-US')} of ${total.toLocaleString('en-US')} ${what}`}
      {shown !== total && onClear && (
        <button type="button" className={styles.textButton} onClick={onClear}>
          Clear the filters
        </button>
      )}
    </p>
  );
}

export function WeightPill({weight}: {weight?: Weight}): React.ReactElement | null {
  if (!weight) return null;
  return <span className={`${styles.weight} ${styles[`w_${weight}`]}`}>{WEIGHT[weight]}</span>;
}

/**
 * A module by course and number: `<Module c="f4-dsp-for-fpgas" n={3} />`. Links to the lesson once it
 * exists. Until then it links to the course page and says that the module is planned.
 */
export function Module({c, n, text, showWeight = false}: {c: string; n?: number; text?: string; showWeight?: boolean}): React.ReactElement {
  const path = useLessonPath();
  const course = courseById(c);
  if (!course) throw new Error(`Module: no course "${c}"`);
  const lesson = n === undefined ? undefined : lessonOfModule(c, n);
  const planned = n === undefined ? course.title : course.modules[n - 1];
  if (!planned) throw new Error(`Module: ${c} has no module ${n}`);
  return (
    <span className={styles.module}>
      <Link to={path(lesson?.id ?? c)!}>
        <span className={styles.code}>
          {course.code}
          {n === undefined ? '' : `.${n}`}
        </span>{' '}
        {text ?? lesson?.title ?? planned}
      </Link>
      {!(n === undefined ? hasLessons(c) : lesson) && <span className={styles.planned}> (planned)</span>}
      {showWeight && <WeightPill weight={lesson?.weight} />}
    </span>
  );
}

/** Where an entry is taught, for the foot of a card. */
export function LessonLink({id}: {id?: string}): React.ReactElement | null {
  const path = useLessonPath();
  const to = path(id);
  if (!id || !to) return null;
  const course = id.split('/')[0];
  return (
    <Link to={to}>
      <span className={styles.code}>{codeOf(course)}</span> {lessonById(id)?.title ?? courseById(course)?.title}
    </Link>
  );
}
export {styles as refStyles};
