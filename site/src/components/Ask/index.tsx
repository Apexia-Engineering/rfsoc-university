// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// An interview-style question: answer it out loud, then compare with a strong answer and what a
// weak one leaves out. Entries live in courses/<course>/questions.yaml.
import React, {useState} from 'react';
import {Actions, Button, ExerciseFrame, Rich, useSolved} from '@site/src/components/Exercise';
import styles from './styles.module.css';

export type QuestionEntry = {
  id: string;
  level: 'new-grad' | 'engineer' | 'senior';
  question: string;
  answer: string;
  weak: string;
  follow?: string;
  lesson?: string;
  course?: string;
};
export const LEVEL: Record<QuestionEntry['level'], string> = {'new-grad': 'New grad', engineer: 'Engineer', senior: 'Senior'};

export default function Ask({json}: {id: string; json?: string}): React.ReactElement | null {
  if (!json) return null;
  return <AskCard q={JSON.parse(json) as QuestionEntry} />;
}

export function AskCard({q}: {q: QuestionEntry}): React.ReactElement {
  const [solved, markSolved] = useSolved(q.id);
  const [open, setOpen] = useState(false);
  return (
    <ExerciseFrame id={q.id} kind="ask" title={q.question} solved={solved}>
      <p className={styles.level}>{LEVEL[q.level]} level. Answer it out loud first, in under a minute.</p>
      {open && (
        <div className={styles.answer}>
          <p className={styles.head}>A strong answer</p>
          <p>
            <Rich>{q.answer}</Rich>
          </p>
          <p className={styles.head}>What a weak answer leaves out</p>
          <p>
            <Rich>{q.weak}</Rich>
          </p>
          {q.follow && (
            <>
              <p className={styles.head}>Expect this follow-up</p>
              <p>
                <Rich>{q.follow}</Rich>
              </p>
            </>
          )}
        </div>
      )}
      <Actions>
        {!open && (
          <Button variant="primary" onClick={() => setOpen(true)}>
            Show a strong answer
          </Button>
        )}
        {open && !solved && (
          <Button variant="primary" onClick={() => markSolved(true)}>
            I had it
          </Button>
        )}
        {open && (
          <Button variant="ghost" onClick={() => setOpen(false)}>
            {solved ? 'Hide the answer' : 'Not yet, hide it'}
          </Button>
        )}
      </Actions>
    </ExerciseFrame>
  );
}
