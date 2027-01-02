// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A data plot drawn from JSON, in the house style: settings strip on top, labelled axes, marks and
// limit lines, and a readout that follows the pointer. Lessons import the JSON that a script in the
// same folder generated (figures/make_figures.py), so every figure can be rebuilt.
import React, {useEffect, useId, useMemo, useRef, useState} from 'react';
import styles from './styles.module.css';

type Axis = {label: string; min?: number; max?: number; log?: boolean; ticks?: number[]};
export type Series = {
  name?: string;
  /** Either x values, or a start and a step. */
  x?: number[];
  x0?: number;
  dx?: number;
  y: (number | null)[];
  style?: 'line' | 'points' | 'stem' | 'step';
  dash?: boolean;
};
export type PlotData = {
  /** Settings strip: 'CF 1228.8 MHz · SPAN 2457.6 MHz · N 4096'. */
  settings?: string;
  x: Axis;
  y: Axis;
  series?: Series[];
  /** A labelled dot, or, with no y, a labelled vertical line. */
  marks?: {x: number; y?: number; label: string}[];
  /** Shaded ranges on x, such as a passband. */
  bands?: {x0: number; x1: number; label?: string}[];
  /** Horizontal limit lines. */
  lines?: {y: number; label?: string}[];
  /** A heat map instead of series: rows from y0 up, columns from x0. */
  heat?: {z: number[][]; x0: number; x1: number; y0: number; y1: number; zmin: number; zmax: number; label: string};
  aspect?: number;
};

const W = 720;
const M = {l: 62, r: 18, t: 16, b: 46};
const COLORS = ['var(--plot-1)', 'var(--plot-2)', 'var(--plot-3)', 'var(--plot-4)', 'var(--plot-5)', 'var(--plot-6)'];
const RAMP: [number, number, number][] = [
  [10, 7, 16],
  [106, 19, 69],
  [179, 24, 86],
  [255, 64, 129],
  [255, 228, 236],
];

const tidy = (v: number): string => {
  const a = Math.abs(v);
  if (v === 0) return '0';
  if (a >= 1e5 || a < 1e-3) return v.toExponential(0).replace('e+', 'e').replace('-', '−');
  return String(Number(v.toPrecision(6))).replace('-', '−');
};

export function niceTicks(lo: number, hi: number, n = 6): number[] {
  const span = hi - lo;
  if (!(span > 0)) return [lo];
  const raw = span / n;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) ?? 10 * mag;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
  return out;
}
const logTicks = (lo: number, hi: number): number[] => {
  const out: number[] = [];
  for (let e = Math.ceil(Math.log10(lo) - 1e-9); 10 ** e <= hi * (1 + 1e-9); e++) out.push(10 ** e);
  return out;
};

const xs = (s: Series): number[] => s.x ?? s.y.map((_, i) => (s.x0 ?? 0) + i * (s.dx ?? 1));

