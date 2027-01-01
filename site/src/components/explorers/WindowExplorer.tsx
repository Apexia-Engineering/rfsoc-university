// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Two tones through one window: leakage, scalloping and when two signals look like one.
import React from 'react';
import {num} from '@site/src/lib/dsp/common.ts';
import {WINDOWS, WIN_N, enbw, judgeWindow, scallopingDb, twoTones, windowNumbers, type WindowName, type WindowState} from '@site/src/lib/dsp/windows.ts';
import Chart from './Chart';
import {Choice, Explorer, Knob, useSettings, type Preset} from './ui';

const BASE: WindowState = {win: 'hann', offset: 0.2, spacing: 12, level2: -60};
const PRESETS: Preset<WindowState>[] = [
  {name: 'Hann, weak neighbour', set: BASE},
  {name: 'Same, no window', set: {...BASE, win: 'rect'}},
  {name: 'No window, on the bin', set: {win: 'rect', offset: 0, spacing: 12, level2: -60}},
  {name: 'Between two bins', set: {win: 'rect', offset: 0.5, spacing: 20, level2: -10}},
  {name: 'Too close', set: {win: 'bh4', offset: 0, spacing: 2, level2: -3}},
];
const OPTIONS = (Object.keys(WINDOWS) as WindowName[]).map((k) => [k, WINDOWS[k].name] as const);

export default function WindowExplorer({start}: {start?: Partial<WindowState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const p = twoTones(s);
  const n = windowNumbers(s);
  const x0 = p.lo - 100;
  return (
    <Explorer
      title="What does the window do?"
      lead="Two tones, one strong and one weak. Change the window and the spacing until you lose the weak one, and notice what the picture looks like just before."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeWindow(s)}
      picture={
        <Chart
          height={250}
          x={{label: 'Bins from the strong tone', min: x0, max: p.hi - 100}}
          y={{label: 'dBFS', min: -130, max: 8, ticks: [0, -20, -40, -60, -80, -100, -120]}}
          traces={[
            {name: 'Zero-padded: the shape between the bins', y: p.fine, x0, dx: 1 / p.pad, tone: 'ref'},
            {name: 'What the FFT shows', y: p.bins, x0, dx: 1, tone: 'main', thick: true},
            {y: p.bins, x0, dx: 1, tone: 'main', style: 'dots'},
          ]}
          flags={[
            {x: p.b1 - 100, y: 0, label: 'tone 1', tone: 'blue', hollow: true},
            {x: p.b2 - 100, y: s.level2, label: 'tone 2', tone: 'blue', hollow: true},
          ]}
          alt={`Spectrum of two tones ${num(s.spacing, 1)} bins apart with a ${WINDOWS[s.win].name} window. Tone 2 should read ${num(n.reads2, 1)} dB and the leakage there is ${num(Math.max(n.leak, -200), 1)} dB.`}
        />
      }
      numbers={[
        {label: 'Tone 1 reads', value: num(n.reads1, 2), unit: 'dBFS', main: true},
        {label: 'Tone 2 should read', value: num(n.reads2, 1), unit: 'dBFS'},
        {label: 'Leakage in its bin', value: n.leak < -200 ? 'none' : num(n.leak, 1), unit: n.leak < -200 ? undefined : 'dBFS', main: true},
        {label: 'Worst scalloping', value: num(scallopingDb(s.win), 2), unit: 'dB'},
        {label: 'Noise bandwidth', value: num(enbw(s.win), 2), unit: 'bins'},
        {label: 'Tones merge below', value: num(WINDOWS[s.win].merge, 2), unit: 'bins'},
      ]}
      controls={
        <>
          <Choice label="Window" options={OPTIONS} value={s.win} onChange={(win) => set({win})} />
          <Knob label="Tone 1, distance from its bin" unit="bins" value={s.offset} min={0} max={0.5} step={0.01} onChange={(offset) => set({offset})} />
          <Knob label="Spacing of tone 2" unit="bins" value={s.spacing} min={1} max={40} step={0.1} onChange={(spacing) => set({spacing})} />
          <Knob label="Level of tone 2" unit="dBFS" value={s.level2} min={-110} max={0} step={1} onChange={(level2) => set({level2})} />
        </>
      }
      how={
        <>
          <p>
            Both tones are computed without noise, multiplied by a {WIN_N}-point window and put through an FFT. The thin curve is the same data with zeros appended, which shows the spectrum between the bins. Zero padding draws the curve more finely. It does not help to separate two tones.
          </p>
          <p>
            Scalloping is the loss of a tone half way between two bins. The leakage is the level of tone 1 alone in the bin where tone 2 is read. The hollow circles mark the true levels. Tones merge when they are closer than the main lobe is wide, 6 dB down.
          </p>
        </>
      }
    />
  );
}
