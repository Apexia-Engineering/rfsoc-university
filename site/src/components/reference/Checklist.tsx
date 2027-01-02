// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A one-page checklist that can be printed on its own, out of the middle of a long page.
import React, {useRef} from 'react';
import {Button, Rich} from '@site/src/components/Exercise';
import styles from './checklist.module.css';

/** Prints one element: everything beside it, at every level up to the body, sits out this print. */
function printOnly(el: HTMLElement): void {
  const out: Element[] = [];
  for (let n: HTMLElement | null = el; n && n !== document.body; n = n.parentElement) {
    for (const s of Array.from(n.parentElement?.children ?? [])) if (s !== n) out.push(s);
  }
  out.forEach((s) => s.setAttribute('data-sits-out-print', ''));
  window.addEventListener('afterprint', () => out.forEach((s) => s.removeAttribute('data-sits-out-print')), {once: true});
  window.print();
}

export default function Checklist({title, groups}: {title: string; groups: {name: string; items: string[]}[]}): React.ReactElement {
  const sheet = useRef<HTMLElement>(null);
  return (
    <section ref={sheet} className={styles.sheet} aria-label={title}>
      <div className={styles.head}>
        <p className={styles.title}>{title}</p>
        <Button className={styles.print} onClick={() => sheet.current && printOnly(sheet.current)}>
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
