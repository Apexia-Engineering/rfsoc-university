// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Where a tone and its harmonics land: folding, then the mixer, then the decimator.
import React from 'react';
import {DECIMATIONS, judgeAlias, toneLines, type AliasState} from '@site/src/lib/dsp/alias.ts';
import {num, short} from '@site/src/lib/dsp/common.ts';
import Chart, {type Flag, type Trace} from './Chart';
import {DataTable, Explorer, Knob, styles, useSettings, useWidth, type Preset} from './ui';

const BASE: AliasState = {fs: 4915.2, tone: 1500, nco: -1228.8, decim: 2};
const PRESETS: Preset<AliasState>[] = [
  {name: 'RFSoC 4x2 base overlay', set: BASE},
  {name: 'Second zone', set: {...BASE, tone: 3500}},
  {name: 'Tone at fs/4', set: {...BASE, tone: 1228.8}},
  {name: 'On a zone edge', set: {...BASE, tone: 2457.6}},
  {name: 'NCO in the wrong place', set: {...BASE, tone: 700, decim: 8}},
];
const F_TOP = 6000; // MHz, analog input range of the Gen 3 RF-ADC
const Y_MIN = -100;
const FATE = {kept: 'kept', edge: 'on edge', rejected: 'gone'} as const;

/** The input axis, cut into Nyquist zones, with the tone on it. */
function Zones({fs, tone}: {fs: number; tone: number}): React.ReactElement {
  const [ref, w] = useWidth();
  const half = fs / 2;
  const n = Math.ceil(F_TOP / half);
  const x = (f: number) => 42 + (Math.min(f, F_TOP) / F_TOP) * (w - 54);
  return (
    <div ref={ref}>
      <svg width={w} height={46} viewBox={`0 0 ${w} 46`} role="img" aria-label={`Input axis from 0 to 6 GHz in Nyquist zones of ${short(half)} MHz. The tone is at ${short(tone)} MHz.`}>
        {Array.from({length: n}, (_, i) => {
          const wide = x((i + 1) * half) - x(i * half);
          return (
            <g key={i}>
              <rect className={styles.band} x={x(i * half)} y={10} width={Math.max(wide - 2, 1)} height={22} opacity={i % 2 ? 0.55 : 1} />
              {wide > 24 && (
                <text className={styles.tick} x={x(i * half) + 6} y={25}>
                  {wide > 62 ? `Zone ${i + 1}` : i + 1}
                </text>
              )}
            </g>
          );
        })}
        <g className={styles.t_main}>
          <line x1={x(tone)} x2={x(tone)} y1={6} y2={36} stroke="currentColor" strokeWidth={3} />
        </g>
        <text className={styles.tick} x={42} y={44}>
          0
        </text>
        <text className={styles.tick} x={w - 12} y={44} textAnchor="end">
          6000 MHz
        </text>
      </svg>
    </div>
  );
}

