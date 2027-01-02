// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Setup slack of one path, and the mean time between failures of a synchronizer.
import {num, short, type Call} from './common.ts';

/** Times in ns. skew: capture clock arrival minus launch clock arrival. */
export type SlackState = {period: number; tcq: number; levels: number; lut: number; net: number; setup: number; skew: number; uncertainty: number};
/** Fastest global clock tree of the Zynq UltraScale+ RFSoC at 0.85 V, in MHz (DS926, BUFG). */
export const BUFG_MAX = {'-2': 775, '-1': 667};

export function slack(s: SlackState) {
  const logic = s.tcq + s.levels * s.lut;
  const nets = s.levels + 1; // one net into each LUT and one into the capturing flip-flop
  const route = nets * s.net;
  const data = logic + route;
  const required = s.period + s.skew - s.uncertainty - s.setup;
  const wns = required - data;
  const least = s.period - wns; // shortest period that would just pass
  return {logic, route, nets, data, required, slack: wns, fmax: 1000 / least, clock: 1000 / s.period, routeShare: route / data};
}

export function judgeSlack(s: SlackState): Call {
  const r = slack(s);
  const share = Math.round(r.routeShare * 100);
  if (r.clock > BUFG_MAX['-2']) return {verdict: 'wrong', why: `No path can save this: a global clock tree in this family stops at ${BUFG_MAX['-2']} MHz (-2) or ${BUFG_MAX['-1']} MHz (-1). Process more samples per clock instead.`};
  if (r.slack < 0) return {verdict: 'wrong', why: `Fails by ${num(-r.slack, 3)} ns. ${share > 65 ? `Routing is ${share} % of the delay, so look at placement and fanout before you rewrite logic.` : `The path is too long: ${100 - share} % logic, ${share} % routing. Cut it in two with a register.`}`};
  if (s.skew > s.tcq + s.net) return {verdict: 'suspicious', why: `${r.slack < s.skew ? 'Setup passes only with help from' : 'There is'} ${num(s.skew, 2)} ns of positive skew, and skew works against hold. A path without logic between the same two places takes ${num(s.tcq + s.net, 2)} ns: its next value arrives before the capture edge has taken this one.`};
  if (r.slack < 0.05 * s.period) return {verdict: 'suspicious', why: `Meets timing, by ${num(r.slack, 3)} ns. A pass is a pass, but the next small change can move the placement and break it. Pipeline this path while you remember it.`};
  return {verdict: 'right', why: `${num(r.slack, 3)} ns to spare. Believe it if the clock is constrained: a path without a constraint also never fails.${r.fmax > BUFG_MAX['-1'] ? ` The ${Math.round(r.fmax)} MHz is this path only; the clock tree stops at ${BUFG_MAX['-1']} to ${BUFG_MAX['-2']} MHz.` : ''}`};
}

/** fclk and fdata in MHz, tau in ps, t0 in ps, stages: flip-flops in the chain, lost: clock-to-q, route and setup in ns. */
export type MtbfState = {fclk: number; fdata: number; tau: number; t0: number; stages: number; lost: number};
export const YEAR_S = 365.25 * 86400;
const LOG_YEAR = Math.log10(YEAR_S);

/** log10 of the mean time between failures in seconds: exp(tr / tau) / (T0 fclk fdata). */
export function mtbfLog10({fclk, fdata, tau, t0, stages, lost}: MtbfState): number {
  const settle = Math.max((stages - 1) * (1000 / fclk - lost), 0); // ns
  return (settle * 1000) / tau / Math.LN10 - Math.log10(t0 * 1e-12 * fclk * 1e6 * fdata * 1e6);
}
export const settleNs = ({fclk, stages, lost}: MtbfState): number => Math.max((stages - 1) * (1000 / fclk - lost), 0);

const units = (v: number, digits: number, one: string): string => `${short(v, digits)} ${one}${short(v, digits) === '1' ? '' : 's'}`;
/** A time given as log10 seconds, in words. */
export function timeWords(log: number): string {
  if (log > LOG_YEAR + 30) return 'over 10^30 years';
  if (log > LOG_YEAR + 12) return `10^${Math.round(log - LOG_YEAR)} years`;
  const s = 10 ** log;
  if (log >= LOG_YEAR + 9) return `${short(s / YEAR_S / 1e9, 0)} billion years`;
  if (log >= LOG_YEAR + 6) return `${short(s / YEAR_S / 1e6, 0)} million years`;
  if (log >= LOG_YEAR + 3) return `${short(s / YEAR_S / 1e3, 0)} thousand years`;
  if (log >= LOG_YEAR) return units(s / YEAR_S, 0, 'year');
  if (s >= 86400) return units(s / 86400, 0, 'day');
  if (s >= 3600) return units(s / 3600, 1, 'hour');
  if (s >= 60) return units(s / 60, 1, 'minute');
  if (s >= 1) return `${short(s, 1)} s`;
  if (s >= 1e-3) return `${short(s * 1e3, 1)} ms`;
  if (s >= 1e-6) return `${short(s * 1e6, 1)} µs`;
  return 'under 1 µs';
}

export function judgeMtbf(s: MtbfState): Call {
  const log = mtbfLog10(s);
  const years = log - LOG_YEAR;
  const advice = s.lost > 500 / s.fclk ? 'Most of the clock period is lost between the flip-flops. Place them side by side first, which is what ASYNC_REG is for.' : '';
  if (s.stages < 2) return {verdict: 'wrong', why: 'One flip-flop is not a synchronizer. Its output can still be undecided when the logic behind it looks, and two places can read two different values.'};
  if (settleNs(s) === 0) return {verdict: 'wrong', why: 'The clock period is all used up by clock-to-q, routing and setup. There is no time left to settle, so more stages do not help. Keep the flip-flops close together.'};
  const more = s.stages < 5 ? 'Add a stage' : 'Five stages are plenty, so slow the receiving clock';
  if (years < 2) return {verdict: 'wrong', why: `${log < -6 ? 'More than a million failures a second' : `One failure every ${timeWords(log)}`}, for a single crossing. ${advice || `Ship a hundred boards with a hundred crossings each and that is ten thousand times as often. ${more}.`}`};
  if (years < 7) return {verdict: 'suspicious', why: `${timeWords(log)} sounds like plenty. But a thousand boards with a hundred crossings each divide it by 100,000. ${advice || (s.stages < 5 ? 'Add a stage: it costs one flip-flop and one clock of delay.' : `${more}.`)}`};
  return {verdict: 'right', why: `${timeWords(log)} for one crossing. Even a large fleet will not see it. This covers one bit only: a bus still needs a handshake, Gray code or a FIFO.`};
}
