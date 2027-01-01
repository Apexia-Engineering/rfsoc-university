// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The response of a polyphase filter bank channel: a windowed sinc in front of an FFT.
import {db20, last, num, type Call} from './common.ts';

/** tone: position in channels from the centre of channel 0, rate: complex sample rate in MSPS. */
export type ChannelizerState = {channels: number; taps: number; tone: number; rate: number};

/** Above this many channels the shape no longer changes, so the sum can stay short. */
const M_MAX = 64;

/** Prototype filter: a sinc one channel wide with a Hamming window. One tap per channel is a plain FFT. */
export function prototype(channels: number, taps: number): Float64Array {
  const n = channels * taps;
  if (taps === 1) return new Float64Array(n).fill(1);
  return Float64Array.from({length: n}, (_, i) => {
    const x = (i + 0.5) / channels - taps / 2;
    const sinc = Math.abs(x) < 1e-9 ? 1 : Math.sin(Math.PI * x) / (Math.PI * x);
    return sinc * (0.54 - 0.46 * Math.cos((2 * Math.PI * (i + 0.5)) / n));
  });
}

/** Level in dB at a distance from the channel centre, in channels. The filter is symmetric. */
export function makeResponse(channels: number, taps: number): (d: number) => number {
  const m = Math.min(channels, M_MAX);
  const h = prototype(m, taps);
  const half = h.length / 2;
  let sum = 0;
  for (let i = 0; i < half; i++) sum += h[i];
  return (d) => {
    // cos(w (i + 1/2)) by recurrence, from the middle outwards
    const w = (2 * Math.PI * d) / m;
    const c = 2 * Math.cos(w);
    let a = Math.cos(w / 2);
    let b = a; // cos(-w/2)
    let s = 0;
    for (let i = half - 1; i >= 0; i--) {
      s += h[i] * a;
      const next = c * a - b;
      b = a;
      a = next;
    }
    return db20(s / sum);
  };
}

export const channelizerNumbers = last((s: ChannelizerState) => {
  const r = makeResponse(s.channels, s.taps);
  // Worst leakage from outside the two direct neighbours' reach: more than one channel away.
  let leak = -400;
  const far = Math.min(8, s.channels / 2);
  for (let d = 1; d <= far; d += 0.02) leak = Math.max(leak, r(d));
  let flat = 0;
  while (flat < 1 && r(flat) > -1) flat += 0.005;
  return {
    response: r,
    edge: r(0.5),
    leak,
    /** Share of a channel where the level is within 1 dB. */
    flat: Math.min(2 * flat, 1),
    spacing: s.rate / s.channels,
    coefficients: s.channels * s.taps,
  };
});

/** What each channel from -reach to +reach reads for the tone. */
export function toneInChannels(s: ChannelizerState, reach = 4): {channel: number; db: number}[] {
  const r = makeResponse(s.channels, s.taps);
  return Array.from({length: 2 * reach + 1}, (_, i) => ({channel: i - reach, db: Math.max(r(s.tone - (i - reach)), -150)}));
}

export function judgeChannelizer(s: ChannelizerState): Call {
  const n = channelizerNumbers(s);
  const near = Math.abs(s.tone - Math.round(s.tone));
  if (s.taps === 1) return {verdict: 'suspicious', why: `One tap per channel is a plain FFT. A strong signal leaks into every channel, only ${num(-n.leak, 0)} dB down in the next ones. Fine for a quick look, poor for a receiver.`};
  if (n.leak > -35) return {verdict: 'suspicious', why: `Channels more than one away still hear a signal ${num(-n.leak, 0)} dB down. A strong one will look like several weak ones. Four taps or more per channel is the usual start.`};
  if (near > 0.4) return {verdict: 'right', why: `One tone, two channels: ${num(n.response(near), 1)} and ${num(n.response(1 - near), 1)} dB. Channels overlap at their edges by design. Do not count this as two signals.`};
  return {verdict: 'right', why: `Channels further than one away are at least ${num(-n.leak, 0)} dB down. Neighbours meet at ${num(n.edge, 1)} dB, so a tone near an edge will show in two of them.`};
}
