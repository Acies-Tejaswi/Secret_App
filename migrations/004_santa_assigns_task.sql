-- =====================================================================
-- Secret Santa migration 004: the Santa assigns the penalty task.
-- Flow: Child uses 3 wrong guesses -> Santa is notified -> Santa picks a
-- task -> Child can "Reveal my Santa" -> Child ticks "task completed".
-- Run AFTER 003. Safe to re-run.
-- =====================================================================
alter table participants add column if not exists penalty_task      text;          -- from 003
alter table participants add column if not exists santa_revealed_at timestamptz;   -- from 003
alter table participants add column if not exists santa_notified_at timestamptz;   -- Santa told "your Child needs a task"
alter table participants add column if not exists task_assigned_at  timestamptz;   -- when the Santa (or Admin) gave the task
alter table participants add column if not exists task_assigned_by  text;          -- 'santa' or 'admin'
alter table participants add column if not exists task_done         boolean not null default false;
alter table participants add column if not exists task_done_at      timestamptz;
