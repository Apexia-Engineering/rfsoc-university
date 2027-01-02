// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Step an AXI4-Stream handshake clock by clock. The learner decides when the sink is ready.
import React, {useState} from 'react';
import {SOURCES, axisNumbers, hex, judgeAxis, runAxis, stepAxis, violations, type AxisState, type SourceMode} from '@site/src/lib/dsp/axis.ts';
import {num} from '@site/src/lib/dsp/common.ts';
import {Choice, Explorer, styles, useWidth, type Preset} from './ui';

type Bit = 0 | 1;
type Settings = {pattern: Bit[]; mode: SourceMode};
const BASE: Settings = {pattern: [1, 1, 0, 0, 1, 1, 1, 0], mode: 'steady'};
const PRESETS: Preset<Settings>[] = [
  {name: 'Normal stalls', set: BASE},
  {name: 'Never stalled', set: {...BASE, pattern: [1, 1, 1, 1, 1, 1, 1, 1]}},
  {name: 'A source that cannot wait', set: {...BASE, mode: 'free'}},
  {name: 'Valid taken back', set: {...BASE, mode: 'drops'}},
  {name: 'Stuck', set: {...BASE, pattern: [0, 0, 0, 0, 0, 0, 0, 0]}},
];
const MODES = (Object.keys(SOURCES) as SourceMode[]).map((k) => [k, SOURCES[k]] as const);
const FIRST = 16; // cycles shown at the start

function Waves({s}: {s: AxisState}): React.ReactElement {
  const [ref, w] = useWidth();
  const L = 58;
  const fits = Math.max(6, Math.floor((w - L - 6) / (w > 500 ? 37 : 29)));
  const cw = (w - L - 6) / fits;
  const from = Math.max(0, s.cycles.length - fits);
  const shown = s.cycles.slice(from);
  const bad = new Set(violations(s.cycles).map((v) => v.cycle));
  const rows = {clk: 26, valid: 60, ready: 92, data: 126, moved: 158};
  const x = (i: number) => L + i * cw;
  const clk = shown.map((_, i) => `${i ? 'L' : 'M'}${x(i)} ${rows.clk - 9}H${x(i) + cw / 2}V${rows.clk + 9}H${x(i + 1)}V${rows.clk - 9}`).join('');
  const level = (key: 'valid' | 'ready') => {
    const mid = rows[key];
    let d = '';
    shown.forEach((c, i) => {
      const y = c[key] ? mid - 9 : mid + 9;
      d += `${i ? 'V' : `M${x(0)} `}${y}H${x(i + 1)}`;
    });
    return d;
  };
  const H = 178;
  return (
    <div ref={ref}>
      <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={`Waveform of the last ${shown.length} clock cycles: ${shown.map((c, i) => `cycle ${from + i}, valid ${c.valid}, ready ${c.ready}${c.moved ? `, word ${hex(c.data)} moved` : ''}`).join('; ')}.`}>
        {(['clk', 'valid', 'ready', 'data', 'moved'] as const).map((k) => (
          <text key={k} className={styles.tick} x={2} y={rows[k] + 4}>
            {k === 'clk' ? 'clk' : k === 'moved' ? 'moved' : `t${k}`}
          </text>
        ))}
        {shown.map((c, i) => (
          <g key={from + i}>
            <text className={styles.tick} x={x(i) + cw / 2} y={10} textAnchor="middle">
              {from + i}
            </text>
            <line className={styles.grid} x1={x(i)} x2={x(i)} y1={14} y2={H - 8} />
          </g>
        ))}
        {shown.length > 0 && (
          <>
            <path className={styles.wave} d={clk} opacity={0.55} />
            <path className={styles.wave} d={level('valid')} />
            <path className={`${styles.wave} ${styles.waveAccent}`} d={level('ready')} />
          </>
        )}
        {shown.map((c, i) => (
          <g key={`d${from + i}`}>
            {c.valid === 1 && <rect className={`${styles.busCell} ${c.moved ? styles.busMoved : ''}`} x={x(i) + 1.5} y={rows.data - 10} width={cw - 3} height={20} />}
            {bad.has(from + i) && <rect className={`${styles.busCell} ${styles.busBad}`} x={x(i) + 1.5} y={rows[c.valid ? 'data' : 'valid'] - 12} width={cw - 3} height={24} />}
            {c.valid === 1 ? (
              <text className={styles.flag} x={x(i) + cw / 2} y={rows.data + 4} textAnchor="middle">
                {hex(c.data)}
              </text>
            ) : (
              <line className={styles.grid} x1={x(i) + 3} x2={x(i + 1) - 3} y1={rows.data} y2={rows.data} />
            )}
            {c.moved && <circle className={styles.moved} cx={x(i) + cw / 2} cy={rows.moved} r={4.5} />}
          </g>
        ))}
      </svg>
    </div>
  );
}

