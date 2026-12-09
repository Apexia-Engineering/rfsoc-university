// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Data model and checking for timing puzzles. Kept free of React so tools and
// tests can reuse it.

/** One cycle's value: "0"/"1" on a bit lane, any short text on a bus lane, null for "not shown / not graded". */
export type Cell = string | number | null;

export type WaveSignal = {
  name: string;
  /** Generated clock lane. Rising edges sit on the cycle boundaries. */
  clock?: boolean;
  /** Multi-bit lane drawn as value boxes. */
  bus?: boolean;
  /** Bus width in bits, used to wrap +1 and -1. */
  width?: number;
  /** Radix for numeric bus values. */
  radix?: 'dec' | 'hex';
  /** Fixed palette for symbolic bus values, for example ["A", "B", "C"]. */
  values?: string[];
  /** Fixed values shown to the learner. */
  given?: Cell[];
  /** Values the learner must draw; null cells are not graded. */
  answer?: Cell[];
  /** The learner draws this lane and rules grade it. */
  draw?: boolean;
  /** Starting drawing for a learner lane. */
  start?: Cell[];
};

export type AxisSourceRules = {
  type: 'axis-source';
  valid: string;
  ready: string;
  data: string;
  /** Beats the sink must receive, in order. */
  send: string[];
};

export type WaveRules = AxisSourceRules;

export type WavePuzzle = {
  id: string;
  title?: string;
  prompt?: string;
  cycles: number;
  signals: WaveSignal[];
  rules?: WaveRules;
  hints?: string[];
  explain?: string;
  /** A correct drawing for rule-graded puzzles, shown on request. */
  example?: Record<string, Cell[]>;
  /** Read by tools/check_waves.py only: the HDL that produced the answers. */
  verify?: unknown;
};

export type Lane = (string | null)[];

export const norm = (v: Cell | undefined): string | null => (v === null || v === undefined || v === '' ? null : String(v));

export const isDrawn = (s: WaveSignal) => Boolean(s.answer || s.draw);

/** Cells the answer leaves ungraded (unknown, before reset) are locked and drawn hatched. */
export const locked = (s: WaveSignal, k: number) => Boolean(s.answer) && norm(s.answer?.[k]) === null;

export function startLane(s: WaveSignal, cycles: number): Lane {
  const src = s.start ?? [];
  return Array.from({length: cycles}, (_, k) => {
    if (locked(s, k)) return null;
    const v = norm(src[k]);
    if (v !== null) return v;
    return s.bus ? null : '0';
  });
}

export function fixedLane(s: WaveSignal, cycles: number): Lane {
  return Array.from({length: cycles}, (_, k) => norm(s.given?.[k]));
}

/** Numeric value of a bus cell in the lane's radix, or null when symbolic or empty. */
export function numeric(v: string | null, radix: 'dec' | 'hex' = 'dec'): number | null {
  if (v === null) return null;
  const re = radix === 'hex' ? /^[0-9a-f]+$/i : /^\d+$/;
  return re.test(v) ? parseInt(v, radix === 'hex' ? 16 : 10) : null;
}

export function format(n: number, s: WaveSignal): string {
  const w = s.width ?? 32;
  const m = w >= 32 ? n : ((n % 2 ** w) + 2 ** w) % 2 ** w;
  return s.radix === 'hex' ? m.toString(16).toUpperCase() : String(m);
}

export function same(a: string | null, b: string | null, s: WaveSignal): boolean {
  if (a === b) return true;
  const na = numeric(a, s.radix);
  const nb = numeric(b, s.radix);
  if (na !== null && nb !== null) return na === nb;
  return (a ?? '').toLowerCase() === (b ?? '').toLowerCase() && a !== null && b !== null;
}

export type Mismatch = {signal: string; cycle: number};
export type Issue = {cycle: number; signals: string[]; message: string};

export function compareAnswers(puzzle: WavePuzzle, lanes: Record<string, Lane>): Mismatch[] {
  const out: Mismatch[] = [];
  for (const s of puzzle.signals) {
    if (!s.answer) continue;
    for (let k = 0; k < puzzle.cycles; k++) {
      const want = norm(s.answer[k]);
      if (want === null) continue;
      if (!same(lanes[s.name]?.[k] ?? null, want, s)) out.push({signal: s.name, cycle: k});
    }
  }
  return out;
}

