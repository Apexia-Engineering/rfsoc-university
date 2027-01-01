// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Where a tone and its harmonics land after sampling, mixing and decimation.
import {clamp, db20, num, type Call} from './common.ts';

/** Decimation factors of the Gen 3 RF-ADC (PG269). */
export const DECIMATIONS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40];
/** Level of each harmonic relative to the tone. Example values for the picture, not a data sheet. */
export const HARMONIC_DBC = [0, -68, -72, -84, -88];
const STOP_DB = 89; // decimator stop band, PG269

/** Wraps a frequency into -fs/2 to fs/2. */
export const wrap = (f: number, fs: number): number => f - Math.floor(f / fs + 0.5) * fs;
/** Where a real input at f appears in the first Nyquist zone. */
export const fold = (f: number, fs: number): number => Math.abs(f - Math.round(f / fs) * fs);
/** Nyquist zone, counted from 1. */
export const zoneOf = (f: number, fs: number): number => Math.floor(f / (fs / 2)) + 1;

export type Fate = 'kept' | 'edge' | 'rejected';
export type OutLine = {f: number; db: number; fate: Fate; image: boolean};
export type ToneLine = {order: number; input: number; zone: number; seen: number; db: number; out: OutLine[]};
export type AliasState = {fs: number; tone: number; nco: number; decim: number};

/** Decimator gain at a frequency after the mixer, in dB. Passband 0.4 and stop band 0.6 of the output rate. */
export function decimatorDb(f: number, fsOut: number, decim: number): number {
  if (decim === 1) return 0;
  const t = clamp((Math.abs(f) / fsOut - 0.4) / 0.2, 0, 1);
  if (t === 0) return 0;
  return Math.max(db20(Math.cos((Math.PI / 2) * t) ** 2), -STOP_DB);
}

export function toneLines({fs, tone, nco, decim}: AliasState): ToneLine[] {
  const fsOut = fs / decim;
  return HARMONIC_DBC.map((db, i) => {
    const order = i + 1;
    const input = order * tone;
    const seen = fold(input, fs);
    // A real input has a line at +f and its image at -f. The mixer moves both the same way.
    const out = [seen, -seen].map((f, j): OutLine => {
      const mixed = wrap(f + nco, fs);
      const g = decimatorDb(mixed, fsOut, decim);
      const fate: Fate = g === 0 ? 'kept' : g <= -STOP_DB ? 'rejected' : 'edge';
      return {f: wrap(mixed, fsOut), db: db + g, fate, image: j === 1};
    });
    return {order, input, zone: zoneOf(input, fs), seen, db, out};
  });
}

export function judgeAlias(s: AliasState): Call {
  const lines = toneLines(s);
  const t = lines[0];
  const half = s.fs / 2;
  // The nearest zone edge that has another zone behind it. 0 Hz has none.
  const edge = Math.abs(s.tone - Math.max(Math.round(s.tone / half), 1) * half);
  const mirrored = t.zone % 2 === 0;
  const close = lines
    .slice(1)
    .map((l) => ({order: l.order, gap: Math.abs(l.seen - t.seen)}))
    .sort((a, b) => a.gap - b.gap || a.order - b.order)[0];
  if (edge < 2) return {verdict: 'wrong', why: `The tone sits on a zone edge, a multiple of fs/2. It and its mirror image fall on the same line, so its level means nothing.`};
  if (close.gap < 2) return {verdict: 'wrong', why: `Harmonic ${close.order} lands on top of the tone, ${num(close.gap, 1)} MHz away. You would measure distortion and call it signal. Move the tone.`};
  const kept = t.out.find((o) => o.fate === 'kept');
  if (!kept) {
    const onEdge = t.out.some((o) => o.fate === 'edge');
    return onEdge
      ? {verdict: 'suspicious', why: 'The tone falls on the edge of the decimation filter. It reads low and can fold back from the other side. Move the NCO.'}
      : {verdict: 'wrong', why: `The decimation filter removes the tone, because the NCO is tuned to another part of the band. ${lines.slice(1).some((l) => l.out.some((o) => o.fate === 'kept')) ? 'What is still there are its harmonics. Do not take one for the signal.' : 'You get an empty spectrum and nothing is broken.'}`};
  }
  if (edge < 0.02 * s.fs) return {verdict: 'suspicious', why: `The tone is only ${num(edge, 0)} MHz from a zone edge. No analog filter is steep enough there to keep the next zone out.`};
  if (close.gap < 20) return {verdict: 'suspicious', why: `Harmonic ${close.order} lands ${num(close.gap, 1)} MHz from the tone. A signal wider than that overlaps it, and then no filter after the ADC can separate the two.`};
  return {
    verdict: 'right',
    why: `Zone ${t.zone}, so the tone shows at ${num(t.seen, 1)} MHz${mirrored ? ' and the band is mirrored: raise the input and the line moves down' : ''}. Harmonic ${close.order} is the closest, ${num(close.gap, 0)} MHz away.`,
  };
}
