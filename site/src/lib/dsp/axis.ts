// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// An AXI4-Stream source and sink, clock by clock, with a check of the handshake rules.
import {num, type Call} from './common.ts';

export type SourceMode = 'steady' | 'gaps' | 'free' | 'drops';
export const SOURCES: Record<SourceMode, string> = {
  steady: 'Always has data',
  gaps: 'Has gaps',
  free: 'Cannot wait, like an ADC',
  drops: 'Broken: takes valid back',
};
export type Cycle = {valid: 0 | 1; ready: 0 | 1; data: number; moved: boolean};
/** What the source drives in the next cycle, and where it is in its gap pattern. */
export type AxisState = {cycles: Cycle[]; valid: 0 | 1; data: number; k: number};
export const AXIS_START: AxisState = {cycles: [], valid: 1, data: 0, k: 0};

const GAPS: (0 | 1)[] = [1, 1, 0, 1, 0, 0, 1];

/** One clock edge. The cycle that just ended is recorded, then the source moves on. */
export function stepAxis(s: AxisState, ready: 0 | 1, mode: SourceMode): AxisState {
  const moved = s.valid === 1 && ready === 1;
  const cycles = [...s.cycles, {valid: s.valid, ready, data: s.data, moved}];
  const stalled = s.valid === 1 && ready === 0;
  let {valid, data, k} = s;
  if (mode === 'free') data += 1;
  else if (moved) data += 1;
  if (mode === 'gaps') {
    if (!stalled) {
      k = (k + 1) % GAPS.length;
      valid = GAPS[k];
    }
  } else if (mode === 'drops') {
    valid = stalled ? 0 : 1;
  } else valid = 1;
  return {cycles, valid, data: data % 256, k};
}

export function runAxis(pattern: (0 | 1)[], mode: SourceMode, n: number): AxisState {
  let s = AXIS_START;
  for (let i = 0; i < n; i++) s = stepAxis(s, pattern[i % pattern.length], mode);
  return s;
}

export type Violation = {cycle: number; kind: 'data' | 'valid'; was: number; now: number};
/** Once valid is high, valid and data must hold until ready is high too. */
export function violations(cycles: Cycle[]): Violation[] {
  const out: Violation[] = [];
  for (let i = 1; i < cycles.length; i++) {
    const a = cycles[i - 1];
    const b = cycles[i];
    if (a.valid && !a.ready) {
      if (!b.valid) out.push({cycle: i, kind: 'valid', was: a.data, now: b.data});
      else if (b.data !== a.data) out.push({cycle: i, kind: 'data', was: a.data, now: b.data});
    }
  }
  return out;
}

const hex = (v: number): string => v.toString(16).toUpperCase().padStart(2, '0');
export {hex};

export function axisNumbers(cycles: Cycle[]) {
  const got = cycles.filter((c) => c.moved).map((c) => c.data);
  return {
    got,
    beats: got.length,
    stalls: cycles.filter((c) => c.valid && !c.ready).length,
    idle: cycles.filter((c) => !c.valid).length,
    throughput: cycles.length ? got.length / cycles.length : 0,
    /** Words that the sink can see are missing. */
    missing: got.reduce((n, v, i) => n + (i ? ((v - got[i - 1] + 256) % 256) - 1 : v), 0),
  };
}

export function judgeAxis(cycles: Cycle[]): Call {
  const v = violations(cycles)[0];
  const n = axisNumbers(cycles);
  if (!cycles.length) return {verdict: 'right', why: 'Nothing has happened yet. Press the clock and watch for a cycle where valid and ready are both high.'};
  if (v?.kind === 'data') return {verdict: 'wrong', why: `In cycle ${v.cycle} the data changed from ${hex(v.was)} to ${hex(v.now)} before ${hex(v.was)} was taken. A source that cannot wait needs a FIFO behind it, or a sink that never says no.`};
  if (v) return {verdict: 'wrong', why: `In cycle ${v.cycle} valid went low before ${hex(v.was)} was taken. Once raised, valid must stay high until ready is high too. Some sinks will lose or repeat that word.`};
  if (n.beats === 0 && cycles.length >= 6) return {verdict: 'suspicious', why: `${cycles.length} clocks and nothing has moved. Valid is high, so the source is fine. Ask why the sink holds ready low: reset, no clock, or a full buffer.`};
  const pct = num(n.throughput * 100, 0);
  if (n.stalls > 0) return {verdict: 'right', why: `Data holds still while it waits, and nothing is lost. ${n.beats} of ${cycles.length} clocks moved a word (${pct} %). Stalls are how a sink asks for time, not an error.`};
  return {verdict: 'right', why: `${n.beats} of ${cycles.length} clocks moved a word (${pct} %) and the sink never made the source wait. Now take ready away for a few clocks and check that the data holds.`};
}
