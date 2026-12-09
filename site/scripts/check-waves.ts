// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Grades each timing puzzle's own answer with the model the page uses.
// Run by tools/check_waves.py:  node --experimental-strip-types site/scripts/check-waves.ts <puzzle.json>...
import {readFileSync} from 'node:fs';
import {
  checkRules,
  compareAnswers,
  fixedLane,
  isDrawn,
  norm,
  startLane,
  type Lane,
  type WavePuzzle,
} from '../src/components/WaveDraw/model.ts';

let failed = 0;
let failedHere = 0;
const short = (file: string) => file.replace(/^.*?(courses\/)/, '$1');
const fail = (file: string, msg: string) => {
  failed++;
  failedHere++;
  console.error(`${short(file)}: ${msg}`);
};

for (const file of process.argv.slice(2)) {
  failedHere = 0;
  const p = JSON.parse(readFileSync(file, 'utf8')) as WavePuzzle;
  const lanes = (drawn: (name: string) => Lane): Record<string, Lane> =>
    Object.fromEntries(p.signals.map((s) => [s.name, s.clock ? [] : isDrawn(s) ? drawn(s.name) : fixedLane(s, p.cycles)]));
  const startLanes = lanes((n) => startLane(p.signals.find((s) => s.name === n)!, p.cycles));

  if (p.rules) {
    if (!p.example) fail(file, 'a rule-graded puzzle needs an example');
    else {
      const ex = lanes((n) => (p.example![n] ?? []).map(norm).concat(Array(p.cycles).fill(null)).slice(0, p.cycles));
      const issues = checkRules(p, ex);
      issues.forEach((i) => fail(file, `example breaks a rule: ${i.message}`));
    }
    if (checkRules(p, startLanes).length === 0) fail(file, 'the starting drawing already passes the rules');
  }
  if (p.signals.some((s) => s.answer)) {
    const solved = lanes((n) => (p.signals.find((s) => s.name === n)!.answer ?? []).map(norm));
    const m = compareAnswers(p, solved);
    if (m.length) fail(file, `the answer does not match itself at ${m[0].signal} cycle ${m[0].cycle}`);
    if (compareAnswers(p, startLanes).length === 0) fail(file, 'the starting drawing already matches the answer');
  }
  if (!failedHere) console.log(`  ok  ${short(file)} graded by the site model`);
}
process.exit(failed ? 1 : 0);
