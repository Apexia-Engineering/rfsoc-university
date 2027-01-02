// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A polyphase filter bank: how channels overlap, and how far a strong signal leaks.
import React from 'react';
import {channelizerNumbers, judgeChannelizer, toneInChannels, type ChannelizerState} from '@site/src/lib/dsp/channelizer.ts';
import {count, num} from '@site/src/lib/dsp/common.ts';
import Chart from './Chart';
import {Explorer, Knob, styles, useSettings, type Preset} from './ui';

const BASE: ChannelizerState = {channels: 64, taps: 8, tone: 0.2, rate: 2457.6};
const PRESETS: Preset<ChannelizerState>[] = [
  {name: '8 taps per channel', set: BASE},
  {name: 'Plain FFT', set: {...BASE, taps: 1}},
  {name: '4 taps per channel', set: {...BASE, taps: 4}},
  {name: 'Tone on a channel edge', set: {...BASE, tone: 0.5}},
];
const CHANNELS = Array.from({length: 10}, (_, i) => 2 ** (i + 3));
const SPAN = 3;
const POINTS = 480;

export default function ChannelizerExplorer({start}: {start?: Partial<ChannelizerState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const n = channelizerNumbers(s);
  const grid = Array.from({length: POINTS + 1}, (_, i) => -SPAN + (2 * SPAN * i) / POINTS);
  const own = grid.map((d) => Math.max(n.response(d), -150));
  // Neighbours are the same curve, one channel over. The grid has a whole number of points per channel.
  const shift = POINTS / (2 * SPAN);
  const moved = (k: number) => grid.map((d, i) => own[i - k * shift] ?? Math.max(n.response(d - k), -150));
  const tones = toneInChannels(s);
  const spacing = n.spacing >= 1 ? [num(n.spacing, 2), 'MHz'] : [num(n.spacing * 1000, 1), 'kHz'];
  return (
    <Explorer
      title="How well do the channels keep apart?"
      lead="A channelizer splits a wide band into narrow ones. Each channel hears a little of its neighbours. See how much, and where one tone shows up twice."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeChannelizer(s)}
      picture={
        <>
          <Chart
            height={220}
            x={{label: 'Frequency, in channels', min: -SPAN, max: SPAN, ticks: [-3, -2, -1, 0, 1, 2, 3]}}
            y={{label: 'Gain, dB', min: -110, max: 8, ticks: [0, -20, -40, -60, -80, -100]}}
            bands={[{x0: -0.5, x1: 0.5}]}
            traces={[
              {name: 'Its neighbours', y: moved(-1), x: grid, tone: 'ref', dash: true},
              {y: moved(1), x: grid, tone: 'ref', dash: true},
              {name: 'Channel 0', y: own, x: grid, tone: 'main', thick: true},
            ]}
            flags={[{x: s.tone, y: 0, label: 'tone', tone: 'blue', hollow: true}]}
            alt={`Response of channel 0 and its neighbours. They cross at ${num(n.edge, 1)} dB, and beyond one channel the leakage is ${num(n.leak, 0)} dB or less.`}
          />
          <p className={styles.pictureTitle}>What each channel reads for the tone</p>
          <Chart
            height={140}
            x={{label: 'Channel', min: -4.5, max: 4.5, ticks: tones.map((v) => v.channel)}}
            y={{label: 'dB', min: -110, max: 12, ticks: [0, -50, -100]}}
            traces={[{y: tones.map((v) => v.db), x: tones.map((v) => v.channel), tone: 'blue', style: 'stem', thick: true}]}
            flags={tones.filter((v) => v.db > -40).map((v) => ({x: v.channel, y: v.db, label: num(v.db, 1), tone: 'blue', bare: true}))}
            alt={`Level of the tone in channels −4 to 4: ${tones.map((v) => num(v.db, 0)).join(', ')} dB.`}
          />
        </>
      }
      numbers={[
        {label: 'Level at the channel edge', value: num(n.edge, 1), unit: 'dB', main: true},
        {label: 'Leakage past one channel', value: num(n.leak, 0), unit: 'dB', main: true},
        {label: 'Flat within 1 dB', value: num(n.flat * 100, 0), unit: '% of a channel'},
        {label: 'Channel spacing', value: spacing[0], unit: spacing[1]},
        {label: 'Coefficients to store', value: count(n.coefficients)},
      ]}
      controls={
        <>
          <Knob label="Taps per channel" value={s.taps} min={1} max={16} step={1} onChange={(taps) => set({taps})} />
          <Knob label="Channels" value={s.channels} list={CHANNELS} show={count} onChange={(channels) => set({channels})} />
          <Knob label="Tone, from the channel centre" unit="channels" value={s.tone} min={0} max={1} step={0.01} onChange={(tone) => set({tone})} />
          <Knob label="Input rate, I/Q" unit="MSPS" value={s.rate} min={50} max={5000} step={0.1} onChange={(rate) => set({rate})} />
        </>
      }
      how={
        <>
          <p>
            The prototype filter is a sinc one channel wide with a Hamming window, <code>channels · taps</code> long. With one tap per channel there is no filter in front of the FFT, and the response is the plain FFT's. The shape depends on the taps, hardly on the number of channels.
          </p>
          <p>
            Neighbours cross 6 dB down on purpose, so that a signal on an edge keeps its power between the two. Each channel here runs at the channel spacing. The part of a neighbour that it still hears then folds into its own edge, which is why people oversample channels they want to use whole. Coefficient rounding is not modelled.
          </p>
        </>
      }
    />
  );
}