/** Beats moved by an AXI4-Stream channel: a transfer happens at the end of every cycle with valid and ready high. */
export function axisTransfers(lanes: Record<string, Lane>, r: AxisSourceRules, cycles: number): {cycle: number; data: string | null}[] {
  const v = lanes[r.valid] ?? [];
  const rd = lanes[r.ready] ?? [];
  const d = lanes[r.data] ?? [];
  const out: {cycle: number; data: string | null}[] = [];
  for (let k = 0; k < cycles; k++) if (v[k] === '1' && rd[k] === '1') out.push({cycle: k, data: d[k] ?? null});
  return out;
}

export function checkAxisSource(lanes: Record<string, Lane>, r: AxisSourceRules, cycles: number): Issue[] {
  const v = lanes[r.valid] ?? [];
  const rd = lanes[r.ready] ?? [];
  const d = lanes[r.data] ?? [];
  const issues: Issue[] = [];
  for (let k = 0; k < cycles; k++) {
    if (v[k] === '1' && d[k] === null) {
      issues.push({cycle: k, signals: [r.data], message: `${r.data} has no value in cycle ${k} while ${r.valid} is high.`});
    }
    if (k + 1 < cycles && v[k] === '1' && rd[k] !== '1') {
      if (v[k + 1] !== '1') {
        issues.push({
          cycle: k + 1,
          signals: [r.valid],
          message: `${r.valid} drops in cycle ${k + 1} before a transfer. Once a source raises ${r.valid} it must hold it until ${r.ready} is high.`,
        });
      } else if (d[k + 1] !== d[k]) {
        issues.push({
          cycle: k + 1,
          signals: [r.data],
          message: `${r.data} changes in cycle ${k + 1} while the sink is not ready. Hold the beat until it is taken.`,
        });
      }
    }
  }
  const moved = axisTransfers(lanes, r, cycles);
  moved.forEach((t, i) => {
    if (i < r.send.length && t.data !== r.send[i]) {
      issues.push({
        cycle: t.cycle,
        signals: [r.data],
        message: `Transfer ${i + 1} carries ${t.data ?? 'nothing'}; the sink expects ${r.send[i]}.`,
      });
    }
  });
  if (moved.length > r.send.length) {
    const extra = moved[r.send.length];
    issues.push({
      cycle: extra.cycle,
      signals: [r.valid],
      message: `${moved.length} transfers happen; send exactly ${r.send.length}: ${r.send.join(', ')}.`,
    });
  } else if (moved.length < r.send.length) {
    issues.push({
      cycle: cycles - 1,
      signals: [r.valid],
      message: `Only ${moved.length} of ${r.send.length} beats arrive. The sink needs ${r.send.join(', ')} by the last cycle.`,
    });
  } else if (v[cycles - 1] === '1' && rd[cycles - 1] !== '1') {
    issues.push({
      cycle: cycles - 1,
      signals: [r.valid],
      message: `An extra beat is still waiting in the last cycle. Lower ${r.valid} once ${r.send.length} beats are through.`,
    });
  }
  return issues;
}

/**
 * A drawing can pass every rule and still hint at a habit that deadlocks real
 * designs: raising valid only when ready is already high. Say so, gently.
 */
export function rulesAdvice(puzzle: WavePuzzle, lanes: Record<string, Lane>): string | null {
  const r = puzzle.rules;
  if (!r || r.type !== 'axis-source') return null;
  const v = lanes[r.valid] ?? [];
  const rd = lanes[r.ready] ?? [];
  const offered = v.some((x) => x === '1');
  const waited = v.some((x, k) => x === '1' && rd[k] !== '1');
  return offered && !waited
    ? `This passes, but ${r.valid} is only ever high when ${r.ready} already is, as if the source waited for the sink. A sink is allowed to wait for ${r.valid} first, so a source that waits for ${r.ready} can deadlock. Raise ${r.valid} as soon as the data is ready.`
    : null;
}

export function checkRules(puzzle: WavePuzzle, lanes: Record<string, Lane>): Issue[] {
  if (!puzzle.rules) return [];
  if (puzzle.rules.type === 'axis-source') return checkAxisSource(lanes, puzzle.rules, puzzle.cycles);
  return [];
}
