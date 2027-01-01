// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// One path between two flip-flops, drawn to scale against the clock period.
import React from 'react';
import {num} from '@site/src/lib/dsp/common.ts';
import {judgeSlack, slack, type SlackState} from '@site/src/lib/dsp/timing.ts';
import {Explorer, Knob, styles, useSettings, useWidth, type Preset} from './ui';

const BASE: SlackState = {period: 3.255, tcq: 0.08, levels: 4, lut: 0.1, net: 0.35, setup: 0.03, skew: 0, uncertainty: 0.035};
const PRESETS: Preset<SlackState>[] = [
  {name: '307.2 MHz, 4 levels', set: BASE},
  {name: 'Too much logic', set: {...BASE, levels: 13, lut: 0.15, net: 0.15}},
  {name: 'Bad placement', set: {...BASE, levels: 2, net: 1.2}},
  {name: 'One register more', set: {...BASE, levels: 1}},
  {name: '800 MHz', set: {...BASE, period: 1.25, levels: 0}},
];

function TimingBar({s}: {s: SlackState}): React.ReactElement {
  const [ref, w] = useWidth();
  const r = slack(s);
  const capture = s.period + s.skew;
  const end = Math.max(r.data + s.setup + s.uncertainty, capture) * 1.03;
  const L = 8;
  const x = (t: number) => L + (Math.max(t, 0) / end) * (w - 2 * L);
  const segs: {kind: 'cell' | 'route' | 'fixed'; t0: number; t1: number}[] = [];
  let t = 0;
  const add = (kind: 'cell' | 'route' | 'fixed', d: number) => {
    segs.push({kind, t0: t, t1: t + d});
    t += d;
  };
  add('fixed', s.tcq);
  add('route', s.net);
  for (let i = 0; i < s.levels; i++) {
    add('cell', s.lut);
    add('route', s.net);
  }
  const arrive = t;
  add('fixed', s.setup + s.uncertainty);
  const need = t;
  const good = need <= capture;
  const gap = Math.abs(x(capture) - x(need));
  const H = 158;
  const step = [0.2, 0.5, 1, 2, 5].find((v) => end / v <= w / 52) ?? 10;
  return (
    <div ref={ref}>
      <svg
        width={w}
        height={H}
        viewBox={`0 0 ${w} ${H}`}
        role="img"
        aria-label={`Data leaves at the launch edge, arrives after ${num(r.data, 2)} ns and must be there by ${num(r.required, 2)} ns. Slack is ${num(r.slack, 3)} ns.`}>
        <text className={styles.tick} x={x(0)} y={12}>
          launch edge
        </text>
        <text className={styles.tick} x={Math.min(x(capture), w - 4)} y={12} textAnchor="end">
          capture edge
        </text>
        <line className={styles.edgeLine} x1={x(0)} x2={x(0)} y1={18} y2={104} />
        <line className={styles.edgeLine} x1={x(capture)} x2={x(capture)} y1={18} y2={104} />
        {segs.map((g, i) => (
          <rect key={i} className={styles[`seg_${g.kind}`]} x={x(g.t0)} y={30} width={Math.max(x(g.t1) - x(g.t0) - 1, 0.75)} height={30} />
        ))}
        <rect className={good ? styles.seg_ok : styles.seg_bad} x={Math.min(x(need), x(capture))} y={70} width={Math.max(gap, 1)} height={16} />
        <text className={styles.flag} x={Math.min(Math.max((x(need) + x(capture)) / 2, 62), w - 62)} y={101} textAnchor="middle">
          {good ? 'slack +' : 'late by '}
          {num(Math.abs(r.slack), 3)} ns
        </text>
        <line className={styles.axis} x1={L} x2={w - L} y1={112} y2={112} />
        {Array.from({length: Math.floor(end / step) + 1}, (_, i) => i * step).map((v) => (
          <g key={v}>
            <line className={styles.axis} x1={x(v)} x2={x(v)} y1={112} y2={117} />
            <text className={styles.tick} x={x(v)} y={130} textAnchor={v === 0 ? 'start' : x(v) > w - 24 ? 'end' : 'middle'}>
              {num(v, step < 1 ? 1 : 0)}
            </text>
          </g>
        ))}
        <text className={styles.axisLabel} x={w / 2} y={150} textAnchor="middle">
          ns after the launch edge. Data arrives at {num(arrive, 2)}
        </text>
      </svg>
        <ul className={styles.legend}>
          {(
            [
              ['fixed', 'Clock-to-q, setup and uncertainty'],
              ['cell', 'Logic'],
              ['route', 'Routing'],
            ] as const
          ).map(([k, name]) => (
            <li key={k}>
              <svg width="14" height="10" aria-hidden="true">
                <rect className={styles[`seg_${k}`]} width="14" height="10" />
              </svg>
              <span>{name}</span>
            </li>
          ))}
        </ul>
    </div>
  );
}

export default function SlackExplorer({start}: {start?: Partial<SlackState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const r = slack(s);
  return (
    <Explorer
      title="Does this path make it?"
      lead="Everything between two flip-flops has to fit in one clock period. See which part takes the room."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeSlack(s)}
      picture={<TimingBar s={s} />}
      numbers={[
        {label: 'Setup slack', value: num(r.slack, 3), unit: 'ns', main: true},
        {label: 'Fmax of this path', value: num(r.fmax, 0), unit: 'MHz', main: true},
        {label: 'Your clock', value: num(r.clock, 1), unit: 'MHz'},
        {label: 'Data path', value: num(r.data, 3), unit: 'ns'},
        {label: 'Logic', value: num(r.logic, 3), unit: `ns, ${num((1 - r.routeShare) * 100, 0)} %`},
        {label: 'Routing', value: num(r.route, 3), unit: `ns, ${num(r.routeShare * 100, 0)} %`},
      ]}
      controls={
        <>
          <Knob label="Clock period" unit="ns" value={s.period} min={1} max={10} step={0.005} onChange={(period) => set({period})} />
          <Knob label="Logic levels" value={s.levels} min={0} max={16} step={1} onChange={(levels) => set({levels})} />
          <Knob label="Delay of one level" unit="ns" value={s.lut} min={0.03} max={0.4} step={0.005} onChange={(lut) => set({lut})} />
          <Knob label="Delay of one net" unit="ns" value={s.net} min={0.05} max={1.5} step={0.01} onChange={(net) => set({net})} />
          <Knob label="Clock-to-q" unit="ns" value={s.tcq} min={0.03} max={0.5} step={0.005} onChange={(tcq) => set({tcq})} />
          <Knob label="Setup time" unit="ns" value={s.setup} min={0} max={0.5} step={0.005} onChange={(setup) => set({setup})} />
          <Knob label="Skew, capture minus launch" unit="ns" value={s.skew} min={-0.6} max={0.6} step={0.01} onChange={(skew) => set({skew})} />
          <Knob label="Clock uncertainty" unit="ns" value={s.uncertainty} min={0} max={0.5} step={0.005} onChange={(uncertainty) => set({uncertainty})} />
        </>
      }
      how={
        <>
          <p>
            <code>slack = period + skew − uncertainty − setup − (clock-to-q + logic + routing)</code>. A path through n levels of logic has n + 1 nets. <code>Fmax = 1 / (period − slack)</code>. A timing report uses the same terms, in the same order.
          </p>
          <p>
            The delays are round example numbers, not data sheet values. Take yours from the path in your own timing report. Real nets differ widely in one path, and hold time is a separate check that the clock period does not change. The clock tree limits of 775 and 667 MHz are from DS926, at 0.85 V.
          </p>
        </>
      }
    />
  );
}
