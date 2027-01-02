// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// How many job postings ask for each skill, by role, and where the course teaches it. The counts
// come from pages/_postings/skills.json, made by count_postings.py.
import React, {useState} from 'react';
import counts from '@site/src/pages/_postings/skills.json';
import {Module} from './index';
import styles from './skills.module.css';

export type RoleKey = 'fpga' | 'dsp' | 'rf' | 'embedded';
const ROLES: [RoleKey, string][] = [
  ['fpga', 'FPGA'],
  ['dsp', 'DSP'],
  ['rf', 'RF'],
  ['embedded', 'Embedded'],
];
const roles = counts.roles as Record<RoleKey, {postings: number; employers: number; junior: number}>;
const skills = counts.skills as Record<string, Record<RoleKey, number>>;
export const percent = (skill: string, r: RoleKey): number => {
  const s = skills[skill];
  if (!s) throw new Error(`no skill "${skill}" in skills.json`);
  return Math.round((100 * s[r]) / roles[r].postings);
};

type Taught = {c: string; n?: number; text?: string} | string;
/** In the order they are shown before sorting. A string is a plain remark instead of a module. */
const TAUGHT: Record<string, Taught[]> = {
  'Any HDL': [{c: 'f1-verilog'}, {c: 'f2-vhdl'}],
  'Verilog or SystemVerilog': [{c: 'f1-verilog'}],
  VHDL: [{c: 'f2-vhdl'}],
  'Simulation or verification': [{c: 'f3-verification'}],
  UVM: ['Not taught. The structure behind it is:', {c: 'f3-verification', n: 1}],
  'Timing closure or timing analysis': [
    {c: 'f6-fpga-engineering', n: 8},
    {c: 'f6-fpga-engineering', n: 11},
  ],
  'Clock domain crossing': [{c: 'f6-fpga-engineering', n: 9}],
  'AMD (Xilinx) parts or tools': [{c: 's2-vivado-vitis'}, {c: 'c120-vivado-rtl'}],
  'Intel (Altera), Microchip or Lattice': ['Not taught. The HDL, the timing and the testing carry over.'],
  'Zynq, RFSoC or another SoC FPGA': [{c: 'f7-building-blocks', n: 1}],
  'RFSoC by name': [{c: 'c101-first-light'}],
  AXI: [{c: 'f7-building-blocks', n: 8}],
  'Fast serial links: PCIe, Ethernet, SerDes': [{c: 'f7-building-blocks', n: 14}],
  'DDR or other external memory': [{c: 'f7-building-blocks', n: 11}],
  HLS: [{c: 'c140-hls'}],
  Python: [{c: 'f8-numpy-to-fpga'}, {c: 's1-free-sim-tools', n: 4}],
  'C or C++': [{c: 'c130-vitis-linux'}, {c: 'c140-hls'}],
  Rust: ['Not taught.'],
  Tcl: [{c: 's2-vivado-vitis', n: 8}],
  'MATLAB or Simulink': [{c: 's6-matlab-setup'}, {c: 'c160-model-based'}],
  'Git or version control': [{c: 's1-free-sim-tools', n: 7}],
  'Automated builds or tests': [{c: 'f3-verification', n: 7}],
  Linux: [{c: 's3-petalinux-yocto'}, {c: 'c130-vitis-linux'}],
  'Lab instruments': [
    {c: 'f5-rf-sampling', n: 9},
    {c: 'c120-vivado-rtl', n: 4},
  ],
  'Board bring-up': [{c: 's4-pynq-bringup'}, {c: 's7-zcu208-216-bringup'}],
  'Reading schematics': [{c: 'c250-rf-hardware', n: 4}],
  'Signal processing': [{c: 'f4-dsp-for-fpgas'}],
  'Filters, FFTs or spectral analysis': [
    {c: 'f4-dsp-for-fpgas', n: 3},
    {c: 'f4-dsp-for-fpgas', n: 6},
  ],
  'Fixed point': [{c: 'f4-dsp-for-fpgas', n: 1}],
  'Modulation, modems or the physical layer': [{c: 'c240-applications', n: 6}],
  'Data converters': [{c: 'f5-rf-sampling', n: 3}],
  RF: [{c: 'f5-rf-sampling'}],
  'Link budgets, noise figure or linearity': [{c: 'f5-rf-sampling', n: 8}],
  'SPI, I2C or UART': [{c: 'f1-verilog', n: 12}],
  'RTOS or bare metal': [{c: 'c130-vitis-linux', n: 2}],
  'Drivers or the kernel': [{c: 'c130-vitis-linux', n: 9}],
  'Yocto, Buildroot or PetaLinux': [{c: 's3-petalinux-yocto'}],
  'Arm processors': [{c: 'c130-vitis-linux', n: 4}],
  'Writing or speaking clearly': ['Practice it with every lab you write up.'],
};

export function PostingFacts(): React.ReactElement {
  const all = Object.values(roles);
  const sum = (k: 'postings' | 'junior') => all.reduce((a, r) => a + r[k], 0);
  return (
    <p>
      We read {sum('postings')} job postings that were open on{' '}
      {new Date(`${counts.date}T12:00:00Z`).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'})}:{' '}
      {ROLES.map(([r, t], i) => (
        <React.Fragment key={r}>
          {i > 0 && (i === ROLES.length - 1 ? ' and ' : ', ')}
          {roles[r].postings} for {t === 'Embedded' ? 'embedded' : t} engineers from {roles[r].employers} employers
        </React.Fragment>
      ))}
      . {sum('junior')} of them are internships or entry-level by their title. A script counted which skills each text names.
    </p>
  );
}

export default function SkillTable(): React.ReactElement {
  const [by, setBy] = useState<RoleKey>('fpga');
  const rows = Object.keys(TAUGHT).sort((a, b) => percent(b, by) - percent(a, by));
  return (
    <div className={styles.wrap}>
      <div className={styles.sort} role="group" aria-label="Sort the table by role">
        <span>Sort by</span>
        {ROLES.map(([r, t]) => (
          <button key={r} type="button" aria-pressed={by === r} onClick={() => setBy(r)}>
            {t}
          </button>
        ))}
      </div>
      <table className={styles.table}>
        <caption>Share of postings that name the skill, in percent, by role.</caption>
        <thead>
          <tr>
            <th scope="col">Skill</th>
            {ROLES.map(([r, t]) => (
              <th key={r} scope="col" className={by === r ? styles.by : undefined} aria-sort={by === r ? 'descending' : undefined}>
                {t}
              </th>
            ))}
            <th scope="col">Where we teach it</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s}>
              <th scope="row">{s}</th>
              {ROLES.map(([r]) => (
                <td key={r} className={`${styles.num} ${by === r ? styles.by : ''}`}>
                  <span>{percent(s, r)}</span>
                  <i style={{width: `${percent(s, r)}%`}} aria-hidden="true" />
                </td>
              ))}
              <td className={styles.taught}>
                {TAUGHT[s].map((t, i) => (
                  <span key={i}>{typeof t === 'string' ? t : <Module c={t.c} n={t.n} text={t.text} />}</span>
                ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
