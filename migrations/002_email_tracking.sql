-- =====================================================================
-- Secret Santa migration 002: remember who has been emailed.
-- Lets the Admin "send to people not emailed yet" and resume safely if a
-- send is interrupted (browser closed, network drop, throttling).
-- Safe to re-run.
-- =====================================================================
alter table participants add column if not exists invite_sent_at   timestamptz;
alter table participants add column if not exists reminder_sent_at timestamptz;
