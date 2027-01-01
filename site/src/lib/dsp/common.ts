// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Small helpers shared by the explorers: decibels, number formatting, seeded noise and an FFT.
// Everything in this folder is pure, so site/scripts/test-explorers.mjs can check it in Node.

export type Verdict = 'right' | 'suspicious' | 'wrong';
/** What an experienced engineer would say about the current settings, and why. */
export type Call = {verdict: Verdict; why: string};

export const db10 = (p: number): number => 10 * Math.log10(Math.max(p, 1e-300));
export const db20 = (a: number): number => 20 * Math.log10(Math.max(Math.abs(a), 1e-150));
export const fromDb10 = (d: number): number => 10 ** (d / 10);
export const fromDb20 = (d: number): number => 10 ** (d / 20);
export const clamp = (v: number, lo: number, hi: number): number => Math.min(Math.max(v, lo), hi);

/** Fixed-point text with a real minus sign, and never "−0.0". */
export function num(v: number, digits = 1): string {
  if (!Number.isFinite(v)) return v > 0 ? '∞' : '−∞';
  const s = v.toFixed(digits);
  return Number(s) === 0 ? s.replace('-', '') : s.replace('-', '−');
}
/** As num, but with trailing zeros dropped: 4915.2, 300, 0.05. */
export const short = (v: number, digits = 3): string => num(Number(v.toFixed(digits)), digits).replace(/(\.\d*?)0+$/, '$1').replace(/\.$/, '');
/** 12,288 */
export const count = (v: number): string => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

/** Remembers the last result, so the picture and the verdict do not work it out twice. */
export function last<S extends object, R>(f: (s: S) => R): (s: S) => R {
  let key = '';
  let value: R;
  return (s) => {
    const k = JSON.stringify(s);
    if (k !== key) {
      value = f(s);
      key = k;
    }
    return value;
  };
}

/** mulberry32: small, fast and repeatable, so server and browser draw the same noise. */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export function gaussian(u: () => number): number {
  return Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(2 * Math.PI * u());
}

/** In-place radix-2 FFT. The length must be a power of two. */
export function fft(re: Float64Array, im: Float64Array): void {
  const n = re.length;
  if (n & (n - 1) || n !== im.length) throw new Error('FFT length must be a power of two');
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      [re[i], re[j]] = [re[j], re[i]];
      [im[i], im[j]] = [im[j], im[i]];
    }
  }
  const cos = new Float64Array(n / 2);
  const sin = new Float64Array(n / 2);
  for (let k = 0; k < n / 2; k++) {
    cos[k] = Math.cos((2 * Math.PI * k) / n);
    sin[k] = -Math.sin((2 * Math.PI * k) / n);
  }
  for (let len = 2; len <= n; len <<= 1) {
    const half = len >> 1;
    const stride = n / len;
    for (let i = 0; i < n; i += len) {
      for (let k = 0; k < half; k++) {
        const c = cos[k * stride];
        const s = sin[k * stride];
        const a = i + k;
        const b = a + half;
        const xr = re[b] * c - im[b] * s;
        const xi = re[b] * s + im[b] * c;
        re[b] = re[a] - xr;
        im[b] = im[a] - xi;
        re[a] += xr;
        im[a] += xi;
      }
    }
  }
}
