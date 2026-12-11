-- =====================================================================
-- Secret Santa: create tables in a NEW / EMPTY Supabase project.
-- Use this for a separate TEST project (recommended), or if your
-- project doesn't have the tables yet.
-- If your project already has these tables, skip this file and run
-- 001 and 002 instead.
-- =====================================================================
create extension if not exists pgcrypto;

create table if not exists participants (
  id               uuid primary key default gen_random_uuid(),
  emp_id           text,
  name             text not null,
  email            text not null,
  location         text not null,
  match_name       text,
  match_email      text,
  match_location   text,
  secret_token     text not null unique default gen_random_uuid()::text,
  wishlist         text,
  wishlist_skipped boolean not null default false,
  clue_1 text, clue_2 text, clue_3 text,
  dare_task        text,
  bonus_task       text,
  clues_submitted  boolean not null default false,
  guess_status     text default 'pending',
  guess_attempts   integer not null default 0,
  guess_history    jsonb not null default '[]'::jsonb,
  last_guess_at    timestamptz,
  game_completed   boolean not null default false,
  dare_proof_url   text,
  game_start_time  timestamptz,
  invite_sent_at   timestamptz,
  reminder_sent_at timestamptz,
  penalty_task     text,
  santa_revealed_at timestamptz,
  created_at       timestamptz not null default now()
);

create table if not exists messages (
  id              uuid primary key default gen_random_uuid(),
  sender_token    text not null,
  receiver_token  text not null,
  message_text    text not null,
  sender_role     text,
  created_at      timestamptz not null default now()
);
create index if not exists messages_sender_idx   on messages (sender_token);
create index if not exists messages_receiver_idx on messages (receiver_token);

-- The rest (constraints, unique email, indexes) comes from 001 and 002;
-- run them right after this file.
