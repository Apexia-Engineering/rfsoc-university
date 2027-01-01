// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Arithmetic for the limits page: where a number lands on a bar of zones, and what kind of number
// a unit is.
import {zoneOf, type LimitEntry, type Zone} from '@site/src/components/Limits';

export const fmt = (v: number): string => {
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(1).replace('e+', 'e').replace(/-/g, '−');
  return String(v).replace('-', '−');
};

/**
 * Position of a value along a bar of equal zones, 0 to 1. Inside a zone with two ends it is linear.
 * The outer zones have no end, so the mark moves toward the edge and never leaves the bar.
 */
export function along(zones: Zone[], v: number): number {
  const i = zoneOf(zones, v);
  const lo = i > 0 ? zones[i - 1].upto : undefined;
  const hi = zones[i].upto;
  const ends = zones.map((z) => z.upto).filter((x): x is number => x !== undefined);
  const scale = (ends.length > 1 ? (ends[ends.length - 1] - ends[0]) / (ends.length - 1) : Math.abs(ends[0] ?? 1)) || 1;
  let f = 0.5;
  if (lo !== undefined && hi !== undefined) f = (v - lo) / (hi - lo);
  else if (hi !== undefined) f = scale / (hi - v + scale);
  else if (lo !== undefined) f = (v - lo) / (v - lo + scale);
  return (i + Math.min(Math.max(f, 0.03), 0.97)) / zones.length;
}

/** What the learner is holding: a number with a unit. */
export const KINDS: [string, string][] = [
  ['db', 'Level, noise and loss (dB)'],
  ['freq', 'Frequency and sample rate'],
  ['time', 'Time and latency'],
  ['data', 'Data size and data rate'],
  ['angle', 'Angle and phase'],
  ['elec', 'Volts, watts and heat'],
  ['count', 'Counts, ratios and percent'],
];
export function kindOf(unit?: string): string {
  const u = (unit ?? '').trim();
  if (/^dB/.test(u)) return 'db';
  if (/^(degrees?|radians?)\b(?! per °C)/.test(u)) return 'angle';
  if (/^(m|k|M|G|T)?Hz\b|[SH]PS\b|^ppm|^ppb|samples\/s/.test(u)) return 'freq';
  if (/^([kKMGT]i?)?(B|b|bytes?|words?)(\/|ps|\b)|^bits?\//.test(u)) return 'data';
  if (/^(f|p|n|µ|u|m)?s\b|^(core )?(seconds?|min|minutes?|hours?|days?|years?|clocks?|cycles?)\b/.test(u)) return 'time';
  if (/^(m|µ|u|k|n)?(V|A|W|Ω|ohm|ohms)(pp|rms|pk|pp?d)?\b|°C|^K\b/.test(u)) return 'elec';
  return 'count';
}

/** True when typing this limit's number on a phone may need a minus sign. */
export const hasNegatives = (e: LimitEntry): boolean => e.zones.some((z) => z.upto !== undefined && z.upto < 0);
/** True when a plain decimal keypad is enough. */
export const isPlain = (e: LimitEntry): boolean =>
  e.zones.every((z) => z.upto === undefined || z.upto === 0 || (Math.abs(z.upto) < 1e6 && Math.abs(z.upto) >= 1e-3));
