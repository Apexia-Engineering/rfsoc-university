// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The spec block at the top of every course page, read from catalog.yaml.
import React from 'react';
import Link from '@docusaurus/Link';
import {catalog, courseById, HARDWARE, STATUS, toolLabel} from '@site/src/lib/catalog';
import styles from './styles.module.css';

export default function CourseMeta({id}: {id: string}): React.ReactElement {
  const c = courseById(id);
  if (!c) return <p>Unknown course: {id}</p>;
  const group = catalog.groups.find((g) => g.id === c.group);
  const rows: [string, React.ReactNode][] = [
    ['Course', `${c.code} · ${group?.title ?? c.group}`],
    ['Status', `${STATUS[c.status]} · Phase ${c.phase}`],
    [
      'Hardware',
      c.board_optional
        ? `None to start. ${HARDWARE[c.hardware] ?? c.hardware} for the closing smoke test.`
        : HARDWARE[c.hardware] ?? c.hardware,
    ],
    ['Tools', c.tools.length ? c.tools.map(toolLabel).join(' · ') : 'None'],
    [
      'Take first',
      c.needs.length
        ? c.needs.map((n, i) => {
            const p = courseById(n);
            return (
              <React.Fragment key={n}>
                {i > 0 && ' · '}
                <Link to={`/courses/${n}`}>{p ? `${p.code} ${p.title}` : n}</Link>
              </React.Fragment>
            );
          })
        : 'Nothing',
    ],
  ];
  if (c.texts?.length) {
    rows.push([
      'Builds on',
      c.texts.map((t, i) => {
        const tx = catalog.texts[t];
        if (!tx) return t;
        const label = `${tx.title} (${tx.authors})`;
        return (
          <React.Fragment key={t}>
            {i > 0 && ' · '}
            {tx.url ? <Link href={tx.url}>{label}</Link> : label}
          </React.Fragment>
        );
      }),
    ]);
  }
  return (
    <dl className={styles.meta}>
      {rows.map(([k, v]) => (
        <div key={k} className={styles.row}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}
