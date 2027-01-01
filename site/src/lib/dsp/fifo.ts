// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A FIFO between a bursty writer and a steady reader, sample by sample.
import {count, num, type Call} from './common.ts';

/** write and read in Msamples/s, burst and gap in samples of the write clock, depth in samples. */
export type FifoState = {write: number; read: number; burst: number; gap: number; depth: number};
export const BURSTS = 4;

/** Depth that one burst needs: the reader takes read/write of it while it arrives. */
export const neededDepth = ({write, read, burst}: FifoState): number => (read >= write ? 1 : Math.ceil(burst * (1 - read / write) - 1e-9));

export function runFifo(s: FifoState, points = 360) {
  const {write, read, burst, gap, depth} = s;
  const slots = BURSTS * (burst + gap);
  const per = Math.max(1, Math.ceil(slots / points));
  const ratio = read / write;
  let fill = 0;
  let credit = 0;
  let lost = 0;
  let peak = 0;
  let idle = 0;
  let offered = 0;
  const t: number[] = [];
  const level: number[] = [];
  let high = 0;
  for (let i = 0; i < slots; i++) {
    // The reader goes first, so a reader as fast as the writer never lets anything pile up.
    credit += ratio;
    while (credit >= 1 - 1e-9) {
      credit -= 1;
      if (fill > 0) fill--;
      else idle++;
    }
    if (i % (burst + gap) < burst) {
      offered++;
      if (fill < depth) fill++;
      else lost++;
    }
    if (fill > peak) peak = fill;
    if (fill > high) high = fill;
    if ((i + 1) % per === 0 || i === slots - 1) {
      t.push((i + 1) / write); // microseconds, for rates in Msamples/s
      level.push(high);
      high = fill;
    }
  }
  const average = (write * burst) / (burst + gap);
  return {t, level, lost, offered, peak, average, idle: idle / (slots * ratio), needed: neededDepth(s), latency: depth / read};
}

export function judgeFifo(s: FifoState): Call {
  const r = runFifo(s);
  if (r.average > s.read * 1.0001) return {verdict: 'wrong', why: `The writer brings ${num(r.average, 0)} Msamples/s on average and the reader takes ${num(s.read, 0)}. No depth fixes that; a deeper FIFO only fails later.`};
  if (r.lost > 0) return {verdict: 'wrong', why: `Overflow: ${count(r.lost)} of ${count(r.offered)} samples are gone. The averages are fine, but one burst needs ${count(r.needed)} places and there are ${count(s.depth)}.`};
  if (r.average > 0.97 * s.read) return {verdict: 'suspicious', why: `It holds, but the reader keeps only ${num((1 - r.average / s.read) * 100, 1)} % in hand. One missed slot, such as a DDR refresh, and the fill never comes back down.`};
  if (s.depth < 1.25 * r.needed + 8) return {verdict: 'suspicious', why: `It fits, just: ${count(r.needed)} needed of ${count(s.depth)}. Full and empty flags cross clock domains and arrive a few clocks late, so leave room for that.`};
  if (s.depth >= 16 * r.needed && s.depth > 512) return {verdict: 'suspicious', why: `No overflow, but ${count(s.depth)} places for a need of ${count(r.needed)}. Oversized FIFOs cost block RAM and can hide a rate mismatch until the demo.`};
  return {verdict: 'right', why: `The burst fills ${count(r.peak)} of ${count(s.depth)} places and the gap drains it again. The peak stays the same burst after burst, which is the sign to look for.`};
}
