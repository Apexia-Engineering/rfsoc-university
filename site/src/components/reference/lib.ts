// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// What the reference pages share: lesson lookup, text search, filters kept in the address bar,
// and lists that grow as you scroll.
import {useCallback, useEffect, useMemo, useRef, useState} from 'react';
import {useAllDocsData} from '@docusaurus/plugin-content-docs/client';
import {catalog, courseById, type Course} from '@site/src/lib/catalog';
import lessonsJson from '@site/src/data/lessons.json';
import type {BookRef, Weight} from '@site/src/components/LessonFoot';

export type Lesson = {
  /** '<course>/<page>', the same form the registries use. */
  id: string;
  course: string;
  title: string;
  label: string;
  weight?: Weight;
  matters?: string;
  rfsoc_book?: BookRef;
};
export const lessons = lessonsJson as unknown as Lesson[];
const byId = new Map(lessons.map((l) => [l.id, l]));
export const lessonById = (id?: string): Lesson | undefined => (id ? byId.get(id) : undefined);

/** '3. Receivers' is module 3. */
export const moduleNumber = (l: Lesson): number | undefined => {
  const m = /^(\d+)\./.exec(l.label);
  return m ? Number(m[1]) : undefined;
};
const byModule = new Map<string, Lesson>();
for (const l of lessons) {
  const n = moduleNumber(l);
  if (n !== undefined && !byModule.has(`${l.course}#${n}`)) byModule.set(`${l.course}#${n}`, l);
}
export const hasLessons = (course: string): boolean => lessons.some((l) => l.course === course);
export const lessonOfModule = (course: string, n: number): Lesson | undefined => byModule.get(`${course}#${n}`);

const courseOrder = new Map(catalog.courses.map((c, i) => [c.id, i]));
export const orderOf = (course?: string): number => courseOrder.get(course ?? '') ?? 999;
export const codeOf = (course?: string): string => (course && courseById(course)?.code) || '';

/**
 * The address of a lesson that is really on the site. Registry entries can name a page that is
 * still being written; those fall back to the course page, so a link never leads nowhere.
 */
export function useLessonPath(): (id?: string) => string | undefined {
  const docs = useAllDocsData().default?.versions[0]?.docs;
  return useMemo(() => {
    const paths = new Map((docs ?? []).map((d) => [d.id, d.path]));
    return (id?: string) => {
      if (!id) return undefined;
      const course = id.split('/')[0];
      return paths.get(id) ?? paths.get(`${course}/index`) ?? (courseById(course) ? `/courses/${course}` : undefined);
    };
  }, [docs]);
}

/** Lower case, plain minus signs, single spaces: what people type and what the data says, alike. */
export const norm = (s: string): string => s.toLowerCase().replace(/[−‐‑]/g, '-').replace(/µ/g, 'u').replace(/[`*]/g, '').replace(/\s+/g, ' ').trim();
export const words = (q: string): string[] => norm(q).split(' ').filter(Boolean);

/**
 * How well a set of fields matches: 0 for no match, higher is better. Every word of the query must
 * appear somewhere; words found in an earlier field, or at the start of a word, count for more.
 */
export function score(fields: string[], query: string[]): number {
  if (!query.length) return 1;
  let total = 0;
  for (const w of query) {
    let best = 0;
    for (let i = 0; i < fields.length; i++) {
      const at = fields[i].indexOf(w);
      if (at < 0) continue;
      const start = at === 0 || /[^a-z0-9]/.test(fields[i][at - 1]);
      best = (fields.length - i) * 4 + (start ? 2 : 0);
      break;
    }
    if (!best) return 0;
    total += best;
  }
  return total;
}

/**
 * Filters that live in the address bar, so a filtered page can be bookmarked and sent. The server
 * and the first paint use the defaults; the address is read just after.
 */
export function useFilters<K extends string>(defaults: Record<K, string>): [Record<K, string>, (patch: Partial<Record<K, string>>) => void] {
  const [f, setF] = useState(defaults);
  const base = useRef(defaults);
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    const found: Partial<Record<K, string>> = {};
    for (const k of Object.keys(base.current) as K[]) {
      const v = p.get(k);
      if (v !== null) found[k] = v;
    }
    if (Object.keys(found).length) setF((old) => ({...old, ...found}));
  }, []);
  const set = useCallback((patch: Partial<Record<K, string>>) => {
    setF((old) => {
      const next = {...old, ...patch} as Record<K, string>;
      const p = new URLSearchParams(window.location.search);
      for (const k of Object.keys(base.current) as K[]) {
        if (next[k] && next[k] !== base.current[k]) p.set(k, next[k]);
        else p.delete(k);
      }
      const q = p.toString();
      window.history.replaceState(window.history.state, '', `${window.location.pathname}${q ? `?${q}` : ''}${window.location.hash}`);
      return next;
    });
  }, []);
  return [f, set];
}

/** Shows `step` rows, then more each time the end of the list comes near. */
export function useGrow(total: number, step: number, resetOn: string): [number, React.RefObject<HTMLDivElement | null>, (n: number) => void] {
  const [n, setN] = useState(step);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => setN(step), [resetOn, step]);
  useEffect(() => {
    const el = end.current;
    if (!el || n >= total) return undefined;
    const io = new IntersectionObserver((e) => e.some((x) => x.isIntersecting) && setN((v) => v + step), {rootMargin: '900px'});
    io.observe(el);
    return () => io.disconnect();
  }, [n, total, step]);
  return [Math.min(n, total), end, (v: number) => setN((old) => Math.max(old, v))];
}

/** Courses that have at least one entry, in catalog order, for a course filter. */
export function courseCounts(ids: (string | undefined)[]): [Course, number][] {
  const c = new Map<string, number>();
  for (const id of ids) if (id) c.set(id, (c.get(id) ?? 0) + 1);
  return catalog.courses.filter((x) => c.has(x.id)).map((x) => [x, c.get(x.id)!]);
}