export default function AxisExplorer({start}: {start?: Partial<Settings>}): React.ReactElement {
  const first = {...BASE, ...start};
  const [s, setS] = useState<Settings>(first);
  const [run, setRun] = useState<AxisState>(() => runAxis(first.pattern, first.mode, FIRST));
  const n = axisNumbers(run.cycles);

  // A new source or a new situation starts again. A changed ready pattern only counts from now on.
  const restart = (patch: Partial<Settings>) => {
    const next = {...s, ...patch};
    setS(next);
    setRun(runAxis(next.pattern, next.mode, FIRST));
  };
  const clock = (times: number) =>
    setRun((r) => {
      let v = r;
      for (let i = 0; i < times; i++) v = stepAxis(v, s.pattern[v.cycles.length % s.pattern.length], s.mode);
      return v;
    });
  const next = run.cycles.length % s.pattern.length;
  const last = n.got.slice(-8);
  return (
    <Explorer
      title="When does a word move?"
      lead="You are the sink. Set when you are ready, step the clock, and check that no word is lost and none arrives twice."
      state={s}
      set={restart}
      presets={PRESETS}
      call={judgeAxis(run.cycles)}
      picture={<Waves s={run} />}
      numbers={[
        {label: 'Words moved', value: String(n.beats), unit: `in ${run.cycles.length} clocks`, main: true},
        {label: 'Throughput', value: num(n.throughput * 100, 0), unit: '%'},
        {label: 'Stalled', value: String(n.stalls), unit: 'clocks'},
        {label: 'Words missing', value: String(n.missing), main: n.missing > 0},
        {label: 'Received last', value: last.length ? last.map(hex).join(' ') : 'nothing', long: true},
      ]}
      controls={
        <>
          <div className={styles.wide}>
            <div className={styles.actions}>
              <button type="button" className={`${styles.action} ${styles.go}`} onClick={() => clock(1)}>
                One clock
              </button>
              <button type="button" className={styles.action} onClick={() => clock(8)}>
                Eight clocks
              </button>
              <button type="button" className={styles.action} onClick={() => setRun(runAxis(s.pattern, s.mode, 0))}>
                Start from zero
              </button>
            </div>
          </div>
          <fieldset className={styles.choice}>
            <legend>Your ready, clock by clock. It repeats</legend>
            <div>
              {s.pattern.map((v, i) => (
                <button
                  key={i}
                  type="button"
                  className={`${styles.toggle} ${i === next ? styles.toggleNext : ''}`}
                  aria-pressed={v === 1}
                  aria-label={`Ready at position ${i}${i === next ? ', next clock' : ''}`}
                  onClick={() => setS({...s, pattern: s.pattern.map((b, j) => (j === i ? ((1 - b) as Bit) : b))})}>
                  {v}
                </button>
              ))}
            </div>
          </fieldset>
          <Choice label="Source" options={MODES} value={s.mode} onChange={(mode) => restart({mode})} />
        </>
      }
      how={
        <>
          <p>
            A word moves at the rising edge that ends a cycle in which <code>tvalid</code> and <code>tready</code> are both high. Once the source raises <code>tvalid</code>, it must hold <code>tvalid</code> and <code>tdata</code> until that happens. The sink may change <code>tready</code> at any time. The source must not wait for <code>tready</code> before it raises <code>tvalid</code>, or both can wait for ever. An RF-ADC is a source that cannot wait: the converter IP has a <code>tready</code> input and does not use it (PG269).
          </p>
          <p>
            The data is a counter, in hexadecimal. That is also the best test pattern on a real board: a missing or repeated word is easy to see. Cycle k runs from rising edge k to the next. <code>tlast</code> and <code>tkeep</code> follow the same rule as the data and are not drawn.
          </p>
        </>
      }
    />
  );
}
