// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The cascaded integrator-comb (CIC) decimator: droop, alias rejection and word growth.
import {db20, last, num, type Call} from './common.ts';

/** r: rate change, n: stages, m: differential delay, band: highest wanted frequency as a fraction of the output rate. */
export type CicState = {r: number; n: number; m: number; band: number};
export const CIC_IN_BITS = 16;
const ALIAS_POINTS = 50;

/** Response in dB at a frequency given as a fraction of the input rate. 0 dB at DC. */
export function cicDb(f: number, {r, n, m}: Pick<CicState, 'r' | 'n' | 'm'>): number {
  const d = r * m * Math.sin(Math.PI * f);
  if (Math.abs(d) < 1e-12) return 0;
  return n * db20(Math.sin(Math.PI * r * m * f) / d);
}

export const cicNumbers = last((s: CicState) => {
  const {r, n, m, band} = s;
  // The bands k/R +- band/R fold onto the wanted one. With M = 1 the edges are the worst places. With
  // M = 2 there is a zero half way between two multiples as well, and the worst place can be the top of
  // the lobe inside the band, so look at all of it.
  let alias = Infinity;
  for (let k = 1; k <= Math.floor(r / 2); k++) {
    for (let i = 0; i <= ALIAS_POINTS; i++) {
      const d = (band * (ALIAS_POINTS - i)) / ALIAS_POINTS;
      for (const f of [(k - d) / r, (k + d) / r]) if (f <= 0.5 + 1e-9) alias = Math.min(alias, -cicDb(f, s));
    }
  }
  const growth = Math.ceil(n * Math.log2(r * m) - 1e-9);
  return {
    droop: -cicDb(band / r, s),
    alias,
    gain: (r * m) ** n,
    growth,
    width: CIC_IN_BITS + growth,
  };
});

export function judgeCic(s: CicState): Call {
  const c = cicNumbers(s);
  if (c.alias < 50) return {verdict: 'wrong', why: `Signals that fold into your band come through only ${num(c.alias, 0)} dB down and look like real ones. Add stages, or keep a narrower band and filter again after it.`};
  if (c.droop > 12) return {verdict: 'wrong', why: `The edge of your band is ${c.droop > 100 ? 'at a zero of the filter' : `${num(c.droop, 0)} dB down`}. No compensating filter can give that back: it would lift noise and aliases by as much. Keep a narrower band, or decimate by less.`};
  if (c.width > 48) return {verdict: 'suspicious', why: `The registers need ${c.width} bits and a DSP48 accumulator has 48. It still works across two slices or in fabric, but split the rate change into two stages first.`};
  if (c.alias < 75) return {verdict: 'suspicious', why: `Aliases fold in ${num(c.alias, 0)} dB down. That can be enough, but it is well above the floor of a good receiver. Check it against the strongest signal you expect.`};
  if (c.droop > 3) return {verdict: 'suspicious', why: `The band edge droops ${num(c.droop, 1)} dB. That is normal for a CIC, and wrong to ship: follow it with a compensating FIR filter.`};
  return {verdict: 'right', why: `Aliases are ${num(c.alias, 0)} dB down and the band edge droops ${num(c.droop, 2)} dB. ${c.droop > 0.1 ? 'A short FIR filter after it takes the droop out.' : 'Too little droop to correct.'}`};
}
