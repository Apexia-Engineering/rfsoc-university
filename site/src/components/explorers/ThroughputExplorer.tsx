// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// From converter rate to bits per second, against what each link on the way can carry.
import React from 'react';
import {DECIMATIONS} from '@site/src/lib/dsp/alias.ts';
import {num} from '@site/src/lib/dsp/common.ts';
import {PATHS, judgeThroughput, throughput, type Link, type Path, type ThroughputState} from '@site/src/lib/dsp/throughput.ts';
import {Choice, Explorer, Knob, styles, useSettings, useWidth, type Preset} from './ui';

const BASE: ThroughputState = {rate: 4915.2, bits: 16, iq: true, decim: 2, channels: 1, clock: 307.2, width: 256, path: 'pl'};
const PRESETS: Preset<ThroughputState>[] = [
  {name: 'One base overlay channel', set: BASE},
  {name: 'The same through one PS port', set: {...BASE, path: 'ps'}},
  {name: 'Four channels to DDR', set: {...BASE, channels: 4, width: 1024}},
  {name: 'Four channels, decimate by 8', set: {...BASE, channels: 4, decim: 8}},
  {name: 'Fill a 100G link', set: {...BASE, decim: 8, channels: 5, width: 512, path: 'eth'}},
];
const PATH_OPTIONS = (Object.keys(PATHS) as Path[]).map((k) => [k, PATHS[k]] as const);
const WIDTHS = [32, 64, 128, 256, 512, 1024, 2048];
const SCALE = 1.5; // the bars run to 150 % of a link's peak

function Meter({link, need}: {link: Link; need: number}): React.ReactElement {
  const [ref, w] = useWidth();
  const load = need / link.peak;
  const x = (v: number) => (Math.min(v, SCALE) / SCALE) * w;
  return (
    <li className={styles.meter} data-used={link.used}>
      <span className={styles.meterName}>
        {link.used ? <strong>{link.name}</strong> : link.name}{' '}
        <small>
          {link.detail}, {num(link.peak, 1)} Gb/s{link.used ? '' : ', not on this path'}
        </small>
      </span>
      <span className={styles.meterLoad}>{load > 9.99 ? 'over 999' : num(load * 100, 0)} %</span>
      <div ref={ref} className={styles.meterBar}>
        <svg width={w} height={16} viewBox={`0 0 ${w} 16`} aria-hidden="true">
          <rect className={styles.band} width={x(1)} height={12} y={2} />
          <g className={link.used ? styles.t_main : styles.t_ref}>
            <rect width={Math.max(x(load), 2)} height={8} y={4} rx={1} fill="currentColor" opacity={link.used ? 1 : 0.5} />
          </g>
          {link.plan < 1 && <line className={styles.limit} x1={x(link.plan)} x2={x(link.plan)} y1={0} y2={16} />}
          <line className={styles.edgeLine} x1={x(1)} x2={x(1)} y1={0} y2={16} />
        </svg>
      </div>
    </li>
  );
}

export default function ThroughputExplorer({start}: {start?: Partial<ThroughputState>}): React.ReactElement {
  const [s, set] = useSettings(BASE, start);
  const t = throughput(s);
  return (
    <Explorer
      title="Will the data fit?"
      lead="A converter never waits. Work out the bits per second before you draw the block diagram, then see which link gives way first."
      state={s}
      set={set}
      presets={PRESETS}
      call={judgeThroughput(s)}
      picture={
        <>
          <p className={styles.pictureTitle}>
            {num(t.need, 1)} Gb/s, as a share of what each link can carry
          </p>
          <ul className={styles.meters}>
            {t.links.map((l) => (
              <Meter key={l.key} link={l} need={t.need} />
            ))}
          </ul>
          <p className={styles.keyNote}>Solid line: the peak. Dotted line: what to plan for.</p>
        </>
      }
      numbers={[
        {label: 'Data rate', value: num(t.need, 1), unit: 'Gb/s', main: true},
        {label: 'In bytes', value: num(t.perSecond, 2), unit: 'GB/s'},
        {label: 'Samples per clock', value: num(t.samplesPerClock, 2), unit: 'per channel'},
        {label: 'Stream must be at least', value: String(Math.ceil(t.minWidth - 1e-9)), unit: 'bits wide'},
        {label: '4 GB of memory lasts', value: t.fill4GB >= 10 ? num(t.fill4GB, 0) : num(t.fill4GB, 2), unit: 's', main: true},
      ]}
      controls={
        <>
          <Knob label="Converter rate" unit="MSPS" value={s.rate} min={100} max={5000} step={0.1} onChange={(rate) => set({rate})} />
          <Knob label="Decimation" unit="x" value={s.decim} list={DECIMATIONS} onChange={(decim) => set({decim})} />
          <Knob label="Channels" value={s.channels} min={1} max={16} step={1} onChange={(channels) => set({channels})} />
          <Knob label="Bits kept per value" unit="bits" value={s.bits} min={2} max={16} step={1} onChange={(bits) => set({bits})} />
          <Knob label="Fabric clock" unit="MHz" value={s.clock} min={50} max={600} step={0.1} onChange={(clock) => set({clock})} />
          <Knob label="Stream width" unit="bits" value={s.width} list={WIDTHS} onChange={(width) => set({width})} />
          <Choice
            label="Samples"
            options={[
              ['iq', 'I/Q, two values'],
              ['real', 'Real, one value'],
            ]}
            value={s.iq ? 'iq' : 'real'}
            onChange={(k) => set({iq: k === 'iq'})}
          />
          <Choice label="Where the data goes" options={PATH_OPTIONS} value={s.path} onChange={(path) => set({path})} />
        </>
      }
      how={
        <>
          <p>
            <code>bits/s = rate / decimation · values per sample · bits · channels</code>. A link's peak is its width times its clock. Both memories of the RFSoC 4x2 are 64 bits at 2400 MT/s in its PYNQ base design, 153.6 Gb/s. A PS port is 128 bits wide and its clock stops at 333 MHz (DS926). Ethernet carries 8192 bytes of payload in frames of 8258 on the wire, gap included.
          </p>
          <p>
            The planning shares, 60 to 95 %, are rules of thumb: a DDR memory loses time to refresh and to turning the bus around, and the PS memory also serves Linux. Reading the data back while you write needs the same rate again. Measure your own design before you rely on any of them.
          </p>
        </>
      }
    />
  );
}
