create table if not exists public.radar_results (
 user_id uuid primary key references auth.users(id) on delete cascade,
 ads jsonb not null default '[]'::jsonb,
 seen jsonb not null default '{}'::jsonb,
 updated_at timestamptz not null default now(),
 criteria jsonb not null default '{}'::jsonb,
 notes text not null default ''
);
alter table public.radar_results enable row level security;
revoke all on public.radar_results from anon, authenticated;
grant select on public.radar_results to authenticated;
grant all on public.radar_results to service_role;
drop policy if exists radar_results_own on public.radar_results;
create policy radar_results_own on public.radar_results for select to authenticated using (auth.uid() = user_id);