function extent(vals: (number | null)[]): [number, number] {
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of vals) {
    if (v === null || !Number.isFinite(v)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (lo === Infinity) return [0, 1];
  return lo === hi ? [lo - 1, hi + 1] : [lo, hi];
}

export default function Plot({data, alt, caption}: {data: PlotData; alt: string; caption?: React.ReactNode}): React.ReactElement {
  const H = Math.round(W / (data.aspect ?? 1.9));
  const clip = useId();
  const svgRef = useRef<SVGSVGElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<{x: number; y: number; s: number} | null>(null);
  const series = data.series ?? [];

  const {X, Y, xt, yt, inv, dom} = useMemo(() => {
    const h = data.heat;
    const [ax0, ax1] = h ? [h.x0, h.x1] : extent(series.flatMap(xs));
    const [ay0, ay1] = h ? [h.y0, h.y1] : extent(series.flatMap((s) => s.y));
    const pad = h ? 0 : (ay1 - ay0) * 0.06;
    const dx: [number, number] = [data.x.min ?? ax0, data.x.max ?? ax1];
    const dy: [number, number] = [data.y.min ?? (data.y.log ? ay0 : ay0 - pad), data.y.max ?? (data.y.log ? ay1 : ay1 + pad)];
    const f = (log?: boolean) => (log ? (v: number) => Math.log10(Math.max(v, 1e-300)) : (v: number) => v);
    const fx = f(data.x.log);
    const fy = f(data.y.log);
    const sx = (W - M.l - M.r) / (fx(dx[1]) - fx(dx[0]) || 1);
    const sy = (H - M.t - M.b) / (fy(dy[1]) - fy(dy[0]) || 1);
    return {
      X: (v: number) => M.l + (fx(v) - fx(dx[0])) * sx,
      Y: (v: number) => H - M.b - (fy(v) - fy(dy[0])) * sy,
      xt: data.x.ticks ?? (data.x.log ? logTicks(dx[0], dx[1]) : niceTicks(dx[0], dx[1], 7)),
      yt: data.y.ticks ?? (data.y.log ? logTicks(dy[0], dy[1]) : niceTicks(dy[0], dy[1], 6)),
      inv: (px: number) => {
        const t = (px - M.l) / sx + fx(dx[0]);
        return data.x.log ? 10 ** t : t;
      },
      dom: {dx, dy},
    };
  }, [data, H]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const h = data.heat;
    const cv = canvasRef.current;
    if (!h || !cv) return;
    const rows = h.z.length;
    const cols = h.z[0].length;
    cv.width = cols;
    cv.height = rows;
    const ctx = cv.getContext('2d');
    if (!ctx) return;
    const img = ctx.createImageData(cols, rows);
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const t = Math.min(Math.max((h.z[r][c] - h.zmin) / (h.zmax - h.zmin), 0), 1) * (RAMP.length - 1);
        const i = Math.min(Math.floor(t), RAMP.length - 2);
        const k = ((rows - 1 - r) * cols + c) * 4;
        for (let j = 0; j < 3; j++) img.data[k + j] = RAMP[i][j] + (RAMP[i + 1][j] - RAMP[i][j]) * (t - i);
        img.data[k + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }, [data]);

  const path = (s: Series): string => {
    const x = xs(s);
    let d = '';
    let pen = false;
    s.y.forEach((v, i) => {
      if (v === null || !Number.isFinite(v)) {
        pen = false;
        return;
      }
      const px = X(x[i]).toFixed(1);
      const py = Y(v).toFixed(1);
      if (s.style === 'step' && pen) d += `H${px}V${py}`;
      else d += `${pen ? 'L' : 'M'}${px} ${py}`;
      pen = true;
    });
    return d;
  };

  const onMove = (e: React.PointerEvent) => {
    const box = svgRef.current?.getBoundingClientRect();
    if (!box || !series.length) return;
    const px = ((e.clientX - box.left) / box.width) * W;
    const py = ((e.clientY - box.top) / box.height) * H;
    if (px < M.l || px > W - M.r) return setHover(null);
    const target = inv(px);
    let best: {x: number; y: number; s: number} | null = null;
    let bestD = Infinity;
    series.forEach((s, si) => {
      const x = xs(s);
      let lo = 0;
      let hi = x.length - 1;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (x[mid] < target) lo = mid;
        else hi = mid;
      }
      const i = Math.abs(x[lo] - target) < Math.abs(x[hi] - target) ? lo : hi;
      const v = s.y[i];
      if (v === null || v === undefined) return;
      const dist = Math.hypot(X(x[i]) - px, (Y(v) - py) * 0.5);
      if (dist < bestD) {
        bestD = dist;
        best = {x: x[i], y: v, s: si};
      }
    });
    setHover(best);
  };

  const named = series.filter((s) => s.name);
  return (
    <figure className={styles.fig}>
      {data.settings && <p className={styles.settings}>{data.settings}</p>}
      <div className={styles.stage}>
        {data.heat && (
          <canvas
            ref={canvasRef}
            className={styles.heat}
            aria-hidden="true"
            style={{
              left: `${(M.l / W) * 100}%`,
              top: `${(M.t / H) * 100}%`,
              width: `${((W - M.l - M.r) / W) * 100}%`,
              height: `${((H - M.t - M.b) / H) * 100}%`,
            }}
          />
        )}
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={alt}
          className={styles.svg}
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}>
          <defs>
            <clipPath id={clip}>
              <rect x={M.l} y={M.t} width={W - M.l - M.r} height={H - M.t - M.b} />
            </clipPath>
          </defs>
          {(data.bands ?? []).map((b, i) => (
            <g key={i}>
              <rect
                className={styles.band}
                x={X(Math.max(b.x0, dom.dx[0]))}
                y={M.t}
                width={Math.max(X(Math.min(b.x1, dom.dx[1])) - X(Math.max(b.x0, dom.dx[0])), 0)}
                height={H - M.t - M.b}
              />
              {b.label && (
                <text className={styles.small} x={X(Math.max(b.x0, dom.dx[0])) + 6} y={M.t + 14}>
                  {b.label}
                </text>
              )}
            </g>
          ))}
          {xt.map((v) => (
            <g key={`x${v}`}>
              {!data.heat && <line className={styles.grid} x1={X(v)} x2={X(v)} y1={M.t} y2={H - M.b} />}
              <text className={styles.tick} x={X(v)} y={H - M.b + 17} textAnchor="middle">
                {tidy(v)}
              </text>
            </g>
          ))}
          {yt.map((v) => (
            <g key={`y${v}`}>
              {!data.heat && <line className={styles.grid} x1={M.l} x2={W - M.r} y1={Y(v)} y2={Y(v)} />}
              <text className={styles.tick} x={M.l - 8} y={Y(v) + 4} textAnchor="end">
                {tidy(v)}
              </text>
            </g>
          ))}
          <line className={styles.axis} x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} />
          <text className={styles.label} x={(M.l + W - M.r) / 2} y={H - 8} textAnchor="middle">
            {data.x.label}
          </text>
          <text className={styles.label} transform={`translate(15 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle">
            {data.y.label}
          </text>
          <g clipPath={`url(#${clip})`}>
            {(data.lines ?? []).map((l, i) => (
              <g key={i}>
                <line className={styles.limit} x1={M.l} x2={W - M.r} y1={Y(l.y)} y2={Y(l.y)} />
                {l.label && (
                  <text className={styles.small} x={W - M.r - 6} y={Y(l.y) - 5} textAnchor="end">
                    {l.label}
                  </text>
                )}
              </g>
            ))}
            {series.map((s, i) => {
              const color = COLORS[i % COLORS.length];
              if (s.style === 'points' || s.style === 'stem') {
                const x = xs(s);
                const base = Y(Math.max(dom.dy[0], Math.min(0, dom.dy[1])));
                return (
                  <g key={i} style={{color}}>
                    {s.y.map((v, j) =>
                      v === null ? null : (
                        <React.Fragment key={j}>
                          {s.style === 'stem' && <line stroke="currentColor" strokeWidth={1.4} x1={X(x[j])} x2={X(x[j])} y1={base} y2={Y(v)} />}
                          <circle fill="currentColor" cx={X(x[j])} cy={Y(v)} r={s.y.length > 300 ? 1.6 : 2.8} />
                        </React.Fragment>
                      ),
                    )}
                  </g>
                );
              }
              return (
                <path key={i} d={path(s)} fill="none" style={{stroke: color}} strokeWidth={1.6} strokeDasharray={s.dash ? '6 4' : undefined} strokeLinejoin="round" />
              );
            })}
            {hover && (
              <>
                <line className={styles.cross} x1={X(hover.x)} x2={X(hover.x)} y1={M.t} y2={H - M.b} />
                <circle cx={X(hover.x)} cy={Y(hover.y)} r={4} className={styles.dot} />
              </>
            )}
          </g>
          {(data.marks ?? []).map((m, i) => {
            const right = X(m.x) > W - 150;
            if (m.y === undefined || m.y === null)
              return (
                <g key={i}>
                  <line className={styles.limit} x1={X(m.x)} x2={X(m.x)} y1={M.t} y2={H - M.b} />
                  <text className={styles.mark} x={X(m.x) + (right ? -6 : 6)} y={M.t + 11} textAnchor={right ? 'end' : 'start'}>
                    {m.label}
                  </text>
                </g>
              );
            return (
              <g key={i}>
                <circle className={styles.dot} cx={X(m.x)} cy={Y(m.y)} r={3.5} />
                <text className={styles.mark} x={X(m.x) + (right ? -8 : 8)} y={Math.max(Y(m.y) - 7, M.t + 11)} textAnchor={right ? 'end' : 'start'}>
                  {m.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      {(named.length > 1 || series.length > 0 || data.heat) && (
        <div className={styles.under}>
          {named.length > 1 && (
            <ul className={styles.legend}>
              {series.map((s, i) =>
                s.name ? (
                  <li key={i}>
                    <svg width="22" height="8" aria-hidden="true">
                      <line x1="0" x2="22" y1="4" y2="4" strokeWidth="2.4" strokeDasharray={s.dash ? '5 3' : undefined} style={{stroke: COLORS[i % COLORS.length]}} />
                    </svg>
                    {s.name}
                  </li>
                ) : null,
              )}
            </ul>
          )}
          {data.heat && (
            <span className={styles.key}>
              {tidy(data.heat.zmin)}
              <span className={styles.ramp} aria-hidden="true" />
              {tidy(data.heat.zmax)} {data.heat.label}
            </span>
          )}
          {series.length > 0 && (
            <span className={styles.readout} aria-hidden="true">
              {hover ? `${named.length > 1 && series[hover.s].name ? `${series[hover.s].name}: ` : ''}${tidy(hover.x)}, ${tidy(hover.y)}` : ' '}
            </span>
          )}
        </div>
      )}
      {caption && <figcaption className={styles.caption}>{caption}</figcaption>}
    </figure>
  );
}
