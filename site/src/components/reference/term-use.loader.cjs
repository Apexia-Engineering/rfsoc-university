// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Build-time loader: reads every lesson and exports which ones use each glossary term, in course
// order, so the glossary can point back to them. terms.ts runs it on term-use.stub.js. Only the
// short list reaches the browser, never the lessons.
const fs = require('node:fs');
const path = require('node:path');

const COURSES = path.resolve(__dirname, '../../../../courses');
const DATA = path.resolve(__dirname, '../../data');
const MAX = 3;
// The same key as plugins/registry.mjs, which gives <Term> its definition.
const key = (s) => s.trim().toLowerCase().replace(/\s+/g, ' ');

module.exports = function termUse() {
  const glossary = JSON.parse(fs.readFileSync(path.join(DATA, 'glossary.json'), 'utf8'));
  const catalog = JSON.parse(fs.readFileSync(path.join(DATA, 'catalog.json'), 'utf8'));
  ['glossary.json', 'catalog.json'].forEach((f) => this.addDependency(path.join(DATA, f)));
  const ids = new Map();
  for (const [id, t] of Object.entries(glossary)) for (const k of [id, t.term, ...(t.aliases ?? [])]) ids.set(key(k), id);
  const use = {};
  for (const {id: course} of catalog.courses) {
    const dir = path.join(COURSES, course);
    if (!fs.existsSync(dir)) continue;
    this.addContextDependency(dir);
    for (const f of fs.readdirSync(dir).sort()) {
      if (!/^\d+-.*\.mdx?$/.test(f)) continue;
      const lesson = `${course}/${f.replace(/^\d+-/, '').replace(/\.mdx?$/, '')}`;
      for (const m of fs.readFileSync(path.join(dir, f), 'utf8').matchAll(/<Term(?:\s+id="([^"]+)")?\s*>([^<]*)<\/Term>/g)) {
        const id = ids.get(key(m[1] ?? m[2]));
        if (!id) continue;
        const list = (use[id] ??= []);
        if (list.length < MAX && !list.includes(lesson)) list.push(lesson);
      }
    }
  }
  return `export default ${JSON.stringify(use)};`;
};
