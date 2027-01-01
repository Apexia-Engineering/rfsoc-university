// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A one-page checklist that can be printed on its own, out of the middle of a long page.
import React, {useEffect} from 'react';
import {Button, Rich} from '@site/src/components/Exercise';
import styles from './checklist.module.css';

const ONLY = 'print-checklist-only';

export default function Checklist({title, groups}: {title: string; groups: {name: string; items: string[]}[]}): React.ReactElement {
  useEffect(() => {
    const off = () => document.body.classList.remove(ONLY);
    window.addEventListener('afterprint', off);
    return () => window.removeEventListener('afterprint', off);
  }, []);
  return (
    <section className={styles.sheet} aria-label={title}>
      <div className={styles.head}>
        <p className={styles.title}>{title}</p>
        <Button
          className={styles.print}
          onClick={() => {
            document.body.classList.add(ONLY);
            window.print();
          }}>
          Print this page
        </Button>
      </div>
      {groups.map((g) => (
        <div key={g.name} className={styles.group}>
          <p className={styles.name}>{g.name}</p>
          <ul>
            {g.items.map((i) => (
              <li key={i}>
                <Rich>{i}</Rich>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className={styles.origin}>university.apexia-us.com/judging-results</p>
    </section>
  );
}
