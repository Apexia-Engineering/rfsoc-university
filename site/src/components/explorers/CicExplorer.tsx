// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A CIC decimator: droop in the band, aliases at the edges, and how wide the registers get.
import React from 'react';
import {CIC_IN_BITS, cicDb, cicNumbers, judgeCic, type CicState} from '@site/src/lib/dsp/cic.ts';
import {count, num} from '@site/src/lib/dsp/common.ts';
import Chart from './Chart';
import {Choice, Explorer, Knob, styles, useSettings, type Preset} from './ui';

const BASE: CicState = {r: 16, n: 5, m: 1, band: 0.1};
const PRESETS: Preset<CicState>[] = [
  {name: 'Narrow band, 5 stages', set: BASE},
  {name: 'Too few stages', set: {...BASE, n: 2}},
  {name: 'Band too wide', set: {...BASE, band: 0.35}},
  {name: 'Registers too wide', set: {r: 128, n: 5, m: 1, band: 0.05}},
];
const POINTS = 900;

export default function CicExplorer({start}: {start?: Partial<CicState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const c = cicNumbers(s);
  const reach = Math.min(s.r / 2, 4); // in output rates
  const wide = Array.from({length: POINTS + 1}, (_, i) => Math.max(cicDb((reach * i) / POINTS / s.r, s), -200));
  const close = Array.from({length: 161}, (_, i) => Math.max(cicDb((0.5 * i) / 160 / s.r, s), -60));
  const bands = [{x0: 0, x1: s.band, label: 'wanted'}];
  for (let k = 1; k <= reach; k++) bands.push({x0: k - s.band, x1: k + s.band, label: k === 1 ? 'folds back' : ''});
  return (
    <Explorer
      title="Is a CIC enough here?"
      lead="A CIC filter needs no multipliers. The price is droop in your band, aliases at its edges, and wide registers."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeCic(s)}
      picture={
        <>
          <Chart
            height={210}
            x={{label: 'Frequency before decimation, in output sample rates', min: 0, max: reach}}
            y={{label: 'Gain, dB', min: -150, max: 8, ticks: [0, -30, -60, -90, -120, -150]}}
            bands={bands}
            lines={[{y: -c.alias, label: `worst alias ${num(-c.alias, 0)} dB`}]}
            traces={[{y: wide, x0: 0, dx: reach / POINTS, tone: 'main', thick: true}]}
            alt={`Response of a ${s.n}-stage CIC that decimates by ${s.r}. The bands around each multiple of the output rate fold onto the wanted band, at worst ${num(c.alias, 0)} dB down.`}
          />
          <p className={styles.pictureTitle}>Your band, up close</p>
          <Chart
            height={150}
            x={{label: 'Frequency after decimation, in output sample rates', min: 0, max: 0.5}}
            y={{label: 'Gain, dB', min: -12, max: 1, ticks: [0, -3, -6, -9, -12]}}
            bands={[{x0: 0, x1: s.band, label: 'wanted'}]}
            traces={[{y: close, x0: 0, dx: 0.5 / 160, tone: 'main', thick: true}]}
            flags={c.droop < 12 ? [{x: s.band, y: -c.droop, label: `${num(-c.droop, 2)} dB`}] : []}
            alt={c.droop > 100 ? 'The edge of the wanted band is at a zero of the filter.' : `The wanted band droops ${num(c.droop, 2)} dB at its edge.`}
          />
        </>
      }
      numbers={[
        {label: 'Worst alias', value: num(-c.alias, 1), unit: 'dB', main: true},
        {label: 'Droop at the band edge', value: c.droop > 100 ? 'at a zero' : num(c.droop, 2), unit: c.droop > 100 ? undefined : 'dB', main: true},
        {label: 'Gain, (R · M)^N', value: c.gain < 1e9 ? count(c.gain) : c.gain.toExponential(2).replace('e+', 'e')},
        {label: 'Word growth', value: `${c.growth}`, unit: 'bits'},
        {label: `Registers, ${CIC_IN_BITS}-bit input`, value: String(c.width), unit: 'bits', main: c.width > 48},
      ]}
      controls={
        <>
          <Knob label="Rate change R" value={s.r} min={2} max={128} step={1} onChange={(r) => set({r})} />
          <Knob label="Stages N" value={s.n} min={1} max={6} step={1} onChange={(n) => set({n})} />
          <Knob label="Your band, up to" unit="fs out" value={s.band} min={0.02} max={0.5} step={0.01} onChange={(band) => set({band})} />
          <Choice
            label="Delay in the combs M"
            options={[
              ['1', '1'],
              ['2', '2'],
            ]}
            value={String(s.m)}
            onChange={(m) => set({m: Number(m)})}
          />
        </>
      }
      how={
        <>
          <p>
            <code>|H(f)| = |sin(π R M f) / (R M sin(π f))|^N</code>, with f as a fraction of the input rate. The zeros sit on the multiples of the output rate, which are the frequencies that fold to 0 Hz. Away from the zero the rejection gets worse, so the edge of your band decides, not its centre. With M = 2 there is one more zero half way between two multiples, so a wide band can be worst somewhere inside.
          </p>
          <p>
            A constant input grows by (R · M)^N, so each register needs the input width plus <code>N · log2(R · M)</code> bits, rounded up. Integrators are allowed to wrap as long as they are that wide. Hogenauer's method trims the later stages; that is not done here.
          </p>
        </>
      }
    />
  );
}
