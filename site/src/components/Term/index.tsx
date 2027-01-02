// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A term with its plain-words definition one tap away. Definitions live in glossary/*.yaml and
// courses/<course>/glossary.yaml; the registry remark plugin passes the entry in as `json`.
import React, {useEffect, useId, useRef, useState} from 'react';
import Link from '@docusaurus/Link';
import styles from './styles.module.css';

export default function Term({json, children}: {id?: string; json?: string; children: React.ReactNode}): React.ReactElement {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLSpanElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const away = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', away);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', away);
    };
  }, [open]);
  if (!json) return <>{children}</>;
  const t = JSON.parse(json) as {id: string; term: string; short: string};
  return (
    <span className={styles.wrap} ref={ref}>
      <button type="button" className={styles.term} aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}>
        {children}
      </button>
      <span id={id} role="tooltip" className={styles.pop} hidden={!open}>
        <strong className={styles.name}>{t.term}</strong>
        {t.short}{' '}
        <Link to={`/glossary#${t.id}`}>Glossary</Link>
      </span>
    </span>
  );
}
