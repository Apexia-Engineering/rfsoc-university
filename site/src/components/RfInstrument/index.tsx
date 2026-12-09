// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// A live, simulated RF-ADC: drag an input tone across the Nyquist zones and
// watch where it lands in the first zone, with its harmonics. Runs entirely in
// the browser. The waterfall uses the Apexia spectrum ramp.
import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "@docusaurus/Link";
import styles from "./styles.module.css";

const FS = 4.9152; // GSPS, a rate the RFSoC 4x2 ADCs support
const NYQ = FS / 2;
const F_MAX = 6.0; // GHz, the Gen 3 RF-ADC analog input range
const BINS = 384;
const DB_TOP = 0;
const DB_BOTTOM = -110;
const RBW_MHZ = (NYQ * 1000) / BINS;

const RAMP: [number, number, number][] = [
  [0x0a, 0x07, 0x10],
  [0x6a, 0x13, 0x45],
  [0xb3, 0x18, 0x56],
  [0xff, 0x40, 0x81],
  [0xff, 0xe4, 0xec],
];

const PRESETS = [
  { label: "Zone 1", f: 1.2 },
  { label: "Zone 2", f: 3.5 },
  { label: "Zone 3", f: 5.6 },
];

// Zone edges on the 0 to 6 GHz control, in its 400-unit viewBox.
const X = (f: number) => (f / F_MAX) * 400;
const ZONES = [
  { n: 1, x0: 0, x1: X(NYQ) },
  { n: 2, x0: X(NYQ), x1: X(FS) },
  { n: 3, x0: X(FS), x1: 400 },
];

export const aliasOf = (f: number): number =>
  Math.abs(f - Math.round(f / FS) * FS);
export const zoneOf = (f: number): number =>
  Math.min(3, Math.floor(f / NYQ) + 1);

function rampColor(t: number): [number, number, number] {
  const x = Math.max(0, Math.min(1, t)) * (RAMP.length - 1);
  const i = Math.min(RAMP.length - 2, Math.floor(x));
  const u = x - i;
  const a = RAMP[i];
  const b = RAMP[i + 1];
  return [
    a[0] + (b[0] - a[0]) * u,
    a[1] + (b[1] - a[1]) * u,
    a[2] + (b[2] - a[2]) * u,
  ];
}

// Approximately normal noise from four uniforms.
const noise = () =>
  (Math.random() + Math.random() + Math.random() + Math.random() - 2) * 1.7;

function spectrum(fin: number, out: Float32Array): void {
  const tones = [
    { f: aliasOf(fin), p: -8 },
    { f: aliasOf(2 * fin), p: -71 },
    { f: aliasOf(3 * fin), p: -76 },
  ];
  const width = (NYQ / BINS) * 1.6;
  for (let i = 0; i < BINS; i++) {
    const f = ((i + 0.5) / BINS) * NYQ;
    let lin = 10 ** ((-96 + noise() * 2.2) / 10);
    for (const t of tones) {
      const d = (f - t.f) / width;
      if (Math.abs(d) < 6) lin += 10 ** (t.p / 10) * Math.exp(-d * d);
    }
    out[i] = 10 * Math.log10(lin);
  }
}

const fmt = (ghz: number) => `${ghz.toFixed(3)} GHz`;

