// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Fast lesson checker: compiles every lesson of a course the way the site does, then checks the
// exercises, limits, links and front matter. A few seconds, against a minute for a full build.
//
//   node site/scripts/check-lessons.mjs <course-id> [...]     one or more courses
//   node site/scripts/check-lessons.mjs --all
//   add --new for the rules every lesson written since January 2027 keeps (weights, gut checks)
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {compile} from '@mdx-js/mdx';
import {transformSync} from '@swc/core';
import * as yaml from 'js-yaml';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import {visit} from 'unist-util-visit';
import registry from '../plugins/registry.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const COURSES = path.join(ROOT, 'courses');
const args = process.argv.slice(2);
const strict = args.includes('--new');
const allCourses = fs.readdirSync(COURSES).filter((d) => d !== '_template' && fs.statSync(path.join(COURSES, d)).isDirectory());
const wanted = args.includes('--all') ? allCourses : args.filter((a) => !a.startsWith('-')).map((a) => a.replace(/^courses\//, '').replace(/\/$/, ''));
if (!wanted.length) {
  console.error('usage: node site/scripts/check-lessons.mjs <course-id> | --all [--new]');
  process.exit(2);
}

const versions = JSON.parse(fs.readFileSync(path.join(ROOT, 'site/src/data/versions.json'), 'utf8')).tools;
const book = JSON.parse(fs.readFileSync(path.join(ROOT, 'site/src/data/rfsoc-book.json'), 'utf8'));
const mdxComponents = fs.readFileSync(path.join(ROOT, 'site/src/theme/MDXComponents.tsx'), 'utf8');
const KNOWN = new Set([...mdxComponents.matchAll(/^ {2}(\w+),$/gm)].map((m) => m[1]));
const EXERCISES = new Set(['Quiz', 'NumericAnswer', 'Parsons', 'GutCheck', 'WaveDraw', 'Ask']);

const problems = [];
const notes = [];
const lessonsOf = (c) => fs.readdirSync(path.join(COURSES, c)).filter((f) => /\.mdx?$/.test(f));
const slug = (f) => f.replace(/\.mdx?$/, '').replace(/^\d+-/, '');

// Every exercise id in the repository, so a new one never reuses an old one.
const idHome = new Map();
for (const c of allCourses) {
  for (const f of lessonsOf(c)) {
    const t = fs.readFileSync(path.join(COURSES, c, f), 'utf8');
    for (const m of t.matchAll(/<(Quiz|NumericAnswer|Parsons|GutCheck)\b[^>]*?\bid="([^"]+)"/gs)) {
      const where = `${c}/${f}`;
      if (idHome.has(m[2])) problems.push(`${where}: exercise id ${m[2]} is also used in ${idHome.get(m[2])}`);
      else idHome.set(m[2], where);
    }
  }
}
for (let i = problems.length - 1; i >= 0; i--) if (!wanted.some((w) => problems[i].includes(w + '/'))) problems.splice(i, 1);

const h = (type, props, ...children) => ({type, props, children});
function evaluate(src, scope) {
  const code = transformSync(`export default (${src});`, {
    jsc: {parser: {syntax: 'ecmascript', jsx: true}, transform: {react: {runtime: 'classic', pragma: 'h', pragmaFrag: '"frag"'}}, target: 'es2022'},
    module: {type: 'es6'},
  }).code.replace(/export default/, 'return');
  return new Function('h', ...Object.keys(scope), code)(h, ...Object.values(scope));
}

for (const course of wanted) {
  const dir = path.join(COURSES, course);
  if (!fs.existsSync(dir)) {
    problems.push(`${course}: no such course folder`);
    continue;
  }
  const pre = course.split('-')[0];
  const reg = JSON.parse(execFileSync('python3', [path.join(ROOT, 'tools/registry.py'), 'dump', course], {maxBuffer: 1 << 28}).toString());
  problems.push(...reg.errors);
  const usedLimits = new Set();
  const usedAsks = new Set();
  let nLessons = 0;
  for (const file of lessonsOf(course)) {
    const full = path.join(dir, file);
    const at = `${course}/${file}`;
    const src = fs.readFileSync(full, 'utf8');
    const bad = (msg) => problems.push(`${at}: ${msg}`);
    const fmText = /^---\n([\s\S]*?)\n---\n/.exec(src);
    if (!fmText) {
      bad('no front matter');
      continue;
    }
    let fm = {};
    try {
      fm = yaml.load(fmText[1]) ?? {};
    } catch (e) {
      bad(`front matter: ${e.message.split('\n')[0]}`);
      continue;
    }
    const body = src.slice(fmText[0].length);
    const isLesson = !/^index\./.test(file);
    for (const t of fm.tools ?? []) if (!versions[t]) bad(`tools: '${t}' is not in toolchains/versions.yaml`);
    if (isLesson) {
      nLessons++;
      const n = Number(/^(\d+)-/.exec(file)?.[1]);
      if (fm.sidebar_position !== n) bad(`sidebar_position should be ${n}`);
      if (!fm.title || !fm.description) bad('needs title and description');
      if (strict) {
        if (!new RegExp(`^${n}\\. `).test(fm.sidebar_label ?? '')) bad(`sidebar_label should start "${n}. "`);
        if (!['core', 'useful', 'reference'].includes(fm.weight)) bad('needs weight: core, useful or reference');
        if (!fm.matters) bad('needs matters: one sentence on why this is worth the time');
        if (fm.engineer_review !== 'pending') bad('needs engineer_review: pending');
      }
      for (const c of fm.rfsoc_book?.chapters ?? []) if (!book.chapters[String(c)]) bad(`rfsoc_book: no chapter ${c} in site/src/data/rfsoc-book.json`);
      for (const k of fm.rfsoc_book?.notebooks ?? []) if (!book.notebooks[k]) bad(`rfsoc_book: no notebook ${k}`);
    }
    const prose = body.replace(/```[\s\S]*?```/g, '').replace(/`[^`\n]*`/g, '');
    if (/[\u2014\u2013]/.test(src)) bad(`em or en dash on line ${src.split('\n').findIndex((l) => /[\u2014\u2013]/.test(l)) + 1}; use a comma, a period or "to"`);
    if (/\b(TODO|FIXME|XXX|lorem)\b/.test(prose)) bad('leftover TODO');

    // imports: local files must exist; JSON is loaded so exercises can use it
    const scope = {};
    for (const m of body.matchAll(/^import\s+(\w+)(?:\s*,\s*\{[^}]*\})?\s+from\s+['"]([^'"]+)['"];?\s*$/gm)) {
      const [, name, spec] = m;
      const p = spec.replace(/^!!raw-loader!/, '');
      if (p.startsWith('.')) {
        const target = path.join(dir, p);
        if (!fs.existsSync(target)) bad(`import of missing file ${p}`);
        else if (p.endsWith('.json')) {
          try {
            scope[name] = JSON.parse(fs.readFileSync(target, 'utf8'));
          } catch (e) {
            bad(`${p} is not valid JSON`);
          }
        } else scope[name] = spec.startsWith('!!raw-loader!') ? fs.readFileSync(target, 'utf8') : name;
      } else scope[name] = name;
    }
    const imported = new Set([...body.matchAll(/^import\s+(?:(\w+)\s*,?\s*)?(?:\{([^}]*)\}\s*)?from/gm)].flatMap((m) => [m[1], ...(m[2] ?? '').split(',').map((x) => x.trim().split(/\s+as\s+/).pop())]).filter(Boolean));

    const counts = {};
    const collect = () => (tree) => {
      visit(tree, (node) => {
        if (node.type === 'link' || node.type === 'image' || node.type === 'definition') {
          const url = node.url ?? '';
          const line = node.position?.start.line;
          if (/^(https?:|mailto:|#|pathname:)/.test(url)) return;
          const clean = decodeURI(url.split('#')[0].split('?')[0]);
          if (!clean) return;
          if (clean.startsWith('/')) {
            if (clean.startsWith('/courses/')) {
              const [, , c, l] = clean.split('/');
              if (!allCourses.includes(c) || (l && !lessonsOf(c).some((f) => slug(f) === l))) bad(`line ${line}: link to missing page ${url}`);
            } else if (clean.startsWith('/img/')) {
              if (!fs.existsSync(path.join(ROOT, 'site/static', clean))) bad(`line ${line}: missing image ${url}`);
            }
          } else {
            const t = path.join(dir, clean);
            const ok = fs.existsSync(t) && (fs.statSync(t).isFile() || fs.existsSync(path.join(t, 'index.md')) || fs.existsSync(path.join(t, 'index.mdx')));
            if (!ok) bad(`line ${line}: link to missing file ${url}`);
          }
          return;
        }
        if (node.type !== 'mdxJsxFlowElement' && node.type !== 'mdxJsxTextElement') return;
        const name = node.name;
        if (!name || /^[a-z]/.test(name)) return;
        const line = node.position?.start.line;
        if (!KNOWN.has(name) && !imported.has(name.split('.')[0])) bad(`line ${line}: unknown component <${name}>`);
        counts[name] = (counts[name] ?? 0) + 1;
        const props = {};
        for (const a of node.attributes) {
          if (a.type !== 'mdxJsxAttribute') continue;
          if (a.value === null || a.value === undefined) props[a.name] = true;
          else if (typeof a.value === 'string') props[a.name] = a.value;
          else {
            try {
              props[a.name] = evaluate(a.value.value, scope);
            } catch (e) {
              bad(`line ${line}: <${name}> ${a.name}: ${e.message.split('\n')[0]}`);
            }
          }
        }
        const where = `line ${line}: <${name}${props.id ? ` ${props.id}` : ''}>`;
        if (['Quiz', 'NumericAnswer', 'Parsons', 'GutCheck'].includes(name)) {
          if (!props.id) bad(`${where} needs an id`);
          else if (!String(props.id).startsWith(pre + '-')) bad(`${where} id must start ${pre}-`);
        }
        if (name === 'Quiz') {
          if (!Array.isArray(props.questions) || !props.questions.length) return bad(`${where} has no questions`);
          props.questions.forEach((q, i) => {
            const right = [q.answer].flat();
            const n = q.choices?.length ?? 0;
            if (n < 2) bad(`${where} question ${i + 1}: fewer than 2 choices`);
            if (!right.length || right.some((r) => !(r >= 0 && r < n))) bad(`${where} question ${i + 1}: answer out of range`);
            if (strict && !q.explain) bad(`${where} question ${i + 1}: no explain`);
            (q.choices ?? []).forEach((c, j) => {
              if (strict && !right.includes(j) && !(c && c.why)) bad(`${where} question ${i + 1}: wrong choice ${j + 1} has no why`);
            });
          });
        }
        if (name === 'NumericAnswer') {
          if (!Number.isFinite(props.answer)) bad(`${where} answer is not a number`);
          if (!props.explain) bad(`${where} no explain`);
          const tol = props.tolerance ?? Math.max(Math.abs(props.answer) * 1e-3, 1e-12);
          for (const t of props.traps ?? []) {
            if (!t.why) bad(`${where} a trap has no why`);
            if (Math.abs(t.value - props.answer) <= tol) bad(`${where} trap ${t.value} is inside the right answer's tolerance`);
          }
          if (strict && !(props.traps ?? []).length) bad(`${where} needs at least one trap: the mistake a learner will make`);
        }
        if (name === 'Parsons' && !(props.lines?.length > 2)) bad(`${where} needs 3 or more lines`);
        if (name === 'GutCheck') {
          if (!['believe', 'check', 'wrong'].includes(props.call)) bad(`${where} call must be believe, check or wrong`);
          if (!props.tell) bad(`${where} needs tell`);
          for (const c of ['believe', 'check', 'wrong']) if (c !== props.call && !props.callWhy?.[c]) bad(`${where} callWhy needs ${c}`);
          if (props.reasons) {
            if (!(props.reason >= 0 && props.reason < props.reasons.length)) bad(`${where} reason out of range`);
            props.reasons.forEach((r, i) => {
              if (i !== props.reason && !(r && r.why)) bad(`${where} wrong reason ${i + 1} has no why`);
            });
          }
          if (!node.children.length) bad(`${where} shows no evidence`);
        }
        if (name === 'Plot') {
          if (!props.alt) bad(`${where} needs alt text`);
          const d = props.data;
          if (!d?.x?.label || !d?.y?.label) bad(`${where} needs data with x.label and y.label`);
          for (const s of d?.series ?? []) {
            if (s.x && s.x.length !== s.y.length) bad(`${where} series ${s.name ?? ''}: x and y differ in length`);
            if (s.y.length > 4100) bad(`${where} series ${s.name ?? ''}: ${s.y.length} points; thin it to 4096 or fewer`);
          }
        }
        if (name === 'Limits') usedLimits.add(props.id);
        if (name === 'Ask') usedAsks.add(props.id);
        if (name === 'WaveDraw' && !props.puzzle?.id) bad(`${where} puzzle did not load`);
      });
    };
    try {
      await compile({value: body, path: full}, {format: 'mdx', remarkPlugins: [remarkGfm, remarkMath, collect, [registry, reg]]});
    } catch (e) {
      bad(`line ${e.line ?? '?'}: ${e.reason ?? e.message}`);
      continue;
    }
    const ex = Object.entries(counts).filter(([k]) => EXERCISES.has(k)).reduce((s, [, v]) => s + v, 0);
    if (strict && isLesson) {
      if (ex < 3) bad(`only ${ex} exercise(s); every lesson needs 3 or more`);
      if (!counts.GutCheck && !counts.Limits) bad('no <GutCheck> or <Limits>: nothing on this page teaches what right and wrong look like');
      if (!counts.Term) notes.push(`${at}: no <Term>; define the words a beginner will not know`);
      if (!/^#+ .*(check your work|what to remember)/im.test(body)) notes.push(`${at}: no "Check your work" or "What to remember" section`);
    }
    if (isLesson) notes.push(`${at}: ${body.split(/\s+/).length} words, ${Object.entries(counts).map(([k, v]) => `${v} ${k}`).join(', ')}`);
  }
  for (const [id, e] of Object.entries(reg.limits)) if (e.course === course && !usedLimits.has(id)) problems.push(`${course}/limits.yaml: ${id} is never shown with <Limits>`);
  for (const [id, e] of Object.entries(reg.questions)) if (e.course === course && !usedAsks.has(id)) problems.push(`${course}/questions.yaml: ${id} is never shown with <Ask>`);
  notes.push(`${course}: ${nLessons} lessons`);
}
if (args.includes('-v') || args.includes('--verbose') || !problems.length) for (const n of notes) console.log(n);
for (const p of problems) console.error(`error: ${p}`);
console.log(problems.length ? `${problems.length} problem(s)` : 'lessons OK');
process.exit(problems.length ? 1 : 0);
