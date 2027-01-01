// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A footnote that opens where you are reading: the aside an experienced engineer would make at
// your shoulder. Use it inline, at the end of the sentence it belongs to.
import React, {useId, useState} from 'react';
import styles from './styles.module.css';

export default function FieldNote({children}: {children: React.ReactNode}): React.ReactElement {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <span className={styles.wrap}>
      <button
        type="button"
        className={`${styles.mark} ${open ? styles.on : ''}`}
        aria-expanded={open}
        aria-controls={id}
        aria-label={open ? 'Close the field note' : 'Open the field note'}
        onClick={() => setOpen((o) => !o)}>
        note
      </button>
      <span id={id} className={styles.note} hidden={!open} role="note">
        <span className={styles.label}>Field note</span>
        {children}
      </span>
    </span>
  );
}
