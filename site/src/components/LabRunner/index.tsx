// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// "Run your first lab" block: open a Codespace, run one command, see it pass.
// The terminal replays the real output of the S1 smoke test when asked.
import React, {useEffect, useRef, useState} from 'react';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import styles from './styles.module.css';

const COMMANDS = 'cd courses/s1-free-sim-tools/labs/smoke-test\nmake test';

type Line = {text: string; kind?: 'cmd' | 'pass' | 'dim'; delay: number};

// Output captured from `make test` on the pinned toolchain.
const OUTPUT: Line[] = [
  {text: '$ make test', kind: 'cmd', delay: 300},
  {text: 'python3 -m pytest -q tests', kind: 'dim', delay: 500},
  {text: '..                                                [100%]', delay: 1400},
  {text: '2 passed in 3.33s', kind: 'pass', delay: 300},
  {text: 'ghdl -a --std=08 rtl/counter.vhd tb/tb_counter.vhd', kind: 'dim', delay: 500},
  {text: 'ghdl -e --std=08 tb_counter', kind: 'dim', delay: 350},
  {text: 'ghdl -r --std=08 tb_counter --assert-level=error', kind: 'dim', delay: 350},
  {text: 'tb/tb_counter.vhd:63:5:@226ns:(report note): tb_counter PASS', kind: 'pass', delay: 600},
];

export default function LabRunner(): React.ReactElement {
  const {siteConfig} = useDocusaurusContext();
  const repoSlug = String(siteConfig.customFields?.repoSlug ?? 'Apexia-Engineering/rfsoc-university');
  const [shown, setShown] = useState<Line[]>([]);
  const [running, setRunning] = useState(false);
  const [copied, setCopied] = useState(false);
  const timers = useRef<number[]>([]);

  useEffect(() => () => timers.current.forEach((t) => window.clearTimeout(t)), []);

  const run = () => {
    timers.current.forEach((t) => window.clearTimeout(t));
    timers.current = [];
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      setShown(OUTPUT);
      return;
    }
    setShown([]);
    setRunning(true);
    let at = 0;
    OUTPUT.forEach((line, i) => {
      at += line.delay;
      timers.current.push(
        window.setTimeout(() => {
          setShown((s) => [...s, line]);
          if (i === OUTPUT.length - 1) setRunning(false);
        }, at),
      );
    });
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(COMMANDS);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const done = shown.length === OUTPUT.length;

  return (
    <section className={styles.runner} aria-labelledby="lr-title">
      <div className={styles.text}>
        <h2 id="lr-title" className={styles.title}>
          Run a real lab in the next five minutes
        </h2>
        <p className={styles.lede}>
          Nothing to install. A GitHub Codespace opens this repository with GHDL, Icarus Verilog and cocotb ready.
        </p>
        <ol className={styles.steps}>
          <li>
            <span className={styles.stepTitle}>Open a Codespace</span>
            <a
              className="button button--primary"
              href={`https://codespaces.new/${repoSlug}?quickstart=1`}
              target="_blank"
              rel="noopener noreferrer">
              Open in GitHub Codespaces
            </a>
            <span className={styles.small}>Runs on your GitHub account&apos;s Codespaces hours.</span>
          </li>
          <li>
            <span className={styles.stepTitle}>Run the smoke test in its terminal</span>
            <div className={styles.code}>
              <pre>{COMMANDS}</pre>
              <button type="button" className={styles.copy} onClick={copy}>
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </li>
          <li>
            <span className={styles.stepTitle}>Break it on purpose, then read why</span>
            <Link to="/courses/s1-free-sim-tools/smoke-test">Open the smoke test lesson</Link>
          </li>
        </ol>
      </div>

      <div className={styles.terminal} role="region" aria-label="Terminal replay of make test">
        <div className={styles.termBar}>
          <span className={styles.termPath}>~/rfsoc-university/courses/s1-free-sim-tools/labs/smoke-test</span>
          <button type="button" className={styles.run} onClick={run} disabled={running}>
            {running ? 'Running' : done ? 'Run again' : 'Run make test'}
          </button>
        </div>
        <pre className={styles.screen} aria-live="polite">
          {shown.length === 0 && <span className={styles.dim}>Press Run make test to replay a passing run.</span>}
          {shown.map((l, i) => (
            <span key={i} className={l.kind ? styles[l.kind] : undefined}>
              {l.text}
              {'\n'}
            </span>
          ))}
          {running && <span className={styles.cursor} aria-hidden="true" />}
        </pre>
        <p className={styles.caption}>Replay of a real run on GHDL 4.1.0, Icarus Verilog 12.0 and cocotb 2.1.0.</p>
      </div>
    </section>
  );
}
