// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The learner's profile: sign in, see progress by course, set their board and email
// preference, sign out, or delete the account.
import React, {useEffect, useMemo, useState} from 'react';
import Layout from '@theme/Layout';
import Link from '@docusaurus/Link';
import {useAllDocsData} from '@docusaurus/plugin-content-docs/client';
import {catalog} from '@site/src/lib/catalog';
import {useProgress} from '@site/src/lib/progress';
import {deleteAccount, signOut, updateProfile, useAccount, type Board} from '@site/src/lib/account';
import SignInButton from '@site/src/components/SignInButton';
import styles from './account.module.css';

const BOARDS: {value: Board; label: string}[] = [
  {value: 'unknown', label: 'Not set'},
  {value: 'none', label: 'No board yet'},
  {value: 'rfsoc4x2', label: 'RFSoC 4x2'},
  {value: 'zcu208', label: 'ZCU208'},
  {value: 'zcu216', label: 'ZCU216'},
];

const plural = (n: number, word: string): string => `${n} ${word}${n === 1 ? '' : 's'}`;

/** Lessons per course, from the docs the site was built with (course overviews left out). */
function useLessonsByCourse(): Map<string, {id: string; path: string}[]> {
  const all = useAllDocsData();
  return useMemo(() => {
    const docs = Object.values(all)[0]?.versions[0]?.docs ?? [];
    const map = new Map<string, {id: string; path: string}[]>();
    for (const d of docs) {
      const [course, rest] = d.id.split('/');
      if (!rest || rest === 'index') continue;
      if (!map.has(course)) map.set(course, []);
      map.get(course)!.push({id: d.id, path: d.path});
    }
    return map;
  }, [all]);
}

