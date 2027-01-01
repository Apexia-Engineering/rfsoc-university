// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A path through the course for one kind of job: modules in order, how much each matters for that
// job, and why. And the list of all lessons by the weight their authors gave them.
import React, {useMemo, useState} from 'react';
import {Rich} from '@site/src/components/Exercise';
import {WEIGHT, type Weight} from '@site/src/components/LessonFoot';
import {courseById} from '@site/src/lib/catalog';
import {CourseSelect, Module, Toggle, WeightPill} from './index';
import {lessons, moduleNumber, orderOf} from './lib';
import {percent, type RoleKey} from './SkillTable';
import styles from './path.module.css';

/** In `why`, [[fpga|VHDL]] becomes the share of FPGA postings that name VHDL, so the text follows the count. */
export type Step = {c: string; n?: number[]; w: Weight; why: string};
const withShares = (s: string): string => s.replace(/\[\[(\w+)\|([^\]]+)\]\]/g, (_, r: string, skill: string) => `${percent(skill, r as RoleKey)} %`);

/** The share of postings for one role that name a skill, for use in a sentence. */
export function Share({s, r}: {s: string; r: RoleKey}): React.ReactElement {
  return <>{percent(s, r)} %</>;
}

export default function PathSteps({steps}: {steps: Step[]}): React.ReactElement {
  return (
    <ol className={styles.steps}>
      {steps.map((s, i) => (
        <li key={i}>
          <div className={styles.what}>
            <WeightPill weight={s.w} />
            {s.n ? (
              <ul>
                {s.n.map((n) => (
                  <li key={n}>
                    <Module c={s.c} n={n} />
                  </li>
                ))}
              </ul>
            ) : (
              <p>
                <Module c={s.c} /> <span className={styles.all}>all {courseById(s.c)?.modules.length} modules</span>
              </p>
            )}
          </div>
          <p className={styles.why}>
            <Rich>{withShares(s.why)}</Rich>
          </p>
        </li>
      ))}
    </ol>
  );
}

const weighed = lessons
  .filter((l) => l.weight)
  .sort((a, b) => orderOf(a.course) - orderOf(b.course) || (moduleNumber(a) ?? 0) - (moduleNumber(b) ?? 0));
const IDS = weighed.map((l) => l.course);
const SHORT = 12;

export function LessonsByWeight(): React.ReactElement {
  const [w, setW] = useState<Weight>('core');
  const [course, setCourse] = useState('');
  const [all, setAll] = useState(false);
  const rows = useMemo(() => weighed.filter((l) => l.weight === w && (!course || l.course === course)), [w, course]);
  const count = (k: Weight) => weighed.filter((l) => l.weight === k && (!course || l.course === course)).length;
  return (
    <div className={styles.by}>
      <div className={styles.pick}>
        <div role="group" aria-label="How much it matters" className={styles.toggles}>
          {(Object.keys(WEIGHT) as Weight[]).map((k) => (
            <Toggle key={k} on={w === k} onClick={() => setW(k)}>
              {WEIGHT[k]} ({count(k)})
            </Toggle>
          ))}
        </div>
        <CourseSelect ids={IDS} value={course} onChange={setCourse} />
      </div>
      <ul className={styles.lessons}>
        {rows.slice(0, all ? undefined : SHORT).map((l) => (
          <li key={l.id}>
            <span className={styles.title}>
              <Module c={l.course} n={moduleNumber(l)} text={l.title} />
            </span>
            <span>
              <Rich>{l.matters}</Rich>
            </span>
          </li>
        ))}
        {rows.length === 0 && <li>None here yet.</li>}
      </ul>
      {rows.length > SHORT && !all && (
        <Toggle on={false} onClick={() => setAll(true)}>
          Show all {rows.length}
        </Toggle>
      )}
    </div>
  );
}
