// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Credits the source texts a lesson draws on, with the parts it uses. Every page
// adapted from a book carries one, at the foot of the page.
//   <Sources from={{'free-range-vhdl': 'chapter 4', 'fpgas-vhdl-first-steps': 'sections 4.5 and 5.1'}} />
import React from 'react';
import Link from '@docusaurus/Link';
import {catalog} from '@site/src/lib/catalog';
import styles from './styles.module.css';

export default function Sources({
  from,
  note,
}: {
  /** Text id from catalog.yaml `texts`, mapped to the parts this page uses. */
  from: Record<string, string>;
  /** Anything else to say, such as what this page adds that the texts do not cover. */
  note?: React.ReactNode;
}): React.ReactElement {
  return (
    <aside className={styles.sources} aria-label="Sources">
      <p className={styles.label}>Sources</p>
      {Object.keys(from).length > 0 && (
      <ul>
        {Object.entries(from).map(([id, parts]) => {
          const t = catalog.texts[id];
          if (!t) return <li key={id}>Unknown text: {id}</li>;
          const title = <cite>{t.title}</cite>;
          return (
            <li key={id}>
              {t.url ? <Link href={t.url}>{title}</Link> : title} by {t.authors} ({t.edition}), {parts}.{' '}
              {t.credit && <span className={styles.credit}>{t.credit}</span>}
            </li>
          );
        })}
      </ul>
      )}
      {note && <p className={styles.note}>{note}</p>}
    </aside>
  );
}