function ProgressByCourse(): React.ReactElement {
  const {done, solved} = useProgress();
  const lessons = useLessonsByCourse();
  const rows = catalog.courses
    .map((c) => {
      const list = lessons.get(c.id) ?? [];
      const n = list.filter((l) => done[l.id]).length;
      return {course: c, total: list.length, done: n};
    })
    .filter((r) => r.total > 0);
  const started = rows.filter((r) => r.done > 0);
  return (
    <section className={styles.section} aria-labelledby="progress">
      <h2 id="progress">Progress</h2>
      <p className={styles.muted}>
        {plural(Object.keys(done).length, 'lesson')} done, {plural(Object.keys(solved).length, 'exercise')} solved.
        {started.length === 0 ? ' Mark a lesson done at the bottom of its page and it shows up here.' : ''}
      </p>
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Course</th>
            <th scope="col" className={styles.num}>
              Lessons done
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({course, total, done: n}) => (
            <tr key={course.id}>
              <td>
                <Link to={`/courses/${course.id}`}>
                  {course.code} · {course.title}
                </Link>
              </td>
              <td className={styles.num}>
                <span className={styles.bar} aria-hidden="true">
                  <span style={{width: `${(100 * n) / total}%`}} />
                </span>
                {n} of {total}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function SignedIn(): React.ReactElement {
  const account = useAccount();
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const profile = account.status === 'signed-in' ? account.profile : null;
  // Show each change at once; put it back if the save fails.
  const [board, setBoard] = useState<Board>(profile?.board ?? 'unknown');
  const [optIn, setOptIn] = useState(Boolean(profile?.updates_opt_in));
  useEffect(() => setBoard(profile?.board ?? 'unknown'), [profile?.board]);
  useEffect(() => setOptIn(Boolean(profile?.updates_opt_in)), [profile?.updates_opt_in]);
  if (account.status !== 'signed-in') return <></>;
  const {user} = account;
  const name = profile?.display_name || profile?.github_login || user.email || 'Learner';

  const save = (what: string, patch: Parameters<typeof updateProfile>[0], undo: () => void) => {
    setSaving(what);
    setError(null);
    updateProfile(patch)
      .catch((e: unknown) => {
        undo();
        setError(`Could not save: ${String((e as Error)?.message ?? e)}`);
      })
      .finally(() => setSaving(null));
  };

  return (
    <>
      <header className={styles.who}>
        {profile?.avatar_url ? <img src={profile.avatar_url} alt="" width={64} height={64} className={styles.avatar} /> : null}
        <div>
          <h1 className={styles.name}>{name}</h1>
          <p className={styles.muted}>
            {profile?.github_login ? `@${profile.github_login} on GitHub` : null}
            {profile?.github_login && user.email ? ' · ' : null}
            {user.email}
          </p>
        </div>
      </header>

      {account.syncError ? (
        <p role="alert" className={styles.alert}>
          Your progress could not be synced just now ({account.syncError}). It is safe in this browser and will sync next time.
        </p>
      ) : (
        <p className={styles.note}>Your progress is saved to this profile and follows you to any device where you sign in.</p>
      )}

      <ProgressByCourse />

      <section className={styles.section} aria-labelledby="settings">
        <h2 id="settings">Settings</h2>
        <label className={styles.field}>
          <span className={styles.fieldLabel}>Your board</span>
          <select
            value={board}
            disabled={saving === 'board'}
            onChange={(e) => {
              const before = board;
              const next = e.target.value as Board;
              setBoard(next);
              save('board', {board: next}, () => setBoard(before));
            }}>
            {BOARDS.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={optIn}
            disabled={saving === 'optin'}
            onChange={(e) => {
              const next = e.target.checked;
              setOptIn(next);
              save('optin', {updates_opt_in: next}, () => setOptIn(!next));
            }}
          />
          <span>
            Email me when new courses and labs come out. Occasional email from Apexia; untick this any time to stop.
          </span>
        </label>
        {error ? (
          <p role="alert" className={styles.alert}>
            {error}
          </p>
        ) : null}
      </section>

      <section className={styles.section} aria-labelledby="account">
        <h2 id="account">Account</h2>
        <div className={styles.actions}>
          <button type="button" className={styles.secondary} onClick={() => void signOut()}>
            Sign out
          </button>
          {!confirmDelete ? (
            <button type="button" className={styles.danger} onClick={() => setConfirmDelete(true)}>
              Delete account
            </button>
          ) : (
            <div className={styles.confirm} role="group" aria-label="Confirm account deletion">
              <p>
                This deletes your profile and the progress saved with it, for good. The copy in this browser stays until you clear it.
              </p>
              <button
                type="button"
                className={styles.danger}
                onClick={() =>
                  deleteAccount().catch((e: unknown) => setError(`Could not delete the account: ${String((e as Error)?.message ?? e)}`))
                }>
                Yes, delete my account
              </button>
              <button type="button" className={styles.secondary} onClick={() => setConfirmDelete(false)}>
                Keep it
              </button>
            </div>
          )}
        </div>
      </section>
    </>
  );
}

function SignedOut(): React.ReactElement {
  return (
    <>
      <h1 className={styles.title}>Your RFSoC University profile</h1>
      <p className={styles.lead}>Sign in to keep your progress on every device you learn on.</p>
      <ul className={styles.list}>
        <li>Lessons you mark done and exercises you solve are saved to your profile.</li>
        <li>Pick up where you left off, on your laptop, the lab bench PC or your phone.</li>
        <li>Progress you already have in this browser comes with you when you sign in.</li>
      </ul>
      <SignInButton className={styles.signIn} />
      <p className={styles.muted}>
        GitHub tells us your name, username, avatar and email. Signing in gives us no access to your repositories.
        See <Link to="/privacy">privacy</Link> for what we keep and how to delete it.
      </p>
      <ProgressByCourse />
    </>
  );
}

export default function AccountPage(): React.ReactElement {
  const account = useAccount();
  return (
    <Layout title="Your profile" description="Sign in to RFSoC University to keep your progress on every device.">
      <main className={styles.page}>
        {account.status === 'signed-in' ? <SignedIn /> : null}
        {account.status === 'signed-out' ? <SignedOut /> : null}
        {account.status === 'loading' ? <p className={styles.muted}>Loading your profile…</p> : null}
        {account.status === 'off' ? (
          <>
            <h1 className={styles.title}>Your progress</h1>
            <p className={styles.lead}>Profiles are not switched on yet. Your progress is saved in this browser.</p>
            <ProgressByCourse />
          </>
        ) : null}
      </main>
    </Layout>
  );
}