/** `explain={false}` drops the caption, for pages that already explain the folding. */
export default function RfInstrument({
  explain = true,
}: { explain?: boolean } = {}): React.ReactElement {
  const [fin, setFin] = useState(3.1);
  const [sweeping, setSweeping] = useState(false);
  const finRef = useRef(fin);
  const specRef = useRef<HTMLCanvasElement>(null);
  const fallRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const zonesRef = useRef<SVGSVGElement>(null);
  const dragging = useRef(false);

  finRef.current = fin;

  // Render loop: one spectrum row per frame, waterfall scrolls down.
  useEffect(() => {
    const spec = specRef.current;
    const fall = fallRef.current;
    const wrap = wrapRef.current;
    if (!spec || !fall || !wrap) return undefined;
    const reduced = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const data = new Float32Array(BINS);
    let raf = 0;
    let visible = true;
    let last = 0;
    let dpr = 1;

    let lastW = -1;
    const size = () => {
      dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = wrap.clientWidth;
      if (w === lastW) return false;
      lastW = w;
      for (const [c, h] of [
        [spec, 170],
        [fall, 120],
      ] as const) {
        c.width = Math.round(w * dpr);
        c.height = Math.round(h * dpr);
        c.style.height = `${h}px`;
      }
      const fctx = fall.getContext("2d");
      if (fctx) {
        fctx.fillStyle = "#0a0710";
        fctx.fillRect(0, 0, fall.width, fall.height);
      }
      return true;
    };

    // Fill the whole waterfall so it never opens half empty.
    const seed = () => {
      const rows = Math.ceil(fall.height / Math.max(1, Math.round(dpr)));
      for (let i = 0; i < rows; i++) {
        spectrum(finRef.current, data);
        pushWaterfall();
      }
    };

    const drawSpectrum = () => {
      const ctx = spec.getContext("2d");
      if (!ctx) return;
      const W = spec.width;
      const H = spec.height;
      const padL = 34 * dpr;
      const padB = 18 * dpr;
      const plotW = W - padL - 8 * dpr;
      const plotH = H - padB - 6 * dpr;
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, W, H);
      ctx.font = `${10 * dpr}px "JetBrains Mono", monospace`;
      ctx.fillStyle = "#8a8a8a";
      ctx.strokeStyle = "#262626";
      ctx.lineWidth = 1;
      for (const db of [0, -30, -60, -90]) {
        const y = 6 * dpr + ((DB_TOP - db) / (DB_TOP - DB_BOTTOM)) * plotH;
        ctx.beginPath();
        ctx.moveTo(padL, y);
        ctx.lineTo(padL + plotW, y);
        ctx.stroke();
        ctx.fillText(String(db), 4 * dpr, y + 3 * dpr);
      }
      for (const f of [0, 0.5, 1, 1.5, 2]) {
        const x = padL + (f / NYQ) * plotW;
        ctx.beginPath();
        ctx.moveTo(x, 6 * dpr);
        ctx.lineTo(x, 6 * dpr + plotH);
        ctx.stroke();
        ctx.fillText(f.toFixed(1), x - 8 * dpr, H - 4 * dpr);
      }
      // trace
      ctx.beginPath();
      for (let i = 0; i < BINS; i++) {
        const x = padL + ((i + 0.5) / BINS) * plotW;
        const y = 6 * dpr + ((DB_TOP - data[i]) / (DB_TOP - DB_BOTTOM)) * plotH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = "#ff4081";
      ctx.lineWidth = 1.25 * dpr;
      ctx.stroke();
      // marker on the fundamental
      const fa = aliasOf(finRef.current);
      const mx = padL + (fa / NYQ) * plotW;
      ctx.fillStyle = "#ffe4ec";
      ctx.beginPath();
      ctx.moveTo(mx, 10 * dpr);
      ctx.lineTo(mx - 4 * dpr, 4 * dpr);
      ctx.lineTo(mx + 4 * dpr, 4 * dpr);
      ctx.closePath();
      ctx.fill();
    };

    const pushWaterfall = () => {
      const ctx = fall.getContext("2d");
      if (!ctx) return;
      const W = fall.width;
      const H = fall.height;
      const padL = 34 * dpr;
      const plotW = W - padL - 8 * dpr;
      ctx.drawImage(fall, 0, 0, W, H - dpr, 0, dpr, W, H - dpr);
      const row = ctx.createImageData(
        Math.max(1, Math.round(plotW)),
        Math.max(1, Math.round(dpr)),
      );
      for (let x = 0; x < row.width; x++) {
        const i = Math.min(BINS - 1, Math.floor((x / row.width) * BINS));
        const t = (data[i] - -105) / 95;
        const [r, g, b] = rampColor(t);
        for (let y = 0; y < row.height; y++) {
          const o = (y * row.width + x) * 4;
          row.data[o] = r;
          row.data[o + 1] = g;
          row.data[o + 2] = b;
          row.data[o + 3] = 255;
        }
      }
      ctx.putImageData(row, padL, 0);
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, padL, H);
    };

    const frame = (now: number) => {
      raf = window.requestAnimationFrame(frame);
      if (!visible || now - last < 33) return;
      last = now;
      spectrum(finRef.current, data);
      drawSpectrum();
      pushWaterfall();
    };

    size();
    seed();
    spectrum(finRef.current, data);
    drawSpectrum();

    const ro = new ResizeObserver(() => {
      if (size()) seed();
      drawSpectrum();
    });
    ro.observe(wrap);
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
    });
    io.observe(wrap);

    let redraw: (() => void) | null = null;
    if (reduced) {
      // One still frame, redrawn only when the tone moves.
      redraw = () => {
        spectrum(finRef.current, data);
        drawSpectrum();
        pushWaterfall();
      };
      window.addEventListener("rfsocu-fin", redraw);
    } else {
      raf = window.requestAnimationFrame(frame);
    }
    return () => {
      window.cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      if (redraw) window.removeEventListener("rfsocu-fin", redraw);
    };
  }, []);

  const update = useCallback((f: number) => {
    const v = Math.max(0.05, Math.min(F_MAX - 0.01, f));
    setFin(v);
    window.dispatchEvent(new Event("rfsocu-fin"));
  }, []);

  // User-started sweep across all four zones.
  useEffect(() => {
    if (!sweeping) return undefined;
    let raf = 0;
    let prev = performance.now();
    const step = (now: number) => {
      const dt = (now - prev) / 1000;
      prev = now;
      const next = finRef.current + dt * 0.7;
      if (next >= F_MAX - 0.02) {
        update(F_MAX - 0.02);
        setSweeping(false);
        return;
      }
      update(next);
      raf = window.requestAnimationFrame(step);
    };
    raf = window.requestAnimationFrame(step);
    return () => window.cancelAnimationFrame(raf);
  }, [sweeping, update]);

  const fromPointer = (clientX: number) => {
    const svg = zonesRef.current;
    if (!svg) return;
    const r = svg.getBoundingClientRect();
    update(((clientX - r.left) / r.width) * F_MAX);
  };

  const fa = aliasOf(fin);
  const z = zoneOf(fin);
  const mirrored = z % 2 === 0;

  return (
    <figure
      className={styles.instrument}
      aria-label="Simulated RF-ADC: how input frequencies fold into the first Nyquist zone"
    >
      <div className={styles.strip}>
        <span>FS 4.9152 GSPS</span>
        <span>SPAN 0 to 2.458 GHz</span>
        <span>RBW {RBW_MHZ.toFixed(1)} MHz</span>
        <span className={styles.sim}>Simulated in your browser</span>
      </div>

      <div ref={wrapRef} className={styles.screens}>
        <canvas ref={specRef} className={styles.canvas} aria-hidden="true" />
        <canvas ref={fallRef} className={styles.canvas} aria-hidden="true" />
        <div className={styles.axisNote}>
          <span>dBFS</span>
          <span>GHz, as the ADC sees it</span>
        </div>
      </div>

      <div className={styles.controls}>
        <div className={styles.readout} aria-live="polite">
          <div>
            <span className={styles.readKey}>Input</span>
            <span className={styles.readVal}>{fmt(fin)}</span>
          </div>
          <div>
            <span className={styles.readKey}>Seen at</span>
            <span className={`${styles.readVal} ${styles.readAccent}`}>
              {fmt(fa)}
            </span>
          </div>
          <div>
            <span className={styles.readKey}>Nyquist zone</span>
            <span className={styles.readVal}>
              {z}
              {mirrored ? ", mirrored" : ""}
            </span>
          </div>
        </div>

        <svg
          ref={zonesRef}
          className={styles.zones}
          viewBox="0 0 400 44"
          preserveAspectRatio="none"
          role="presentation"
          onPointerDown={(e) => {
            dragging.current = true;
            setSweeping(false);
            (e.target as Element).setPointerCapture?.(e.pointerId);
            fromPointer(e.clientX);
          }}
          onPointerMove={(e) => dragging.current && fromPointer(e.clientX)}
          onPointerUp={() => {
            dragging.current = false;
          }}
        >
          {ZONES.map((zn) => (
            <g key={zn.n}>
              <rect
                x={zn.x0}
                y={6}
                width={zn.x1 - zn.x0}
                height={26}
                className={
                  zn.n === z
                    ? styles.zoneOn
                    : zn.n % 2
                      ? styles.zoneA
                      : styles.zoneB
                }
              />
              <text x={zn.x0 + 6} y={23} className={styles.zoneText}>
                Zone {zn.n}
              </text>
            </g>
          ))}
          <line
            x1={X(fin)}
            x2={X(fin)}
            y1={2}
            y2={36}
            className={styles.marker}
          />
          <text x={0} y={43} className={styles.tick}>
            0
          </text>
          <text x={X(NYQ)} y={43} className={styles.tick} textAnchor="middle">
            2.458
          </text>
          <text x={X(FS)} y={43} className={styles.tick} textAnchor="middle">
            4.915
          </text>
          <text x={400} y={43} className={styles.tick} textAnchor="end">
            6 GHz
          </text>
        </svg>

        <label className={styles.sliderLabel}>
          <span>Input tone</span>
          <input
            type="range"
            min={0.05}
            max={F_MAX - 0.01}
            step={0.005}
            value={fin}
            onChange={(e) => {
              setSweeping(false);
              update(Number(e.target.value));
            }}
            className={styles.slider}
            aria-valuetext={`${fmt(fin)}, seen at ${fmt(fa)}, zone ${z}`}
          />
        </label>

        <div className={styles.buttons}>
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className={styles.preset}
              aria-pressed={zoneOf(fin) === zoneOf(p.f)}
              onClick={() => {
                setSweeping(false);
                update(p.f);
              }}
            >
              {p.label}
            </button>
          ))}
          <button
            type="button"
            className={styles.sweep}
            onClick={() => {
              if (!sweeping && finRef.current > F_MAX - 0.2) update(0.05);
              setSweeping((s) => !s);
            }}
          >
            {sweeping ? "Stop sweep" : "Sweep 0 to 6 GHz"}
          </button>
        </div>

        {explain && (
          <p className={styles.explain}>
            The RFSoC 4x2 takes inputs up to 6 GHz straight into its ADCs, but
            at 4.9152 GSPS each ADC only ever sees 0 to {NYQ.toFixed(3)} GHz.
            Higher frequencies fold onto that band, and even zones arrive
            mirrored. The faint peaks are the second and third harmonics,
            folding too.{" "}
            <Link to="/courses/f5-rf-sampling">
              Frequency planning is taught in F5
            </Link>
            .
          </p>
        )}
      </div>
    </figure>
  );
}
