// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The glossary, ready to show: sorted, with the letter each term files under, the other terms its
// definition uses, and the lessons that teach it.
import glossaryJson from '@site/src/data/glossary.json';
import {lessons, norm, orderOf} from './lib';

// For each term, the first lessons that use it, found when the site is built.
declare const require: (path: string) => {default: Record<string, string[]>};
const use = require('!!./term-use.loader.cjs!./term-use.stub.js').default;

type Raw = {id: string; term: string; short: string; aliases?: string[]; more?: string; lesson?: string; course?: string};
export type Entry = Raw & {
  letter: string;
  /** Aliases worth showing: not plurals or other spellings of the term itself. */
  also: string[];
  see: {id: string; term: string}[];
  taught: string[];
  /** For terms that name no lesson: the first lessons that use them. */
  used: string[];
  fields: string[];
};

const raw = Object.values(glossaryJson) as Raw[];
const collate = new Intl.Collator('en', {sensitivity: 'base', numeric: true});
const tokens = (s: string): string[] => norm(s).match(/[a-z0-9]+(?:[-/.+&][a-z0-9]+)*/g) ?? [];
const plain = (w: string): string => (w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w);

// Names by their first word, longest first, so "block RAM" is found before "RAM".
const names = new Map<string, {words: string[]; id: string}[]>();
for (const t of raw) {
  for (const n of [t.term, ...(t.aliases ?? [])]) {
    const w = tokens(n).map(plain);
    if (!w.length || (w.length === 1 && w[0].length < 3)) continue;
    const list = names.get(w[0]) ?? [];
    list.push({words: w, id: t.id});
    names.set(w[0], list);
  }
}
names.forEach((l) => l.sort((a, b) => b.words.length - a.words.length));

function mentions(text: string, self: string, max: number): string[] {
  const w = tokens(text).map(plain);
  const out: string[] = [];
  for (let i = 0; i < w.length && out.length < max; i++) {
    const hit = names.get(w[i])?.find((n) => n.words.every((x, k) => w[i + k] === x));
    if (!hit) continue;
    if (hit.id !== self && !out.includes(hit.id)) out.push(hit.id);
    i += hit.words.length - 1;
  }
  return out;
}

// Lessons whose title names a term, for the terms that do not name a lesson themselves.
const titled = new Map<string, string[]>();
for (const l of [...lessons].sort((a, b) => orderOf(a.course) - orderOf(b.course))) {
  for (const id of mentions(l.title, '', 6)) titled.set(id, [...(titled.get(id) ?? []), l.id]);
}

const byId = new Map(raw.map((t) => [t.id, t]));
export const TERMS: Entry[] = raw
  .map((t): Entry => {
    const first = t.term
      .replace(/^[^A-Za-z0-9]+/, '')
      .charAt(0)
      .toUpperCase();
    const key = plain(norm(t.term));
    const taught = t.lesson ? [t.lesson] : (titled.get(t.id) ?? []).slice(0, 2);
    return {
      ...t,
      course: t.course ?? t.lesson?.split('/')[0],
      letter: /[A-Z]/.test(first) ? first : '#',
      also: (t.aliases ?? []).filter((a) => plain(norm(a)) !== key),
      see: mentions(`${t.short} ${t.more ?? ''}`, t.id, 5).map((id) => ({id, term: byId.get(id)!.term})),
      taught,
      used: taught.length ? [] : (use[t.id] ?? []),
      fields: [norm(t.term), norm((t.aliases ?? []).join(' ')), norm(`${t.short} ${t.more ?? ''}`)],
    };
  })
  .sort((a, b) => (a.letter === b.letter ? collate.compare(a.term, b.term) : a.letter < b.letter ? -1 : 1));
