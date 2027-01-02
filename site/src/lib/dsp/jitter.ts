// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Clock jitter and the best signal-to-noise ratio it allows.
import {db10, fromDb10, num, type Call} from './common.ts';

/** jitter in fs rms, fin in MHz, enob: the converter's own effective bits with a perfect clock. */
export type JitterState = {jitter: number; fin: number; enob: number};

/** SNR limit for a full-scale sine: -20 log10(2 pi f sigma). */
export const jitterSnr = (finMHz: number, jitterFs: number): number => -20 * Math.log10(2 * Math.PI * finMHz * 1e6 * jitterFs * 1e-15);
export const enobOf = (snr: number): number => (snr - 1.76) / 6.02;
export const snrOfEnob = (enob: number): number => 6.02 * enob + 1.76;
/** Noise powers add, so the result is always below the lower of the two. */
export const combineSnr = (a: number, b: number): number => -db10(fromDb10(-a) + fromDb10(-b));
/** Input frequency where the clock and the converter add the same noise, in MHz. */
export const crossover = ({jitter, enob}: JitterState): number => 10 ** (-snrOfEnob(enob) / 20) / (2 * Math.PI * jitter * 1e-15) / 1e6;

export function jitterNumbers(s: JitterState) {
  const clock = jitterSnr(s.fin, s.jitter);
  const own = snrOfEnob(s.enob);
  const total = combineSnr(clock, own);
  return {clock, own, total, enob: enobOf(total), lost: own - total, crossover: crossover(s)};
}

export function judgeJitter(s: JitterState): Call {
  const n = jitterNumbers(s);
  const d = n.clock - n.own;
  if (d < -6) return {verdict: 'wrong', why: `The clock is the limit. Your ${num(s.enob, 1)}-bit converter works like one of ${num(n.enob, 1)} bits here, and even a perfect converter would gain ${n.clock - n.total < 0.05 ? 'nothing' : `only ${num(n.clock - n.total, 1)} dB`}. Fix the clock or lower the input frequency.`};
  if (d < 6) return {verdict: 'suspicious', why: `Clock and converter noise are about equal, and together they cost ${num(n.lost, 1)} dB. A small change in jitter now shows in the result.`};
  return {verdict: 'right', why: `The converter sets the result, ${num(n.total, 1)} dB. The clock allows ${num(n.clock, 0)} dB, so it costs you only ${num(n.lost, 2)} dB. A better clock would not help.`};
}

/** Is a measured SNR possible here? */
export function judgeReading(s: JitterState, measured: number): Call {
  const n = jitterNumbers(s);
  const d = measured - n.total;
  if (measured > n.clock + 0.5) return {verdict: 'wrong', why: `Impossible. This clock cannot give more than ${num(n.clock, 1)} dB at this frequency. Check the jitter figure, the bins you counted as noise, and that the tone really is at this frequency.`};
  if (d > 1) return {verdict: 'wrong', why: `${num(d, 1)} dB better than clock and converter allow together. Look for noise you left out: a narrow noise band, averaging, or a filter after the ADC.`};
  if (d > -3) return {verdict: 'right', why: `Within 3 dB of the ${num(n.total, 1)} dB that the clock and the converter allow. Believe it.`};
  if (d > -12) return {verdict: 'suspicious', why: `${num(-d, 1)} dB worse than it should be. Look at the signal generator first: its noise and harmonics count too. Then the input level, then the clock.`};
  return {verdict: 'wrong', why: `${num(-d, 0)} dB worse than it should be. A clock that is a little worse than you think does not explain that. Look for clipping, leakage without a window, or a tone far below full scale.`};
}
