// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Which interviews a question belongs to. It follows from the course that asks it, plus the
// lesson's title for verification, which every HDL course also teaches.
import type {QuestionEntry} from '@site/src/components/Ask';
import {lessonById} from './lib';

export type Role = 'rtl' | 'verification' | 'dsp' | 'rf' | 'embedded';
export const ROLES: [Role, string][] = [
  ['rtl', 'RTL and FPGA design'],
  ['verification', 'Verification'],
  ['dsp', 'DSP'],
  ['rf', 'RF and converters'],
  ['embedded', 'Embedded software'],
];
const BY_CODE: Record<string, Role[]> = {
  s1: ['verification'],
  s2: ['rtl'],
  s3: ['embedded'],
  s4: ['embedded'],
  s5: ['dsp'],
  s6: ['dsp'],
  s7: ['rf'],
  f1: ['rtl'],
  f2: ['rtl'],
  f3: ['verification'],
  f4: ['dsp'],
  f5: ['rf'],
  f6: ['rtl'],
  f7: ['rtl'],
  f8: ['dsp', 'rtl'],
  c101: ['rf'],
  c110: ['embedded'],
  c120: ['rtl'],
  c130: ['embedded'],
  c140: ['rtl', 'dsp'],
  c150: ['dsp'],
  c160: ['dsp'],
  c201: ['rf'],
  c210: ['rf', 'dsp'],
  c220: ['rf'],
  c230: ['dsp', 'rtl'],
  c240: ['dsp'],
  c250: ['rf'],
  e1: ['rf', 'embedded'],
  e2: ['dsp', 'rf'],
};
export function rolesOf(q: QuestionEntry): Role[] {
  const roles = [...(BY_CODE[(q.course ?? q.id).split('-')[0]] ?? [])];
  const title = lessonById(q.lesson)?.title ?? '';
  if (!roles.includes('verification') && /test ?bench|verif|simulat|cocotb|self-checking|assertion|coverage|regression|golden model/i.test(title))
    roles.push('verification');
  return roles;
}
