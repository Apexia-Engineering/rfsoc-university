// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The parts every explorer is made of: the frame, sliders with a typed value, choices, the
// readouts, and the line that says whether the current state looks right, suspicious or wrong.
import React, {useEffect, useId, useRef, useState} from 'react';
import {clamp, short, type Call, type Verdict} from '@site/src/lib/dsp/common.ts';
import styles from './styles.module.css';

const WORD: Record<Verdict, string> = {right: 'Looks right', suspicious: 'Suspicious', wrong: 'Wrong'};

/** Settings of one explorer: the defaults, changed by the `start` prop, then by the learner. */
export function useSettings<S extends object>(defaults: S, start?: Partial<S>) {
  const [s, setS] = useState<S>(() => ({...defaults, ...start}));
  const set = (patch: Partial<S>) => setS((p) => ({...p, ...patch}));
  return [s, set] as const;
}

/** Width of an element in CSS pixels. The server and the first paint use the guess. */
export function useWidth(guess = 680): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(guess);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const read = () => setW((old) => (el.clientWidth && el.clientWidth !== old ? el.clientWidth : old));
    read();
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

export type Num = {label: string; value: string; unit?: string; main?: boolean; /** Takes two places, for long values. */ long?: boolean};
export type Preset<S> = {name: string; set: Partial<S>};

export function Explorer<S extends object>({
  title,
  lead,
  state,
  set,
  presets,
  picture,
  call,
  numbers,
  controls,
  extra,
  how,
}: {
  title: string;
  lead: string;
  state: S;
  set: (patch: Partial<S>) => void;
  presets: Preset<S>[];
  picture: React.ReactNode;
  call: Call;
  numbers: Num[];
  controls: React.ReactNode;
  /** A table or more controls, below the sliders. */
  extra?: React.ReactNode;
  /** The formulas, and what the model leaves out. */
  how: React.ReactNode;
}): React.ReactElement {
  const id = useId();
  const on = (p: Preset<S>) => (Object.keys(p.set) as (keyof S)[]).every((k) => JSON.stringify(state[k]) === JSON.stringify(p.set[k]));
  return (
    <section className={styles.frame} aria-labelledby={id}>
      <header className={styles.head}>
        <span className={styles.kind}>Explorer</span>
        <h3 className={styles.title} id={id}>
          {title}
        </h3>
        <p className={styles.lead}>{lead}</p>
      </header>
      <div className={styles.presets} role="group" aria-label="Situations to try">
        <span className={styles.presetsLabel}>Try</span>
        {presets.map((p) => (
          <button key={p.name} type="button" className={styles.preset} aria-pressed={on(p)} onClick={() => set(p.set)}>
            {p.name}
          </button>
        ))}
      </div>
      <div className={styles.picture}>{picture}</div>
      <div className={`${styles.call} ${styles[`v_${call.verdict}`]}`} role="status">
        <span className={styles.word}>
          <span className={styles.form} aria-hidden="true" />
          {WORD[call.verdict]}
        </span>
        <span className={styles.why}>{call.why}</span>
      </div>
      <dl className={styles.numbers}>
        {numbers.map((n) => (
          <div key={n.label} className={n.long ? styles.long : undefined}>
            <dt>{n.label}</dt>
            <dd className={n.main ? styles.mainNumber : undefined}>
              {n.value}
              {n.unit && <span className={styles.unit}> {n.unit}</span>}
            </dd>
          </div>
        ))}
      </dl>
      <div className={styles.controls}>{controls}</div>
      {extra && <div className={styles.extra}>{extra}</div>}
      <details className={styles.how}>
        <summary>How it is worked out, and what it leaves out</summary>
        <div>{how}</div>
      </details>
    </section>
  );
}

const LOG_STEPS = 400;
const parse = (s: string): number | null => {
  const t = s.replace(/−/g, '-').replace(/[,\s]/g, '');
  return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) ? Number(t) : null;
};
const sig3 = (v: number): number => Number(v.toPrecision(3));

