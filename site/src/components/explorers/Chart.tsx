// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A chart that redraws while a slider moves. It is drawn at its real pixel size, so the labels stay
// readable on a phone, and the axes stay where they are, so the eye can follow what changes.
// For figures that do not move, use <Plot>.
import React, {useId, useState} from 'react';
import {niceTicks} from '@site/src/components/Plot';
import {short} from '@site/src/lib/dsp/common.ts';
import {styles, useWidth} from './ui';

export type Tone = 'main' | 'ref' | 'blue' | 'amber';
export type Trace = {
  name?: string;
  y: ArrayLike<number | null>;
  /** Either x values, or a start and a step. */
  x?: ArrayLike<number>;
  x0?: number;
  dx?: number;
  style?: 'line' | 'step' | 'stem' | 'dots';
  tone: Tone;
  dash?: boolean;
  thick?: boolean;
  /** Where stems start. Left out: the bottom of the chart. */
  base?: number;
};
export type Flag = {x: number; y: number; label: string; tone?: Tone; hollow?: boolean; /** No dot, only the text. */ bare?: boolean; /** Text under the dot. */ below?: boolean};
type AxisSpec = {label: string; min: number; max: number; log?: boolean; ticks?: number[]; format?: (v: number) => string};

const MARGIN = {l: 42, r: 12, t: 24, b: 38};
const CHAR = 6.7; // width of one label character at 11 px

