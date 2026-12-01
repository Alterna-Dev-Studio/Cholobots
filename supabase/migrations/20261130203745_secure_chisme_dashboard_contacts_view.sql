-- Bug #193: chisme_dashboard_contacts was a view that ran with its owner's (postgres) rights
-- and was granted ALL to anon and authenticated, so the dashboards' publishable key could read,
-- insert, update and delete every contact past chisme_contacts RLS.
--
-- 1. The view runs as the caller, so chisme_contacts RLS decides which rows anon sees and edits.
-- 2. anon and authenticated keep only what the dashboards use (mobile/customers.html,
--    mobile/loadbar.html): SELECT, and anon UPDATE of hotlist_temperature and do_not_pursue.
-- 3. The anon read policy on chisme_contacts no longer requires lifetime_value > 0. No bot writes
--    lifetime_value, so that predicate would hide every bot-created contact from the dashboards
--    once the view stops bypassing RLS. Rows outside the -10..100 hotlist range stay hidden.
--    Bots use the service-role key and are not affected. Story #43 replaces this with login and
--    tenant-scoped RLS.

alter view public.chisme_dashboard_contacts set (security_invoker = true);

revoke all on table public.chisme_dashboard_contacts from anon, authenticated;
grant select on table public.chisme_dashboard_contacts to anon, authenticated;
grant update (hotlist_temperature, do_not_pursue)
  on table public.chisme_dashboard_contacts to anon;

drop policy if exists "Customer workflow records can be read" on public.chisme_contacts;
create policy "Hotlist contacts can be read" on public.chisme_contacts
  for select to anon
  using (hotlist_temperature between -10 and 100);
