// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Gut check: the learner sees a result (a plot, a log, a report) and decides whether to trust it,
// then says what gave it away. Once answered, the page says what an experienced engineer looks
// at first. This is practice at judging results, so the evidence comes before any explanation.
import React, {useId, useState} from 'react';
import {Actions, Button, ExerciseFrame, Feedback, Rich, useSolved, type Text} from '@site/src/components/Exercise';
import styles from './styles.module.css';

export type Call = 'believe' | 'check' | 'wrong';
const CALLS: [Call, string][] = [
  ['believe', 'Believe it'],
  ['check', 'Check it first'],
  ['wrong', 'It is wrong'],
];
export type Reason = string | {text: Text; why?: Text};
const norm = (r: Reason) => (typeof r === 'string' ? {text: r, why: undefined} : r);

export default function GutCheck({
  id,
  title,
  ask = 'Would you trust this result?',
  call,
  callWhy = {},
  reasonPrompt = 'What gave it away?',
  reasons,
  reason,
  tell,
  children,
}: {
  id: string;
  title?: Text;
  ask?: Text;
  /** The right call. */
  call: Call;
  /** What to say to a learner who makes one of the other calls. */
  callWhy?: Partial<Record<Call, Text>>;
  reasonPrompt?: Text;
  reasons?: Reason[];
  /** Index of the right reason. */
  reason?: number;
  /** What an experienced engineer sees first, and the quick check they would run. */
  tell: Text;
  children: React.ReactNode;
}): React.ReactElement {
  const [solved, markSolved] = useSolved(id);
  const [picked, setPicked] = useState<Call | null>(null);
  const [why, setWhy] = useState<number | null>(null);
  const [tries, setTries] = useState(0);
  const [shown, setShown] = useState(false);
  const name = useId();
  const callRight = picked === call;
  const needReason = Boolean(reasons?.length);
  const done = callRight && (!needReason || why === reason);
  const over = done || shown;

  const pickCall = (c: Call) => {
    if (over) return;
    setPicked(c);
    if (c !== call) setTries((t) => t + 1);
    else if (!needReason) markSolved(true);
  };
  const pickReason = (i: number) => {
    if (over) return;
    setWhy(i);
    if (i === reason) markSolved(true);
    else setTries((t) => t + 1);
  };

  return (
    <ExerciseFrame id={id} kind="gut" title={title} solved={solved}>
      <div className={styles.evidence}>{children}</div>
      <p className={styles.ask}>
        <Rich>{ask}</Rich>
      </p>
      <div className={styles.calls} role="group" aria-label="Your call">
        {CALLS.map(([c, label]) => (
          <button
            key={c}
            type="button"
            data-call={c}
            className={`${styles.call} ${styles[`c_${c}`]} ${picked === c ? styles.on : ''}`}
            aria-pressed={picked === c}
            disabled={over && picked !== c}
            onClick={() => pickCall(c)}>
            <span className={styles.form} aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
      {picked && !callRight && !shown && (
        <Feedback tone="warn" word="Look again">
          <Rich>{callWhy[picked] ?? 'Look at the numbers again, and at the conditions they were taken under.'}</Rich>
        </Feedback>
      )}
      {(callRight || shown) && needReason && (
        <fieldset className={styles.reasons}>
          <legend className={styles.ask}>
            <Rich>{reasonPrompt}</Rich>
          </legend>
          {reasons!.map((r, i) => (
            <label key={i} className={`${styles.reason} ${(over && i === reason) || why === i ? styles.reasonOn : ''}`}>
              <input type="radio" name={name} checked={why === i} disabled={over} onChange={() => pickReason(i)} />
              <span>
                <Rich>{norm(r).text}</Rich>
              </span>
            </label>
          ))}
          {why !== null && why !== reason && !shown && (
            <Feedback tone="warn" word="Not that">
              <Rich>{norm(reasons![why]).why ?? 'That is true of many good results too. Look for what only a bad one shows.'}</Rich>
            </Feedback>
          )}
        </fieldset>
      )}
      {over && (
        <Feedback tone={done ? 'ok' : 'info'} word={done ? 'Good call' : 'Answer shown'}>
          <p className={styles.tellHead}>What an experienced engineer sees first</p>
          <Rich>{tell}</Rich>
        </Feedback>
      )}
      <Actions>
        {tries >= 2 && !over && (
          <Button variant="ghost" onClick={() => setShown(true)}>
            Show the answer
          </Button>
        )}
        {shown && (
          <Button
            variant="ghost"
            onClick={() => {
              setShown(false);
              setPicked(null);
              setWhy(null);
              setTries(0);
            }}>
            Try again
          </Button>
        )}
      </Actions>
    </ExerciseFrame>
  );
}
