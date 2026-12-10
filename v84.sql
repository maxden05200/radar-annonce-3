begin;
create table if not exists public.radar_favorites (
 user_id uuid not null references auth.users(id) on delete cascade,
 ad_id text not null,
 ad jsonb not null,
 note text not null default '' check (length(note)<=4000),
 status text not null default 'saved' check(status in ('saved','contact','contacted','visit','negotiation','bought')),
 history jsonb not null default '[]',
 primary key(user_id,ad_id)
);
alter table public.radar_favorites enable row level security;
revoke all on public.radar_favorites from anon, authenticated;
grant select,insert,update,delete on public.radar_favorites to authenticated;
grant all on public.radar_favorites to service_role;
drop policy if exists own_favorites on public.radar_favorites;
create policy own_favorites on public.radar_favorites for all to authenticated using(auth.uid()=user_id) with check(auth.uid()=user_id);
commit;
