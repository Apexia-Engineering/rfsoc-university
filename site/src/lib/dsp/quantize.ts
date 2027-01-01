// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Quantizing a sine: rounding against dropping bits, signal-to-noise ratio and clipping.
import {db10, fft, fromDb20, last, num, type Call} from './common.ts';

export type Rounding = 'nearest' | 'floor' | 'zero';
export const ROUNDINGS: Record<Rounding, string> = {nearest: 'Round to nearest', floor: 'Drop bits (floor)', zero: 'Toward zero'};
export type QuantState = {bits: number; level: number; rounding: Rounding};

export const Q_N = 4096;
/** Cycles in the record: prime, so the error pattern does not repeat and the tone sits on a bin. */
export const Q_CYCLES = 401;

/**
 * A small offset, in steps. Without it the second half of the record repeats the errors of the first
 * with the sign turned, and every other bin is empty. With it, odd and even bins hold the same noise:
 * it solves t (1 - t) = 1/6 for t = 2 * NUDGE, where the two errors are uncorrelated.
 */
const NUDGE = (1 - Math.sqrt(1 / 3)) / 4;
/** A sine of a step or two has no noise floor to spread, and the offset alone could push it over a threshold. */
const nudgeFor = (amp: number): number => (amp < 2 ? 0 : NUDGE);
/** Peak, in steps, below which every code is 0. Dropping bits has no such level: a hair below zero is already -1. */
const SILENT: Record<Rounding, number> = {nearest: 0.5, floor: 0, zero: 1};

/** Signal-to-noise ratio of an ideal converter for a full-scale sine, in dB. */
export const idealSnr = (bits: number): number => 20 * Math.log10(2) * bits + 10 * Math.log10(1.5);

export function quantize(lsb: number, bits: number, mode: Rounding): number {
  const top = 2 ** (bits - 1);
  const q = mode === 'nearest' ? Math.round(lsb) : mode === 'floor' ? Math.floor(lsb) : Math.trunc(lsb);
  return Math.min(Math.max(q, -top), top - 1);
}

export const quantizeSine = last(({bits, level, rounding}: QuantState) => {
  const top = 2 ** (bits - 1);
  const amp = fromDb20(level) * top; // peak, in LSB
  const nudge = nudgeFor(amp);
  const re = new Float64Array(Q_N);
  const im = new Float64Array(Q_N);
  let clipped = 0;
  let used = 0;
  for (let i = 0; i < Q_N; i++) {
    const x = amp * Math.sin((2 * Math.PI * ((i * Q_CYCLES) % Q_N)) / Q_N + 0.3) + nudge;
    const q = quantize(x, bits, rounding);
    if (x - nudge > top - 1 + (rounding === 'nearest' ? 0.5 : 1) || x - nudge < -top - 0.5) clipped++;
    if (q !== 0) used++;
    re[i] = (q - nudge) / top;
  }
  fft(re, im);
  // One-sided power, 0 dB is a full-scale sine.
  const p = new Float64Array(Q_N / 2);
  for (let k = 0; k < Q_N / 2; k++) p[k] = ((re[k] ** 2 + im[k] ** 2) / Q_N ** 2) * (k === 0 ? 2 : 4);
  let noise = 0;
  for (let k = 1; k < Q_N / 2; k++) if (k !== Q_CYCLES) noise += p[k];
  const dc = re[0] / Q_N; // fraction of full scale
  const spectrum = Array.from(p, (v) => Math.max(db10(v), -200));
  let spur = -Infinity;
  for (let k = 1; k < Q_N / 2; k++) if (k !== Q_CYCLES && spectrum[k] > spur) spur = spectrum[k];
  return {
    amp,
    /** Signal to noise and distortion, with DC left out. */
    sinad: used ? db10(p[Q_CYCLES]) - db10(noise) : 0,
    expected: idealSnr(bits) + level,
    dcLsb: dc * top,
    clipped: clipped / Q_N,
    silent: amp < SILENT[rounding],
    spectrum,
    spur,
    /** Level each noise bin should have on average. */
    floor: -idealSnr(bits) - 10 * Math.log10(Q_N / 2),
  };
});

/** One cycle for the picture: the input, the codes and the error, in LSB. */
export function oneCycle({bits, level, rounding}: QuantState, points = 256) {
  const amp = fromDb20(level) * 2 ** (bits - 1);
  const t = Array.from({length: points + 1}, (_, i) => i / points);
  const x = t.map((v) => amp * Math.sin(2 * Math.PI * v));
  const q = x.map((v) => quantize(v, bits, rounding));
  return {t, x, q, err: q.map((v, i) => v - x[i])};
}

export function judgeQuantize(s: QuantState): Call {
  const r = quantizeSine(s);
  const top = 2 ** (s.bits - 1);
  if (r.amp > top + 0.5) return {verdict: 'wrong', why: `The sine is larger than the converter's range and ${num(r.clipped * 100, 1)} % of the samples clip. That makes harmonics, and the SNR formula no longer applies.`};
  if (r.silent) return {verdict: 'wrong', why: `The signal is smaller than ${s.rounding === 'zero' ? 'one step' : 'half a step'}, so every code is 0. The signal is gone, not small. Real converters are saved by their own noise; this ideal one has none.`};
  if (r.amp > top - 0.5) return {verdict: 'suspicious', why: `Full scale is one step too much: two's complement stops at +${top - 1}, so the positive peak is cut by one step. Back off by 1 dB and it is clean.`};
  if (r.amp < 1 && s.rounding === 'floor') return {verdict: 'suspicious', why: `${r.amp < 0.1 ? 'Less than a tenth of a step' : `Only ${num(r.amp, 1)} steps`} of swing. Dropping bits turns it into a square wave between −1 and 0. You still see its frequency, but its level now says nothing about the input.`};
  if (r.amp < 4) return {verdict: 'suspicious', why: `Only ${num(r.amp, 1)} steps of swing. The error now follows the signal, so it shows up as spurs and not as flat noise. The formula assumes a busy signal.`};
  if (s.rounding === 'floor') return {verdict: 'suspicious', why: `The noise is as expected, but dropping bits rounds everything down: an offset of ${num(r.dcLsb, 2)} steps, seen as a line at 0 Hz. Round instead, or know it is there.`};
  if (s.rounding === 'zero') return {verdict: 'suspicious', why: `Rounding toward zero makes an error that flips sign with the signal: odd harmonics, and about 2 dB less SNR. This is what a plain cast to int does in C.`};
  const d = r.sinad - r.expected;
  if (Math.abs(d) > 1) return {verdict: 'suspicious', why: `The SNR is ${num(Math.abs(d), 1)} dB ${d > 0 ? 'above' : 'below'} the formula. With this few steps the error is not random enough for the rule to hold.`};
  return {verdict: 'right', why: `${num(r.sinad, 1)} dB measured against ${num(r.expected, 1)} dB from 6.02N + 1.76${s.level < -0.05 ? `, less the ${num(-s.level, 1)} dB you are below full scale` : ''}. Within a decibel is as good as it gets.`};
}