export default function AliasExplorer({start}: {start?: Partial<AliasState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const lines = toneLines(s);
  const t = lines[0];
  const fsOut = s.fs / s.decim;
  const out = t.out.find((o) => o.fate === 'kept') ?? t.out.find((o) => o.fate === 'edge');
  const name = (order: number) => (order === 1 ? 'Tone' : `H${order}`);

  // The decimator's pass band, seen in the first zone. It can fold at 0 and at fs/2, like a tone.
  const bands: {x0: number; x1: number; label?: string}[] = [];
  if (s.decim > 1) {
    for (const c of [-s.nco, s.nco]) {
      for (const k of [-1, 0, 1]) {
        const x0 = Math.max(c + k * s.fs - 0.4 * fsOut, 0);
        const x1 = Math.min(c + k * s.fs + 0.4 * fsOut, s.fs / 2);
        if (x1 > x0) bands.push({x0, x1});
      }
    }
    const widest = [...bands].sort((a, b) => b.x1 - b.x0 - (a.x1 - a.x0))[0];
    if (widest) widest.label = 'kept';
  }
  const before: Trace[] = [
    {y: [0], x: [t.seen], style: 'stem', tone: 'main', thick: true},
    {y: lines.slice(1).map((l) => l.db), x: lines.slice(1).map((l) => l.seen), style: 'stem', tone: 'blue'},
  ];
  const beforeFlags: Flag[] = lines.map((l) => ({x: l.seen, y: l.db, label: name(l.order), tone: l.order === 1 ? 'main' : 'blue', bare: true}));
  const after = lines.flatMap((l) => l.out.filter((o) => o.fate !== 'rejected' && o.db > Y_MIN).map((o) => ({...o, order: l.order})));
  const afterTraces: Trace[] = [
    {y: after.filter((o) => o.order === 1).map((o) => o.db), x: after.filter((o) => o.order === 1).map((o) => o.f), style: 'stem', tone: 'main', thick: true},
    {y: after.filter((o) => o.order > 1).map((o) => o.db), x: after.filter((o) => o.order > 1).map((o) => o.f), style: 'stem', tone: 'blue'},
  ];
  const afterFlags: Flag[] = after.map((o) => ({x: o.f, y: o.db, label: `${name(o.order)}${o.image ? ' image' : ''}`, tone: o.order === 1 ? 'main' : 'blue', bare: true}));
  const y = {label: 'dB, tone = 0', min: Y_MIN, max: 8, ticks: [0, -20, -40, -60, -80, -100]};

  return (
    <Explorer
      title="Where does the tone land?"
      lead="Move the input, the sample rate, the mixer and the decimation. Say where the line will be before you let go."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeAlias(s)}
      picture={
        <>
          <Zones fs={s.fs} tone={s.tone} />
          <p className={styles.pictureTitle}>At the ADC, after folding</p>
          <Chart
            height={176}
            x={{label: 'MHz, first Nyquist zone', min: 0, max: s.fs / 2}}
            y={y}
            bands={bands}
            traces={before}
            flags={beforeFlags}
            alt={`First Nyquist zone. The tone is at ${num(t.seen, 1)} MHz and its harmonics at ${lines.slice(1).map((l) => num(l.seen, 0)).join(', ')} MHz.`}
          />
          <p className={styles.pictureTitle}>After the NCO and the decimator</p>
          <Chart
            height={176}
            x={{label: 'MHz, complex output', min: -fsOut / 2, max: fsOut / 2}}
            y={y}
            bands={s.decim > 1 ? [{x0: -0.4 * fsOut, x1: 0.4 * fsOut, label: 'flat'}] : []}
            traces={afterTraces}
            flags={afterFlags}
            alt={out ? `Complex output. The tone is at ${num(out.f, 1)} MHz.` : 'Complex output. The tone has been filtered out.'}
          />
        </>
      }
      numbers={[
        {label: 'Nyquist zone', value: `${t.zone}${t.zone % 2 ? '' : ', mirrored'}`},
        {label: 'Tone seen at', value: num(t.seen, 1), unit: 'MHz', main: true},
        {label: 'At the output', value: out ? num(out.f, 1) : 'gone', unit: out ? 'MHz' : undefined, main: true},
        {label: 'Output rate', value: num(fsOut, 1), unit: 'MSPS I/Q'},
        {label: 'Flat to', value: s.decim > 1 ? `±${num(0.4 * fsOut, 1)}` : `±${num(fsOut / 2, 1)}`, unit: 'MHz'},
      ]}
      controls={
        <>
          <Knob label="Input tone" unit="MHz" value={s.tone} min={10} max={F_TOP} step={1} onChange={(tone) => set({tone})} />
          <Knob label="Sample rate fs" unit="MSPS" value={s.fs} min={500} max={5000} step={0.1} onChange={(fs) => set({fs, nco: Math.max(-fs / 2, Math.min(fs / 2, s.nco))})} />
          <Knob label="NCO, added to every line" unit="MHz" value={s.nco} min={-s.fs / 2} max={s.fs / 2} step={0.1} onChange={(nco) => set({nco})} />
          <Knob label="Decimation" unit="x" value={s.decim} list={DECIMATIONS} onChange={(decim) => set({decim})} />
        </>
      }
      extra={
        <DataTable
          caption="Every line in MHz, before and after the mixer"
          head={['Line', 'Input', 'Zone', 'Seen at', 'Output', 'Filter']}
          rows={lines.map((l) => {
            const o = l.out.find((v) => v.fate === 'kept') ?? l.out.find((v) => v.fate === 'edge') ?? l.out[0];
            return [name(l.order), num(l.input, 1), String(l.zone), num(l.seen, 1), o.fate === 'rejected' ? 'none' : num(o.f, 1), FATE[o.fate]];
          })}
        />
      }
      how={
        <>
          <p>
            Folding: <code>seen = |f − round(f / fs) · fs|</code>. Harmonic k starts at <code>k · f</code> and folds the same way, so it can land anywhere, also right beside the tone. The mixer adds the NCO frequency to every line, so a negative NCO moves the band down, and the line of a real signal at −f moves too.
          </p>
          <p>
            The decimation filter is flat to 0.4 of the output rate and blocks from 0.6 on, with 89 dB of rejection (PG269). The slope between the two is a stand-in. The harmonic levels are examples, not data sheet values. Real converters also show interleaving spurs, which are not drawn here.
          </p>
        </>
      }
    />
  );
}
