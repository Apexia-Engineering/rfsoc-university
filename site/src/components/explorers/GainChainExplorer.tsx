// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A receive chain in front of the ADC: where the noise figure comes from, and where it runs out of room.
import React, {useState} from 'react';
import {ADC_FS_DBM, adcNoiseFigure, chain, judgeChain, type ChainState, type Stage} from '@site/src/lib/dsp/cascade.ts';
import {num} from '@site/src/lib/dsp/common.ts';
import Chart, {type Flag} from './Chart';
import {Explorer, Knob, styles, useSettings, type Preset} from './ui';

const filter: Stage = {name: 'Filter', gain: -1.5, nf: 1.5, iip3: 60};
const lna: Stage = {name: 'LNA', gain: 20, nf: 1.5, iip3: 10};
const amp: Stage = {name: 'Amplifier', gain: 15, nf: 4, iip3: 20};
const cable: Stage = {name: 'Cable', gain: -1, nf: 1, iip3: 60};
const pad: Stage = {name: 'Attenuator', gain: -10, nf: 10, iip3: 60};
const BASE: ChainState = {stages: [filter, lna, {...filter, gain: -2, nf: 2}, amp, cable], input: -50, bw: 20, adcNsd: -154};
const PRESETS: Preset<ChainState>[] = [
  {name: 'A sound chain', set: BASE},
  {name: 'Attenuator first', set: {...BASE, stages: [pad, lna, amp, cable]}},
  {name: 'ADC alone', set: {...BASE, stages: [cable]}},
  {name: 'Strong input', set: {...BASE, input: -22}},
  {name: 'Too much gain', set: {...BASE, stages: [filter, lna, amp, {...amp, iip3: 30}, cable], input: -75}},
];
const MAX = 5;

