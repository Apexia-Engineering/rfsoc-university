-- SPDX-FileCopyrightText: 2026 Apexia LLC
-- SPDX-License-Identifier: MIT
-- Checks for the profiles and progress schema. Each block raises on failure.
\set ON_ERROR_STOP on
\set a '''11111111-1111-1111-1111-111111111111'''
\set b '''22222222-2222-2222-2222-222222222222'''

-- Two learners sign in with GitHub: the trigger makes their profiles.
insert into auth.users (id, raw_user_meta_data) values
  (:a, '{"full_name": "Ada Learner", "user_name": "ada", "avatar_url": "https://avatars.example/ada"}'),
  (:b, '{"name": "Bob", "user_name": "bob"}');
do $$ begin
  assert (select count(*) from public.profiles) = 2, 'trigger did not make both profiles';
  assert (select github_login from public.profiles where id = '11111111-1111-1111-1111-111111111111') = 'ada', 'github_login not copied';
  assert (select display_name from public.profiles where id = '22222222-2222-2222-2222-222222222222') = 'Bob', 'name fallback failed';
end $$;

-- As Ada.
set role authenticated;
select set_config('request.jwt.claim.sub', '11111111-1111-1111-1111-111111111111', false);
insert into public.progress (user_id, kind, item_id) values (auth.uid(), 'lesson', 's1-free-sim-tools/host-paths');
insert into public.progress (user_id, kind, item_id) values (auth.uid(), 'exercise', 's1-host');
do $$ begin
  assert (select count(*) from public.profiles) = 1, 'Ada can see other profiles';
  assert (select count(*) from public.progress) = 2, 'Ada cannot see her own progress';
end $$;
-- Ada cannot write progress as Bob.
do $$ begin
  begin
    insert into public.progress (user_id, kind, item_id) values ('22222222-2222-2222-2222-222222222222', 'lesson', 'x');
    raise exception 'FAIL: Ada wrote a row as Bob';
  exception when insufficient_privilege then null;
  end;
end $$;
-- Ada cannot change her github_login or created_at, only the allowed columns.
do $$ begin
  begin
    update public.profiles set github_login = 'mallory';
    raise exception 'FAIL: Ada changed github_login';
  exception when insufficient_privilege then null;
  end;
end $$;
update public.profiles set display_name = 'Ada L.', board = 'rfsoc4x2', updates_opt_in = true;
do $$ begin
  assert (select updates_opt_in_at is not null from public.profiles), 'opt-in time not set';
  assert (select board from public.profiles) = 'rfsoc4x2', 'board not saved';
end $$;
-- Bad values are refused.
do $$ begin
  begin
    update public.profiles set board = 'ham-radio';
    raise exception 'FAIL: bad board accepted';
  exception when check_violation then null;
  end;
end $$;
update public.profiles set updates_opt_in = false;
do $$ begin assert (select updates_opt_in_at is null from public.profiles), 'opt-out kept the opt-in time'; end $$;
-- Updating Bob's profile touches nothing.
update public.profiles set display_name = 'hacked' where id = '22222222-2222-2222-2222-222222222222';
reset role;
do $$ begin
  assert (select display_name from public.profiles where id = '22222222-2222-2222-2222-222222222222') = 'Bob', 'Ada changed Bob';
end $$;

-- As Bob: sees none of Ada's progress, and deletes nothing of hers.
set role authenticated;
select set_config('request.jwt.claim.sub', '22222222-2222-2222-2222-222222222222', false);
delete from public.progress;
do $$ begin assert (select count(*) from public.progress) = 0, 'Bob can see Ada''s progress'; end $$;
reset role;
do $$ begin assert (select count(*) from public.progress) = 2, 'Bob deleted Ada''s progress'; end $$;

-- Signed out: nothing at all.
set role anon;
select set_config('request.jwt.claim.sub', '', false);
do $$ begin
  begin
    perform count(*) from public.progress;
    raise exception 'FAIL: anon read progress';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.delete_my_account();
    raise exception 'FAIL: anon called delete_my_account';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;

-- Ada deletes her account: her profile and progress go, Bob's stay.
set role authenticated;
select set_config('request.jwt.claim.sub', '11111111-1111-1111-1111-111111111111', false);
select public.delete_my_account();
reset role;
do $$ begin
  assert (select count(*) from auth.users) = 1, 'auth user not deleted';
  assert (select count(*) from public.profiles) = 1, 'profile not deleted';
  assert (select count(*) from public.progress) = 0, 'progress not deleted';
end $$;

\echo 'rls tests: all passed'
