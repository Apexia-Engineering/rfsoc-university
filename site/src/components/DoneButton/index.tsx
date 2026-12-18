// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// End-of-lesson control: mark the lesson done, see course progress, go to the next lesson.
import React, {useEffect, useState} from 'react';
import Link from '@docusaurus/Link';
import {useAllDocsData} from '@docusaurus/plugin-content-docs/client';
import {setDone, useProgress} from '@site/src/lib/progress';
import {useAccount} from '@site/src/lib/account';
import styles from './styles.module.css';

type Props = {docId: string; next?: {permalink: string; title: string}};

export default function DoneButton({docId, next}: Props): React.ReactElement {
  const progress = useProgress();
  const account = useAccount();
  const done = Boolean(progress.done[docId]);
  const course = docId.split('/')[0];
  const docs = useAllDocsData().default?.versions[0]?.docs ?? [];
  const lessons = docs.filter((d) => d.id.startsWith(`${course}/`) && !d.id.endsWith('/index'));
  const count = lessons.filter((d) => progress.done[d.id]).length;

  // Exercises rendered on this page, found once the page has mounted.
  const [exercises, setExercises] = useState<string[]>([]);
  useEffect(() => {
    const ids = Array.from(document.querySelectorAll<HTMLElement>('[data-exercise]')).map((el) => el.dataset.exercise!);
    setExercises(Array.from(new Set(ids)));
  }, [docId]);
  const solved = exercises.filter((id) => progress.solved[id]).length;

  return (
    <div className={styles.box}>
      <button
        type="button"
        className={`${styles.button} ${done ? styles.isDone : ''}`}
        aria-pressed={done}
        onClick={() => setDone(docId, !done)}>
        <span className={styles.check} aria-hidden="true" />
        {done ? 'Done' : 'Mark this lesson done'}
      </button>
      <span className={styles.count}>
        {count} of {lessons.length} lesson{lessons.length === 1 ? '' : 's'} in this course done
        {exercises.length > 0 && (
          <>
            <br />
            {solved} of {exercises.length} exercise{exercises.length === 1 ? '' : 's'} on this page solved
          </>
        )}
      </span>
      {done && next && (
        <Link className={styles.next} to={next.permalink}>
          Next: {next.title}
        </Link>
      )}
      <span className={styles.privacy}>
        {account.status === 'signed-in' ? (
          <>Progress is saved to your <Link to="/account">profile</Link>.</>
        ) : account.status === 'off' ? (
          'Progress is saved in this browser only.'
        ) : (
          <>
            Progress is saved in this browser. <Link to="/account">Sign in</Link> to keep it on every device.
          </>
        )}
      </span>
    </div>
  );
}
