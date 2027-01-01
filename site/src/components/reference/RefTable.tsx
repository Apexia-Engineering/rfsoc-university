// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A table that stays readable on a phone: below 760 px each row becomes a small block with its
// column names inside. Cells are text (backticks give code) or JSX.
import React from 'react';
import {Rich} from '@site/src/components/Exercise';
import styles from './table.module.css';

export default function RefTable({
  head,
  rows,
  caption,
  widths,
}: {
  head: string[];
  rows: React.ReactNode[][];
  caption?: React.ReactNode;
  /** Column widths, such as ['20%', '30%', '50%']. */
  widths?: string[];
}): React.ReactElement {
  return (
    <div className={styles.wrap}>
      <table className={styles.table}>
        {caption && <caption>{caption}</caption>}
        {widths && (
          <colgroup>
            {widths.map((w, i) => (
              <col key={i} style={{width: w}} />
            ))}
          </colgroup>
        )}
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) =>
                j === 0 ? (
                  <th key={j} scope="row">
                    <Rich>{c}</Rich>
                  </th>
                ) : (
                  <td key={j} data-label={head[j]}>
                    <Rich>{c}</Rich>
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
