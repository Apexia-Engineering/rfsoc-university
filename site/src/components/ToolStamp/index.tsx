// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The label line at the top of a lesson: which pinned tools it was tested with, and what has
// not been checked yet. From the lesson's front matter:
//   board_check: pending      steps on a real board have not been run
//   tool_check: pending       steps in a licensed or vendor tool (Vivado, Vitis, MATLAB) have not been run
//   engineer_review: pending  an engineer has not yet worked through the page
import React from 'react';
import {versions} from '@site/src/lib/catalog';
import styles from './styles.module.css';

const PENDING = {
  board: ['Board run pending', 'The steps that need a board have not been run on one yet.'],
  tool: ['Tool run pending', 'The steps in the vendor tools have been written from the documentation and not run yet.'],
  review: ['Engineer review pending', 'Checked by simulation and against the sources it cites. An engineer has not yet worked through it.'],
} as const;

export default function ToolStamp({
  tools,
  pending = false,
  toolPending = false,
  reviewPending = false,
}: {
  tools: string[];
  /** The board steps on this page have not yet been run on hardware. */
  pending?: boolean;
  toolPending?: boolean;
  reviewPending?: boolean;
}): React.ReactElement | null {
  const flags = [pending && PENDING.board, toolPending && PENDING.tool, reviewPending && PENDING.review].filter(
    (f): f is (typeof PENDING)['board'] => Boolean(f),
  );
  if (!tools?.length && !flags.length) return null;
  const label = pending || toolPending ? 'Written for' : 'Tested with';
  return (
    <div className={styles.stamp} aria-label={tools?.length ? label : 'Status'}>
      {tools?.length > 0 && <span className={styles.key}>{label}</span>}
      {tools?.map((k) => {
        const t = versions.tools[k];
        return (
          <span key={k} className={styles.tool} title={t?.note ?? ''}>
            {t ? `${t.label} ${t.version}` : k}
          </span>
        );
      })}
      {flags.map(([text, title]) => (
        <span key={text} className={styles.pending} title={title}>
          {text}
        </span>
      ))}
      {tools?.length > 0 && <span className={styles.asof}>pins as of {versions.as_of}</span>}
    </div>
  );
}
