-- =====================================================================
-- Secret Santa migration 005: lock the tables down.
-- Turns on Row Level Security with NO policies, so nobody can read or change
-- the data through Supabase's public API with the publishable/anon key.
-- The app uses the SECRET (service_role) key on the server, which bypasses
-- RLS, so the app keeps working normally. Safe to re-run.
-- =====================================================================
alter table participants enable row level security;
alter table messages     enable row level security;
