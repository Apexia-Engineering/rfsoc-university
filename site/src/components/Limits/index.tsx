// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Left and right limits: what a result should look like, where it gets suspicious, and where it
// is simply wrong, with what each zone tells you. The learner can type the number they measured
// and see where it lands. Entries live in courses/<course>/limits.yaml; the registry remark
// plugin passes the entry in as `json`.
import React, {useId, useState} from 'react';
import Link from '@docusaurus/Link';
import {Rich} from '@site/src/components/Exercise';
import {parseNumber} from '@site/src/components/NumericAnswer';
import styles from './styles.module.css';

export type Verdict = 'normal' | 'check' | 'wrong';
export type Zone = {upto?: number; verdict: Verdict; says: string};
export type LimitEntry = {
  id: string;
  quantity: string;
  context?: string;
  unit?: string;
  zones: Zone[];
  basis: 'physics' | 'arithmetic' | 'datasheet' | 'rule-of-thumb' | 'simulated';
  why: string;
  source?: string;
  lesson?: string;
  course?: string;
};

export const VERDICT: Record<Verdict, string> = {normal: 'Normal', check: 'Check it', wrong: 'Wrong'};
export const BASIS: Record<LimitEntry['basis'], string> = {
  physics: 'A law of physics',
  arithmetic: 'Arithmetic',
  datasheet: 'The data sheet',
  'rule-of-thumb': 'Rule of thumb',
  simulated: 'Simulated',
};

const fmt = (v: number): string => {
  const a = Math.abs(v);
  if (a !== 0 && (a >= 1e6 || a < 1e-3)) return v.toExponential(1).replace('e+', 'e').replace('-', '−');
  return String(v).replace('-', '−');
};

/** The zone a value falls in. A value on a boundary belongs to the lower zone. */
export function zoneOf(zones: Zone[], v: number): number {
  const i = zones.findIndex((z) => z.upto !== undefined && v <= z.upto);
  return i < 0 ? zones.length - 1 : i;
}

export function range(zones: Zone[], i: number, unit?: string): string {
  const lo = i > 0 ? zones[i - 1].upto : undefined;
  const hi = zones[i].upto;
  const u = unit ? ` ${unit}` : '';
  if (lo === undefined && hi === undefined) return 'any value';
  if (lo === undefined) return `up to ${fmt(hi!)}${u}`;
  if (hi === undefined) return `above ${fmt(lo)}${u}`;
  return `${fmt(lo)} to ${fmt(hi)}${u}`;
}

export function LimitsCard({entry, linkLesson = false}: {entry: LimitEntry; linkLesson?: boolean}): React.ReactElement {
  const firstNormal = Math.max(entry.zones.findIndex((z) => z.verdict === 'normal'), 0);
  const [at, setAt] = useState(firstNormal);
  const [raw, setRaw] = useState('');
  const [mine, setMine] = useState<number | null>(null);
  const inputId = useId();
  const zone = entry.zones[at];

  const onType = (s: string) => {
    setRaw(s);
    const v = parseNumber(s.replace('−', '-'));
    setMine(v);
    if (v !== null) setAt(zoneOf(entry.zones, v));
  };

  return (
    <section className={styles.card} id={`limit-${entry.id}`} data-limit={entry.id} aria-label={`Left and right limits: ${entry.quantity}`}>
      <header className={styles.head}>
        <span className={styles.kind}>Left and right limits</span>
        <p className={styles.quantity}>
          <Rich>{entry.quantity}</Rich>
        </p>
        {entry.context && (
          <p className={styles.context}>
            <Rich>{entry.context}</Rich>
          </p>
        )}
      </header>
      <div className={styles.bar} role="group" aria-label="Zones, lowest values first">
        {entry.zones.map((z, i) => (
          <button
            key={i}
            type="button"
            className={`${styles.zone} ${styles[`v_${z.verdict}`]} ${i === at ? styles.on : ''}`}
            aria-pressed={i === at}
            onClick={() => setAt(i)}>
            <span className={styles.word}>
              <span className={styles.form} aria-hidden="true" />
              {VERDICT[z.verdict]}
            </span>
            <span className={styles.range}>{range(entry.zones, i, entry.unit)}</span>
          </button>
        ))}
      </div>
      <div className={`${styles.says} ${styles[`v_${zone.verdict}`]}`} role="status">
        <p className={styles.saysHead}>
          {mine !== null && raw.trim() ? `${fmt(mine)}${entry.unit ? ` ${entry.unit}` : ''}: ` : ''}
          {VERDICT[zone.verdict]}
        </p>
        <p>
          <Rich>{zone.says}</Rich>
        </p>
      </div>
      <div className={styles.foot}>
        <label htmlFor={inputId} className={styles.try}>
          Your number
          <span className={styles.field}>
            <input
              id={inputId}
              type="text"
              inputMode="text"
              autoComplete="off"
              spellCheck={false}
              value={raw}
              onChange={(e) => onType(e.target.value)}
            />
            {entry.unit && <span className={styles.unit}>{entry.unit}</span>}
          </span>
        </label>
        <p className={styles.why}>
          <strong>{BASIS[entry.basis]}.</strong> <Rich>{entry.why}</Rich>
          {entry.source && (
            <span className={styles.source}>
              {' '}
              <Rich>{entry.source}</Rich>
            </span>
          )}
          {linkLesson && entry.lesson && (
            <>
              {' '}
              <Link to={`/courses/${entry.lesson}`}>Read the lesson</Link>
            </>
          )}
        </p>
      </div>
    </section>
  );
}

export default function Limits({json}: {id: string; json?: string}): React.ReactElement | null {
  if (!json) return null;
  return <LimitsCard entry={JSON.parse(json) as LimitEntry} />;
}
