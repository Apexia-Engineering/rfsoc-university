// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
import React from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import {catalog} from '@site/src/lib/catalog';
import {useProgress} from '@site/src/lib/progress';
import RfInstrument from '@site/src/components/RfInstrument';
import PathFinder from '@site/src/components/PathFinder';
import LabRunner from '@site/src/components/LabRunner';
import CourseMap from '@site/src/components/CourseMap';
import styles from './index.module.css';

const UNITS = ['Setup', 'Tool tour', 'Basic examples', 'Building blocks', 'RFSoC specifics', 'Capstone', 'Debug'];

function Continue() {
  const {last} = useProgress();
  if (!last) return null;
  return (
    <Link to={last.permalink} className={styles.continue}>
      <span className={styles.continueKey}>Continue where you left off</span>
      <span className={styles.continueTitle}>{last.title}</span>
    </Link>
  );
}

export default function Home(): React.ReactElement {
  return (
    <Layout title="Learn the RFSoC, end to end" description={catalog.program.tagline}>
      <header className={styles.hero}>
        <div className={styles.eyebrowRow}>
          <span className="apx-eyebrow">RFSoC University</span>
          <span className="apx-label">Free and open · Pins as of Dec 2026</span>
        </div>
        <div className={styles.heroGrid}>
          <div className={styles.heroText}>
            <h1 className={styles.title}>
              <span>Learn the RFSoC,</span> <span>end to end</span>
            </h1>
            <p className={styles.lede}>
              {catalog.courses.length} free courses, from your first line of HDL to multi-board, phase-coherent
              systems on the RFSoC 4x2, ZCU208 and ZCU216.
            </p>
            <p className={styles.try}>Try the instrument: drag the tone and watch where the ADC sees it.</p>
            <div className={styles.cta}>
              <Link className="button button--primary button--lg" to="#start">
                Find my starting point
              </Link>
              <Link className="button button--secondary button--lg" to="/courses/s1-free-sim-tools/smoke-test">
                Run the first lab
              </Link>
            </div>
            <Continue />
            <p className={styles.caveat}>Boards not included. Tier 0 needs only a laptop.</p>
          </div>
          <div className={styles.heroInstrument}>
            <RfInstrument />
          </div>
        </div>
      </header>

      <main>
        <PathFinder />
        <LabRunner />
        <CourseMap />
        <p className={styles.reference}>
          <strong>Keep at hand:</strong> <Link to="/limits">left and right limits</Link> for every number in the course,{' '}
          <Link to="/judging-results">how to judge a result</Link>, the <Link to="/glossary">glossary</Link>,{' '}
          <Link to="/interview">interview questions</Link>, <Link to="/what-matters">what matters for a job</Link> and{' '}
          <Link to="/without-a-board">learning without a board</Link>.
        </p>

        <section className={styles.units} aria-labelledby="units-title">
          <h2 id="units-title" className={styles.unitsTitle}>
            Every flow course is built the same way
          </h2>
          <ol className={styles.unitList}>
            {UNITS.map((u, i) => (
              <li key={u}>
                <span className={styles.unitNum}>{String(i + 1).padStart(2, '0')}</span>
                <span>{u}</span>
              </li>
            ))}
          </ol>
          <p className={styles.unitsNote}>
            RFSoC builds need a licensed Vivado. Labs on PYNQ's own base overlay do not, and the logic of every design
            runs in free simulators on your laptop. Prebuilt bitstreams for our own designs are planned.
          </p>
        </section>
      </main>
    </Layout>
  );
}
