-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
--
-- Learner profiles and progress for university.apexia-us.com.
--
-- The site talks to these tables straight from the browser with the project's
-- publishable key, so Row Level Security is the only thing standing between one
-- learner and another's data: every table has it on, and every policy is
-- "your own rows only". Apexia reads across learners from the dashboard
-- (see supabase/README.md), never from the site.

-- Profiles: one row per signed-in learner, made by the trigger below.
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text check (char_length(display_name) <= 120),
  avatar_url text check (char_length(avatar_url) <= 500),
  github_login text check (char_length(github_login) <= 100),
  -- Which board the learner has, so the site can suggest a path.
  board text not null default 'unknown'
    check (board in ('unknown', 'none', 'rfsoc4x2', 'zcu208', 'zcu216')),
  -- Opt-in to occasional email from Apexia. Off unless the learner turns it on.
  updates_opt_in boolean not null default false,
  updates_opt_in_at timestamptz,
  -- The last lesson opened, for the "Continue" pill on other devices.
  last_lesson jsonb check (last_lesson is null or pg_column_size(last_lesson) <= 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.profiles is 'One row per learner. Written by the learner (own row only) and by the new-user trigger.';

-- Progress: a lesson marked done or an exercise solved.
-- item_id is the lesson's doc id (s1-free-sim-tools/host-paths) or the exercise id (s1-host).
create table public.progress (
  user_id uuid not null references auth.users (id) on delete cascade,
  kind text not null check (kind in ('lesson', 'exercise')),
  item_id text not null check (char_length(item_id) between 1 and 200),
  completed_at timestamptz not null default now(),
  primary key (user_id, kind, item_id)
);

comment on table public.progress is 'Lessons done and exercises solved, one row each. Learners read and write their own rows only.';

alter table public.profiles enable row level security;
alter table public.progress enable row level security;

-- (select auth.uid()) rather than auth.uid() lets Postgres evaluate it once per query.
create policy "profiles: read own" on public.profiles
  for select to authenticated using (id = (select auth.uid()));
create policy "profiles: update own" on public.profiles
  for update to authenticated using (id = (select auth.uid())) with check (id = (select auth.uid()));

create policy "progress: read own" on public.progress
  for select to authenticated using (user_id = (select auth.uid()));
create policy "progress: add own" on public.progress
  for insert to authenticated with check (user_id = (select auth.uid()));
create policy "progress: change own" on public.progress
  for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy "progress: remove own" on public.progress
  for delete to authenticated using (user_id = (select auth.uid()));

-- Table access for the API roles, spelled out: new Supabase projects no longer grant
-- new tables to them automatically, and older ones grant everything. Either way the
-- result is the same: signed-out visitors get nothing, signed-in learners get exactly
-- what the policies above need, and only four profile columns are writable.
revoke all on public.profiles, public.progress from anon, authenticated;
grant select on public.profiles to authenticated;
grant update (display_name, board, updates_opt_in, last_lesson) on public.profiles to authenticated;
grant select, insert, update, delete on public.progress to authenticated;

-- Keep updated_at and the opt-in timestamp honest, whatever the client sends.
create function public.profiles_touch()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  if new.updates_opt_in and not coalesce(old.updates_opt_in, false) then
    new.updates_opt_in_at := now();
  elsif not new.updates_opt_in then
    new.updates_opt_in_at := null;
  end if;
  return new;
end;
$$;

create trigger profiles_touch
  before update on public.profiles
  for each row execute function public.profiles_touch();

-- Make a profile when someone signs in for the first time, filled from GitHub.
create function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, display_name, avatar_url, github_login)
  values (
    new.id,
    left(coalesce(new.raw_user_meta_data ->> 'full_name', new.raw_user_meta_data ->> 'name', new.raw_user_meta_data ->> 'user_name'), 120),
    left(new.raw_user_meta_data ->> 'avatar_url', 500),
    left(new.raw_user_meta_data ->> 'user_name', 100)
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Let a learner delete their own account. Profile and progress go with it (on delete cascade).
create function public.delete_my_account()
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in';
  end if;
  delete from auth.users where id = auth.uid();
end;
$$;

revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;
revoke all on function public.handle_new_user() from public, anon, authenticated;
revoke all on function public.profiles_touch() from public, anon, authenticated;
