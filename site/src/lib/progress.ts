// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Per-visitor progress, always kept in this browser (localStorage). When the learner is
// signed in, lib/account.ts listens for changes here and copies them to their profile,
// and merges their profile's progress back in.
import {useEffect, useState} from 'react';

const KEY = 'rfsocu.progress.v1';
const EVT = 'rfsocu-progress';

export type LastLesson = {id: string; title: string; permalink: string; at: number};
/** done: lessons marked done. solved: exercises answered correctly. Both map id to a timestamp. */
export type Progress = {done: Record<string, number>; solved: Record<string, number>; last?: LastLesson};

/** One change made on this page, for the profile sync to copy. */
export type ProgressChange =
  | {kind: 'lesson' | 'exercise'; id: string; on: boolean; at: number}
  | {kind: 'last'; last: LastLesson}
  | {kind: 'clear'};

const EMPTY: Progress = {done: {}, solved: {}};
const listeners = new Set<(change: ProgressChange) => void>();

export function readProgress(): Progress {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return EMPTY;
    const parsed = JSON.parse(raw) as Progress;
    return {done: parsed.done ?? {}, solved: parsed.solved ?? {}, last: parsed.last};
  } catch {
    return EMPTY;
  }
}

function write(next: Progress, change?: ProgressChange): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // storage full or blocked: progress simply is not remembered
  }
  window.dispatchEvent(new Event(EVT));
  if (change) listeners.forEach((fn) => fn(change));
}

/** Called by the profile sync for every change made here. Returns an unsubscribe function. */
export function onProgressChange(fn: (change: ProgressChange) => void): () => void {
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}

/** Fold progress from the learner's profile into this browser. Nothing is removed. */
export function mergeProgress(remote: Progress): Progress {
  const p = readProgress();
  const merged: Progress = {
    done: {...remote.done, ...p.done},
    solved: {...remote.solved, ...p.solved},
    last: !p.last || (remote.last && remote.last.at > p.last.at) ? remote.last ?? p.last : p.last,
  };
  write(merged);
  return merged;
}

export function setDone(id: string, done: boolean): void {
  const p = read();
  const doneMap = {...p.done};
  const at = Date.now();
  if (done) doneMap[id] = at;
  else delete doneMap[id];
  write({...p, done: doneMap}, {kind: 'lesson', id, on: done, at});
}

export function setSolved(id: string, solved: boolean): void {
  const p = read();
  const map = {...p.solved};
  if (solved) map[id] = map[id] ?? Date.now();
  else delete map[id];
  write({...p, solved: map}, {kind: 'exercise', id, on: solved, at: map[id] ?? Date.now()});
}

export function setLast(last: LastLesson): void {
  write({...read(), last}, {kind: 'last', last});
}

export function clearProgress(): void {
  write(EMPTY, {kind: 'clear'});
}

const read = readProgress;

/** Progress for rendering. Empty during server rendering and the first client paint. */
export function useProgress(): Progress {
  const [state, setState] = useState<Progress>(EMPTY);
  useEffect(() => {
    const sync = () => setState(readProgress());
    sync();
    window.addEventListener(EVT, sync);
    window.addEventListener('storage', sync);
    return () => {
      window.removeEventListener(EVT, sync);
      window.removeEventListener('storage', sync);
    };
  }, []);
  return state;
}
