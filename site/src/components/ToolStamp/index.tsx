// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The label line at the top of a lesson: which pinned tools it was tested with.
// A lesson with `board_check: pending` in its front matter has steps that have not yet
// been run on a real board, so the stamp says "Written for" and flags it.
import React from 'react';
import {versions} from '@site/src/lib/catalog';
import styles from './styles.module.css';

export default function ToolStamp({
  tools,
  pending = false,
}: {
  tools: string[];
  /** The board steps on this page have not yet been run on hardware. */
  pending?: boolean;
}): React.ReactElement | null {
  if (!tools?.length) return null;
  const label = pending ? 'Written for' : 'Tested with';
  return (
    <div className={styles.stamp} aria-label={label}>
      <span className={styles.key}>{label}</span>
      {tools.map((k) => {
        const t = versions.tools[k];
        return (
          <span key={k} className={styles.tool} title={t?.note ?? ''}>
            {t ? `${t.label} ${t.version}` : k}
          </span>
        );
      })}
      {pending && (
        <span className={styles.pending} title="The steps that need a board have not been run on one yet. The course page says what has been checked.">
          Board run pending
        </span>
      )}
      <span className={styles.asof}>pins as of {versions.as_of}</span>
    </div>
  );
}
