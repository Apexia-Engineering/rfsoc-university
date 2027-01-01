// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// From samples per second to bits per second, against what each link can carry.
import {num, type Call} from './common.ts';

export type Path = 'stream' | 'pl' | 'ps' | 'eth';
/** rate in MSPS, bits per real value, iq: two values per sample, clock in MHz, width in bits. */
export type ThroughputState = {rate: number; bits: number; iq: boolean; decim: number; channels: number; clock: number; width: number; path: Path};
export const PATHS: Record<Path, string> = {stream: 'Stay in the fabric', pl: 'PL DDR4', ps: 'DMA to PS DDR4', eth: '100G Ethernet'};

/** Fastest PS-PL AXI port clock, in MHz (DS926, FAXICLK). */
export const AXI_PS_MAX = 333;
/** 64 bits at 2400 MT/s: both memories of the RFSoC 4x2, in Gb/s. */
export const DDR4_PEAK = (64 * 2400) / 1000;
/** UDP payload of 8192 bytes, and everything Ethernet puts around it, in bytes. */
export const FRAME = {payload: 8192, overhead: 8 + 20 + 14 + 4 + 8 + 12};
export const ETH_PAYLOAD = (100 * FRAME.payload) / (FRAME.payload + FRAME.overhead);

/** plan: the share of the peak that is safe to plan for. */
export type Link = {key: string; name: string; detail: string; peak: number; plan: number; used: boolean};

export function throughput(s: ThroughputState) {
  const perValue = s.bits;
  const need = (s.rate / s.decim) * 1e6 * perValue * (s.iq ? 2 : 1) * s.channels / 1e9;
  const axi = Math.min(s.clock, AXI_PS_MAX);
  const links: Link[] = [
    {key: 'stream', name: 'AXI4-Stream', detail: `${s.width} bits at ${num(s.clock, 1)} MHz`, peak: (s.width * s.clock) / 1000, plan: 1, used: true},
    {key: 'pl', name: 'PL DDR4', detail: '64 bits at 2400 MT/s', peak: DDR4_PEAK, plan: 0.7, used: s.path === 'pl'},
    {key: 'hp', name: 'DMA through one PS port', detail: `128 bits at ${num(axi, 1)} MHz`, peak: (128 * axi) / 1000, plan: 0.8, used: s.path === 'ps'},
    {key: 'ps', name: 'PS DDR4', detail: '64 bits at 2400 MT/s, shared with Linux', peak: DDR4_PEAK, plan: 0.6, used: s.path === 'ps'},
    {key: 'eth', name: '100G Ethernet', detail: '8192-byte UDP payloads', peak: ETH_PAYLOAD, plan: 0.95, used: s.path === 'eth'},
  ];
  const samplesPerClock = s.rate / s.decim / s.clock;
  return {need, links, samplesPerClock, perSecond: need / 8, fill4GB: (4 * 2 ** 30 * 8) / (need * 1e9), minWidth: (need * 1000) / s.clock};
}

export function judgeThroughput(s: ThroughputState): Call {
  const t = throughput(s);
  const used = t.links.filter((l) => l.used).map((l) => ({...l, load: t.need / l.peak}));
  const worst = [...used].sort((a, b) => b.load / b.plan - a.load / a.plan)[0];
  const over = [...used].sort((a, b) => b.load - a.load)[0];
  if (over.load > 1.0001) return {verdict: 'wrong', why: `${over.name} would have to carry ${over.load > 9.99 ? `${num(over.load, 0)} times` : `${num(over.load * 100, 0)} % of`} its peak. Samples will be lost, whatever the software does. Decimate, drop channels or bits, or use a wider path.`};
  if (worst.load > worst.plan) return {verdict: 'suspicious', why: `${worst.name} at ${num(worst.load * 100, 0)} % of its peak. On paper it fits. ${worst.key === 'eth' ? 'Headers are counted, but pauses between packets and other traffic are not' : 'Refresh, bus turnaround and arbitration take their share'}, so plan for about ${num(worst.plan * 100, 0)} %.`};
  if (worst.key === 'stream' && worst.load > 0.95) return {verdict: 'right', why: `The stream runs at ${num(worst.load * 100, 0)} % of its peak. For a converter that is normal: it has data on every clock. So nothing after it may ever hold ready low.`};
  return {verdict: 'right', why: `${num(t.need, 1)} Gb/s fits: ${worst.name} is the tightest link, at ${num(worst.load * 100, 0)} % of its peak. Still measure it with a counter pattern, which shows a single lost word.`};
}
