// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Multiple-choice quiz. One answer index gives radio buttons, an array gives checkboxes.
// Each wrong choice can carry `why`, shown when the learner picks it.
import React, {useEffect, useId, useState} from 'react';
import {Actions, Button, ExerciseFrame, Feedback, Rich, useSolved, type Text} from '@site/src/components/Exercise';
import styles from './styles.module.css';

export type Choice = string | {text: Text; why?: Text; code?: boolean};

export type Question = {
  prompt: Text;
  choices: Choice[];
  /** Index of the right choice, or indexes when several are right. */
  answer: number | number[];
  /** Shown once the question is answered or revealed. */
  explain?: Text;
  /** Shown after the first wrong attempt. */
  hint?: Text;
};

type Status = 'idle' | 'right' | 'wrong' | 'shown';

const norm = (c: Choice) => (typeof c === 'string' ? {text: c} : c);
const isCode = (c: {text: Text; code?: boolean}) =>
  c.code ?? (typeof c.text === 'string' && c.text.includes('\n'));

function QuestionBlock({
  q,
  index,
  total,
  onStatus,
}: {
  q: Question;
  index: number;
  total: number;
  onStatus: (s: Status) => void;
}): React.ReactElement {
  const multi = Array.isArray(q.answer);
  const right = new Set(Array.isArray(q.answer) ? q.answer : [q.answer]);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [status, setStatus] = useState<Status>('idle');
  const [attempts, setAttempts] = useState(0);
  const name = useId();
  const choices = q.choices.map(norm);

  useEffect(() => onStatus(status), [status]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = (i: number) => {
    if (status === 'shown') return;
    const next = new Set(multi ? picked : []);
    if (multi && next.has(i)) next.delete(i);
    else next.add(i);
    setPicked(next);
    if (status !== 'idle') setStatus('idle');
  };

  const check = () => {
    const ok = picked.size === right.size && [...picked].every((i) => right.has(i));
    setAttempts((a) => a + 1);
    setStatus(ok ? 'right' : 'wrong');
  };

  const wrongPicks = [...picked].filter((i) => !right.has(i));
  const missing = [...right].filter((i) => !picked.has(i)).length;
  const reveal = status === 'shown';

  return (
    <fieldset className={styles.question}>
      <legend className={styles.prompt}>
        {total > 1 && (
          <span className={styles.count}>
            {index + 1} of {total}
          </span>
        )}
        <Rich>{q.prompt}</Rich>
      </legend>
      {multi && <p className={styles.multiNote}>Choose every answer that applies.</p>}
      <div className={styles.choices}>
        {choices.map((c, i) => {
          const checked = picked.has(i);
          const mark =
            reveal && right.has(i) ? styles.isAnswer : status === 'wrong' && checked && !right.has(i) ? styles.isWrong : '';
          return (
            <label key={i} className={`${styles.choice} ${checked ? styles.isPicked : ''} ${mark}`}>
              <input
                type={multi ? 'checkbox' : 'radio'}
                name={name}
                checked={checked}
                disabled={reveal}
                onChange={() => toggle(i)}
              />
              <span className={styles.choiceText}>
                {isCode(c) && typeof c.text === 'string' ? (
                  <pre className={styles.code}>
                    <code>{c.text}</code>
                  </pre>
                ) : (
                  <Rich>{c.text}</Rich>
                )}
                {reveal && right.has(i) && <span className={styles.tag}>Answer</span>}
              </span>
            </label>
          );
        })}
      </div>

      {status === 'right' && (
        <Feedback tone="ok" word="Correct">
          {q.explain && <Rich>{q.explain}</Rich>}
        </Feedback>
      )}
      {status === 'wrong' && (
        <Feedback tone="warn" word="Not yet">
          {wrongPicks.map((i) =>
            choices[i].why ? (
              <p key={i}>
                <Rich>{choices[i].why}</Rich>
              </p>
            ) : null,
          )}
          {multi && wrongPicks.length === 0 && missing > 0 && (
            <p>
              Close. {missing === 1 ? 'One more choice is' : `${missing} more choices are`} right.
            </p>
          )}
          {attempts >= 1 && q.hint && (
            <p>
              <strong>Hint:</strong> <Rich>{q.hint}</Rich>
            </p>
          )}
        </Feedback>
      )}
      {reveal && (
        <Feedback tone="info" word="Answer shown">
          {q.explain && <Rich>{q.explain}</Rich>}
        </Feedback>
      )}

      <Actions>
        <Button variant="primary" onClick={check} disabled={picked.size === 0 || reveal || status === 'right'}>
          Check
        </Button>
        {attempts >= 2 && status !== 'right' && !reveal && (
          <Button variant="ghost" onClick={() => setStatus('shown')}>
            Show the answer
          </Button>
        )}
        {reveal && (
          <Button
            variant="ghost"
            onClick={() => {
              setPicked(new Set());
              setAttempts(0);
              setStatus('idle');
            }}>
            Try again
          </Button>
        )}
      </Actions>
    </fieldset>
  );
}

export default function Quiz({
  id,
  title,
  questions,
}: {
  id: string;
  title?: Text;
  questions: Question[];
}): React.ReactElement {
  const [solved, markSolved] = useSolved(id);
  const [statuses, setStatuses] = useState<Status[]>(() => questions.map(() => 'idle'));

  useEffect(() => {
    if (statuses.length && statuses.every((s) => s === 'right')) markSolved(true);
  }, [statuses, markSolved]);

  const rightCount = statuses.filter((s) => s === 'right').length;

  return (
    <ExerciseFrame id={id} kind="quiz" title={title} solved={solved}>
      {questions.map((q, i) => (
        <div key={i} className={styles.qwrap}>
          <QuestionBlock
            q={q}
            index={i}
            total={questions.length}
            onStatus={(s) => setStatuses((prev) => prev.map((p, j) => (j === i ? s : p)))}
          />
        </div>
      ))}
      {questions.length > 1 && (
        <p className={styles.tally} aria-live="polite">
          {rightCount} of {questions.length} answered correctly
        </p>
      )}
    </ExerciseFrame>
  );
}
