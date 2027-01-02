// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Which labs run on a laptop with free tools, by course. Read from each lab's own lab.yaml when the
// site is built, so the list is never older than the labs.
import React from 'react';
import {catalog, HARDWARE} from '@site/src/lib/catalog';
import {Module} from './index';
import styles from './labs.module.css';

type Lab = {course: string; title: string; ci: string};
declare const require: {context(dir: string, deep: boolean, match: RegExp): {keys(): string[]; (key: string): {default: string}}};
// raw-loader gives the text of each file; only the two fields below are read from it.
const files = require.context('!!raw-loader!../../../../courses', true, /^\.\/[a-z0-9][^/]*\/labs\/[^/]+\/lab\.yaml$/);
const field = (text: string, name: string): string => new RegExp(`^${name}:\\s*["']?(.*?)["']?\\s*(?:#.*)?$`, 'm').exec(text)?.[1] ?? '';
const LABS: Lab[] = files.keys().map((k) => {
  const text = files(k).default;
  return {course: k.split('/')[1], title: field(text, 'title').replace(/\\"/g, '"'), ci: field(text, 'ci')};
});

const rows = catalog.courses.map((c) => {
  const labs = LABS.filter((l) => l.course === c.id);
  return {c, free: labs.filter((l) => l.ci === 'sim'), other: labs.filter((l) => l.ci !== 'sim')};
});

/** How many labs there are, and how many of them need nothing but free tools. */
export function LabCount(): React.ReactElement {
  const free = LABS.filter((l) => l.ci === 'sim').length;
  return (
    <>
      {free} of the {LABS.length} labs
    </>
  );
}

export default function LabList(): React.ReactElement {
  return (
    <div className={styles.list}>
      {rows.map(({c, free, other}) => {
        const board = c.hardware === 'none' ? 'No board' : c.board_optional ? `${HARDWARE[c.hardware]}, last lab only` : HARDWARE[c.hardware];
        return (
          <div key={c.id} className={styles.row}>
            <p className={styles.course}>
              <Module c={c.id} />
            </p>
            <p className={c.hardware === 'none' ? styles.none : styles.board}>{board}</p>
            {free.length + other.length > 0 ? (
              <details>
                <summary>
                  {free.length} {free.length === 1 ? 'lab runs' : 'labs run'} on a laptop
                  {other.length > 0 && `, ${other.length} ${other.length === 1 ? 'needs' : 'need'} Vivado or a board`}
                </summary>
                <ul>
                  {free.map((l) => (
                    <li key={l.title}>{l.title}</li>
                  ))}
                  {other.map((l) => (
                    <li key={l.title}>
                      {l.title} <span>({l.ci === 'board' ? 'board' : 'Vivado'})</span>
                    </li>
                  ))}
                </ul>
              </details>
            ) : (
              <p className={styles.soon}>No labs yet</p>
            )}
          </div>
        );
      })}
    </div>
  );
}
