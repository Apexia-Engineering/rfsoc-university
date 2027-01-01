// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Clock jitter against converter noise: which one sets the SNR, and which readings are impossible.
import React, {useState} from 'react';
import {num, short} from '@site/src/lib/dsp/common.ts';
import {jitterNumbers, jitterSnr, judgeJitter, judgeReading, combineSnr, type JitterState} from '@site/src/lib/dsp/jitter.ts';
import Chart, {type Flag} from './Chart';
import {Explorer, Knob, ReadingToggle, styles, useSettings, type Preset} from './ui';

const BASE: JitterState = {jitter: 100, fin: 500, enob: 9.7};
const PRESETS: Preset<JitterState>[] = [
  {name: 'Good clock, low input', set: BASE},
  {name: 'Same clock, 5 GHz', set: {...BASE, fin: 5000}},
  {name: 'Lab generator, 1 ps', set: {...BASE, jitter: 1000, fin: 3000}},
  {name: 'A perfect 14 bits', set: {jitter: 100, fin: 2000, enob: 14}},
];
const F = Array.from({length: 121}, (_, i) => 10 * 1000 ** (i / 120)); // 10 MHz to 10 GHz

export default function JitterExplorer({start}: {start?: Partial<JitterState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const [reading, setReading] = useState<number | null>(null);
  const n = jitterNumbers(s);
  const flags: Flag[] = [{x: s.fin, y: n.total, label: `${num(n.total, 1)} dB`}];
  if (reading !== null) flags.push({x: s.fin, y: reading, label: 'your reading', tone: 'amber', hollow: true});
  return (
    <Explorer
      title="Is it the clock or the converter?"
      lead="Jitter moves the sampling instant. The faster the input, the more that moves the sample. Find the frequency where the clock takes over."
      state={s}
      set={set}
      presets={PRESETS}
      call={reading === null ? judgeJitter(s) : judgeReading(s, reading)}
      picture={
        <Chart
          height={250}
          x={{label: 'Input frequency, MHz', min: 10, max: 10000, log: true, ticks: [10, 100, 1000, 10000]}}
          y={{label: 'SNR, dB', min: 20, max: 110, ticks: [20, 40, 60, 80, 100]}}
          traces={[
            {name: 'Clock limit', y: F.map((f) => jitterSnr(f, s.jitter)), x: F, tone: 'blue'},
            {name: 'Converter alone', y: F.map(() => n.own), x: F, tone: 'ref', dash: true},
            {name: 'Both together', y: F.map((f) => combineSnr(jitterSnr(f, s.jitter), n.own)), x: F, tone: 'main', thick: true},
          ]}
          flags={flags}
          alt={`SNR against input frequency. At ${short(s.fin)} MHz the clock allows ${num(n.clock, 1)} dB, the converter ${num(n.own, 1)} dB, and together they give ${num(n.total, 1)} dB.`}
        />
      }
      numbers={[
        {label: 'Best SNR you can see', value: num(n.total, 1), unit: 'dB', main: true},
        {label: 'Clock allows', value: num(n.clock, 1), unit: 'dB'},
        {label: 'Converter allows', value: num(n.own, 1), unit: 'dB'},
        {label: 'Effective bits', value: num(n.enob, 1), unit: 'bits', main: true},
        {label: 'Lost to the clock', value: num(n.lost, 2), unit: 'dB'},
        {label: 'Equal at', value: num(n.crossover, 0), unit: 'MHz'},
      ]}
      controls={
        <>
          <Knob label="Clock jitter, rms" unit="fs" value={s.jitter} min={10} max={5000} log onChange={(jitter) => set({jitter})} />
          <Knob label="Input frequency" unit="MHz" value={s.fin} min={10} max={10000} log onChange={(fin) => set({fin})} />
          <Knob label="Converter alone" unit="ENOB" value={s.enob} min={6} max={16} step={0.1} onChange={(enob) => set({enob})} />
          {reading !== null && <Knob label="SNR you measured" unit="dB" value={reading} min={10} max={110} step={0.5} onChange={setReading} />}
        </>
      }
      extra={
        <div className={styles.actions}>
          <ReadingToggle on={reading !== null} label="Check an SNR you measured" onToggle={() => setReading(reading === null ? Number(n.total.toFixed(1)) : null)} />
        </div>
      }
      how={
        <>
          <p>
            <code>SNR = −20 · log10(2π · f · σ)</code> for a full-scale sine at f with an rms jitter of σ. Ten times the frequency, or ten times the jitter, costs 20 dB. Jitter noise and converter noise add as powers. Effective bits are <code>(SNR − 1.76) / 6.02</code>.
          </p>
          <p>
            σ is the jitter of everything that decides the sampling instant: reference, PLL, distribution and the converter's own aperture. The 9.7 bits are what −154 dBFS/Hz gives over 2.5 GHz, the small-signal noise that DS926 lists as typical for the 5 GSPS converters of Gen 3. Below full scale the clock's limit stays where it is, because jitter noise falls with the tone. The converter's limit drops with the level instead.
          </p>
        </>
      }
    />
  );
}
