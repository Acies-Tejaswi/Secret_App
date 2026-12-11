-- =====================================================================
-- Secret Santa migration 001
-- Run ONCE in Supabase: Dashboard -> SQL Editor -> paste -> Run.
-- Safe to re-run (uses IF NOT EXISTS). Does not delete any data.
-- =====================================================================

-- 1. Guess tracking stored in the DB (fixes the "refresh = unlimited guesses" bug)
alter table participants add column if not exists guess_attempts integer not null default 0;
alter table participants add column if not exists guess_history  jsonb   not null default '[]'::jsonb;
alter table participants add column if not exists last_guess_at  timestamptz;

-- guess_status must never be NULL (the app treats NULL as 'pending', but be explicit)
alter table participants add column if not exists guess_status text;
update participants set guess_status = 'pending' where guess_status is null;
alter table participants alter column guess_status set default 'pending';

alter table participants add column if not exists game_completed boolean not null default false;

-- Guess counter can never go negative or above 10 (safety net)
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'participants_guess_attempts_range') then
    alter table participants
      add constraint participants_guess_attempts_range check (guess_attempts between 0 and 10);
  end if;
end $$;

-- 2. Optional wishlist ("Skip" button)
alter table participants add column if not exists wishlist_skipped boolean not null default false;

-- 3. One row per email (prevents duplicate participants).
--    If this line fails, you already have duplicate emails — find them with:
--      select lower(email), count(*) from participants group by 1 having count(*) > 1;
create unique index if not exists participants_email_unique on participants (lower(email));

-- 4. Speed up the lookups the app does on every page load
create index if not exists participants_match_email_idx on participants (match_email);
create index if not exists participants_location_idx    on participants (location);
