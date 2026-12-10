begin;
create table if not exists public.radar_activity (
 id bigint generated always as identity primary key,
 at timestamptz not null default now(),
 kind text not null check(kind in ('scan','push')),
 outcome text not null check(outcome in ('ok','error','skipped')),
 detail text not null default '' check(length(detail)<=120)
);
alter table public.radar_activity enable row level security;
revoke all on public.radar_activity from public,anon,authenticated;
grant insert,select,delete on public.radar_activity to service_role;
grant usage,select on sequence public.radar_activity_id_seq to service_role;
create or replace function public.radar_admin_metrics() returns jsonb language plpgsql security definer set search_path='' as $$
begin
 if auth.uid() is distinct from '898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid or not public.radar_is_active() then raise exception 'Accès interdit' using errcode='42501'; end if;
 return jsonb_build_object(
 'active',(select count(*) from public.radar_access where active),
 'free',(select count(*) from public.radar_access where active and tier='free' and user_id<>auth.uid()),
 'premium',(select count(*) from public.radar_access where active and tier='premium' and user_id<>auth.uid()),
 'sources',coalesce((select jsonb_object_agg(source,n) from (select a->>'source' source,count(*) n from public.radar_results r cross join lateral jsonb_array_elements(r.ads) a where a->>'source' is not null group by 1) q),'{}'::jsonb),
 'push24',(select count(*) from public.radar_activity where kind='push' and outcome='ok' and at>now()-interval '24 hours'),
 'errors24',(select count(*) from public.radar_activity where outcome='error' and at>now()-interval '24 hours'),
 'events',coalesce((select jsonb_agg(to_jsonb(e) order by e.id desc) from (select id,at,kind,outcome,detail from public.radar_activity order by id desc limit 50) e),'[]'::jsonb));
end $$;
revoke all on function public.radar_admin_metrics() from public,anon,authenticated;
grant execute on function public.radar_admin_metrics() to authenticated;
commit;
