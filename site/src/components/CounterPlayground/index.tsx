// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Drive the 4-bit counter from the S1 smoke test by hand and watch its waveform.
// "Break it" adds the same bug as the lesson's exercise; the expected row shows
// what the cocotb test checks, and mismatches are marked.
import React, {useState} from 'react';
import styles from './styles.module.css';

type Sample = {rst: boolean; en: boolean; count: number; expected: number};

const WIDTH = 4;
const MOD = 2 ** WIDTH;
const CELL = 30;
const MAX_SHOWN = 22;

export default function CounterPlayground(): React.ReactElement {
  const [rst, setRst] = useState(false);
  const [en, setEn] = useState(true);
  const [broken, setBroken] = useState(false);
  const [samples, setSamples] = useState<Sample[]>([]);

  const clock = (n = 1) => {
    setSamples((prev) => {
      const out = [...prev];
      for (let i = 0; i < n; i++) {
        const last = out[out.length - 1] ?? {count: 0, expected: 0};
        const count = rst ? 0 : en ? (last.count + (broken ? 2 : 1)) % MOD : last.count;
        const expected = rst ? 0 : en ? (last.expected + 1) % MOD : last.expected;
        out.push({rst, en, count, expected});
      }
      return out.slice(-MAX_SHOWN);
    });
  };

  const shown = samples;
  const w = Math.max(MAX_SHOWN, shown.length) * CELL;
  const rows = ['clk', 'rst', 'en', 'count', 'expected'];
  const rowY = (r: number) => 14 + r * 34;
  const mismatches = shown.filter((s) => s.count !== s.expected).length;

  const level = (key: 'rst' | 'en') => {
    let d = '';
    shown.forEach((s, i) => {
      const y = s[key] ? -10 : 10;
      const x0 = i * CELL;
      d += `${i === 0 ? 'M' : 'L'}${x0},${y} L${x0 + CELL},${y} `;
    });
    return d;
  };

  return (
    <div className={styles.play}>
      <div className={styles.controls}>
        <button type="button" className={styles.primary} onClick={() => clock(1)}>
          Clock edge
        </button>
        <button type="button" className={styles.btn} onClick={() => clock(8)}>
          8 clocks
        </button>
        <button type="button" className={styles.btn} aria-pressed={en} onClick={() => setEn((v) => !v)}>
          en = {en ? '1' : '0'}
        </button>
        <button type="button" className={styles.btn} aria-pressed={rst} onClick={() => setRst((v) => !v)}>
          rst = {rst ? '1' : '0'}
        </button>
        <button type="button" className={styles.btn} aria-pressed={broken} onClick={() => setBroken((v) => !v)}>
          {broken ? 'Bug on: q + 2' : 'Break it'}
        </button>
        <button type="button" className={styles.ghost} onClick={() => setSamples([])}>
          Clear
        </button>
      </div>

      <div className={styles.scroll}>
        <svg
          className={styles.wave}
          width={w + 80}
          height={rowY(rows.length - 1) + 22}
          role="img"
          aria-label={`Waveform of ${shown.length} clock cycles, last count ${shown.at(-1)?.count ?? 0}`}>
          {rows.map((r, i) => (
            <text key={r} x={0} y={rowY(i) + 4} className={styles.name}>
              {r}
            </text>
          ))}
          <g transform={`translate(78, 0)`}>
            {/* clock: one full period per cycle */}
            <g transform={`translate(0, ${rowY(0)})`}>
              {shown.map((_, i) => (
                <path
                  key={i}
                  d={`M${i * CELL},10 L${i * CELL},-10 L${i * CELL + CELL / 2},-10 L${i * CELL + CELL / 2},10 L${(i + 1) * CELL},10`}
                  className={styles.sig}
                />
              ))}
            </g>
            <g transform={`translate(0, ${rowY(1)})`}>
              <path d={level('rst')} className={styles.sig} />
            </g>
            <g transform={`translate(0, ${rowY(2)})`}>
              <path d={level('en')} className={styles.sig} />
            </g>
            {(['count', 'expected'] as const).map((key, r) => (
              <g key={key} transform={`translate(0, ${rowY(3 + r)})`}>
                {shown.map((s, i) => {
                  const bad = key === 'count' && s.count !== s.expected;
                  return (
                    <g key={i}>
                      <path
                        d={`M${i * CELL + 3},-10 L${(i + 1) * CELL - 3},-10 L${(i + 1) * CELL},0 L${(i + 1) * CELL - 3},10 L${i * CELL + 3},10 L${i * CELL},0 Z`}
                        className={bad ? styles.busBad : key === 'expected' ? styles.busExp : styles.bus}
                      />
                      <text x={i * CELL + CELL / 2} y={4} textAnchor="middle" className={styles.busText}>
                        {s[key].toString(16).toUpperCase()}
                      </text>
                    </g>
                  );
                })}
              </g>
            ))}
          </g>
        </svg>
      </div>

      <p className={styles.status} aria-live="polite">
        {shown.length === 0
          ? 'Press Clock edge. The counter adds one on each rising edge while en is 1, and wraps from F back to 0.'
          : mismatches
            ? `${mismatches} cycle${mismatches === 1 ? '' : 's'} disagree with the expected count. This is exactly what counts_and_wraps catches.`
            : `${shown.length} cycle${shown.length === 1 ? '' : 's'}, count = ${shown.at(-1)?.count.toString(16).toUpperCase()}. Matches the expected count.`}
      </p>
    </div>
  );
}
