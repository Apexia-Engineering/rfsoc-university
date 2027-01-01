// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Rounding a sine to a word length: the steps up close, and the spectrum they make.
import React from 'react';
import {num} from '@site/src/lib/dsp/common.ts';
import {Q_N, ROUNDINGS, judgeQuantize, quantize, quantizeSine, type QuantState, type Rounding} from '@site/src/lib/dsp/quantize.ts';
import Chart from './Chart';
import {Choice, Explorer, Knob, styles, useSettings, type Preset} from './ui';

const BASE: QuantState = {bits: 12, level: -1, rounding: 'nearest'};
const PRESETS: Preset<QuantState>[] = [
  {name: '12 bits, done right', set: BASE},
  {name: 'Bits dropped', set: {...BASE, rounding: 'floor'}},
  {name: 'Cast to int in C', set: {bits: 8, level: -1, rounding: 'zero'}},
  {name: 'Too small a signal', set: {...BASE, level: -66}},
  {name: 'Clipped', set: {...BASE, level: 2}},
];
const OPTIONS = (Object.keys(ROUNDINGS) as Rounding[]).map((k) => [k, ROUNDINGS[k]] as const);
const POINTS = 640;

/** The input against the code it gets: up to 6 steps each side of zero, or the whole swing if it is smaller. */
function closeUp(s: QuantState, amp: number) {
  const reach = Math.min(6.5, amp * 1.05);
  const span = amp <= 6.5 ? 1 : Math.asin(reach / amp) / (2 * Math.PI);
  const t0 = amp <= 6.5 ? 0 : -span;
  const width = amp <= 6.5 ? 1 : 2 * span;
  const x: number[] = [];
  const q: number[] = [];
  for (let i = 0; i <= POINTS; i++) {
    const v = amp * Math.sin(2 * Math.PI * (t0 + (width * i) / POINTS));
    x.push(v);
    q.push(quantize(v, s.bits, s.rounding));
  }
  return {x, q, whole: amp <= 6.5};
}

export default function QuantizeExplorer({start}: {start?: Partial<QuantState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const r = quantizeSine(s);
  const c = closeUp(s, r.amp);
  const db = (v: number) => num(v, 1);
  return (
    <Explorer
      title="What does a word length cost?"
      lead="A pure sine, rounded to a few bits. Change one thing at a time and watch the spectrum, not the sine."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeQuantize(s)}
      picture={
        <>
          <p className={styles.pictureTitle}>{c.whole ? 'One cycle' : 'Close up, where the sine crosses zero'}</p>
          <Chart
            height={165}
            x={{label: 'Time', min: 0, max: POINTS, ticks: []}}
            y={{label: 'Steps (LSB)', min: -7, max: 7, ticks: [-6, -4, -2, 0, 2, 4, 6]}}
            traces={[
              {name: 'Input', y: c.x, tone: 'ref'},
              {name: 'Code', y: c.q, tone: 'main', style: 'step', thick: true},
            ]}
            alt={`The input sine and the codes it becomes, near zero, with ${ROUNDINGS[s.rounding].toLowerCase()}.`}
          />
          <p className={styles.pictureTitle}>Spectrum of the codes</p>
          <Chart
            height={210}
            x={{label: 'Fraction of the sample rate', min: 0, max: 0.5}}
            y={{label: 'dBFS per bin', min: -160, max: 8, ticks: [0, -40, -80, -120, -160]}}
            traces={[{y: r.spectrum, x0: 0, dx: 1 / Q_N, tone: 'main'}]}
            lines={[{y: r.floor, label: `expected floor ${db(r.floor)}`, lift: 18}]}
            alt={`${Q_N}-point spectrum. Signal to noise is ${db(r.sinad)} dB and the expected floor is ${db(r.floor)} dBFS per bin.`}
          />
        </>
      }
      numbers={[
        {label: 'SNR measured', value: r.silent ? 'no signal' : db(r.sinad), unit: r.silent ? undefined : 'dB', main: true},
        {label: '6.02N + 1.76, at this level', value: db(r.expected), unit: 'dB'},
        {label: 'Largest spur', value: r.silent ? 'none' : db(r.spur), unit: r.silent ? undefined : 'dBFS'},
        {label: 'Offset', value: num(r.dcLsb, 2), unit: 'LSB', main: s.rounding === 'floor'},
        {label: 'Swing', value: r.amp >= 100 ? num(r.amp, 0) : num(r.amp, 2), unit: 'LSB peak'},
        {label: 'Clipped', value: num(r.clipped * 100, 1), unit: '%'},
      ]}
      controls={
        <>
          <Knob label="Word length" unit="bits" value={s.bits} min={2} max={16} step={1} onChange={(bits) => set({bits})} />
          <Knob label="Level of the sine" unit="dBFS" value={s.level} min={-100} max={6} step={0.5} onChange={(level) => set({level})} />
          <Choice label="Rounding" options={OPTIONS} value={s.rounding} onChange={(rounding) => set({rounding})} />
        </>
      }
      how={
        <>
          <p>
            {Q_N} samples with a whole number of cycles, rounded, then an FFT without a window. Everything outside the tone's bin and 0 Hz counts as noise. 0 dBFS is a sine whose peak is 2^(N−1) steps.
          </p>
          <p>
            A rounding error spread evenly over one step has a power of 1/12 step². Divide the power of a full-scale sine by it and you get <code>1.5 · 4^N</code>, which is 6.02N + 1.76 dB. An FFT spreads that noise over N/2 bins, so each bin is lower by <code>10 · log10({Q_N / 2})</code> = 33.1 dB. There is no other noise here; a real converter has more, and it is usually larger.
          </p>
        </>
      }
    />
  );
}
