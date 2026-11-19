-- Task 1: enable RLS on every table, public read only.
-- Writes are not exposed via the anon/authenticated roles at all — the ETL
-- pipeline writes using the service_role key, which bypasses RLS by design.
-- See docs/schema_rationale.md for the reasoning.

alter table associations enable row level security;
create policy "Public read access" on associations for select using (true);

alter table people enable row level security;
create policy "Public read access" on people for select using (true);

alter table board_memberships enable row level security;
create policy "Public read access" on board_memberships for select using (true);
