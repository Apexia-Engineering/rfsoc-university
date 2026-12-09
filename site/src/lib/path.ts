// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Turns three answers into an ordered list of courses, using catalog.yaml `needs`.
import {catalog, courseById, type Course} from './catalog';

export type Hdl = 'none' | 'some' | 'daily';
export type Hardware = 'laptop' | 'rfsoc4x2' | 'zcu';
export type Goal = 'fpga' | 'dsp' | 'python' | 'vivado' | 'casper' | 'sync';
export type Lang = 'vhdl' | 'verilog';
export type Answers = {hdl: Hdl; hw: Hardware; goal: Goal; lang: Lang};

export const DEFAULT_ANSWERS: Answers = {hdl: 'none', hw: 'laptop', goal: 'fpga', lang: 'vhdl'};

export const QUESTIONS = {
  hdl: {
    label: 'Have you written VHDL or Verilog?',
    options: [
      {value: 'none', label: 'Never'},
      {value: 'some', label: 'A little'},
      {value: 'daily', label: 'Yes, often'},
    ],
  },
  hw: {
    label: 'What hardware do you have?',
    options: [
      {value: 'laptop', label: 'Just a laptop'},
      {value: 'rfsoc4x2', label: 'RFSoC 4x2'},
      {value: 'zcu', label: 'ZCU208 or ZCU216'},
    ],
  },
  goal: {
    label: 'What do you want to do first?',
    options: [
      {value: 'fpga', label: 'Learn FPGA design'},
      {value: 'dsp', label: 'Learn DSP for FPGAs'},
      {value: 'python', label: 'Capture RF in Python'},
      {value: 'vivado', label: 'Build an RF data path in Vivado'},
      {value: 'casper', label: 'Use CASPER'},
      {value: 'sync', label: 'Sync many channels'},
    ],
  },
} as const;

const GOAL_TARGETS: Record<Goal, string[]> = {
  fpga: ['f7-building-blocks', 'f6-fpga-engineering'],
  dsp: ['f4-dsp-for-fpgas', 'f5-rf-sampling'],
  python: ['c110-pynq'],
  vivado: ['c120-vivado-rtl'],
  casper: ['c150-casper'],
  sync: ['c210-coherence'],
};

// Goals where a learner new to HDL should take an HDL course first.
const NEEDS_HDL: Goal[] = ['fpga', 'dsp', 'vivado', 'sync'];

/** 'required': the course's labs run on a board. 'optional': only its closing smoke test does. */
export type Board = 'required' | 'optional' | null;
export type Step = {course: Course; board: Board};
export type PathResult = {steps: Step[]; notes: string[]; hasHdl: boolean};

export function computePath(a: Answers): PathResult {
  const targets = [...GOAL_TARGETS[a.goal]];
  const hdlCourse = a.lang === 'vhdl' ? 'f2-vhdl' : 'f1-verilog';
  const hasHdl = a.hdl !== 'daily' && NEEDS_HDL.includes(a.goal);
  if (hasHdl) targets.unshift(hdlCourse);

  // Collect every course the targets need, directly or not.
  const wanted = new Set<string>();
  const collect = (id: string) => {
    if (wanted.has(id)) return;
    const c = courseById(id);
    if (!c) return;
    wanted.add(id);
    c.needs.forEach(collect);
  };
  targets.forEach(collect);

  // Order them so each course follows everything it needs. Among the courses
  // that are ready, laptop-only ones go first, so a learner without a board
  // gets as far as possible before buying one. Ties follow catalog order, which
  // already runs setup, then foundations, then tiers.
  const boardRank = (c: Course) => (c.hardware === 'none' ? 0 : c.board_optional ? 1 : 2);
  const catalogIndex = new Map(catalog.courses.map((c, i) => [c.id, i]));
  const ordered: string[] = [];
  const placed = new Set<string>();
  while (placed.size < wanted.size) {
    const ready = [...wanted]
      .filter((id) => !placed.has(id))
      .filter((id) => courseById(id)!.needs.every((n) => placed.has(n) || !wanted.has(n)));
    if (!ready.length) break; // a cycle in the catalog; tools/catalog.py check reports it
    ready.sort((x, y) => {
      const cx = courseById(x)!;
      const cy = courseById(y)!;
      return boardRank(cx) - boardRank(cy) || (catalogIndex.get(x) ?? 0) - (catalogIndex.get(y) ?? 0);
    });
    ordered.push(ready[0]);
    placed.add(ready[0]);
  }

  const steps = ordered
    .map((id) => courseById(id))
    .filter((c): c is Course => Boolean(c))
    .map((course) => ({
      course,
      board: (course.hardware === 'none' ? null : course.board_optional ? 'optional' : 'required') as Board,
    }));

  const notes: string[] = [];
  const firstBoard = steps.find((s) => s.board === 'required');
  const anyOptional = steps.some((s) => s.board === 'optional');
  if (a.hw === 'laptop') {
    if (firstBoard && steps[0] === firstBoard) {
      notes.push('This path needs a board from the first step. Every board lab ships a prebuilt bitstream, so you can skip straight to running it.');
    } else if (firstBoard) {
      notes.push(
        `Everything before ${firstBoard.course.code} runs on your laptop. Steps marked "Board" need an RFSoC 4x2 or a ZCU208/216, and every board lab ships a prebuilt bitstream.`,
      );
    } else if (anyOptional) {
      notes.push('This whole path runs on your laptop. Steps marked "Board optional" end with a smoke test you can run later.');
    }
  }
  if (a.hw === 'zcu' && steps.some((st) => st.course.hardware === 'rfsoc4x2' && st.board === 'required')) {
    notes.push('Tier 1 courses are written for the RFSoC 4x2. On a ZCU208 or ZCU216, start your board work with S7; Tier 1 lessons are planned to flag where your board differs.');
  }
  if (a.goal === 'sync' && a.hw !== 'zcu') {
    notes.push('Multichannel sync needs a ZCU208 or ZCU216. 101 and 120 on the RFSoC 4x2 come first either way.');
  }
  if (a.goal === 'python' && a.hdl === 'none') {
    notes.push('No HDL needed to start: PYNQ drives the board from Python.');
  }
  if (a.goal === 'casper') {
    notes.push('CASPER designs are drawn in Simulink, so you can start without HDL.');
  }
  return {steps, notes, hasHdl};
}

export function encodeAnswers(a: Answers): string {
  return `path=${a.hdl}.${a.hw}.${a.goal}.${a.lang}`;
}

export function decodeAnswers(hash: string): Answers | null {
  const m = /path=([a-z]+)\.([a-z0-9]+)\.([a-z]+)\.([a-z]+)/.exec(hash);
  if (!m) return null;
  const [, hdl, hw, goal, lang] = m;
  const ok =
    ['none', 'some', 'daily'].includes(hdl) &&
    ['laptop', 'rfsoc4x2', 'zcu'].includes(hw) &&
    Object.keys(GOAL_TARGETS).includes(goal) &&
    ['vhdl', 'verilog'].includes(lang);
  return ok ? ({hdl, hw, goal, lang} as Answers) : null;
}

export const totalCourses = catalog.courses.length;
