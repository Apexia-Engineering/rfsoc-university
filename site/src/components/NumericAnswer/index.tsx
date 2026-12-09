// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A worked problem with a numeric answer. `traps` catch the common wrong answers
// and explain the mistake behind each one.
import React, {useId, useState} from 'react';
import {Actions, Button, ExerciseFrame, Feedback, Rich, useSolved, type Text} from '@site/src/components/Exercise';
import styles from './styles.module.css';

export type Trap = {value: number; why: Text; tolerance?: number};

type Status = 'idle' | 'right' | 'trap' | 'wrong' | 'invalid' | 'shown';

/** Accepts 1.5, 1,5, -0.25, 2.4576e9 and stray spaces. */
export function parseNumber(raw: string): number | null {
  let s = raw.trim().replace(/\s+/g, '');
  if (!s) return null;
  if (!s.includes('.') && /^-?\d+,\d+$/.test(s)) s = s.replace(',', '.');
  s = s.replace(/,/g, '');
  if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(s)) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

export default function NumericAnswer({
  id,
  title,
  prompt,
  answer,
  tolerance,
  unit,
  traps = [],
  hint,
  explain,
  direction = false,
}: {
  id: string;
  title?: Text;
  prompt: Text;
  answer: number;
  /** Absolute tolerance in the answer's unit. Defaults to 0.1 % of the answer. */
  tolerance?: number;
  unit?: string;
  traps?: Trap[];
  hint?: Text;
  explain?: Text;
  /** Say whether a wrong answer is too high or too low. */
  direction?: boolean;
}): React.ReactElement {
  const [solved, markSolved] = useSolved(id);
  const [raw, setRaw] = useState('');
  const [status, setStatus] = useState<Status>('idle');
  const [trap, setTrap] = useState<Trap | null>(null);
  const [attempts, setAttempts] = useState(0);
  const [last, setLast] = useState<number | null>(null);
  const inputId = useId();
  const tol = tolerance ?? Math.max(Math.abs(answer) * 1e-3, 1e-12);

  const check = (e?: React.FormEvent) => {
    e?.preventDefault();
    const v = parseNumber(raw);
    if (v === null) {
      setStatus('invalid');
      return;
    }
    setAttempts((a) => a + 1);
    setLast(v);
    if (Math.abs(v - answer) <= tol) {
      setStatus('right');
      markSolved(true);
      return;
    }
    const hit = traps.find((t) => Math.abs(v - t.value) <= (t.tolerance ?? tol));
    setTrap(hit ?? null);
    setStatus(hit ? 'trap' : 'wrong');
  };

  const shown = status === 'shown';

  return (
    <ExerciseFrame id={id} kind="problem" title={title} solved={solved}>
      <div className={styles.prompt}>
        <Rich>{prompt}</Rich>
      </div>
      <form className={styles.row} onSubmit={check}>
        <label htmlFor={inputId} className={styles.label}>
          Your answer
        </label>
        <span className={styles.field}>
          <input
            id={inputId}
            className={styles.input}
            type="text"
            inputMode="decimal"
            autoComplete="off"
            spellCheck={false}
            value={raw}
            disabled={shown}
            onChange={(e) => {
              setRaw(e.target.value);
              if (status !== 'idle' && status !== 'right') setStatus('idle');
            }}
          />
          {unit && <span className={styles.unit}>{unit}</span>}
        </span>
        <Button variant="primary" type="submit" disabled={!raw.trim() || shown || status === 'right'}>
          Check
        </Button>
      </form>

      {status === 'invalid' && (
        <Feedback tone="warn" word="Not a number">
          Type digits only, for example <code>1.25</code>
          {unit ? (
            <>
              . The unit is already <code>{unit}</code>.
            </>
          ) : (
            '.'
          )}
        </Feedback>
      )}
      {status === 'right' && (
        <Feedback tone="ok" word="Correct">
          {explain && <Rich>{explain}</Rich>}
        </Feedback>
      )}
      {status === 'trap' && trap && (
        <Feedback tone="warn" word="Not yet">
          <Rich>{trap.why}</Rich>
        </Feedback>
      )}
      {status === 'wrong' && (
        <Feedback tone="warn" word="Not yet">
          {direction && last !== null && <p>That is too {last > answer ? 'high' : 'low'}.</p>}
          {hint ? (
            <p>
              <strong>Hint:</strong> <Rich>{hint}</Rich>
            </p>
          ) : (
            !direction && <p>Check each step and try again.</p>
          )}
        </Feedback>
      )}
      {shown && (
        <Feedback tone="info" word="Answer shown">
          <p>
            <code>
              {answer}
              {unit ? ` ${unit}` : ''}
            </code>
          </p>
          {explain && <Rich>{explain}</Rich>}
        </Feedback>
      )}

      {attempts >= 2 && status !== 'right' && !shown && (
        <Actions>
          <Button variant="ghost" onClick={() => setStatus('shown')}>
            Show the answer
          </Button>
        </Actions>
      )}
      {shown && (
        <Actions>
          <Button
            variant="ghost"
            onClick={() => {
              setRaw('');
              setAttempts(0);
              setStatus('idle');
            }}>
            Try again
          </Button>
        </Actions>
      )}
    </ExerciseFrame>
  );
}
