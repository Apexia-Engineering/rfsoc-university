// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Where the noise floor of an FFT should be, and how far single bins scatter around it.
import {db10, gaussian, last, num, rng, type Call} from './common.ts';
import {idealSnr} from './quantize.ts';
import {enbw} from './windows.ts';

/** n: FFT length, averages: spectra averaged in power, bits: effective bits, rate: real sample rate in MSPS. */
export type FloorState = {n: number; averages: number; bits: number; rate: number};

/** Hann window, real input, 0 dBFS is a full-scale sine. */
export const floorNumbers = last(({n, averages, bits, rate}: FloorState) => {
  const snr = idealSnr(bits);
  const gain = 10 * Math.log10(n / 2);
  const wide = 10 * Math.log10(enbw('hann'));
  return {
    snr,
    gain,
    /** Mean noise power in one bin, dBFS. */
    floor: -snr - gain + wide,
    /** Noise density, dBFS/Hz, spread over fs/2. */
    nsd: -snr - 10 * Math.log10((rate * 1e6) / 2),
    bin: (rate * 1e3) / n, // kHz
    rbw: (rate * 1e3 * enbw('hann')) / n,
    spread: spread(averages),
    range: scatterRange(averages),
    time: (n * averages) / rate, // microseconds of signal
  };
});

/** Standard deviation in dB of a bin after averaging k powers: the log of a gamma variable. */
export function spread(k: number): number {
  // trigamma(k) by recurrence and an asymptotic series
  let x = k;
  let t = 0;
  while (x < 8) {
    t += 1 / (x * x);
    x += 1;
  }
  t += 1 / x + 1 / (2 * x * x) + 1 / (6 * x ** 3) - 1 / (30 * x ** 5);
  return (10 / Math.LN10) * Math.sqrt(t);
}

/** Regularized lower incomplete gamma function for a whole number k: P(gamma(k) < x). */
function gammaCdf(k: number, x: number): number {
  let logTerm = -x;
  let sum = Math.exp(logTerm);
  for (let i = 1; i < k; i++) {
    logTerm += Math.log(x / i);
    sum += Math.exp(logTerm);
  }
  return 1 - sum;
}
function quantile(k: number, p: number): number {
  // Wilson and Hilferty's cube-root formula is good to 0.001 dB from here on
  if (k > 60) return k * (1 - 1 / (9 * k) + (p < 0.5 ? -1.644854 : 1.644854) / (3 * Math.sqrt(k))) ** 3;
  let lo = 0;
  let hi = k + 12 * Math.sqrt(k) + 20;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (gammaCdf(k, mid) < p) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}
/** The range, in dB around the mean power, that holds 90 % of the bins: 5 % below and 5 % above. */
export function scatterRange(k: number): [number, number] {
  return [db10(quantile(k, 0.05) / k), db10(quantile(k, 0.95) / k)];
}

/** A gamma variable of whole order k with mean 1: the average of k exponential powers. */
function averagedPower(k: number, u: () => number): number {
  if (k <= 12) {
    let s = 0;
    for (let i = 0; i < k; i++) s -= Math.log(1 - u());
    return s / k;
  }
  // Marsaglia and Tsang
  const d = k - 1 / 3;
  const c = 1 / Math.sqrt(9 * d);
  for (;;) {
    const x = gaussian(u);
    const v = (1 + c * x) ** 3;
    if (v > 0 && Math.log(1 - u()) < 0.5 * x * x + d - d * v + d * Math.log(v)) return (d * v) / k;
  }
}

/** A picture of the spectrum: noise bins drawn from their real distribution and a Hann-windowed tone at -1 dBFS. */
export function floorSpectrum(s: FloorState, maxPoints = 1024, seed = 7) {
  const u = rng(seed);
  const mean = 10 ** (floorNumbers(s).floor / 10);
  const bins = s.n / 2;
  const points = Math.min(bins, maxPoints);
  const step = bins / points;
  const tone = Math.round(points * 0.3);
  const y: number[] = [];
  for (let i = 0; i < points; i++) {
    const p = mean * averagedPower(s.averages, u);
    const line = i === tone ? 1 : step === 1 && Math.abs(i - tone) === 1 ? 0.25 : 0;
    y.push(db10(p + line * 10 ** -0.1));
  }
  return {x: y.map((_, i) => ((i * step) / s.n) * s.rate), y, tone: ((tone * step) / s.n) * s.rate};
}

export function judgeFloor(s: FloorState): Call {
  const f = floorNumbers(s);
  const [lo, hi] = f.range;
  if (s.averages < 4) return {verdict: 'suspicious', why: `${s.averages === 1 ? 'A single FFT' : `Only ${s.averages} averages`}: bins run from ${num(-lo, 0)} dB below to ${num(hi, 0)} dB above the mean. Nothing is broken, but do not read the floor from one bin. Average first.`};
  return {verdict: 'right', why: `The floor belongs at ${num(f.floor, 1)} dBFS per bin, and 90 % of the bins should lie within ${num(lo, 1)} to +${num(hi, 1)} dB of it. If yours does not, ask which number is wrong.`};
}

/** What a reading that misses the expected floor by d dB most likely means. */
export function judgeFloorReading(s: FloorState, reading: number): Call {
  const f = floorNumbers(s);
  const d = reading - f.floor;
  const near = (v: number, tol: number) => Math.abs(d - v) < tol;
  const say = (verdict: Call['verdict'], why: string): Call => ({verdict, why});
  if (Math.abs(d) <= 1) return say('right', `${num(Math.abs(d), 1)} dB from where it should be. Believe it.`);
  if (near(-2.5, 0.35)) return say('suspicious', '2.5 dB low is what you get when decibels are averaged instead of powers. Average first, then take the log.');
  if (near(3, 0.6)) return say('suspicious', '3 dB high is often the missing factor of two between a one-sided and a two-sided spectrum. Check how your code scales a real signal.');
  if (near(-3, 0.6)) return say('suspicious', '3 dB low is often a factor of two counted twice, in a one-sided spectrum. Put a full-scale sine in: its peak must read 0 dBFS.');
  if (near(6, 0.6)) return say('suspicious', '6 dB high is one bit. Look for a lost bit: a shift too many, a sign bit counted as data, or a signal scaled by half.');
  if (near(-6, 0.6)) return say('suspicious', '6 dB low is what I/Q samples from a mixer read: the mixer halves a real tone, and the floor in dBFS drops with it. In real samples it means a spectrum scaled by half. Check where a full-scale sine lands.');
  if (near(f.gain, 1.5)) return say('wrong', `${num(d, 0)} dB high is the FFT gain for this length. That is the total noise, not the noise in one bin.`);
  if (near(-f.gain, 1.5)) return say('wrong', `${num(-d, 0)} dB low is the FFT gain for this length, taken off twice. Divide by the window sum once, and by nothing else.`);
  if (d < 0) return say(d < -3 ? 'wrong' : 'suspicious', `${num(-d, 1)} dB lower than ${num(s.bits, 1)} bits can give. Too good is also wrong. Check the scaling, the window sum, and whether the FFT is as long as you think.`);
  if (d > 30) return say('wrong', `${num(d, 0)} dB higher than it should be. Few front ends make that much noise. Look for leakage without a window, clipping, or a wrong sample format.`);
  return say('suspicious', `${num(d, 1)} dB higher than the converter alone. ${d > 15 ? 'An amplifier in front can do that. Terminate the input and look again: if it stays, look for leakage without a window or clipping.' : 'Look for noise before the ADC, clock jitter at a high input, or a window with no correction.'}`);
}
