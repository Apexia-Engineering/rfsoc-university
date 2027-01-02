// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Shared frame, feedback line and text helpers for every exercise component.
import React, {useCallback} from 'react';
import {setSolved, useProgress} from '@site/src/lib/progress';
import styles from './styles.module.css';

export type Text = string | React.ReactNode;

/**
 * Renders author text. Strings get `inline code` from backticks and keep line
 * breaks; anything else (JSX from MDX) renders as is.
 */
export function Rich({children}: {children?: Text}): React.ReactElement | null {
  if (children === undefined || children === null) return null;
  if (typeof children !== 'string') return <>{children}</>;
  const parts = children.split(/(`[^`]+`)/g);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith('`') && part.endsWith('`') && part.length > 1 ? (
          <code key={i}>{part.slice(1, -1)}</code>
        ) : (
          <React.Fragment key={i}>{part}</React.Fragment>
        ),
      )}
    </>
  );
}

/** Whether this exercise has been solved in this browser, and a setter. */
export function useSolved(id: string): [boolean, (solved: boolean) => void] {
  const progress = useProgress();
  const mark = useCallback((solved: boolean) => setSolved(id, solved), [id]);
  return [Boolean(progress.solved[id]), mark];
}

export type Tone = 'ok' | 'warn' | 'info' | 'neutral';

/** A status line: word first, then form, then colour, as the brand asks. */
export function Feedback({
  tone,
  word,
  children,
}: {
  tone: Tone;
  word: string;
  children?: React.ReactNode;
}): React.ReactElement {
  return (
    <div className={`${styles.feedback} ${styles[`tone_${tone}`]}`} role="status">
      <span className={styles.feedbackWord}>
        <span className={styles.form} aria-hidden="true" />
        {word}
      </span>
      {children && <div className={styles.feedbackBody}>{children}</div>}
    </div>
  );
}

const KIND_LABEL = {
  quiz: 'Quiz',
  problem: 'Problem',
  puzzle: 'Timing puzzle',
  arrange: 'Arrange the code',
  gut: 'Gut check',
  ask: 'Interview question',
} as const;

export type Kind = keyof typeof KIND_LABEL;

export function ExerciseFrame({
  id,
  kind,
  title,
  solved,
  children,
}: {
  id: string;
  kind: Kind;
  title?: Text;
  solved: boolean;
  children: React.ReactNode;
}): React.ReactElement {
  const titleId = `ex-${id}`;
  return (
    <section className={styles.frame} data-exercise={id} data-solved={solved || undefined} aria-labelledby={titleId}>
      <header className={styles.head}>
        <span className={styles.kind}>{KIND_LABEL[kind]}</span>
        <h3 className={styles.title} id={titleId}>
          {title ? <Rich>{title}</Rich> : KIND_LABEL[kind]}
        </h3>
        {solved && (
          <span className={styles.solved}>
            <span className={styles.form} aria-hidden="true" />
            Solved
          </span>
        )}
      </header>
      <div className={styles.body}>{children}</div>
    </section>
  );
}

/** Buttons row used by every exercise. */
export function Actions({children}: {children: React.ReactNode}): React.ReactElement {
  return <div className={styles.actions}>{children}</div>;
}

export function Button({
  variant = 'default',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {variant?: 'primary' | 'default' | 'ghost'}): React.ReactElement {
  return <button type="button" {...props} className={`${styles.btn} ${styles[`btn_${variant}`]} ${props.className ?? ''}`} />;
}

export {styles as exerciseStyles};