export default function GainChainExplorer({start}: {start?: Partial<ChainState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const [picked, setPicked] = useState(1);
  const c = chain(s);
  const n = s.stages.length;
  const at = Math.min(picked, n - 1);
  const stage = s.stages[at];
  const edit = (patch: Partial<Stage>) => set({stages: s.stages.map((v, i) => (i === at ? {...v, ...patch} : v))});
  const x = Array.from({length: n + 1}, (_, i) => i);
  const thermal = -173.975 + 10 * Math.log10(s.bw * 1e6);
  const level = [s.input, ...c.nodes.map((v) => v.level)];
  const noise = [thermal, ...c.nodes.map((v) => v.noise)];
  const adcNoise = s.adcNsd + ADC_FS_DBM + 10 * Math.log10(s.bw * 1e6);
  const flags: Flag[] = [{x: n, y: adcNoise, label: 'ADC noise', tone: 'ref', hollow: true, below: true}];
  return (
    <Explorer
      title="Is the gain in the right place?"
      lead="Too little gain and the ADC's own noise wins. Too much and something clips. The good range is in between, and it is narrower than it looks."
      state={s}
      set={(p) => {
        set(p);
        if (p.stages) setPicked(Math.min(1, p.stages.length - 1));
      }}
      presets={PRESETS}
      call={judgeChain(s)}
      picture={
        <Chart
          height={240}
          x={{label: 'After each stage', min: -0.15, max: n + 0.15, ticks: x, format: (v) => (v === 0 ? 'in' : v === n ? 'ADC' : String(v))}}
          y={{label: 'dBm', min: -140, max: 20, ticks: [0, -20, -40, -60, -80, -100, -120, -140]}}
          traces={[
            {name: 'Signal', y: level, tone: 'main', thick: true},
            {name: `Noise in ${num(s.bw, s.bw < 1 ? 3 : 0)} MHz`, y: noise, tone: 'blue', thick: true},
            {y: level, tone: 'main', style: 'dots'},
            {y: noise, tone: 'blue', style: 'dots'},
          ]}
          lines={[{y: ADC_FS_DBM, label: `ADC full scale +${ADC_FS_DBM} dBm`, below: c.headroom < 0}]}
          flags={flags}
          alt={`Signal and noise level through ${n} stages. ${num(c.level, 1)} dBm arrives at the ADC, which is ${num(c.dbfs, 1)} dBFS.`}
        />
      }
      numbers={[
        {label: 'Level at the ADC', value: num(c.level, 1), unit: 'dBm'},
        {label: 'Against full scale', value: num(c.dbfs, 1), unit: 'dBFS', main: true},
        {label: 'Headroom', value: num(c.headroom, 1), unit: 'dB', main: true},
        {label: 'Total gain', value: num(c.gain, 1), unit: 'dB'},
        {label: 'Noise figure, chain', value: num(c.nf, 2), unit: 'dB'},
        {label: 'Noise figure, with ADC', value: num(c.system, 2), unit: 'dB', main: true},
        {label: 'IIP3, chain', value: num(c.iip3, 1), unit: 'dBm'},
        {label: 'SNR in the bandwidth', value: num(c.snr, 1), unit: 'dB'},
      ]}
      controls={
        <>
          <Knob label="Input level" unit="dBm" value={s.input} min={-120} max={10} step={1} onChange={(input) => set({input})} />
          <Knob label="Signal bandwidth" unit="MHz" value={s.bw} min={0.01} max={1000} log onChange={(bw) => set({bw})} />
          <Knob label="Noise of the ADC itself" unit="dBFS/Hz" value={s.adcNsd} min={-160} max={-140} step={0.5} onChange={(adcNsd) => set({adcNsd})} />
        </>
      }
      extra={
        <>
          <div className={styles.tableBox} tabIndex={0} role="region" aria-label="The stages of the chain, with levels in dBm. Pick one to change it.">
            <table className={styles.table}>
              <thead>
                <tr>
                  {['Stage', 'Gain', 'NF', 'IIP3', 'NF so far', 'Out'].map((h) => (
                    <th key={h} scope="col">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {s.stages.map((v, i) => (
                  <tr key={i} className={i === at ? styles.rowOn : undefined}>
                    <td>
                      <button type="button" className={styles.action} aria-pressed={i === at} onClick={() => setPicked(i)}>
                        {i + 1} {v.name}
                      </button>
                    </td>
                    <td>{num(v.gain, 1)}</td>
                    <td>{num(v.nf, 1)}</td>
                    <td>{num(v.iip3, 0)}</td>
                    <td>{num(c.nodes[i].nf, 2)}</td>
                    <td>{num(c.nodes[i].level, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className={styles.pictureTitle}>
            Stage {at + 1}: {stage.name}
          </p>
          <div className={styles.stageKnobs}>
            <Knob label="Gain (loss is negative)" unit="dB" value={stage.gain} min={-30} max={35} step={0.5} onChange={(gain) => edit({gain})} />
            <Knob label="Noise figure" unit="dB" value={stage.nf} min={0} max={30} step={0.1} onChange={(nf) => edit({nf})} />
            <Knob label="IIP3, at its input" unit="dBm" value={stage.iip3} min={-20} max={60} step={1} onChange={(iip3) => edit({iip3})} />
          </div>
          <div className={styles.actions}>
            <button
              type="button"
              className={styles.action}
              disabled={n >= MAX}
              onClick={() => {
                set({stages: [...s.stages.slice(0, at + 1), {...amp, name: 'New stage', gain: 10}, ...s.stages.slice(at + 1)]});
                setPicked(at + 1);
              }}>
              Add a stage after it
            </button>
            <button
              type="button"
              className={styles.action}
              disabled={n <= 1}
              onClick={() => {
                set({stages: s.stages.filter((_, i) => i !== at)});
                setPicked(Math.max(at - 1, 0));
              }}>
              Remove it
            </button>
            <button type="button" className={styles.action} disabled={at === 0} onClick={() => {
              const t = [...s.stages];
              [t[at - 1], t[at]] = [t[at], t[at - 1]];
              set({stages: t});
              setPicked(at - 1);
            }}>
              Move it earlier
            </button>
          </div>
        </>
      }
      how={
        <>
          <p>
            Noise: Friis, <code>F = F1 + (F2 − 1)/G1 + (F3 − 1)/(G1·G2) + …</code>, in linear units. Linearity: <code>1/IIP3 = 1/I1 + G1/I2 + G1·G2/I3 + …</code>, in milliwatts. A passive part at room temperature has a noise figure equal to its loss, so change both together. Thermal noise is −174 dBm/Hz at 290 K.
          </p>
          <p>
            The ADC counts as the last stage. Its full scale is +1 dBm with the internal attenuator at 0 dB (DS926), so {num(s.adcNsd, 1)} dBFS/Hz is a noise figure of {num(adcNoiseFigure(s.adcNsd), 1)} dB. Two equal tones, each P below the IIP3, make products 2P below them. Compression usually starts about 10 dB below the IIP3. Mismatch, filters' shapes and the noise folded in from other Nyquist zones are left out.
          </p>
        </>
      }
    />
  );
}
