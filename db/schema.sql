-- Run this once in the Supabase SQL Editor for the SAME project your EMS
-- app already uses. Everything here lives in its own schema (jlpt_quiz),
-- not `public`, so it cannot collide with EMS's tables no matter what
-- EMS happens to be called.
--
-- After running this, go to Project Settings -> Data API -> Exposed schemas
-- and add "jlpt_quiz" to the list (public/storage are there by default,
-- custom schemas are not exposed automatically). Without that step the
-- app will get a "schema must be one of the following: public" error.

create schema if not exists jlpt_quiz;

create table if not exists jlpt_quiz.attempts (
    id bigint generated always as identity primary key,
    created_at timestamptz not null default now(),
    level text not null check (level in ('N5', 'N4', 'N3')),
    question_type text not null check (question_type in ('meaning', 'reading', 'kanji_recall')),
    word_id text not null,
    was_correct boolean not null
);

create index if not exists attempts_word_id_idx on jlpt_quiz.attempts (word_id);
create index if not exists attempts_level_idx on jlpt_quiz.attempts (level);
create index if not exists attempts_created_at_idx on jlpt_quiz.attempts (created_at desc);

-- Grants: required for any custom schema, Supabase does not do this
-- automatically the way it does for `public`.
grant usage on schema jlpt_quiz to anon, authenticated, service_role;
grant all on all tables in schema jlpt_quiz to anon, authenticated, service_role;
grant all on all sequences in schema jlpt_quiz to anon, authenticated, service_role;
alter default privileges for role postgres in schema jlpt_quiz
    grant all on tables to anon, authenticated, service_role;

-- No RLS is enabled here, matching a single-user personal app (same model
-- as EMS). Since this schema and table are entirely separate from EMS's,
-- this cannot expose or overwrite anything in EMS's tables even without RLS.
-- If you ever want RLS anyway:
-- alter table jlpt_quiz.attempts enable row level security;
-- create policy "allow all for anon" on jlpt_quiz.attempts for all using (true) with check (true);
