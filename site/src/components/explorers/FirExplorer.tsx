// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A low-pass FIR filter: taps, cutoff and coefficient word length against the response.
import React from 'react';
import {num} from '@site/src/lib/dsp/common.ts';
import {KAISER_ATTEN, KAISER_BETA, firNumbers, judgeFir, type FirState} from '@site/src/lib/dsp/fir.ts';
import Chart from './Chart';
import {Explorer, Knob, styles, useSettings, type Preset} from './ui';

const BASE: FirState = {taps: 64, cutoff: 0.125, bits: 16};
const PRESETS: Preset<FirState>[] = [
  {name: '64 taps, 16 bits', set: BASE},
  {name: '8-bit coefficients', set: {...BASE, bits: 8}},
  {name: 'More taps instead', set: {taps: 200, cutoff: 0.125, bits: 8}},
  {name: 'Too few taps', set: {taps: 15, cutoff: 0.04, bits: 16}},
  {name: 'DSP48 coefficient, 18 bits', set: {...BASE, bits: 18}},
];

export default function FirExplorer({start}: {start?: Partial<FirState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const n = firNumbers(s);
  const top = 2 ** (s.bits - 1);
  const ok = n.stop < 0.5;
  return (
    <Explorer
      title="What limits this filter?"
      lead="Taps buy a narrow transition. Coefficient bits buy a deep stop band. Find out what happens when you pay for only one of them."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeFir(s)}
      picture={
        <>
          <Chart
            height={230}
            x={{label: 'Fraction of the sample rate', min: 0, max: 0.5}}
            y={{label: 'Gain, dB', min: -130, max: 8, ticks: [0, -20, -40, -60, -80, -100, -120]}}
            bands={n.pass > 0 ? [{x0: 0, x1: n.pass, label: 'pass'}] : []}
            lines={ok ? [{y: -n.atten, label: `stop band ${num(-n.atten, 0)} dB`}] : []}
            traces={[
              {name: 'Exact coefficients', y: n.ideal, x0: 0, dx: 1 / 4096, tone: 'ref', dash: true},
              {name: `Rounded to ${s.bits} bits`, y: n.quantized, x0: 0, dx: 1 / 4096, tone: 'main', thick: true},
            ]}
            alt={`Frequency response of a ${s.taps}-tap low-pass filter with ${s.bits}-bit coefficients. ${ok ? `The stop band is ${num(n.atten, 0)} dB down.` : 'It has no stop band.'}`}
          />
          <p className={styles.pictureTitle}>The rounded coefficients</p>
          <Chart
            height={110}
            x={{label: 'Tap', min: -0.5, max: s.taps - 0.5}}
            y={{label: '', min: -top * 0.35, max: top * 1.05, ticks: [0, top - 1]}}
            traces={[s.taps <= 100 ? {y: n.ints, tone: 'main', style: 'stem', base: 0} : {y: n.ints, tone: 'main'}]}
            alt={`The ${s.taps} coefficients as integers, of which ${n.zeros} round to zero.`}
          />
        </>
      }
      numbers={[
        {label: 'Stop band reached', value: ok ? num(n.atten, 1) : 'none', unit: ok ? 'dB' : undefined, main: true},
        {label: 'Stop band designed', value: ok ? num(n.attenIdeal, 1) : 'none', unit: ok ? 'dB' : undefined},
        {label: 'Transition width', value: num(n.width, 3), unit: 'fs'},
        {label: 'Taps rounded to zero', value: `${n.zeros} of ${s.taps}`},
        {label: 'Word growth, nothing lost', value: `${n.growth}`, unit: 'bits'},
        {label: 'Multipliers, symmetric', value: String(n.multipliers)},
        {label: 'Delay', value: num(n.delay, 1), unit: 'samples'},
      ]}
      controls={
        <>
          <Knob label="Taps" value={s.taps} min={5} max={256} step={1} onChange={(taps) => set({taps})} />
          <Knob label="Cutoff, the 6 dB point" unit="fs" value={s.cutoff} min={0.01} max={0.49} step={0.005} onChange={(cutoff) => set({cutoff})} />
          <Knob label="Coefficient word length" unit="bits" value={s.bits} min={4} max={18} step={1} onChange={(bits) => set({bits})} />
        </>
      }
      how={
        <>
          <p>
            A sinc with a Kaiser window, beta {KAISER_BETA}, which is good for {num(KAISER_ATTEN, 0)} dB. The transition is <code>(A − 7.95) / (14.36 · (taps − 1))</code> of the sample rate, so it depends on the taps and not on the cutoff. The coefficients are scaled so that the largest one fills the word, then rounded.
          </p>
          <p>
            Rounding puts an error of up to half a step on each coefficient. Its spectrum is flat, so it fills in the stop band. One more bit halves it: 6 dB. “Word growth” is how many bits the output needs on top of the input if nothing may overflow or be rounded. Data word length and output rounding are not modelled.
          </p>
        </>
      }
    />
  );
}
