// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A course's planned modules, numbered, from catalog.yaml.
import React from 'react';
import {courseById} from '@site/src/lib/catalog';
import styles from './styles.module.css';

export default function ModuleList({id}: {id: string}): React.ReactElement | null {
  const c = courseById(id);
  if (!c) return null;
  return (
    <ol className={styles.list}>
      {c.modules.map((m, i) => (
        <li key={m}>
          <span className={styles.num}>{String(i + 1).padStart(2, '0')}</span>
          <span>{m}</span>
        </li>
      ))}
    </ol>
  );
}
