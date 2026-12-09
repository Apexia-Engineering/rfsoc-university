// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Per-visitor progress kept in this browser only (localStorage). Nothing leaves the device.
import {useEffect, useState} from 'react';

const KEY = 'rfsocu.progress.v1';
const EVT = 'rfsocu-progress';

export type LastLesson = {id: string; title: string; permalink: string; at: number};
/** done: lessons marked done. solved: exercises answered correctly. Both map id to a timestamp. */
export type Progress = {done: Record<string, number>; solved: Record<string, number>; last?: LastLesson};

const EMPTY: Progress = {done: {}, solved: {}};

function read(): Progress {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return EMPTY;
    const parsed = JSON.parse(raw) as Progress;
    return {done: parsed.done ?? {}, solved: parsed.solved ?? {}, last: parsed.last};
  } catch {
    return EMPTY;
  }
}

function write(next: Progress): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // storage full or blocked: progress simply is not remembered
  }
  window.dispatchEvent(new Event(EVT));
}

export function setDone(id: string, done: boolean): void {
  const p = read();
  const doneMap = {...p.done};
  if (done) doneMap[id] = Date.now();
  else delete doneMap[id];
  write({...p, done: doneMap});
}

export function setSolved(id: string, solved: boolean): void {
  const p = read();
  const map = {...p.solved};
  if (solved) map[id] = map[id] ?? Date.now();
  else delete map[id];
  write({...p, solved: map});
}

export function setLast(last: LastLesson): void {
  write({...read(), last});
}

export function clearProgress(): void {
  write(EMPTY);
}

/** Progress for rendering. Empty during server rendering and the first client paint. */
export function useProgress(): Progress {
  const [state, setState] = useState<Progress>(EMPTY);
  useEffect(() => {
    const sync = () => setState(read());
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
