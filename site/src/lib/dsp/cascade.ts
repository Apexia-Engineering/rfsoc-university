// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A receive chain: cascade gain, noise figure and linearity, and what arrives at the ADC.
import {db10, fromDb10, num, type Call} from './common.ts';

/** gain and nf in dB, iip3 in dBm. */
export type Stage = {name: string; gain: number; nf: number; iip3: number};
/** input in dBm, bw in MHz, adcNsd: the converter's own noise in dBFS/Hz. */
export type ChainState = {stages: Stage[]; input: number; bw: number; adcNsd: number};

/** Thermal noise at 290 K, in dBm/Hz. */
export const KT = 10 * Math.log10(1.380649e-23 * 290 * 1000);
/** Full scale of the Gen 3 RF-ADC with its attenuator at 0 dB, in dBm (DS926). */
export const ADC_FS_DBM = 1;

/** Noise figure the ADC has as the last stage of the chain, in dB. */
export const adcNoiseFigure = (nsd: number): number => ADC_FS_DBM + nsd - KT;

export function chain({stages, input, bw, adcNsd}: ChainState) {
  let gain = 0;
  let f = 1;
  let inv = 0; // 1 / cascaded IIP3, per mW
  const nodes = stages.map((s, i) => {
    const levelIn = input + gain;
    f += (fromDb10(s.nf) - 1) / fromDb10(gain);
    if (i === 0) f = fromDb10(s.nf);
    inv += fromDb10(gain - s.iip3);
    gain += s.gain;
    const nf = db10(f);
    return {
      name: s.name,
      levelIn,
      /** How far the signal at this stage's input is below its IIP3, in dB. */
      room: s.iip3 - levelIn,
      gain,
      nf,
      level: input + gain,
      noise: KT + nf + gain + 10 * Math.log10(bw * 1e6),
    };
  });
  const nf = stages.length ? db10(f) : 0;
  const level = input + gain;
  const front = KT + nf + gain - ADC_FS_DBM; // chain noise at the ADC, dBFS/Hz
  const adcF = fromDb10(adcNoiseFigure(adcNsd));
  const system = db10((stages.length ? f : 1) + (adcF - 1) / fromDb10(gain));
  const noise = db10(fromDb10(front) + fromDb10(adcNsd)) + 10 * Math.log10(bw * 1e6); // dBFS in the bandwidth
  return {
    nodes,
    gain,
    nf,
    system,
    iip3: inv > 0 ? -db10(inv) : Infinity,
    level,
    dbfs: level - ADC_FS_DBM,
    headroom: ADC_FS_DBM - level,
    front,
    /** How far the chain's noise stands above the ADC's own, in dB. */
    lift: front - adcNsd,
    noise,
    snr: level - ADC_FS_DBM - noise,
  };
}

export function judgeChain(s: ChainState): Call {
  const c = chain(s);
  const tight = c.nodes.map((n, i) => ({...n, i: i + 1})).sort((a, b) => a.room - b.room)[0];
  const free = s.stages.findIndex((v) => v.gain < 0 && v.nf < -v.gain - 0.05);
  if (free >= 0) return {verdict: 'wrong', why: `Stage ${free + 1} (${s.stages[free].name}) loses ${num(-s.stages[free].gain, 1)} dB with a noise figure of ${num(s.stages[free].nf, 1)} dB. No part at room temperature can do that: a loss is also a noise figure. Every number after it is too good.`};
  // The first part that gives up comes first: what follows it gets a signal that is already bent.
  if (tight && tight.room < 10) return {verdict: 'wrong', why: `Stage ${tight.i} (${tight.name}) is compressing. Its input is ${num(Math.abs(tight.room), 0)} dB ${tight.room < 0 ? 'above' : 'below'} its IIP3, and gain falls off from about 10 dB below. ${tight.i === 1 ? 'Put an attenuator in front, or a part with a higher IIP3.' : 'Reduce the gain in front of it.'}`};
  if (c.headroom <= 0) return {verdict: 'wrong', why: `The ADC clips: ${num(c.level, 1)} dBm arrives and full scale is +${ADC_FS_DBM} dBm. Take ${num(10 - c.headroom, 0)} dB of gain out before you look at anything else.`};
  if (c.headroom < 10) return {verdict: 'suspicious', why: `Only ${num(c.headroom, 1)} dB of headroom. A single tone fits, but a wideband signal peaks some 10 to 12 dB above its average and will clip.`};
  if (tight && tight.room < 20) return {verdict: 'suspicious', why: `Stage ${tight.i} (${tight.name}) runs ${num(tight.room, 0)} dB below its IIP3. Two such tones make products only ${num(2 * tight.room, 0)} dB down. Check it before you blame the ADC.`};
  if (c.lift < 3) return {verdict: 'suspicious', why: `The ADC's own noise is ${c.lift < 0 ? 'above' : 'close to'} the chain's. The system noise figure is ${num(c.system, 1)} dB, not the ${num(c.nf, 1)} dB of the front end. Add gain.`};
  const firstGain = s.stages.findIndex((v) => v.gain > 0);
  const front = -(c.nodes[firstGain - 1]?.gain ?? 0);
  if (front >= 5) return {verdict: 'suspicious', why: `${num(front, 1)} dB is lost before the first amplifier, and every one of them adds to the noise figure, now ${num(c.nf, 1)} dB. Right for a strong input, costly for a weak one.`};
  if (c.snr < 0) return {verdict: 'suspicious', why: `The signal is ${num(-c.snr, 0)} dB below the noise in this bandwidth. That can be fine if you integrate later, but you will not see it on a spectrum with bins this wide.`};
  if (c.lift > 25) return {verdict: 'suspicious', why: `The chain's noise is already ${num(c.lift, 0)} dB above the ADC's. More gain no longer improves the noise figure; it only takes headroom away.`};
  return {verdict: 'right', why: `${num(c.headroom, 0)} dB of headroom, and the chain's noise is ${num(c.lift, 0)} dB above the ADC's, so the ADC adds only ${num(c.system - c.nf, 1)} dB to the noise figure. Gain is in the right place.`};
}
