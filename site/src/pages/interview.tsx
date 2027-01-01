// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Every interview question in the course: read them as a list, or be asked one at a time.
import React, {useCallback, useDeferredValue, useEffect, useMemo, useRef, useState} from 'react';
import Layout from '@theme/Layout';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import questionsJson from '@site/src/data/questions.json';
import {LEVEL, type QuestionEntry} from '@site/src/components/Ask';
import {Button, Rich} from '@site/src/components/Exercise';
import {WEIGHT} from '@site/src/components/LessonFoot';
import {CourseSelect, FilterBar, Found, LessonLink, PageHead, SearchBox, Select, Toggle, WeightPill} from '@site/src/components/reference';
import {codeOf, lessonById, norm, orderOf, score, useFilters, useGrow, words} from '@site/src/components/reference/lib';
import {ROLES, rolesOf} from '@site/src/components/reference/roles';
import {setSolved, useProgress} from '@site/src/lib/progress';
import styles from '@site/src/components/reference/interview.module.css';

const ALL = (Object.values(questionsJson) as unknown as QuestionEntry[])
  .map((q, i) => ({
    q,
    i,
    roles: rolesOf(q),
    weight: lessonById(q.lesson)?.weight,
    fields: [norm(q.question), norm(`${codeOf(q.course)} ${lessonById(q.lesson)?.title ?? ''}`), norm(`${q.answer} ${q.weak} ${q.follow ?? ''}`)],
  }))
  .sort((a, b) => orderOf(a.q.course) - orderOf(b.q.course) || a.i - b.i);
type Item = (typeof ALL)[number];
const COURSES = ALL.map((x) => x.q.course);
const DEFAULTS = {q: '', role: '', level: '', course: '', weight: '', state: ''};

/* "Could answer" is the same record a lesson keeps when you press "I had it", so the two agree and
   it follows a signed-in learner. "Not yet" is only kept here, in this browser. */
const KEY = 'rfsocu.interview.v1';
type State = 'yes' | 'no' | 'new';
function readMisses(): Record<string, number> {
  try {
    return (JSON.parse(window.localStorage.getItem(KEY) ?? '{}') as Record<string, number>) ?? {};
  } catch {
    return {};
  }
}
function useStates(): [(id: string) => State, (id: string, s: State) => void] {
  const {solved} = useProgress();
  const [misses, setMisses] = useState<Record<string, number>>({});
  useEffect(() => setMisses(readMisses()), []);
  const of = useCallback((id: string): State => (solved[id] ? 'yes' : misses[id] ? 'no' : 'new'), [solved, misses]);
  const set = useCallback((id: string, s: State) => {
    const next = {...readMisses()};
    if (s === 'no') next[id] = Date.now();
    else delete next[id];
    try {
      window.localStorage.setItem(KEY, JSON.stringify(next));
    } catch {
      // storage full or blocked: the mark lasts until the page is closed
    }
    setMisses(next);
    setSolved(id, s === 'yes');
  }, []);
  return [of, set];
}
const STATE: Record<State, string> = {yes: 'Could answer', no: 'Not yet', new: 'Not tried'};

function Notes({q}: {q: QuestionEntry}): React.ReactElement {
  return (
    <div className={styles.notes}>
      <h4>A strong answer</h4>
      <p>
        <Rich>{q.answer}</Rich>
      </p>
      <h4>What a weak answer leaves out</h4>
      <p>
        <Rich>{q.weak}</Rich>
      </p>
      {q.follow && (
        <>
          <h4>Expect this follow-up</h4>
          <p>
            <Rich>{q.follow}</Rich>
          </p>
        </>
      )}
      <p className={styles.source}>
        Taught in <LessonLink id={q.lesson} />
      </p>
    </div>
  );
}

function Meta({x, state}: {x: Item; state: State}): React.ReactElement {
  return (
    <p className={styles.meta}>
      <span className={styles.code}>{codeOf(x.q.course)}</span>
      <span>{LEVEL[x.q.level]}</span>
      <WeightPill weight={x.weight} />
      {state !== 'new' && (
        <span className={`${styles.state} ${styles[`s_${state}`]}`}>
          <span className={styles.form} aria-hidden="true" />
          {STATE[state]}
        </span>
      )}
    </p>
  );
}

