-- =====================================================================
-- Secret Santa migration 003: "Reveal my Santa" + funny penalty task.
-- When someone uses all 3 guesses, they can reveal their Santa and get a
-- funny task. The task is saved here the first time, so refreshing can't
-- swap it for an easier one. Safe to re-run.
-- =====================================================================
alter table participants add column if not exists penalty_task      text;
alter table participants add column if not exists santa_revealed_at timestamptz;
