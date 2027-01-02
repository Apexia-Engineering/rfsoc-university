// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Window functions: leakage, scalloping and how well two tones can be told apart.
import {db20, fft, fromDb20, num, type Call} from './common.ts';

export type WindowName = 'rect' | 'hann' | 'bh4';
type Info = {
  name: string;
  terms: number[];
  /** Half the main lobe width, null to peak, in bins. */
  lobe: number;
  /** Width of the main lobe 6 dB down, in bins: closer than this, two equal tones merge. */
  merge: number;
};
/** Cosine-sum terms. Blackman-Harris is the 4-term, -92 dB version. */
export const WINDOWS: Record<WindowName, Info> = {
  rect: {name: 'Rectangular', terms: [1], lobe: 1, merge: 1.21},
  hann: {name: 'Hann', terms: [0.5, 0.5], lobe: 2, merge: 2},
  bh4: {name: 'Blackman-Harris', terms: [0.35875, 0.48829, 0.14128, 0.01168], lobe: 4, merge: 2.67},
};

/** A DFT-even (periodic) window of n points. */
export function windowOf(name: WindowName, n: number): Float64Array {
  const {terms} = WINDOWS[name];
  return Float64Array.from({length: n}, (_, i) => terms.reduce((s, a, k) => s + (k % 2 ? -a : a) * Math.cos((2 * Math.PI * k * i) / n), 0));
}

/** Equivalent noise bandwidth in bins: N * sum(w^2) / sum(w)^2. */
export function enbw(name: WindowName): number {
  const {terms} = WINDOWS[name];
  return 1 + terms.slice(1).reduce((s, a) => s + (a / terms[0]) ** 2 / 2, 0);
}

const sincPi = (x: number): number => (Math.abs(x) < 1e-12 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x));
/** Level in dB, d bins away from a tone, for a long window. 0 dB is the level on the bin. */
export function windowResponseDb(name: WindowName, d: number): number {
  const {terms} = WINDOWS[name];
  let v = terms[0] * sincPi(d);
  for (let k = 1; k < terms.length; k++) v += (terms[k] / 2) * (sincPi(d - k) + sincPi(d + k));
  return db20(v / terms[0]);
}
/** Loss for a tone half way between two bins. */
export const scallopingDb = (name: WindowName): number => -windowResponseDb(name, 0.5);

export type WindowState = {win: WindowName; offset: number; spacing: number; level2: number};
export const WIN_N = 1024;
const BASE = 100;
const SPAN_LO = 76;
const SPAN_HI = 152;
const PAD = 4;

/** Two complex tones through one window. bins: the FFT. fine: the same data zero-padded four times. */
export function twoTones({win, offset, spacing, level2}: WindowState) {
  const w = windowOf(win, WIN_N);
  const gain = w.reduce((s, v) => s + v, 0);
  const b1 = BASE + offset;
  const b2 = b1 + spacing;
  const a2 = fromDb20(level2);
  const re = new Float64Array(WIN_N * PAD);
  const im = new Float64Array(WIN_N * PAD);
  for (let i = 0; i < WIN_N; i++) {
    const p1 = (2 * Math.PI * b1 * i) / WIN_N;
    const p2 = (2 * Math.PI * b2 * i) / WIN_N + 1.1;
    re[i] = w[i] * (Math.cos(p1) + a2 * Math.cos(p2));
    im[i] = w[i] * (Math.sin(p1) + a2 * Math.sin(p2));
  }
  fft(re, im);
  const at = (k: number) => db20(Math.hypot(re[k], im[k]) / gain);
  const fine = Array.from({length: (SPAN_HI - SPAN_LO) * PAD + 1}, (_, i) => at(SPAN_LO * PAD + i));
  const bins = Array.from({length: SPAN_HI - SPAN_LO + 1}, (_, i) => at((SPAN_LO + i) * PAD));
  return {b1, b2, lo: SPAN_LO, hi: SPAN_HI, pad: PAD, fine, bins};
}

export function windowNumbers(s: WindowState) {
  const b2 = s.offset + s.spacing;
  const bin1 = Math.round(s.offset);
  const bin2 = Math.round(b2);
  const reads1 = windowResponseDb(s.win, bin1 - s.offset);
  const true2 = s.level2 + windowResponseDb(s.win, bin2 - b2);
  const leak = windowResponseDb(s.win, bin2 - s.offset);
  const margin = true2 - leak;
  return {reads1, loss2: s.level2 - true2, reads2: true2, leak, margin, /** Worst error that leakage can add to tone 2. */ error2: db20(1 + fromDb20(-margin))};
}

export function judgeWindow(s: WindowState): Call {
  const n = windowNumbers(s);
  const {name, lobe, merge} = WINDOWS[s.win];
  if (s.spacing < merge) return {verdict: 'wrong', why: `The two tones merge. This window needs them at least ${merge} bins apart, and they are ${num(s.spacing, 1)}. One lump does not mean one signal. Use a longer FFT.`};
  if (n.margin < 0) return {verdict: 'wrong', why: `The second tone is buried. The first tone leaks ${num(n.leak, 0)} dB into its bin, above the ${num(n.reads2, 0)} dB it should read. Nothing here tells you it exists.`};
  if (s.spacing < lobe) return {verdict: 'suspicious', why: `The second tone sits on the first one's main lobe, which is ${lobe} bins wide on each side for this window. Its level can be wrong by up to ${num(n.error2, 1)} dB. Use a longer FFT.`};
  if (n.margin < 10) return {verdict: 'suspicious', why: `The second tone stands only ${num(n.margin, 1)} dB above the leakage, so its level can be wrong by up to ${num(n.error2, 1)} dB. Try a window with lower side lobes.`};
  if (n.reads1 < -1) return {verdict: 'suspicious', why: `The first tone falls between two bins and reads ${num(-n.reads1, 1)} dB low. That is scalloping: the tone did not get weaker.`};
  if (n.loss2 > 1) return {verdict: 'suspicious', why: `The second tone falls between two bins and reads ${num(n.loss2, 1)} dB low. That is scalloping: the tone did not get weaker.`};
  if (s.win === 'rect' && n.leak < -100) return {verdict: 'right', why: 'Both tones sit on their bins, where the leakage of the other is zero. This only happens when tone and clock are locked. Move the tone half a bin and look again.'};
  return {verdict: 'right', why: `Both tones are clear. ${name} leaks ${n.leak < -150 ? 'less than −150' : num(n.leak, 0)} dB into the second tone's bin, ${n.margin > 150 ? 'far' : `${num(n.margin, 0)} dB`} below it${n.margin < 20 ? `, which can still shift its reading by ${num(n.error2, 1)} dB` : ''}.`};
}
