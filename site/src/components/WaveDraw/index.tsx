// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Timing puzzle: the learner draws waveforms cycle by cycle, then checks them
// against the answer (exact match) or against protocol rules (AXI4-Stream).
import React, {useCallback, useEffect, useId, useMemo, useRef, useState} from 'react';
import {Actions, Button, ExerciseFrame, Feedback, Rich, useSolved, type Text} from '@site/src/components/Exercise';
import {
  axisTransfers,
  checkRules,
  compareAnswers,
  fixedLane,
  format,
  isDrawn,
  locked,
  norm,
  numeric,
  rulesAdvice,
  same,
  startLane,
  type Issue,
  type Lane,
  type Mismatch,
  type WavePuzzle,
  type WaveSignal,
} from './model';
import styles from './styles.module.css';

type Status = 'idle' | 'right' | 'wrong' | 'shown';
type Pos = {row: number; col: number};

const HEAD_H = 22;
const ROW_H = 38;
const PAD_R = 10;

function lanesFromStart(p: WavePuzzle): Record<string, Lane> {
  const out: Record<string, Lane> = {};
  p.signals.filter(isDrawn).forEach((s) => (out[s.name] = startLane(s, p.cycles)));
  return out;
}

export default function WaveDraw({
  puzzle,
  title,
  prompt,
}: {
  puzzle: WavePuzzle;
  title?: Text;
  prompt?: Text;
}): React.ReactElement {
  const {id, cycles, signals} = puzzle;
  const [solved, markSolved] = useSolved(id);
  const [lanes, setLanes] = useState<Record<string, Lane>>(() => lanesFromStart(puzzle));
  const [active, setActive] = useState<Pos | null>(null);
  const [hover, setHover] = useState<Pos | null>(null);
  const [status, setStatus] = useState<Status>('idle');
  const [attempts, setAttempts] = useState(0);
  const [result, setResult] = useState<{mismatches: Mismatch[]; issues: Issue[]}>({mismatches: [], issues: []});
  const [width, setWidth] = useState(720);
  const wrapRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const drag = useRef<{row: number; val: string | null; last: number} | null>(null);
  const typed = useRef<{text: string; at: number; key: string}>({text: '', at: 0, key: ''});
  const uid = useId().replace(/:/g, '');
  const helpId = `${uid}-help`;

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth);
    return () => ro.disconnect();
  }, []);

  const narrow = width < 520;
  const nameW = narrow ? 58 : 82;
  const cw = Math.max(24, Math.min(56, Math.floor((width - nameW - PAD_R) / cycles)));
  const svgW = nameW + cw * cycles + PAD_R;
  const axis = puzzle.rules?.type === 'axis-source' ? puzzle.rules : null;
  const rowCount = signals.length + (axis ? 1 : 0);
  const svgH = HEAD_H + rowCount * ROW_H + 6;

  const drawRows = useMemo(() => signals.map((s, i) => (isDrawn(s) ? i : -1)).filter((i) => i >= 0), [signals]);

  const laneOf = useCallback(
    (s: WaveSignal): Lane => (isDrawn(s) ? lanes[s.name] : fixedLane(s, cycles)),
    [lanes, cycles],
  );
  const allLanes = useMemo(() => {
    const m: Record<string, Lane> = {};
    signals.forEach((s) => (m[s.name] = s.clock ? [] : laneOf(s)));
    return m;
  }, [signals, laneOf]);
  const transfers = axis ? axisTransfers(allLanes, axis, cycles) : [];

  // ---------------------------------------------------------------- editing
  const setCell = useCallback(
    (row: number, col: number, val: string | null) => {
      const s = signals[row];
      if (!s || !isDrawn(s) || col < 0 || col >= cycles || locked(s, col)) return;
      setLanes((prev) => {
        if (prev[s.name][col] === val) return prev;
        const lane = prev[s.name].slice();
        lane[col] = val;
        return {...prev, [s.name]: lane};
      });
      setStatus((st) => (st === 'wrong' || st === 'right' ? 'idle' : st));
    },
    [signals, cycles],
  );

  const cellAt = (e: React.PointerEvent): Pos | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const r = svg.getBoundingClientRect();
    const col = Math.floor((e.clientX - r.left - nameW) / cw);
    const row = Math.floor((e.clientY - r.top - HEAD_H) / ROW_H);
    if (row < 0 || row >= signals.length || col < 0 || col >= cycles) return null;
    return {row, col};
  };

  const onPointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    const p = cellAt(e);
    if (!p || !isDrawn(signals[p.row]) || status === 'shown' || locked(signals[p.row], p.col)) return;
    e.preventDefault();
    wrapRef.current?.focus({preventScroll: true});
    setActive(p);
    const s = signals[p.row];
    const cur = lanes[s.name][p.col];
    const val = s.bus ? cur : cur === '1' ? '0' : '1';
    if (!s.bus) setCell(p.row, p.col, val);
    drag.current = {row: p.row, val, last: p.col};
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const p = cellAt(e);
    setHover(p && isDrawn(signals[p.row]) ? p : null);
    const d = drag.current;
    if (!d || !p) return;
    if (d.val === null) return;
    const lo = Math.min(d.last, p.col);
    const hi = Math.max(d.last, p.col);
    for (let c = lo; c <= hi; c++) setCell(d.row, c, d.val);
    d.last = p.col;
    setActive({row: d.row, col: p.col});
  };

  const endDrag = () => {
    drag.current = null;
  };

  const step = (s: WaveSignal, cur: string | null, delta: number): string | null => {
    const prev = numeric(cur, s.radix) ?? -delta;
    return format(prev + delta, s);
  };

  const prevValue = (row: number, col: number) => (col > 0 ? lanes[signals[row].name][col - 1] : null);

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (status === 'shown') return;
    const pos = active ?? (drawRows.length ? {row: drawRows[0], col: 0} : null);
    if (!pos) return;
    const s = signals[pos.row];
    const cur = lanes[s.name]?.[pos.col] ?? null;
    const move = (col: number, row = pos.row) => setActive({row, col: Math.max(0, Math.min(cycles - 1, col))});
    const k = e.key;
    let handled = true;

    if (k === 'ArrowRight' && e.shiftKey) {
      if (pos.col + 1 < cycles) setCell(pos.row, pos.col + 1, cur);
      move(pos.col + 1);
    } else if (k === 'ArrowRight') move(pos.col + 1);
    else if (k === 'ArrowLeft') move(pos.col - 1);
    else if (k === 'Home') move(0);
    else if (k === 'End') move(cycles - 1);
    else if (k === 'ArrowDown' || k === 'ArrowUp') {
      const i = drawRows.indexOf(pos.row);
      const next = drawRows[Math.max(0, Math.min(drawRows.length - 1, i + (k === 'ArrowDown' ? 1 : -1)))];
      move(pos.col, next);
    } else if (!s.bus && (k === '0' || k === '1')) {
      setCell(pos.row, pos.col, k);
      move(pos.col + 1);
    } else if (!s.bus && (k === ' ' || k === 'Enter')) {
      setCell(pos.row, pos.col, cur === '1' ? '0' : '1');
    } else if (s.bus && (k === 'Backspace' || k === 'Delete')) {
      setCell(pos.row, pos.col, null);
    } else if (s.bus && (k === '+' || k === '=')) {
      setCell(pos.row, pos.col, step(s, cur, 1));
    } else if (s.bus && k === '-') {
      setCell(pos.row, pos.col, step(s, cur, -1));
    } else if (s.bus && k === 'Enter') {
      move(pos.col + 1);
    } else if (s.bus && s.values && k.length === 1) {
      const hit = s.values.find((v) => v.toLowerCase().startsWith(k.toLowerCase()));
      if (hit) setCell(pos.row, pos.col, hit);
      else handled = false;
    } else if (s.bus && k.length === 1 && (s.radix === 'hex' ? /[0-9a-f]/i : /\d/).test(k)) {
      const now = Date.now();
      const key = `${pos.row}:${pos.col}`;
      const t = typed.current;
      let text = now - t.at < 900 && t.key === key ? t.text + k : k;
      const max = 2 ** (s.width ?? 32);
      if ((numeric(text, s.radix) ?? 0) >= max) text = k;
      typed.current = {text, at: now, key};
      setCell(pos.row, pos.col, format(numeric(text, s.radix) ?? 0, s));
    } else handled = false;

    if (handled) {
      e.preventDefault();
      if (!active) setActive(pos);
    }
  };

  // ---------------------------------------------------------------- checking
  const check = () => {
    const mismatches = compareAnswers(puzzle, allLanes);
    const issues = checkRules(puzzle, allLanes);
    setResult({mismatches, issues});
    setAttempts((a) => a + 1);
    const ok = mismatches.length === 0 && issues.length === 0;
    setStatus(ok ? 'right' : 'wrong');
    if (ok) markSolved(true);
  };

  const reset = () => {
    setLanes(lanesFromStart(puzzle));
    setStatus('idle');
    setResult({mismatches: [], issues: []});
  };

  const advice = status === 'right' ? rulesAdvice(puzzle, allLanes) : null;

  const bad = new Set<string>();
  const badCycles = new Set<number>();
  if (status === 'wrong') {
    result.mismatches.forEach((m) => {
      bad.add(`${m.signal}:${m.cycle}`);
      badCycles.add(m.cycle);
    });
    result.issues.forEach((i) => {
      i.signals.forEach((n) => bad.add(`${n}:${i.cycle}`));
      badCycles.add(i.cycle);
    });
  }

  // ---------------------------------------------------------------- drawing
  const x = (k: number) => nameW + k * cw;
  const rowTop = (r: number) => HEAD_H + r * ROW_H;
  const hiY = (r: number) => rowTop(r) + 9;
  const loY = (r: number) => rowTop(r) + ROW_H - 9;

  const clockPath = (r: number) => {
    let d = `M${x(0)},${loY(r)}`;
    for (let k = 0; k < cycles; k++) d += `V${hiY(r)}H${x(k) + cw / 2}V${loY(r)}H${x(k + 1)}`;
    return d;
  };

  const bitPath = (lane: Lane, r: number) => {
    let d = '';
    let prev: number | null = null;
    lane.forEach((v, k) => {
      if (v === null) {
        prev = null;
        return;
      }
      const y = v === '1' ? hiY(r) : loY(r);
      d += prev === null ? `M${x(k)},${y}` : prev !== y ? `V${y}` : '';
      d += `H${x(k + 1)}`;
      prev = y;
    });
    return d;
  };

  const runs = (lane: Lane, s: WaveSignal) => {
    const out: {a: number; b: number; v: string | null; lock: boolean}[] = [];
    lane.forEach((v, k) => {
      const last = out[out.length - 1];
      const lock = locked(s, k);
      const joins =
        last &&
        ((last.v === null && v === null && last.lock === lock) || (last.v !== null && v !== null && same(last.v, v, s)));
      if (joins) last.b = k + 1;
      else out.push({a: k, b: k + 1, v, lock});
    });
    return out;
  };

  const busShapes = (lane: Lane, s: WaveSignal, r: number, cls: string, withText = true) =>
    runs(lane, s).map(({a, b, v, lock}) => {
      const xa = x(a);
      const xb = x(b);
      const top = hiY(r);
      const bot = loY(r);
      // An empty cell the learner has not filled yet stays blank; hatching means unknown.
      if (v === null && isDrawn(s) && !lock) return null;
      if (v === null) {
        return withText ? (
          <rect key={`n${a}`} x={xa} y={top} width={xb - xa} height={bot - top} className={styles.hatch} style={{fill: `url(#${uid}-hatch)`}} />
        ) : null;
      }
      const sl = Math.min(5, (xb - xa) / 4);
      const mid = (top + bot) / 2;
      const pts = `${xa},${mid} ${xa + sl},${top} ${xb - sl},${top} ${xb},${mid} ${xb - sl},${bot} ${xa + sl},${bot}`;
      const fits = (xb - xa) > v.length * 7.4 + 8;
      return (
        <g key={`v${a}`}>
          <polygon points={pts} className={cls} />
          {withText && fits && (
            <text x={(xa + xb) / 2} y={mid + 4} className={styles.busText} textAnchor="middle">
              {v}
            </text>
          )}
        </g>
      );
    });

  const ghostLanes: Record<string, Lane> | null =
    status === 'shown'
      ? Object.fromEntries(
          signals
            .filter(isDrawn)
            .map((s) => [s.name, s.answer ? s.answer.map(norm) : (puzzle.example?.[s.name] ?? []).map(norm)])
            .filter(([, l]) => (l as Lane).length > 0),
        )
      : null;

  const activeSignal = active ? signals[active.row] : null;
  const activeValue = active && activeSignal && isDrawn(activeSignal) ? lanes[activeSignal.name][active.col] : null;
  const describe =
    active && activeSignal
      ? `${activeSignal.name}, cycle ${active.col}: ${locked(activeSignal, active.col) ? 'not graded' : (activeValue ?? 'empty')}`
      : '';

  const drawnNames = signals.filter(isDrawn).map((s) => s.name);
  const hint = puzzle.hints?.length ? puzzle.hints[Math.min(attempts - 1, puzzle.hints.length - 1)] : null;
  const showLabelEvery = cw >= 30 ? 1 : 2;

  return (
    <ExerciseFrame id={id} kind="puzzle" title={title ?? puzzle.title} solved={solved}>
      {(prompt ?? puzzle.prompt) && (
        <div className={styles.prompt}>
          <Rich>{prompt ?? puzzle.prompt}</Rich>
        </div>
      )}

      <div
        ref={wrapRef}
        className={styles.wrap}
        tabIndex={0}
        role="application"
        aria-label={`Waveform editor. You draw ${drawnNames.join(' and ')}.`}
        aria-describedby={helpId}
        onKeyDown={onKeyDown}
        onFocus={() => {
          if (active || !drawRows.length) return;
          const first = signals[drawRows[0]];
          const col = Array.from({length: cycles}, (_, k) => k).find((k) => !locked(first, k)) ?? 0;
          setActive({row: drawRows[0], col});
        }}>
        <svg
          ref={svgRef}
          width={svgW}
          height={svgH}
          viewBox={`0 0 ${svgW} ${svgH}`}
          className={styles.svg}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
          onPointerLeave={() => setHover(null)}
          aria-hidden="true">
          <defs>
            <pattern id={`${uid}-hatch`} width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="6" className={styles.hatchLine} />
            </pattern>
          </defs>

          {/* cycle numbers and edge guides */}
          {Array.from({length: cycles}, (_, k) => (
            <g key={`h${k}`}>
              {k % showLabelEvery === 0 && (
                <text x={x(k) + cw / 2} y={14} textAnchor="middle" className={`${styles.cycleNum} ${badCycles.has(k) ? styles.cycleBad : ''}`}>
                  {k}
                </text>
              )}
            </g>
          ))}
          {Array.from({length: cycles + 1}, (_, k) => (
            <line key={`e${k}`} x1={x(k)} x2={x(k)} y1={HEAD_H - 2} y2={svgH - 4} className={styles.edge} />
          ))}

          {/* learner lanes get a faint band so it is clear where to draw */}
          {signals.map((s, r) =>
            isDrawn(s) ? <rect key={`band${r}`} x={nameW} y={rowTop(r) + 2} width={cw * cycles} height={ROW_H - 4} className={styles.drawBand} /> : null,
          )}

          {/* hover column and mismatch cells */}
          {hover && <rect x={x(hover.col)} y={rowTop(hover.row)} width={cw} height={ROW_H} className={styles.hover} />}
          {signals.map((s, r) =>
            Array.from({length: cycles}, (_, k) =>
              bad.has(`${s.name}:${k}`) ? <rect key={`b${r}-${k}`} x={x(k)} y={rowTop(r) + 2} width={cw} height={ROW_H - 4} className={styles.bad} /> : null,
            ),
          )}

          {signals.map((s, r) => {
            const drawn = isDrawn(s);
            const lane = s.clock ? [] : laneOf(s);
            return (
              <g key={s.name}>
                <text x={8} y={rowTop(r) + ROW_H / 2 + 4} className={drawn ? styles.nameDraw : styles.name}>
                  {s.name}
                </text>
                {s.clock ? (
                  <path d={clockPath(r)} className={styles.clock} />
                ) : s.bus ? (
                  busShapes(lane, s, r, drawn ? styles.busDraw : styles.bus)
                ) : (
                  <>
                    {lane.map((v, k) =>
                      v === null ? (
                        <rect key={`n${k}`} x={x(k)} y={hiY(r)} width={cw} height={loY(r) - hiY(r)} style={{fill: `url(#${uid}-hatch)`}} className={styles.hatch} />
                      ) : null,
                    )}
                    <path d={bitPath(lane, r)} className={drawn ? styles.sigDraw : styles.sig} />
                  </>
                )}
                {ghostLanes?.[s.name] &&
                  (s.bus ? (
                    busShapes(ghostLanes[s.name], s, r, styles.ghostBus, false)
                  ) : (
                    <path d={bitPath(ghostLanes[s.name], r)} className={styles.ghost} />
                  ))}
              </g>
            );
          })}

          {axis && (
            <g>
              <text x={8} y={rowTop(signals.length) + ROW_H / 2 + 4} className={styles.nameDerived}>
                transfer
              </text>
              {transfers.map((t) => (
                <g key={`t${t.cycle}`}>
                  <line x1={x(t.cycle + 1)} x2={x(t.cycle + 1)} y1={rowTop(signals.length) + 6} y2={rowTop(signals.length) + ROW_H - 6} className={styles.xfer} />
                  <text x={x(t.cycle + 1) - 4} y={rowTop(signals.length) + ROW_H / 2 + 4} textAnchor="end" className={styles.xferText}>
                    {t.data ?? '?'}
                  </text>
                </g>
              ))}
            </g>
          )}

          {active && isDrawn(signals[active.row]) && (
            <rect x={x(active.col) + 1} y={rowTop(active.row) + 1} width={cw - 2} height={ROW_H - 2} className={styles.active} />
          )}
        </svg>
      </div>

      <p className={styles.sr} aria-live="polite">
        {describe}
      </p>

      {activeSignal?.bus && isDrawn(activeSignal) && active && status !== 'shown' && !locked(activeSignal, active.col) && (
        <div className={styles.palette} aria-label={`Set ${activeSignal.name} in cycle ${active.col}`} role="group">
          <span className={styles.paletteLabel}>
            {activeSignal.name}, cycle {active.col}
          </span>
          {activeSignal.values ? (
            activeSignal.values.map((v) => (
              <button key={v} type="button" className={`${styles.chip} ${activeValue === v ? styles.chipOn : ''}`} onClick={() => setCell(active.row, active.col, v)}>
                {v}
              </button>
            ))
          ) : (
            <>
              <button type="button" className={styles.chip} onClick={() => setCell(active.row, active.col, step(activeSignal, activeValue, -1))}>
                −1
              </button>
              <span className={styles.chipValue}>{activeValue ?? 'empty'}</span>
              <button type="button" className={styles.chip} onClick={() => setCell(active.row, active.col, step(activeSignal, activeValue, 1))}>
                +1
              </button>
            </>
          )}
          <button
            type="button"
            className={styles.chip}
            disabled={active.col === 0}
            onClick={() => setCell(active.row, active.col, prevValue(active.row, active.col))}>
            Same as cycle {Math.max(0, active.col - 1)}
          </button>
          <button type="button" className={styles.chip} onClick={() => setCell(active.row, active.col, null)}>
            Clear
          </button>
        </div>
      )}

      <p id={helpId} className={styles.help}>
        Click a cycle to flip a bit, or drag across cycles to paint. Keys: arrows move, <kbd>0</kbd> and <kbd>1</kbd> set a bit,
        digits or <kbd>+</kbd> <kbd>−</kbd> set a bus value, <kbd>Shift</kbd>+<kbd>→</kbd> holds the value into the next cycle.
      </p>

      <div className={styles.legend}>
        <span>
          <i className={styles.keyDraw} /> You draw
        </span>
        <span>
          <i className={styles.keyGiven} /> Given
        </span>
        <span>
          <i className={styles.keyHatch} /> Unknown, not graded
        </span>
        {status === 'wrong' && (
          <span>
            <i className={styles.keyBad} /> Differs
          </span>
        )}
        {status === 'shown' && (
          <span>
            <i className={styles.keyGhost} /> Answer
          </span>
        )}
      </div>

      {status === 'right' && (
        <Feedback tone="ok" word="Correct">
          {advice ? <p>{advice}</p> : puzzle.explain && <Rich>{puzzle.explain}</Rich>}
        </Feedback>
      )}
      {status === 'wrong' && (
        <Feedback tone="warn" word="Not yet">
          {result.mismatches.length > 0 && (
            <p>
              {result.mismatches.length === 1 ? 'One cycle differs' : `${result.mismatches.length} cycles differ`}. The first is{' '}
              <code>{result.mismatches[0].signal}</code> in cycle {result.mismatches[0].cycle}.
            </p>
          )}
          {result.issues.slice(0, 4).map((i, n) => (
            <p key={n}>{i.message}</p>
          ))}
          {hint && (
            <p>
              <strong>Hint:</strong> <Rich>{hint}</Rich>
            </p>
          )}
        </Feedback>
      )}
      {status === 'shown' && (
        <Feedback tone="info" word="Answer shown">
          <p>The dashed trace is {puzzle.rules ? 'one correct drawing' : 'the answer'}.</p>
          {puzzle.explain && <Rich>{puzzle.explain}</Rich>}
        </Feedback>
      )}

      <Actions>
        <Button variant="primary" onClick={check} disabled={status === 'shown' || status === 'right'}>
          Check
        </Button>
        <Button onClick={reset}>Start over</Button>
        {attempts >= 2 && status === 'wrong' && (puzzle.rules ? Boolean(puzzle.example) : true) && (
          <Button variant="ghost" onClick={() => setStatus('shown')}>
            Show the answer
          </Button>
        )}
        {status === 'shown' && (
          <Button variant="ghost" onClick={() => setStatus('idle')}>
            Hide the answer
          </Button>
        )}
      </Actions>
    </ExerciseFrame>
  );
}

export type {WavePuzzle} from './model';
