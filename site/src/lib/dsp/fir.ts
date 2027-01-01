// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A windowed-sinc low-pass filter, with its coefficients rounded to a word length.
import {db20, fft, last, num, type Call} from './common.ts';

export const KAISER_BETA = 8;
/** Stop-band attenuation that Kaiser's formula gives for this beta: beta = 0.1102 (A - 8.7). */
export const KAISER_ATTEN = KAISER_BETA / 0.1102 + 8.7;
const NFFT = 4096;

/** Modified Bessel function of the first kind, order 0. */
export function besselI0(x: number): number {
  let sum = 1;
  let term = 1;
  for (let k = 1; k < 60; k++) {
    term *= (x / (2 * k)) ** 2;
    sum += term;
    if (term < sum * 1e-16) break;
  }
  return sum;
}

export type FirState = {taps: number; cutoff: number; bits: number};

/** Impulse response with unity gain at DC. The cutoff is a fraction of the sample rate. */
export function designLowpass(taps: number, cutoff: number, beta = KAISER_BETA): number[] {
  const mid = (taps - 1) / 2;
  const i0 = besselI0(beta);
  const h = Array.from({length: taps}, (_, n) => {
    const m = n - mid;
    const ideal = Math.abs(m) < 1e-9 ? 2 * cutoff : Math.sin(2 * Math.PI * cutoff * m) / (Math.PI * m);
    return (ideal * besselI0(beta * Math.sqrt(Math.max(1 - (m / mid) ** 2, 0)))) / i0;
  });
  const sum = h.reduce((s, v) => s + v, 0);
  return h.map((v) => v / sum);
}

/** Integers that use the whole word: the largest coefficient becomes the largest positive code. */
export function quantizeTaps(h: number[], bits: number): number[] {
  const peak = h.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
  const k = (2 ** (bits - 1) - 1) / peak;
  return h.map((v) => Math.round(v * k));
}

/** Magnitude in dB from 0 to fs/2, relative to the gain at DC. */
export function responseDb(h: number[]): Float64Array {
  const re = new Float64Array(NFFT);
  const im = new Float64Array(NFFT);
  h.forEach((v, i) => (re[i] = v));
  fft(re, im);
  const dc = Math.abs(re[0]) || 1;
  return Float64Array.from({length: NFFT / 2 + 1}, (_, k) => db20(Math.hypot(re[k], im[k]) / dc));
}

/** Transition width as a fraction of the sample rate (Kaiser's estimate). */
export const transitionWidth = (taps: number): number => (KAISER_ATTEN - 7.95) / (14.36 * (taps - 1));

export const firNumbers = last((s: FirState) => {
  const ideal = designLowpass(s.taps, s.cutoff);
  const ints = quantizeTaps(ideal, s.bits);
  const width = transitionWidth(s.taps);
  const pass = s.cutoff - width / 2;
  const stop = s.cutoff + width / 2;
  const a = responseDb(ideal);
  const b = responseDb(ints);
  const from = Math.ceil(stop * NFFT);
  const worst = (r: Float64Array) => (from > NFFT / 2 ? NaN : -r.slice(from).reduce((m, v) => Math.max(m, v), -400));
  const sum = ints.reduce((t, v) => t + v, 0);
  const absSum = ints.reduce((t, v) => t + Math.abs(v), 0);
  return {
    ideal: a,
    quantized: b,
    ints,
    width,
    pass,
    stop,
    attenIdeal: worst(a),
    atten: worst(b),
    /** Typical height of the floor that rounding the coefficients leaves, from an error of 1/12 LSB^2 on each. */
    roundingFloor: db20(Math.sqrt(s.taps / 12) / sum),
    zeros: ints.filter((v) => v === 0).length,
    growth: Math.ceil(Math.log2(absSum)),
    multipliers: Math.ceil(s.taps / 2),
    delay: (s.taps - 1) / 2,
  };
});

export function judgeFir(s: FirState): Call {
  const n = firNumbers(s);
  if (n.pass <= 0) return {verdict: 'wrong', why: `Too few taps. The transition is ${num(n.width, 3)} fs wide, wider than the pass band itself, so no part of the band is flat. Add taps or move the cutoff up.`};
  if (n.stop >= 0.5) return {verdict: 'wrong', why: `The stop band would start above fs/2, so there is none. Add taps to make the transition narrower, or move the cutoff down.`};
  const loss = n.attenIdeal - n.atten;
  if (loss > 25) return {verdict: 'wrong', why: `The coefficients are too short for this filter: ${num(n.atten, 0)} dB where the design gives ${num(n.attenIdeal, 0)}. More taps will not help. Each coefficient bit buys about 6 dB.`};
  if (loss > 3) return {verdict: 'suspicious', why: `Coefficient rounding sets the stop band: ${num(n.atten, 0)} dB where the design gives ${num(n.attenIdeal, 0)}. Fine if that is enough for you, but then you are paying for taps you do not use.`};
  return {verdict: 'right', why: `The stop band reaches ${num(n.atten, 0)} dB, as designed. At ${s.bits} bits the coefficients do not limit it. The price of a narrower transition is more taps, and nothing else.`};
}
