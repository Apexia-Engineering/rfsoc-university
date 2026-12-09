// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The label line at the top of a lesson: which pinned tools it was tested with.
import React from 'react';
import {versions} from '@site/src/lib/catalog';
import styles from './styles.module.css';

export default function ToolStamp({tools}: {tools: string[]}): React.ReactElement | null {
  if (!tools?.length) return null;
  return (
    <div className={styles.stamp} aria-label="Tested with">
      <span className={styles.key}>Tested with</span>
      {tools.map((k) => {
        const t = versions.tools[k];
        return (
          <span key={k} className={styles.tool} title={t?.note ?? ''}>
            {t ? `${t.label} ${t.version}` : k}
          </span>
        );
      })}
      <span className={styles.asof}>pins as of {versions.as_of}</span>
    </div>
  );
}
