// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Learner accounts: GitHub sign-in through Supabase, the learner's profile, and the
// copy of their progress kept with it. Supabase is loaded only in the browser and only
// when the site is configured with a project URL and publishable key; without them
// the status stays 'off' and the site behaves as before.
import {useEffect, useState} from 'react';
import siteConfig from '@generated/docusaurus.config';
import type {SupabaseClient, User} from '@supabase/supabase-js';
import {mergeProgress, onProgressChange, readProgress, type LastLesson, type Progress, type ProgressChange} from './progress';

export type Board = 'unknown' | 'none' | 'rfsoc4x2' | 'zcu208' | 'zcu216';
export type Profile = {
  id: string;
  display_name: string | null;
  avatar_url: string | null;
  github_login: string | null;
  board: Board;
  updates_opt_in: boolean;
  updates_opt_in_at: string | null;
  last_lesson: LastLesson | null;
  created_at: string;
};
export type AccountState =
  | {status: 'off' | 'loading' | 'signed-out'; user: null; profile: null; syncError?: string}
  | {status: 'signed-in'; user: User; profile: Profile | null; syncError?: string};

const fields = siteConfig.customFields as {supabaseUrl?: string; supabasePublishableKey?: string};
export const accountsConfigured = Boolean(fields.supabaseUrl && fields.supabasePublishableKey);

let state: AccountState = {status: accountsConfigured ? 'loading' : 'off', user: null, profile: null};
const subscribers = new Set<(s: AccountState) => void>();
let clientPromise: Promise<SupabaseClient | null> | null = null;
let started = false;
let stopPush: (() => void) | null = null;

function setState(next: AccountState): void {
  state = next;
  subscribers.forEach((fn) => fn(state));
}

/** The Supabase client, created on first use in the browser. Null when accounts are off. */
export function getClient(): Promise<SupabaseClient | null> {
  if (typeof window === 'undefined' || !accountsConfigured) return Promise.resolve(null);
  clientPromise ??= import('@supabase/supabase-js').then(({createClient}) =>
    createClient(fields.supabaseUrl!, fields.supabasePublishableKey!, {
      auth: {flowType: 'pkce', persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, storageKey: 'rfsocu.auth'},
    }),
  );
  return clientPromise;
}

async function loadProfile(sb: SupabaseClient, userId: string): Promise<Profile | null> {
  const {data, error} = await sb.from('profiles').select('*').eq('id', userId).maybeSingle();
  if (error) throw error;
  return data as Profile | null;
}

/** Every progress row the learner has, a page at a time (the API returns at most 1000 per request). */
async function loadRemoteProgress(sb: SupabaseClient): Promise<Progress> {
  const remote: Progress = {done: {}, solved: {}};
  for (let from = 0; ; from += 1000) {
    const {data, error} = await sb
      .from('progress')
      .select('kind,item_id,completed_at')
      .order('item_id')
      .range(from, from + 999);
    if (error) throw error;
    for (const row of data ?? []) {
      const at = Date.parse(row.completed_at as string);
      if (row.kind === 'lesson') remote.done[row.item_id as string] = at;
      else remote.solved[row.item_id as string] = at;
    }
    if (!data || data.length < 1000) return remote;
  }
}

function rows(userId: string, kind: 'lesson' | 'exercise', map: Record<string, number>) {
  return Object.entries(map).map(([item_id, at]) => ({user_id: userId, kind, item_id, completed_at: new Date(at).toISOString()}));
}

/**
 * Two-way merge on sign-in and on every page load while signed in: rows only this browser
 * has go up, rows only the profile has come down. Nothing is deleted here.
 */
async function syncAll(sb: SupabaseClient, user: User, profile: Profile | null): Promise<void> {
  const local = readProgress();
  const remote = await loadRemoteProgress(sb);
  const upDone = Object.fromEntries(Object.entries(local.done).filter(([id]) => !(id in remote.done)));
  const upSolved = Object.fromEntries(Object.entries(local.solved).filter(([id]) => !(id in remote.solved)));
  const up = [...rows(user.id, 'lesson', upDone), ...rows(user.id, 'exercise', upSolved)];
  for (let i = 0; i < up.length; i += 500) {
    const {error} = await sb.from('progress').upsert(up.slice(i, i + 500), {onConflict: 'user_id,kind,item_id', ignoreDuplicates: true});
    if (error) throw error;
  }
  const merged = mergeProgress({...remote, last: profile?.last_lesson ?? undefined});
  if (merged.last && (!profile?.last_lesson || merged.last.at > profile.last_lesson.at)) {
    await sb.from('profiles').update({last_lesson: merged.last}).eq('id', user.id);
  }
}

