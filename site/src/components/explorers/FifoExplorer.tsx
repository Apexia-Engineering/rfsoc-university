// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A FIFO between a bursty writer and a steady reader: how deep, and when depth does not help.
import React from 'react';
import {count, num} from '@site/src/lib/dsp/common.ts';
import {BURSTS, judgeFifo, runFifo, type FifoState} from '@site/src/lib/dsp/fifo.ts';
import Chart from './Chart';
import {Explorer, Knob, useSettings, type Preset} from './ui';

const BASE: FifoState = {write: 300, read: 200, burst: 1000, gap: 800, depth: 512};
const PRESETS: Preset<FifoState>[] = [
  {name: 'Sized with room', set: BASE},
  {name: 'Too shallow', set: {...BASE, depth: 256}},
  {name: 'Reader too slow', set: {...BASE, read: 150, depth: 2048}},
  {name: 'Just balanced', set: {...BASE, gap: 510}},
  {name: 'Far too deep', set: {...BASE, depth: 8192}},
];
const DEPTHS = Array.from({length: 11}, (_, i) => 2 ** (i + 4));

export default function FifoExplorer({start}: {start?: Partial<FifoState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const r = runFifo(s);
  const top = Math.max(s.depth, r.peak) * 1.12;
  const end = r.t[r.t.length - 1];
  return (
    <Explorer
      title="How deep does this FIFO need to be?"
      lead="The writer sends bursts, the reader takes samples at a steady rate. Watch whether the fill comes back to zero between bursts."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeFifo(s)}
      picture={
        <Chart
          height={230}
          x={{label: `Time, µs (${BURSTS} bursts)`, min: 0, max: end}}
          y={{label: 'Samples in the FIFO', min: 0, max: top}}
          bands={Array.from({length: BURSTS}, (_, i) => ({x0: (i * (s.burst + s.gap)) / s.write, x1: (i * (s.burst + s.gap) + s.burst) / s.write, label: i === 0 ? 'burst' : undefined}))}
          lines={[{y: s.depth, label: `depth ${count(s.depth)}`, below: true}]}
          traces={[{y: r.level, x: r.t, tone: 'main', thick: true}]}
          alt={`Fill of the FIFO over ${BURSTS} bursts. It peaks at ${count(r.peak)} of ${count(s.depth)} and ${r.lost ? `loses ${count(r.lost)} samples` : 'loses nothing'}.`}
        />
      }
      numbers={[
        {label: 'Deepest fill', value: count(r.peak), unit: `of ${count(s.depth)}`, main: true},
        {label: 'One burst needs', value: count(r.needed), unit: 'places'},
        {label: 'Samples lost', value: count(r.lost), main: r.lost > 0},
        {label: 'Written on average', value: num(r.average, 1), unit: 'MS/s'},
        {label: 'Reader finds it empty', value: num(r.idle * 100, 0), unit: '% of the time'},
        {label: 'Delay when full', value: num(r.latency, 2), unit: 'µs'},
      ]}
      controls={
        <>
          <Knob label="Write rate in a burst" unit="MS/s" value={s.write} min={10} max={600} step={1} onChange={(write) => set({write})} />
          <Knob label="Read rate" unit="MS/s" value={s.read} min={10} max={600} step={1} onChange={(read) => set({read})} />
          <Knob label="Burst length" unit="samples" value={s.burst} min={16} max={4096} step={1} onChange={(burst) => set({burst})} />
          <Knob label="Gap, at the write rate" unit="samples" value={s.gap} min={0} max={4096} step={1} onChange={(gap) => set({gap})} />
          <Knob label="FIFO depth" unit="samples" value={s.depth} list={DEPTHS} show={count} onChange={(depth) => set({depth})} />
        </>
      }
      how={
        <>
          <p>
            During a burst the FIFO gains <code>write − read</code> samples per second, so one burst needs <code>burst · (1 − read / write)</code> places. Between bursts it drains at the read rate. That only works if the average write rate, <code>write · burst / (burst + gap)</code>, is below the read rate.
          </p>
          <p>
            Counted sample by sample, with the reader taking a sample whenever one is there. Left out: the few clocks that the full and empty flags need to cross clock domains, and readers that pause, such as a memory controller during a refresh. Add both to the depth.
          </p>
        </>
      }
    />
  );
}
