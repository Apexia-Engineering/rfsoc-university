// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Remark plugin: gives <Limits id>, <Term> and <Ask id> their data at build time, from the
// registries in courses/*/{limits,glossary,questions}.yaml (exported to site/src/data by
// tools/registry.py). A page carries only the entries it uses, and an unknown id stops the build.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {visit} from 'unist-util-visit';

const DATA = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'data');
const load = (name) => {
  const p = path.join(DATA, name);
  return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
};

const attr = (node, name) => {
  const a = node.attributes.find((x) => x.type === 'mdxJsxAttribute' && x.name === name);
  return a && typeof a.value === 'string' ? a.value : undefined;
};
const give = (node, entry) => {
  node.attributes.push({type: 'mdxJsxAttribute', name: 'json', value: JSON.stringify(entry)});
};
const text = (node) => (node.value ?? (node.children ?? []).map(text).join(''));

export const termKey = (s) => s.trim().toLowerCase().replace(/\s+/g, ' ');

export default function registry(options = {}) {
  const limits = options.limits ?? load('limits.json');
  const questions = options.questions ?? load('questions.json');
  const glossary = options.glossary ?? load('glossary.json');
  const terms = new Map();
  for (const [id, t] of Object.entries(glossary)) {
    for (const k of [id, t.term, ...(t.aliases ?? [])]) terms.set(termKey(k), {id, ...t});
  }
  return (tree, file) => {
    visit(tree, (n) => n.type === 'mdxJsxFlowElement' || n.type === 'mdxJsxTextElement', (node) => {
      if (node.name === 'Limits' || node.name === 'Ask') {
        const id = attr(node, 'id');
        const entry = (node.name === 'Limits' ? limits : questions)[id];
        if (!entry) file.fail(`<${node.name} id="${id}"> is not in the registry (run: python tools/registry.py export)`, node);
        give(node, entry);
      } else if (node.name === 'Term') {
        const key = attr(node, 'id') ?? text(node);
        const entry = terms.get(termKey(key));
        if (!entry) file.fail(`<Term>${key}</Term> is not in the glossary`, node);
        give(node, {id: entry.id, term: entry.term, short: entry.short});
      }
    });
  };
}
