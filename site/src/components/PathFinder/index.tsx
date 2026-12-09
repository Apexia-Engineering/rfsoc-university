// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Three questions, one ordered path through the catalog. Answers stay in this
// browser and in the page URL, so a path can be shared.
import React, {useEffect, useMemo, useState} from 'react';
import Link from '@docusaurus/Link';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import {STATUS} from '@site/src/lib/catalog';
import {
  computePath,
  decodeAnswers,
  DEFAULT_ANSWERS,
  encodeAnswers,
  QUESTIONS,
  type Answers,
} from '@site/src/lib/path';
import styles from './styles.module.css';

const KEY = 'rfsocu.path.v1';

type QKey = keyof typeof QUESTIONS;

function Choice({q, value, onChange}: {q: QKey; value: string; onChange: (v: string) => void}) {
  const spec = QUESTIONS[q];
  const id = `pf-${q}`;
  return (
    <fieldset className={styles.question}>
      <legend id={id} className={styles.legend}>
        {spec.label}
      </legend>
      <div role="radiogroup" aria-labelledby={id} className={styles.options}>
        {spec.options.map((o) => (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={value === o.value}
            className={styles.option}
            onClick={() => onChange(o.value)}>
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export default function PathFinder(): React.ReactElement {
  const [a, setA] = useState<Answers>(DEFAULT_ANSWERS);
  const [copied, setCopied] = useState(false);

  // Restore from the URL first, then from this browser.
  useEffect(() => {
    const fromHash = decodeAnswers(window.location.hash);
    if (fromHash) {
      setA(fromHash);
    } else {
      try {
        const saved = window.localStorage.getItem(KEY);
        if (saved) setA({...DEFAULT_ANSWERS, ...(JSON.parse(saved) as Answers)});
      } catch {
        // ignore unreadable storage
      }
    }
    // A shared path link opened while the page is already up.
    const onHash = () => {
      const next = decodeAnswers(window.location.hash);
      if (next) setA(next);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  const set = <K extends keyof Answers>(k: K, v: Answers[K]) => {
    const next = {...a, [k]: v};
    setA(next);
    setCopied(false);
    try {
      window.localStorage.setItem(KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const result = useMemo(() => computePath(a), [a]);
  const first = result.steps[0]?.course;

  const share = async () => {
    const url = `${window.location.origin}${window.location.pathname}#${encodeAnswers(a)}`;
    window.history.replaceState(null, '', `#${encodeAnswers(a)}`);
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  // Tell the build's link checker that #start exists on this page.
  useBrokenLinks().collectAnchor('start');

  return (
    <section id="start" className={styles.finder} aria-labelledby="pf-title">
      <div className={styles.head}>
        <h2 id="pf-title" className={styles.title}>
          Find your starting point
        </h2>
        <p className={styles.lede}>Answer three questions. You get an ordered list of courses, prerequisites included.</p>
      </div>

      <div className={styles.questions}>
        <Choice q="hdl" value={a.hdl} onChange={(v) => set('hdl', v as Answers['hdl'])} />
        <Choice q="hw" value={a.hw} onChange={(v) => set('hw', v as Answers['hw'])} />
        <Choice q="goal" value={a.goal} onChange={(v) => set('goal', v as Answers['goal'])} />
      </div>

      <div className={styles.result} aria-live="polite">
        <div className={styles.resultHead}>
          <h3 className={styles.resultTitle}>
            Your path: {result.steps.length} course{result.steps.length === 1 ? '' : 's'}
          </h3>
          {result.hasHdl && (
            <div className={styles.lang} role="radiogroup" aria-label="Learn HDL in">
              <span className={styles.langLabel}>Learn HDL in</span>
              {(['vhdl', 'verilog'] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  role="radio"
                  aria-checked={a.lang === l}
                  className={styles.langOption}
                  onClick={() => set('lang', l)}>
                  {l === 'vhdl' ? 'VHDL' : 'Verilog'}
                </button>
              ))}
            </div>
          )}
        </div>

        <ol className={styles.steps}>
          {result.steps.map(({course, board}, i) => (
            <li key={course.id} className={styles.step}>
              <span className={styles.stepNum}>{i + 1}</span>
              <Link to={`/courses/${course.id}`} className={styles.stepLink}>
                <span className={styles.stepCode}>{course.code}</span>
                <span className={styles.stepTitle}>{course.title}</span>
              </Link>
              <span className={styles.stepMeta}>
                {board === 'required' && <span className={styles.board}>Board</span>}
                {board === 'optional' && (
                  <span className={styles.boardOptional} title="Only the closing smoke test uses a board.">
                    Board optional
                  </span>
                )}
                <span>{STATUS[course.status]}</span>
              </span>
            </li>
          ))}
        </ol>

        {result.notes.map((n) => (
          <p key={n} className={styles.note}>
            {n}
          </p>
        ))}

        <div className={styles.actions}>
          {first && (
            <Link className="button button--primary button--lg" to={`/courses/${first.id}`}>
              Start with {first.code} {first.title}
            </Link>
          )}
          <button type="button" className={styles.share} onClick={share}>
            {copied ? 'Link copied' : 'Copy a link to this path'}
          </button>
        </div>
      </div>
    </section>
  );
}