/** Copy each change made on this page to the profile while signed in. */
function startPushing(sb: SupabaseClient, user: User): () => void {
  let lastSent = '';
  return onProgressChange((change: ProgressChange) => {
    const run = async () => {
      if (change.kind === 'last') {
        if (change.last.id === lastSent) return;
        lastSent = change.last.id;
        await sb.from('profiles').update({last_lesson: change.last}).eq('id', user.id);
      } else if (change.kind === 'clear') {
        await sb.from('progress').delete().eq('user_id', user.id);
      } else if (change.on) {
        await sb.from('progress').upsert(
          {user_id: user.id, kind: change.kind, item_id: change.id, completed_at: new Date(change.at).toISOString()},
          {onConflict: 'user_id,kind,item_id', ignoreDuplicates: change.kind === 'exercise'},
        );
      } else {
        await sb.from('progress').delete().match({user_id: user.id, kind: change.kind, item_id: change.id});
      }
    };
    run().catch((e: unknown) => setState({...state, syncError: String((e as Error)?.message ?? e)} as AccountState));
  });
}

async function onSignedIn(sb: SupabaseClient, user: User): Promise<void> {
  stopPush?.();
  stopPush = startPushing(sb, user);
  setState({status: 'signed-in', user, profile: state.status === 'signed-in' ? state.profile : null});
  try {
    const profile = await loadProfile(sb, user.id);
    setState({status: 'signed-in', user, profile});
    await syncAll(sb, user, profile);
    setState({status: 'signed-in', user, profile: await loadProfile(sb, user.id)});
  } catch (e) {
    setState({status: 'signed-in', user, profile: state.profile, syncError: String((e as Error)?.message ?? e)} as AccountState);
  }
}

function start(): void {
  if (started) return;
  started = true;
  void getClient().then(async (sb) => {
    if (!sb) {
      setState({status: 'off', user: null, profile: null});
      return;
    }
    let current: string | null = null;
    const handle = (user: User | null) => {
      if (user && user.id !== current) {
        current = user.id;
        void onSignedIn(sb, user);
      } else if (!user) {
        current = null;
        stopPush?.();
        stopPush = null;
        setState({status: 'signed-out', user: null, profile: null});
      }
    };
    // Supabase recommends doing no awaited Supabase calls inside this callback.
    sb.auth.onAuthStateChange((_event, session) => {
      setTimeout(() => handle(session?.user ?? null), 0);
    });
    const {data} = await sb.auth.getSession();
    handle(data.session?.user ?? null);
    // Coming back from GitHub leaves ?code=... in the address bar; it is spent now.
    const url = new URL(window.location.href);
    if (url.searchParams.has('code')) {
      url.searchParams.delete('code');
      window.history.replaceState(window.history.state, '', url.toString());
    }
  });
}

/** Account state for rendering. 'loading' during server rendering when accounts are on. */
export function useAccount(): AccountState {
  const [s, setS] = useState<AccountState>(state);
  useEffect(() => {
    subscribers.add(setS);
    start();
    setS(state);
    return () => {
      subscribers.delete(setS);
    };
  }, []);
  return s;
}

/** Leave for GitHub, then come back to `returnTo` signed in. */
export async function signInWithGitHub(returnTo: string = window.location.href): Promise<void> {
  const sb = await getClient();
  if (!sb) return;
  const {error} = await sb.auth.signInWithOAuth({provider: 'github', options: {redirectTo: returnTo}});
  if (error) throw error;
}

export async function signOut(): Promise<void> {
  const sb = await getClient();
  await sb?.auth.signOut();
}

export async function updateProfile(patch: Partial<Pick<Profile, 'display_name' | 'board' | 'updates_opt_in'>>): Promise<void> {
  const sb = await getClient();
  if (!sb || state.status !== 'signed-in') return;
  const {data, error} = await sb.from('profiles').update(patch).eq('id', state.user.id).select('*').single();
  if (error) throw error;
  setState({status: 'signed-in', user: state.user, profile: data as Profile});
}

/** Delete the account, its profile and its progress copy. This browser's own copy stays. */
export async function deleteAccount(): Promise<void> {
  const sb = await getClient();
  if (!sb) return;
  const {error} = await sb.rpc('delete_my_account');
  if (error) throw error;
  await sb.auth.signOut({scope: 'local'});
}