/**
 * A labelled slider whose value can also be typed. `log` spaces the slider by ratio. `list` lets it
 * stop only at the given values.
 */
export function Knob({
  label,
  unit,
  value,
  min = 0,
  max = 1,
  step = 1,
  log = false,
  list,
  show,
  onChange,
}: {
  label: string;
  unit?: string;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  log?: boolean;
  list?: readonly number[];
  /** How the value is written, when it is not just the number. */
  show?: (v: number) => string;
  onChange: (v: number) => void;
}): React.ReactElement {
  const id = useId();
  const [draft, setDraft] = useState<string | null>(null);
  const lo = list ? list[0] : min;
  const hi = list ? list[list.length - 1] : max;
  const text = show ? show(value) : short(value, 4);

  let slider: {min: number; max: number; step: number; value: number};
  let from: (p: number) => number;
  if (list) {
    const at = list.reduce((best, v, i) => (Math.abs(v - value) < Math.abs(list[best] - value) ? i : best), 0);
    slider = {min: 0, max: list.length - 1, step: 1, value: at};
    from = (p) => list[Math.round(p)];
  } else if (log) {
    slider = {min: 0, max: LOG_STEPS, step: 1, value: Math.round((Math.log(value / min) / Math.log(max / min)) * LOG_STEPS)};
    from = (p) => (p <= 0 ? min : p >= LOG_STEPS ? max : sig3(min * (max / min) ** (p / LOG_STEPS)));
  } else {
    slider = {min, max, step, value};
    from = (p) => p;
  }
  const commit = () => {
    if (draft !== null) {
      const v = parse(draft);
      if (v !== null) {
        const c = clamp(v, lo, hi);
        onChange(list ? list.reduce((a, b) => (Math.abs(b - c) < Math.abs(a - c) ? b : a)) : Number.isInteger(step) && Number.isInteger(min) && !log ? Math.round(c) : c);
      }
    }
    setDraft(null);
  };

  return (
    <div className={styles.knob}>
      <label htmlFor={id}>{label}</label>
      <span className={styles.field}>
        <input
          type="text"
          inputMode="text"
          autoComplete="off"
          spellCheck={false}
          aria-label={`${label}, type a value${unit ? ` in ${unit}` : ''}`}
          value={draft ?? text}
          size={7}
          onFocus={(e) => e.target.select()}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commit();
            if (e.key === 'Escape') setDraft(null);
          }}
        />
        {unit && <span>{unit}</span>}
      </span>
      <input
        id={id}
        type="range"
        {...slider}
        aria-valuetext={`${text}${unit ? ` ${unit}` : ''}`}
        onChange={(e) => {
          setDraft(null);
          onChange(from(Number(e.target.value)));
        }}
      />
    </div>
  );
}

/** One of a few named options. */
export function Choice<K extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly (readonly [K, string])[];
  value: K;
  onChange: (k: K) => void;
}): React.ReactElement {
  const name = useId();
  return (
    <fieldset className={styles.choice}>
      <legend>{label}</legend>
      <div>
        {options.map(([k, text]) => (
          <label key={k} className={k === value ? styles.choiceOn : undefined}>
            <input type="radio" name={name} checked={k === value} onChange={() => onChange(k)} />
            {text}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** A small data table that scrolls in its own box when it must. */
export function DataTable({head, rows, caption}: {head: string[]; rows: (React.ReactNode | string)[][]; caption: string}): React.ReactElement {
  return (
    <div className={styles.tableBox} tabIndex={0} role="region" aria-label={caption}>
      <table className={styles.table}>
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
              {r.map((c, j) => (
                <td key={j}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Lets the learner check a number of their own against the model. */
export function ReadingToggle({on, label, onToggle}: {on: boolean; label: string; onToggle: () => void}): React.ReactElement {
  return (
    <button type="button" className={styles.action} aria-pressed={on} onClick={onToggle}>
      {on ? 'Stop checking a reading' : label}
    </button>
  );
}

export {styles};
