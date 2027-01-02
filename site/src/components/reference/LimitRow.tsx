// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// One limit on the limits page: the zones as a bar you can read at a glance, a field for the number
// in front of you, and everything else one tap away. Same words, shapes and colours as <Limits>.
import React, {useId, useState} from 'react';
import {Rich} from '@site/src/components/Exercise';
import {BASIS, range, VERDICT, zoneOf, type LimitEntry, type Verdict} from '@site/src/components/Limits';
import {parseNumber} from '@site/src/components/NumericAnswer';
import {codeOf} from './lib';
import {LessonLink} from './index';
import {along, fmt, hasNegatives, isPlain} from './zones';
import styles from './limits.module.css';

function Mark({verdict}: {verdict: Verdict}): React.ReactElement {
  return (
    <span className={`${styles.verdict} ${styles[`v_${verdict}`]}`}>
      <span className={styles.form} aria-hidden="true" />
      {VERDICT[verdict]}
    </span>
  );
}

export function ZoneBar({entry, value}: {entry: LimitEntry; value: number | null}): React.ReactElement {
  const at = value === null ? -1 : zoneOf(entry.zones, value);
  const n = entry.zones.length;
  const spoken = entry.zones.map((z, i) => `${range(entry.zones, i, entry.unit)}: ${VERDICT[z.verdict]}`).join('. ');
  return (
    <div className={styles.zones} role="img" aria-label={`Zones, lowest first. ${spoken}.`}>
      <div className={styles.segments}>
        {entry.zones.map((z, i) => (
          <span key={i} className={`${styles.segment} ${styles[`v_${z.verdict}`]} ${i === at ? styles.here : ''}`}>
            <span className={styles.form} />
            <span className={styles.word}>{VERDICT[z.verdict]}</span>
          </span>
        ))}
        {value !== null && <span className={styles.needle} style={{left: `${along(entry.zones, value) * 100}%`}} />}
      </div>
      <div className={styles.ends}>
        {entry.zones.slice(0, -1).map((z, i) => (
          <span key={i} style={{left: `${((i + 1) / n) * 100}%`}}>
            {fmt(z.upto!)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function ZoneList({entry, at}: {entry: LimitEntry; at?: number}): React.ReactElement {
  return (
    <ul className={styles.list}>
      {entry.zones.map((z, i) => (
        <li key={i} className={`${styles[`v_${z.verdict}`]} ${i === at ? styles.here : ''}`}>
          <span className={styles.listHead}>
            <Mark verdict={z.verdict} />
            <span className={styles.range}>{range(entry.zones, i, entry.unit)}</span>
          </span>
          <span className={styles.says}>
            <Rich>{z.says}</Rich>
          </span>
        </li>
      ))}
    </ul>
  );
}

export const LimitRow = React.memo(function LimitRow({
  entry,
  showCourse,
  startOpen = false,
}: {
  entry: LimitEntry;
  /** Name the course on the row: for lists that are not grouped by course. */
  showCourse: boolean;
  startOpen?: boolean;
}): React.ReactElement {
  const [open, setOpen] = useState(startOpen);
  const [raw, setRaw] = useState('');
  const inputId = useId();
  const bodyId = useId();
  const mine = parseNumber(raw.replace('−', '-'));
  const at = mine === null ? undefined : zoneOf(entry.zones, mine);
  const zone = at === undefined ? undefined : entry.zones[at];
  const unit = entry.unit?.trim();
  return (
    <article className={styles.row} id={`limit-${entry.id}`} data-limit={entry.id}>
      <h3 className={styles.name}>
        <button type="button" aria-expanded={open} aria-controls={bodyId} onClick={() => setOpen((o) => !o)}>
          <span className={styles.quantity}>
            <Rich>{entry.quantity}</Rich>
          </span>
          <span className={styles.chevron} aria-hidden="true" />
        </button>
      </h3>
      <p className={styles.context}>
        {showCourse && <span className={styles.code}>{codeOf(entry.course)} </span>}
        {entry.context && <Rich>{entry.context}</Rich>}
      </p>
      <ZoneBar entry={entry} value={mine} />
      <div className={styles.mine}>
        <label htmlFor={inputId}>Your number</label>
        <span className={styles.field}>
          {hasNegatives(entry) && (
            <button
              type="button"
              className={styles.sign}
              aria-label="Change the sign"
              onClick={() => setRaw((r) => (/^[-−]/.test(r.trim()) ? r.trim().slice(1) : `−${r.trim()}`))}>
              ±
            </button>
          )}
          <input
            id={inputId}
            type="text"
            inputMode={isPlain(entry) ? 'decimal' : 'text'}
            autoComplete="off"
            spellCheck={false}
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
          />
          {unit && <span className={styles.unit}>{unit}</span>}
        </span>
      </div>
      <div className={styles.result} role="status">
        {zone && (
          <p className={styles[`v_${zone.verdict}`]}>
            <Mark verdict={zone.verdict} />
            <span className={styles.says}>
              <Rich>{zone.says}</Rich>
            </span>
          </p>
        )}
        {raw.trim() && mine === null && !/^[-−+.]?$/.test(raw.trim()) && (
          <p className={styles.says}>That is not a number yet. Digits, a point and a minus sign are enough; 1e-9 works too.</p>
        )}
      </div>
      <div id={bodyId} className={styles.more} hidden={!open}>
        {open && (
          <>
            <ZoneList entry={entry} at={at} />
            <p className={styles.why}>
              <strong>{BASIS[entry.basis]}.</strong> <Rich>{entry.why}</Rich>
              {entry.source && (
                <>
                  {' '}
                  <Rich>{entry.source}</Rich>
                </>
              )}
            </p>
            <p className={styles.links}>
              <span>
                Taught in <LessonLink id={entry.lesson} />
              </span>
              <a href={`#limit-${entry.id}`}>Link to this limit</a>
            </p>
          </>
        )}
      </div>
    </article>
  );
});

/** The same entry as a card for paper: every zone written out, and a line for the value you read. */
export function PrintCard({entry}: {entry: LimitEntry}): React.ReactElement {
  return (
    <article className={styles.card}>
      <p className={styles.cardHead}>
        <span className={styles.code}>{codeOf(entry.course)}</span>
        <strong>
          <Rich>{entry.quantity}</Rich>
        </strong>
      </p>
      {entry.context && (
        <p className={styles.cardContext}>
          <Rich>{entry.context}</Rich>
        </p>
      )}
      <ZoneList entry={entry} />
      <p className={styles.cardWhy}>
        <Rich>{entry.why}</Rich>
      </p>
      <p className={styles.cardMine}>
        I read: <span /> {entry.unit}
      </p>
    </article>
  );
}
