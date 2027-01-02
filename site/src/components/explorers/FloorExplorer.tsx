// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Where the noise floor of an FFT belongs, how much single bins scatter, and what a wrong reading means.
import React, {useState} from 'react';
import {count, num, short} from '@site/src/lib/dsp/common.ts';
import {floorNumbers, floorSpectrum, judgeFloor, judgeFloorReading, type FloorState} from '@site/src/lib/dsp/floor.ts';
import Chart from './Chart';
import {Explorer, Knob, ReadingToggle, styles, useSettings, type Preset} from './ui';

const BASE: FloorState = {n: 4096, averages: 16, bits: 12, rate: 4915.2};
const PRESETS: Preset<FloorState>[] = [
  {name: 'Ideal 12 bits', set: BASE},
  {name: 'One FFT, no averaging', set: {...BASE, averages: 1}},
  {name: 'Four times the length', set: {...BASE, n: 16384}},
  {name: 'Gen 3 RF-ADC, 9.7 effective bits', set: {...BASE, bits: 9.7}},
];
const LENGTHS = Array.from({length: 11}, (_, i) => 2 ** (i + 6));
const AVERAGES = Array.from({length: 11}, (_, i) => 2 ** i);

const time = (us: number): [string, string] => (us < 1 ? [num(us * 1000, 0), 'ns'] : us < 1000 ? [num(us, 1), 'µs'] : [num(us / 1000, 1), 'ms']);

export default function FloorExplorer({start}: {start?: Partial<FloorState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const [reading, setReading] = useState<number | null>(null);
  const f = floorNumbers(s);
  const p = floorSpectrum(s);
  const from = Math.round(p.y.length * 0.5);
  const near = p.y.slice(from, from + 97).map((v) => v - f.floor);
  const [t, tUnit] = time(f.time);
  const lines: {y: number; label: string; lift?: number; below?: boolean}[] = [{y: f.floor, label: `expected ${num(f.floor, 1)}`, lift: 8}];
  if (reading !== null) lines.push({y: reading, label: `your reading ${num(reading, 1)}`, below: reading < f.floor, lift: reading < f.floor || reading > f.floor + 25 ? 0 : 20});
  return (
    <Explorer
      title="Where should the noise floor be?"
      lead="Work out the floor before you look at it. Then a floor in the wrong place tells you which step went wrong."
      state={s}
      set={set}
      presets={PRESETS}
      call={reading === null ? judgeFloor(s) : judgeFloorReading(s, reading)}
      picture={
        <>
        <Chart
          height={220}
          x={{label: 'MHz', min: 0, max: s.rate / 2}}
          y={{label: 'dBFS per bin', min: -170, max: 8, ticks: [0, -20, -40, -60, -80, -100, -120, -140, -160]}}
          lines={lines}
          traces={[{y: p.y, x: p.x, tone: 'main'}]}
          flags={[{x: p.tone, y: -1, label: '−1 dBFS tone', bare: true}]}
          alt={`Simulated spectrum with its floor at ${num(f.floor, 1)} dBFS per bin. Nine bins in ten lie between ${num(f.floor + f.range[0], 1)} and ${num(f.floor + f.range[1], 1)}.`}
        />
        <p className={styles.pictureTitle}>The floor, up close</p>
        <Chart
          height={165}
          x={{label: 'Neighbouring bins', min: 0, max: near.length - 1}}
          y={{label: 'dB from the expected floor', min: -16, max: 10, ticks: [-15, -10, -5, 0, 5, 10]}}
          rows={[{y0: f.range[0], y1: f.range[1]}]}
          lines={[{y: 0}]}
          traces={[
            {y: near, tone: 'main'},
            {y: near, tone: 'main', style: 'dots'},
          ]}
          alt={`${near.length} neighbouring bins around the expected floor. The shaded strip holds nine bins in ten.`}
        />
        </>
      }
      numbers={[
        {label: 'Floor per bin', value: num(f.floor, 1), unit: 'dBFS', main: true},
        {label: '9 bins in 10 within', value: `${num(f.range[0], 1)} to +${num(f.range[1], 1)}`, unit: 'dB', main: true},
        {label: 'Total SNR', value: num(f.snr, 1), unit: 'dB'},
        {label: 'FFT gain', value: num(f.gain, 1), unit: 'dB'},
        {label: 'Bin width', value: f.bin >= 1000 ? num(f.bin / 1000, 2) : num(f.bin, 1), unit: f.bin >= 1000 ? 'MHz' : 'kHz'},
        {label: 'Noise density', value: num(f.nsd, 1), unit: 'dBFS/Hz'},
        {label: 'Signal needed', value: t, unit: tUnit},
      ]}
      controls={
        <>
          <Knob label="FFT length" unit="points" value={s.n} list={LENGTHS} show={count} onChange={(n) => set({n})} />
          <Knob label="Spectra averaged" value={s.averages} list={AVERAGES} show={count} onChange={(averages) => set({averages})} />
          <Knob label="Effective bits" unit="bits" value={s.bits} min={6} max={16} step={0.1} onChange={(bits) => set({bits})} />
          <Knob label="Sample rate" unit="MSPS" value={s.rate} min={50} max={5000} step={0.1} onChange={(rate) => set({rate})} />
          {reading !== null && <Knob label="Floor you read" unit="dBFS" value={reading} min={-170} max={0} step={0.5} onChange={setReading} />}
        </>
      }
      extra={
        <div className={styles.actions}>
          <ReadingToggle on={reading !== null} label="Check a floor you measured" onToggle={() => setReading(reading === null ? Number(f.floor.toFixed(1)) : null)} />
        </div>
      }
      how={
        <>
          <p>
            <code>floor = −(6.02 · bits + 1.76) − 10 · log10(N / 2) + 1.76</code>. The first part is all the noise of the converter. The FFT shares it out over N/2 bins. The last 1.76 dB is the Hann window, whose bins are 1.5 wide; that it equals the other 1.76 is chance. Averaging does not lower the floor. It only makes it smoother.
          </p>
          <p>
            The power in one noise bin follows an exponential distribution, so a single FFT scatters by 5.6 dB rms, and dips go deeper than peaks go high. The shaded strip holds 9 bins in 10. The noise is white here; the picture draws at most 1024 bins ({short(s.n / 2)} in this FFT). Real converters add spurs and noise that depends on the input. All of this is for real samples: in I/Q samples from the RF-ADC's mixer, a real tone and the floor both read 6 dB lower.
          </p>
        </>
      }
    />
  );
}
