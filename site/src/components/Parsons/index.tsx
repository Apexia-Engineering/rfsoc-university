// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// "Arrange the code" puzzle: build the right code from shuffled lines, leaving
// out the distractors. Works with buttons only, so it is usable by keyboard and touch.
import React, {useMemo, useState} from 'react';
import {Actions, Button, ExerciseFrame, Feedback, Rich, useSolved, type Text} from '@site/src/components/Exercise';
import styles from './styles.module.css';

export type Distractor = string | {text: string; why?: Text};

type Item = {key: string; text: string; index: number; why?: Text}; // index -1 for distractors
type Status = 'idle' | 'right' | 'wrong' | 'shown';

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/** Deterministic shuffle, so the server render and the browser agree. */
function shuffle<T>(items: T[], seed: number): T[] {
  const out = items.slice();
  let s = seed || 1;
  for (let i = out.length - 1; i > 0; i--) {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    const j = s % (i + 1);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export default function Parsons({
  id,
  title,
  prompt,
  lines,
  distractors = [],
  swappable = [],
  accept = [],
  explain,
}: {
  id: string;
  title?: Text;
  prompt?: Text;
  /** The solution, one string per line, indentation included. */
  lines: string[];
  distractors?: Distractor[];
  /** Groups of solution line indexes that may appear in any order among themselves. */
  swappable?: number[][];
  /** Other complete orders that are also right, as solution line indexes. For orders `swappable` cannot say. */
  accept?: number[][];
  explain?: Text;
}): React.ReactElement {
  const [solved, markSolved] = useSolved(id);

  const all: Item[] = useMemo(() => {
    const real = lines.map((text, index) => ({key: `l${index}`, text, index}));
    const extra = distractors.map((d, i) => {
      const o = typeof d === 'string' ? {text: d} : d;
      return {key: `d${i}`, text: o.text, index: -1, why: o.why};
    });
    let mixed = shuffle([...real, ...extra], hash(id));
    // never hand out the solution already in order
    if (mixed.filter((m) => m.index >= 0).every((m, i, arr) => i === 0 || arr[i - 1].index < m.index)) {
      mixed = shuffle(mixed, hash(id) + 7);
    }
    return mixed;
  }, [id, lines, distractors]);

  const group = useMemo(() => {
    const g = new Map<number, number>();
    swappable.forEach((members, gi) => members.forEach((m) => g.set(m, gi)));
    return g;
  }, [swappable]);

  const [placed, setPlaced] = useState<string[]>([]);
  const [status, setStatus] = useState<Status>('idle');
  const [attempts, setAttempts] = useState(0);

  const byKey = (k: string) => all.find((a) => a.key === k)!;
  const pool = all.filter((a) => !placed.includes(a.key));
  const seq = placed.map(byKey);

  // Lines with the same text (two `end if;`, say) are interchangeable, and so are swappable groups.
  const fits = (pos: number, item: Item) =>
    item.index === pos ||
    (item.index >= 0 && pos < lines.length && lines[pos].trim() === item.text.trim()) ||
    (item.index >= 0 && group.has(pos) && group.get(pos) === group.get(item.index));
  // An interchangeable line takes the indentation of the slot it sits in.
  const shown = (pos: number, item: Item) =>
    item.index >= 0 && pos < lines.length && lines[pos].trim() === item.text.trim() ? lines[pos] : item.text;
  const wrongAt = new Set(status === 'wrong' ? seq.map((it, p) => (fits(p, it) ? -1 : p)).filter((p) => p >= 0) : []);

  const edit = (next: string[]) => {
    setPlaced(next);
    if (status !== 'idle' && status !== 'shown') setStatus('idle');
  };
  const move = (from: number, to: number) => {
    if (to < 0 || to >= placed.length) return;
    const next = placed.slice();
    [next[from], next[to]] = [next[to], next[from]];
    edit(next);
  };

  const check = () => {
    setAttempts((a) => a + 1);
    const ok =
      seq.length === lines.length &&
      (seq.every((it, p) => fits(p, it)) || accept.some((order) => seq.every((it, p) => it.index === order[p])));
    setStatus(ok ? 'right' : 'wrong');
    if (ok) markSolved(true);
  };

  const usedDistractors = seq.filter((s) => s.index < 0);
  const inPlace = seq.filter((it, p) => fits(p, it)).length;
  const locked = status === 'shown' || status === 'right';

  const wide = [...lines, ...distractors.map((d) => (typeof d === 'string' ? d : d.text))].some((t) => t.replace(/\t/g, '    ').length > 36);

  return (
    <ExerciseFrame id={id} kind="arrange" title={title} solved={solved}>
      {prompt && (
        <div className={styles.prompt}>
          <Rich>{prompt}</Rich>
        </div>
      )}
      {/* Long code reads better full width: stack the two lists when any line is long. */}
      <div className={`${styles.board} ${wide ? styles.boardStacked : ''}`}>
        <div className={styles.col}>
          <p className={styles.colHead}>
            Your code <span>{seq.length} lines</span>
          </p>
          {seq.length === 0 ? (
            <p className={styles.empty}>Pick lines from the list to build the code here, top to bottom.</p>
          ) : (
            <ol className={styles.answer}>
              {seq.map((it, p) => (
                <li key={it.key} className={`${styles.line} ${wrongAt.has(p) ? styles.lineWrong : ''}`}>
                  <span className={styles.num}>{p + 1}</span>
                  <code className={styles.text}>{shown(p, it)}</code>
                  {!locked && (
                    <span className={styles.tools}>
                      <button type="button" aria-label={`Move line ${p + 1} up`} disabled={p === 0} onClick={() => move(p, p - 1)}>
                        ↑
                      </button>
                      <button
                        type="button"
                        aria-label={`Move line ${p + 1} down`}
                        disabled={p === seq.length - 1}
                        onClick={() => move(p, p + 1)}>
                        ↓
                      </button>
                      <button
                        type="button"
                        aria-label={`Remove line ${p + 1}`}
                        onClick={() => edit(placed.filter((k) => k !== it.key))}>
                        ×
                      </button>
                    </span>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
        <div className={styles.col}>
          <p className={styles.colHead}>
            Available lines <span>{pool.length} left</span>
          </p>
          {pool.length === 0 ? (
            <p className={styles.empty}>Every line is placed.</p>
          ) : (
            <ul className={styles.pool}>
              {pool.map((it) => (
                <li key={it.key}>
                  <button type="button" className={styles.poolLine} disabled={locked} onClick={() => edit([...placed, it.key])}>
                    <code>{it.text.trim()}</code>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {status === 'right' && (
        <Feedback tone="ok" word="Correct">
          {explain && <Rich>{explain}</Rich>}
        </Feedback>
      )}
      {status === 'wrong' && (
        <Feedback tone="warn" word="Not yet">
          {usedDistractors.length > 0 ? (
            usedDistractors.map((d) => (
              <p key={d.key}>
                <code>{d.text.trim()}</code> does not belong.{' '}
                {d.why && <Rich>{d.why}</Rich>}
              </p>
            ))
          ) : seq.length < lines.length ? (
            <p>
              {lines.length - seq.length === 1 ? 'One line is' : `${lines.length - seq.length} lines are`} still missing.
            </p>
          ) : (
            <p>
              {inPlace} of {lines.length} lines are in the right place. The marked lines need to move.
            </p>
          )}
        </Feedback>
      )}
      {status === 'shown' && (
        <Feedback tone="info" word="Answer shown">
          {explain && <Rich>{explain}</Rich>}
        </Feedback>
      )}

      <Actions>
        <Button variant="primary" onClick={check} disabled={seq.length === 0 || locked}>
          Check
        </Button>
        {placed.length > 0 && !locked && (
          <Button onClick={() => edit([])}>Start over</Button>
        )}
        {attempts >= 2 && status === 'wrong' && (
          <Button
            variant="ghost"
            onClick={() => {
              setPlaced(lines.map((_, i) => `l${i}`));
              setStatus('shown');
            }}>
            Show the answer
          </Button>
        )}
        {status === 'shown' && (
          <Button
            variant="ghost"
            onClick={() => {
              setPlaced([]);
              setAttempts(0);
              setStatus('idle');
            }}>
            Try again
          </Button>
        )}
      </Actions>
    </ExerciseFrame>
  );
}