export default function Chart({
  x,
  y,
  traces,
  bands = [],
  rows = [],
  lines = [],
  flags = [],
  height = 220,
  alt,
}: {
  x: AxisSpec;
  y: AxisSpec;
  traces: Trace[];
  /** Shaded ranges on x. */
  bands?: {x0: number; x1: number; label?: string}[];
  /** Shaded ranges on y. */
  rows?: {y0: number; y1: number; label?: string}[];
  /** Horizontal lines. */
  lines?: {y: number; label?: string; below?: boolean; /** Extra room between line and label, when the data is noisy there. */ lift?: number}[];
  flags?: Flag[];
  height?: number;
  alt: string;
}): React.ReactElement {
  const clip = useId();
  const [ref, W] = useWidth();
  const [hover, setHover] = useState<{x: number; y: number; name?: string} | null>(null);
  const H = height;
  const fx = x.format ?? ((v: number) => short(v));
  const fy = y.format ?? ((v: number) => short(v));
  const yt = y.ticks ?? niceTicks(y.min, y.max, Math.max(3, Math.floor((H - MARGIN.t - MARGIN.b) / 32)));
  const M = {...MARGIN, l: Math.max(MARGIN.l, ...yt.map((v) => 8 + fy(v).length * CHAR)), b: x.ticks?.length === 0 ? 22 : MARGIN.b};
  const pw = Math.max(W - M.l - M.r, 40);
  const ph = H - M.t - M.b;
  const lx = (v: number) => (x.log ? Math.log10(v) : v);
  const X = (v: number) => M.l + ((lx(v) - lx(x.min)) / (lx(x.max) - lx(x.min))) * pw;
  const Y = (v: number) => M.t + ((y.max - v) / (y.max - y.min)) * ph;
  const xt = x.ticks ?? niceTicks(x.min, x.max, Math.max(3, Math.min(8, Math.floor(pw / 62))));
  const at = (t: Trace, i: number) => (t.x ? t.x[i] : (t.x0 ?? 0) + i * (t.dx ?? 1));
  const Yc = (v: number) => Math.min(Math.max(Y(v), -50), H + 50);

  const path = (t: Trace): string => {
    const n = t.y.length;
    let d = '';
    let pen = false;
    const put = (px: number, v: number) => {
      const py = Yc(v).toFixed(1);
      if (t.style === 'step' && pen) d += `H${px.toFixed(1)}V${py}`;
      else d += `${pen ? 'L' : 'M'}${px.toFixed(1)} ${py}`;
      pen = true;
    };
    if (n > 2.5 * pw && t.style !== 'step') {
      // More points than pixels: keep the lowest and the highest of each column.
      let col = -1;
      let lo = Infinity;
      let hi = -Infinity;
      const flush = () => {
        if (lo === Infinity) return;
        put(M.l + col, lo);
        if (hi !== lo) put(M.l + col, hi);
      };
      for (let i = 0; i < n; i++) {
        const v = t.y[i];
        if (v === null) continue;
        const c = Math.round(X(at(t, i)) - M.l);
        if (c !== col) {
          flush();
          col = c;
          lo = Infinity;
          hi = -Infinity;
        }
        lo = Math.min(lo, v);
        hi = Math.max(hi, v);
      }
      flush();
      return d;
    }
    for (let i = 0; i < n; i++) {
      const v = t.y[i];
      if (v === null || !Number.isFinite(v)) pen = false;
      else put(X(at(t, i)), v);
    }
    return d;
  };

  // Labels move up, then sideways, until they stand clear of each other.
  const boxes: [number, number, number, number][] = [];
  const placed = flags
    .filter((f) => f.x >= x.min - 1e-9 && f.x <= x.max + 1e-9)
    .map((f) => {
      const w = f.label.length * CHAR + 4;
      const px = X(f.x);
      const py = Math.min(Math.max(Y(f.y), M.t), H - M.b);
      const free = (bx: number, by: number) => boxes.every((b) => bx + w < b[0] || bx > b[0] + b[2] || by < b[1] - 11 || by - 11 > b[1]);
      const fit = (bx: number) => Math.min(Math.max(bx, M.l + 1), W - M.r - w);
      let best: [number, number] = [fit(px - w / 2), Math.max(py - 8, 10)];
      search: for (const up of f.below ? [-24] : [0, 13, 26, 39]) {
        for (const side of [-w / 2, 7, -w - 5]) {
          const c: [number, number] = [fit(px + side), side === -w / 2 ? py - 8 - up : py + 4 - up];
          if (c[1] >= 10 && free(c[0], c[1])) {
            best = c;
            break search;
          }
        }
      }
      boxes.push([best[0], best[1], w, 11]);
      return {...f, px, py, tx: best[0], ty: best[1]};
    });

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const mx = e.clientX - box.left;
    const my = e.clientY - box.top;
    if (mx < M.l || mx > W - M.r) return setHover(null);
    let best: typeof hover = null;
    let dist = Infinity;
    for (const t of traces) {
      const n = t.y.length;
      if (!n) continue;
      // x rises along every trace, so a binary search finds the nearest point
      let lo = 0;
      let hi = n - 1;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (X(at(t, mid)) < mx) lo = mid;
        else hi = mid;
      }
      for (const i of [lo, hi]) {
        const v = t.y[i];
        if (v === null) continue;
        const d = Math.hypot(X(at(t, i)) - mx, (Yc(v) - my) * 0.4);
        if (d < dist) {
          dist = d;
          best = {x: at(t, i), y: v, name: t.name};
        }
      }
    }
    setHover(best);
  };

  const named = traces.filter((t) => t.name);
  return (
    <div className={styles.chart}>
      <div ref={ref}>
        <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={alt} onPointerMove={onMove} onPointerLeave={() => setHover(null)}>
          <defs>
            <clipPath id={clip}>
              <rect x={M.l} y={M.t - 1} width={pw} height={ph + 2} />
            </clipPath>
          </defs>
          <g clipPath={`url(#${clip})`}>
            {bands.map((b, i) => (
              <rect key={i} className={styles.band} x={X(Math.max(b.x0, x.min))} y={M.t} width={Math.max(X(Math.min(b.x1, x.max)) - X(Math.max(b.x0, x.min)), 1)} height={ph} />
            ))}
            {rows.map((b, i) => (
              <rect key={i} className={styles.band} x={M.l} y={Y(b.y1)} width={pw} height={Math.max(Y(b.y0) - Y(b.y1), 1)} />
            ))}
          </g>
          {xt.map((v) => (
            <g key={`x${v}`}>
              <line className={styles.grid} x1={X(v)} x2={X(v)} y1={M.t} y2={H - M.b} />
              <text className={styles.tick} x={X(v)} y={H - M.b + 14} textAnchor={X(v) + (fx(v).length * CHAR) / 2 > W ? 'end' : 'middle'}>
                {fx(v)}
              </text>
            </g>
          ))}
          {yt.map((v) => (
            <g key={`y${v}`}>
              <line className={styles.grid} x1={M.l} x2={W - M.r} y1={Y(v)} y2={Y(v)} />
              <text className={styles.tick} x={M.l - 6} y={Y(v) + 4} textAnchor="end">
                {fy(v)}
              </text>
            </g>
          ))}
          <line className={styles.axis} x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} />
          <text className={styles.axisLabel} x={2} y={12}>
            {y.label}
          </text>
          {hover && (
            <text className={styles.readout} x={W - M.r} y={12} textAnchor="end">
              {named.length > 1 && hover.name ? `${hover.name}: ` : ''}
              {fx(hover.x)}, {short(hover.y, 2)}
            </text>
          )}
          <text className={styles.axisLabel} x={M.l + pw / 2} y={H - 6} textAnchor="middle">
            {x.label}
          </text>
          <g clipPath={`url(#${clip})`}>
            {traces.map((t, i) => {
              if (t.style === 'stem' || t.style === 'dots') {
                const base = Y(t.base ?? y.min);
                return (
                  <g key={i} className={styles[`t_${t.tone}`]}>
                    {Array.from({length: t.y.length}, (_, j) => {
                      const v = t.y[j];
                      if (v === null || v < y.min) return null;
                      const px = X(at(t, j)).toFixed(1);
                      return (
                        <React.Fragment key={j}>
                          {t.style === 'stem' && <line className={styles.stem} strokeWidth={t.thick ? 2.5 : 1.5} x1={px} x2={px} y1={base} y2={Y(v)} />}
                          {(t.style === 'dots' || t.y.length < 60) && <circle className={styles.point} cx={px} cy={Y(v)} r={t.style === 'dots' ? 2.4 : 3.2} />}
                        </React.Fragment>
                      );
                    })}
                  </g>
                );
              }
              return <path key={i} d={path(t)} fill="none" className={styles[`t_${t.tone}`]} stroke="currentColor" strokeWidth={t.thick ? 2.2 : 1.5} strokeDasharray={t.dash ? '5 4' : undefined} strokeLinejoin="round" />;
            })}
            {lines.map((l, i) => (
              <line key={i} className={styles.limit} x1={M.l} x2={W - M.r} y1={Y(l.y)} y2={Y(l.y)} />
            ))}
            {hover && <line className={styles.cross} x1={X(hover.x)} x2={X(hover.x)} y1={M.t} y2={H - M.b} />}
            {hover && <circle className={styles.hoverDot} cx={X(hover.x)} cy={Yc(hover.y)} r={4} />}
          </g>
          {bands.map((b, i) =>
            b.label ? (
              <text key={i} className={styles.note} x={X(Math.max(b.x0, x.min)) + 5} y={H - M.b - 6}>
                {b.label}
              </text>
            ) : null,
          )}
          {lines.map((l, i) =>
            l.label && l.y >= y.min && l.y <= y.max ? (
              <text key={i} className={styles.note} x={W - M.r - 4} y={Math.max(Y(l.y) + (l.below ? 13 : -5 - (l.lift ?? 0)), M.t + 9)} textAnchor="end">
                {l.label}
              </text>
            ) : null,
          )}
          {placed.map((f, i) => (
            <g key={i} className={styles[`t_${f.tone ?? 'main'}`]}>
              {!f.bare && <circle className={f.hollow ? styles.hollow : styles.point} cx={f.px} cy={f.py} r={4} />}
              <text className={styles.flag} x={f.tx} y={f.ty}>
                {f.label}
              </text>
            </g>
          ))}
        </svg>
      </div>
      {named.length > 1 && (
        <ul className={styles.legend}>
          {named.map((t) => (
            <li key={t.name} className={styles[`t_${t.tone}`]}>
              <svg width="20" height="8" aria-hidden="true">
                <line x1="0" x2="20" y1="4" y2="4" stroke="currentColor" strokeWidth={t.thick ? 2.6 : 2} strokeDasharray={t.dash ? '5 3' : undefined} />
              </svg>
              <span>{t.name}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
