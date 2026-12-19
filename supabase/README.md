<!--
SPDX-FileCopyrightText: 2026 Apexia LLC
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Learner profiles (Supabase)

The site lets learners sign in with GitHub so their progress follows them across devices. Sign-in and storage are a Supabase project; the site talks to it from the browser with the project's **publishable** key, which is safe to ship. Row Level Security in the migration is what keeps each learner to their own rows.

Without a Supabase URL and key, the site builds and works exactly as before: progress stays in the browser and the sign-in button does not appear.

## What is stored

| Table | Rows | Written by |
| --- | --- | --- |
| `auth.users` | One per learner: GitHub id, email, name, avatar | Supabase Auth |
| `public.profiles` | Display name, GitHub login, avatar, board, email opt-in, last lesson | The new-user trigger, then the learner (own row, four columns only) |
| `public.progress` | One row per lesson done or exercise solved | The learner (own rows only) |

Deleting an account (the button on `/account`) removes all three.

## The live project

`rfsoc-university` in the Supabase organization **Apexia** (Free plan), East US (North Virginia), ref `sswkuamjuifalywjngmu`. Migrations applied by hand in the SQL editor on 19 Dec 2026. Only GitHub sign-in is on; the email provider is off.

## Set up a project

1. Create a Supabase project. Region: East US.
2. Run `migrations/*.sql` in order (SQL editor, or `supabase db push`).
3. **Authentication, URL configuration:**
   - Site URL: `https://university.apexia-us.com`
   - Redirect URLs: `https://university.apexia-us.com/**`, `http://localhost:3000/**`, `https://*-connerbiedenstein-6632s-projects.vercel.app/**`
4. **GitHub sign-in:** on GitHub, create an OAuth app (owner: the Apexia-Engineering org).
   - Homepage URL: `https://university.apexia-us.com`
   - Authorization callback URL: `https://<project-ref>.supabase.co/auth/v1/callback`
   - Paste its client ID and a new client secret into Supabase, **Authentication, Sign In / Providers, GitHub**.
5. Put the project URL and publishable key in `site/docusaurus.config.ts` (`SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, or the defaults there). Never the secret key.

Email (magic link) sign-in needs a custom SMTP provider first: Supabase's built-in sender only delivers to members of the Supabase organization.

## Test the schema

The checks run on a plain Postgres with a small stub of Supabase's `auth` schema, and CI runs them on every change here:

```bash
PGHOST=... PGUSER=postgres supabase/tests/run.sh
```

## Reading across learners

From the Supabase SQL editor (which runs as an admin, past Row Level Security):

```sql
-- Learners per course: how many finished at least one lesson
select split_part(item_id, '/', 1) as course, count(distinct user_id) as learners
from public.progress where kind = 'lesson'
group by 1 order by 2 desc;

-- Where learners stop: lesson completions in one course
select item_id, count(*) from public.progress
where kind = 'lesson' and item_id like 's1-free-sim-tools/%'
group by 1 order by 1;

-- The opt-in list (only learners who ticked the box)
select u.email, p.display_name, p.github_login, p.updates_opt_in_at
from public.profiles p join auth.users u on u.id = p.id
where p.updates_opt_in order by p.updates_opt_in_at;
```

Only email the opt-in list, and honor an opt-out right away.
