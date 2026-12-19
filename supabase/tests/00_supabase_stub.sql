-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- The few Supabase pieces the migration relies on, for testing it on a plain Postgres.
-- Never run this against the real project: Supabase already has all of it.
-- Roles belong to the whole cluster, so a second run finds them already there.
do $$ begin create role anon nologin; exception when duplicate_object then null; end $$;
do $$ begin create role authenticated nologin; exception when duplicate_object then null; end $$;
create schema auth;
create table auth.users (
  id uuid primary key default gen_random_uuid(),
  raw_user_meta_data jsonb not null default '{}'
);
create function auth.uid() returns uuid language sql stable
  as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
grant usage on schema public, auth to anon, authenticated;
grant execute on function auth.uid() to anon, authenticated;
-- Older Supabase projects grant every new public table and function to both API roles;
-- new ones grant nothing. RFSOCU_AUTO_GRANT=1 (see run.sh) tests the older behavior.
\if :{?auto_grant}
alter default privileges in schema public grant all on tables to anon, authenticated;
alter default privileges in schema public grant execute on functions to anon, authenticated;
\endif