const Row = React.memo(function Row({x, state, mark}: {x: Item; state: State; mark: (id: string, s: State) => void}): React.ReactElement {
  const [open, setOpen] = useState(false);
  return (
    <article className={styles.row} id={x.q.id}>
      <h3>
        <button type="button" aria-expanded={open} aria-controls={`${x.q.id}-notes`} onClick={() => setOpen((o) => !o)}>
          <span>
            <Rich>{x.q.question}</Rich>
          </span>
          <span className={styles.chevron} aria-hidden="true" />
        </button>
      </h3>
      <Meta x={x} state={state} />
      <div id={`${x.q.id}-notes`} hidden={!open}>
        {open && (
          <>
            <Notes q={x.q} />
            <div className={styles.actions}>
              <Toggle on={state === 'yes'} onClick={() => mark(x.q.id, state === 'yes' ? 'new' : 'yes')}>
                Could answer
              </Toggle>
              <Toggle on={state === 'no'} onClick={() => mark(x.q.id, state === 'no' ? 'new' : 'no')}>
                Not yet
              </Toggle>
            </div>
          </>
        )}
      </div>
    </article>
  );
});

function shuffle<T>(a: T[]): T[] {
  const out = [...a];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

/** One question at a time, in random order, the ones you could not answer before the ones you could. */
function Drill({
  pool,
  stateOf,
  mark,
  onClose,
}: {
  pool: Item[];
  stateOf: (id: string) => State;
  mark: (id: string, s: State) => void;
  onClose: () => void;
}): React.ReactElement {
  const deal = useCallback(
    () => [...shuffle(pool.filter((x) => stateOf(x.q.id) !== 'yes')), ...shuffle(pool.filter((x) => stateOf(x.q.id) === 'yes'))],
    [pool, stateOf],
  );
  const dealRef = useRef(deal);
  dealRef.current = deal;
  const [deck, setDeck] = useState<Item[]>([]);
  const [at, setAt] = useState(0);
  const [open, setOpen] = useState(false);
  const [tally, setTally] = useState({yes: 0, no: 0});
  const main = useRef<HTMLButtonElement>(null);
  const top = useRef<HTMLElement>(null);
  useEffect(() => {
    // In braces: some browsers return a promise here, and an effect must not return one.
    top.current?.scrollIntoView({block: 'start'});
  }, []);
  const restart = useCallback(() => {
    setDeck(dealRef.current());
    setAt(0);
    setOpen(false);
    setTally({yes: 0, no: 0});
  }, []);
  // A new deal for a new set of questions, not when an answer changes what is known.
  const key = pool.map((x) => x.q.id).join();
  useEffect(restart, [key, restart]);
  // Keep the keyboard on the button that comes next, so Enter alone drives the drill.
  useEffect(() => {
    main.current?.focus({preventScroll: true});
  }, [at, open, deck]);

  const x = deck[at];
  const answer = (s: 'yes' | 'no') => {
    mark(x.q.id, s);
    setTally((t) => ({...t, [s]: t[s] + 1}));
    setOpen(false);
    setAt((i) => i + 1);
  };
  return (
    <section ref={top} className={styles.drill} aria-label="Drill">
      <p className={styles.drillTop}>
        <span>{x ? `Question ${at + 1} of ${deck.length}` : 'Done'}</span>
        <Button variant="ghost" onClick={onClose}>
          Back to the list
        </Button>
      </p>
      {x ? (
        <>
          <h2 className={styles.drillQ} aria-live="polite">
            <Rich>{x.q.question}</Rich>
          </h2>
          <Meta x={x} state={stateOf(x.q.id)} />
          {!open && (
            <>
              <p className={styles.hint}>Answer out loud, in under a minute. Then look.</p>
              <div className={styles.actions}>
                <button ref={main} type="button" className={`${styles.big} ${styles.primary}`} onClick={() => setOpen(true)}>
                  Show the notes
                </button>
                <button type="button" className={styles.big} onClick={() => setAt((i) => i + 1)}>
                  Skip
                </button>
              </div>
            </>
          )}
          {open && (
            <>
              <Notes q={x.q} />
              <div className={styles.actions}>
                <button ref={main} type="button" className={`${styles.big} ${styles.primary}`} onClick={() => answer('yes')}>
                  Could answer
                </button>
                <button type="button" className={styles.big} onClick={() => answer('no')}>
                  Not yet
                </button>
              </div>
            </>
          )}
        </>
      ) : (
        <>
          <p className={styles.hint}>
            {deck.length === 0
              ? 'No question matches the filters.'
              : `You went through ${deck.length}. You could answer ${tally.yes}, and ${tally.no} are worth another look. Questions marked "not yet" come first next time.`}
          </p>
          {deck.length > 0 && (
            <div className={styles.actions}>
              <button ref={main} type="button" className={`${styles.big} ${styles.primary}`} onClick={restart}>
                Go again
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default function Interview(): React.ReactElement {
  const [f, setF] = useFilters(DEFAULTS);
  const [drill, setDrill] = useState(false);
  const [stateOf, mark] = useStates();
  const anchors = useBrokenLinks();
  ALL.forEach((x) => anchors.collectAnchor(x.q.id));
  const q = useDeferredValue(f.q);

  const base = useMemo(() => {
    const w = words(q);
    const hits = ALL.filter(
      (x) =>
        (!f.role || x.roles.some((r) => r === f.role)) &&
        (!f.level || x.q.level === f.level) &&
        (!f.course || x.q.course === f.course) &&
        (!f.weight || x.weight === f.weight),
    );
    if (!w.length) return hits;
    return hits
      .map((x) => ({x, s: score(x.fields, w)}))
      .filter((h) => h.s > 0)
      .sort((a, b) => b.s - a.s)
      .map((h) => h.x);
  }, [q, f.role, f.level, f.course, f.weight]);
  const found = useMemo(() => (f.state ? base.filter((x) => stateOf(x.q.id) === f.state) : base), [base, f.state, stateOf]);
  // While a drill runs, answering must not change which questions are in it, so it keeps the marks
  // as they were when it started.
  const marks = useRef<Record<string, State>>({});
  const pool = useMemo(() => (drill && f.state ? base.filter((x) => marks.current[x.q.id] === f.state) : base), [base, drill, f.state]);
  const startDrill = () => {
    marks.current = Object.fromEntries(ALL.map((x) => [x.q.id, stateOf(x.q.id)]));
    setDrill(true);
  };

  const [shown, end] = useGrow(found.length, 40, JSON.stringify({...f, q}));
  const yes = ALL.filter((x) => stateOf(x.q.id) === 'yes').length;
  const no = ALL.filter((x) => stateOf(x.q.id) === 'no').length;
  const weights = (Object.keys(WEIGHT) as (keyof typeof WEIGHT)[]).filter((w) => ALL.some((x) => x.weight === w));

  return (
    <Layout
      title="Interview questions"
      description="FPGA, RTL, verification, DSP, RF and embedded interview questions from the course, with what a strong answer says and what a weak one leaves out.">
      <main className="container margin-vert--lg">
        <PageHead title="Interview questions">
          <p>
            The questions a good interviewer asks to find out whether you understand the work. Say your answer out loud before you open the notes:
            reading a good answer feels like knowing it, and is not.
          </p>
        </PageHead>
        {!drill && (
          <FilterBar label="Choose questions">
            <SearchBox label="Search" placeholder="metastability, rounding, jitter" value={f.q} onChange={(q2) => setF({q: q2})} />
            <Select
              label="Role"
              value={f.role}
              onChange={(role) => setF({role})}
              options={[['', 'Any role'], ...ROLES.filter(([r]) => ALL.some((x) => x.roles.includes(r)))]}
            />
            <Select
              label="Level"
              value={f.level}
              onChange={(level) => setF({level})}
              options={[['', 'Any level'], ...(Object.entries(LEVEL) as [string, string][])]}
            />
            <CourseSelect ids={COURSES} value={f.course} onChange={(course) => setF({course})} />
            <Select
              label="How much it matters"
              value={f.weight}
              onChange={(weight) => setF({weight})}
              options={[['', 'All'], ...weights.map((w): [string, string] => [w, WEIGHT[w]])]}
            />
          </FilterBar>
        )}
        {!drill && (
          <div className={styles.tools}>
            <div role="group" aria-label="Your progress" className={styles.states}>
              {(
                [
                  ['', `All ${ALL.length}`],
                  ['new', `Not tried ${ALL.length - yes - no}`],
                  ['no', `Not yet ${no}`],
                  ['yes', `Could answer ${yes}`],
                ] as const
              ).map(([v, t]) => (
                <Toggle key={v} on={f.state === v} onClick={() => setF({state: v})}>
                  {t}
                </Toggle>
              ))}
            </div>
            {found.length > 0 && (
              <button type="button" className={`${styles.big} ${styles.primary}`} onClick={startDrill}>
                Drill me on {found.length === ALL.length ? 'all of them' : found.length === 1 ? 'this one' : `these ${found.length}`}
              </button>
            )}
          </div>
        )}
        {drill ? (
          <Drill pool={pool} stateOf={stateOf} mark={mark} onClose={() => setDrill(false)} />
        ) : (
          <>
            <Found shown={found.length} total={ALL.length} what="questions" onClear={() => setF(DEFAULTS)} />
            {found.slice(0, shown).map((x) => (
              <Row key={x.q.id} x={x} state={stateOf(x.q.id)} mark={mark} />
            ))}
            <div ref={end} className={styles.end} />
            {found.length === 0 && <p>No question matches.</p>}
          </>
        )}
      </main>
    </Layout>
  );
}
