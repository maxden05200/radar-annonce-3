begin;
create table if not exists public.radar_push_subscriptions (
 endpoint text primary key, user_id uuid not null references auth.users(id) on delete cascade,
 subscription jsonb not null, created_at timestamptz not null default now(),
 check (subscription->>'endpoint'=endpoint)
);
create table if not exists public.radar_notification_state (
 endpoint text primary key references public.radar_push_subscriptions(endpoint) on delete cascade,
 state jsonb not null default '{}'::jsonb
);
alter table public.radar_push_subscriptions enable row level security;
alter table public.radar_notification_state enable row level security;
revoke all on public.radar_push_subscriptions, public.radar_notification_state from anon, authenticated;
grant select,insert,delete on public.radar_push_subscriptions to authenticated;
grant all on public.radar_push_subscriptions, public.radar_notification_state to service_role;
drop policy if exists own_push on public.radar_push_subscriptions;
create policy own_push on public.radar_push_subscriptions for all to authenticated using (auth.uid()=user_id) with check (auth.uid()=user_id);
commit;
