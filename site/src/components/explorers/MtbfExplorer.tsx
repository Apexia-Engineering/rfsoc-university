// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// How long a synchronizer runs before it lets an undecided value through.
import React from 'react';
import {num, short} from '@site/src/lib/dsp/common.ts';
import {YEAR_S, judgeMtbf, mtbfLog10, settleNs, timeWords, type MtbfState} from '@site/src/lib/dsp/timing.ts';
import Chart, {type Flag, type Trace} from './Chart';
import {Explorer, Knob, useSettings, type Preset} from './ui';

const BASE: MtbfState = {fclk: 300, fdata: 10, tau: 50, t0: 100, stages: 2, lost: 0.5};
const PRESETS: Preset<MtbfState>[] = [
  {name: '300 MHz, two flip-flops', set: BASE},
  {name: 'Same circuit, 600 MHz', set: {...BASE, fclk: 600}},
  {name: 'And a third flip-flop', set: {...BASE, fclk: 600, stages: 3}},
  {name: 'Flip-flops far apart', set: {...BASE, fclk: 400, lost: 1.9}},
  {name: 'No synchronizer', set: {...BASE, stages: 1}},
];
const F = Array.from({length: 76}, (_, i) => 50 + i * 10);
const LOG_YEAR = Math.log10(YEAR_S);
const LO = -12;
const HI = 36;

export default function MtbfExplorer({start}: {start?: Partial<MtbfState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const log = mtbfLog10(s);
  const settle = settleNs(s);
  const others = [1, 2, 3, 4, 5].filter((n) => n !== s.stages);
  const curve = (stages: number) => F.map((fclk) => mtbfLog10({...s, fclk, stages}));
  const traces: Trace[] = [
    ...others.map((n): Trace => ({y: curve(n), x: F, tone: 'ref', dash: true})),
    {y: curve(s.stages), x: F, tone: 'main', thick: true},
  ];
  // Name each curve where it leaves the top of the picture, or at its right end.
  const names: Flag[] = others.flatMap((n) => {
    const y = curve(n);
    const i = y.findIndex((v) => v < HI - 3);
    return i < 0 || n === 1 ? [] : [{x: F[i], y: y[i], label: `${n} FF`, tone: 'ref' as const, bare: true}];
  });
  return (
    <Explorer
      title="How long until this synchronizer fails?"
      lead="Every synchronizer fails some day. The question is whether that is next Tuesday or after the sun has gone out. The answer changes very fast."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeMtbf(s)}
      picture={
        <Chart
          height={250}
          x={{label: 'Clock of the receiving side, MHz', min: 50, max: 800, ticks: [100, 200, 300, 400, 500, 600, 700, 800]}}
          y={{label: 'Mean time between failures', min: LO, max: HI, ticks: [-6, 0, LOG_YEAR, LOG_YEAR + 9, LOG_YEAR + 18, LOG_YEAR + 27], format: (v) => (v === -6 ? '1 µs' : v === 0 ? '1 s' : v === LOG_YEAR ? '1 yr' : v === LOG_YEAR + 9 ? '1e9 y' : v === LOG_YEAR + 18 ? '1e18 y' : '1e27 y')}}
          rows={[{y0: LOG_YEAR + 7, y1: HI}]}
          traces={traces}
          flags={[...names, {x: s.fclk, y: Math.min(Math.max(log, LO), HI), label: timeWords(log)}]}
          alt={`Mean time between failures against clock frequency for 1 to 5 flip-flops. With ${s.stages} at ${short(s.fclk)} MHz it is ${timeWords(log)}.`}
        />
      }
      numbers={[
        {label: 'Mean time between failures', value: timeWords(log), main: true, long: true},
        {label: 'Time left to settle', value: num(settle, 2), unit: 'ns'},
        {label: 'In units of tau', value: num((settle * 1000) / s.tau, 1)},
        {label: 'Each extra tau', value: 'x 2.7', unit: 'longer'},
        {label: 'Delay through it', value: `${s.stages} to ${s.stages + 1}`, unit: 'clocks'},
      ]}
      controls={
        <>
          <Knob label="Receiving clock" unit="MHz" value={s.fclk} min={50} max={800} step={1} onChange={(fclk) => set({fclk})} />
          <Knob label="Flip-flops in the chain" value={s.stages} min={1} max={5} step={1} onChange={(stages) => set({stages})} />
          <Knob label="Data changes" unit="M/s" value={s.fdata} min={0.001} max={300} log onChange={(fdata) => set({fdata})} />
          <Knob label="Lost per stage" unit="ns" value={s.lost} min={0.1} max={3} step={0.05} onChange={(lost) => set({lost})} />
          <Knob label="Tau, settling constant" unit="ps" value={s.tau} min={10} max={300} step={1} onChange={(tau) => set({tau})} />
          <Knob label="T0, risky window" unit="ps" value={s.t0} min={10} max={1000} step={10} onChange={(t0) => set({t0})} />
        </>
      }
      how={
        <>
          <p>
            <code>MTBF = exp(t / tau) / (T0 · f_clk · f_data)</code>. Here <code>t = (flip-flops − 1) · (1/f_clk − lost)</code> is the time the first flip-flop has to make up its mind before the last one passes the value on. “Lost” is clock-to-q, routing and setup between two of them.
          </p>
          <p>
            The dashed curves are for other numbers of flip-flops (FF). The shaded area is where a single crossing is safe even in a large fleet. Tau and T0 are example values: they belong to the process, voltage and temperature, and vendors often keep them inside their own tools. Ask Vivado with <code>report_synchronizer_mtbf</code>. What holds for any values is how steep the curve is.
          </p>
        </>
      }
    />
  );
}
