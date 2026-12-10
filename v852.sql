begin;
create table if not exists public.radar_access (
 user_id uuid primary key references auth.users(id) on delete cascade,
 active boolean not null default true,
 tier text not null default 'free' check(tier in ('free','premium')),
 sources text[] not null default array['autoscout24','paruvendu_auto','paruvendu_moto'],
 check(sources <@ array['autoscout24','paruvendu_auto','paruvendu_moto','leboncoin','motostation']),
 check(user_id='898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid or not (sources && array['leboncoin','motostation']))
);
create table if not exists public.radar_admin_log(id bigint generated always as identity primary key, at timestamptz default now(), target uuid, action text not null);
alter table public.radar_access enable row level security;
alter table public.radar_admin_log enable row level security;
revoke all on public.radar_access,public.radar_admin_log from public,anon,authenticated;
grant all on public.radar_access,public.radar_admin_log to service_role;
insert into public.radar_access(user_id,sources) select id,case when id='898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid then array['autoscout24','paruvendu_auto','paruvendu_moto','leboncoin','motostation'] else array['autoscout24','paruvendu_auto','paruvendu_moto'] end from auth.users on conflict do nothing;
create or replace function public.radar_is_active() returns boolean language sql stable security definer set search_path='' as $$ select coalesce((select active from public.radar_access where user_id=auth.uid()),false) $$;
revoke all on function public.radar_is_active() from public,anon;
grant execute on function public.radar_is_active() to authenticated;
do $$ declare t text; begin foreach t in array array['radar_preferences','radar_results','radar_favorites','radar_push_subscriptions'] loop execute format('drop policy if exists active_account on public.%I',t); execute format('create policy active_account on public.%I as restrictive for all to authenticated using (public.radar_is_active()) with check (public.radar_is_active())',t); end loop; end $$;
create or replace function public.radar_my_sources() returns text[] language sql stable security definer set search_path='' as $$ select coalesce((select sources from public.radar_access where user_id=auth.uid() and active),array[]::text[]) $$;
revoke all on function public.radar_my_sources() from public,anon;
grant execute on function public.radar_my_sources() to authenticated;
create or replace function public.radar_admin_set(target uuid, enabled boolean, plan text, allowed text[]) returns void language plpgsql security definer set search_path='' as $$ begin
 if auth.uid() is distinct from '898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid then raise exception 'Accès interdit' using errcode='42501'; end if;
 if target=auth.uid() then raise exception 'Compte principal protégé'; end if;
 insert into public.radar_access(user_id,active,tier,sources) values(target,enabled,plan,allowed) on conflict(user_id) do update set active=excluded.active,tier=excluded.tier,sources=excluded.sources;
 delete from public.radar_results where user_id=target;
 delete from public.radar_notification_state where endpoint in (select endpoint from public.radar_push_subscriptions where user_id=target);
 insert into public.radar_admin_log(target,action) values(target,'Modification des accès');
end $$;
revoke all on function public.radar_admin_set(uuid,boolean,text,text[]) from public,anon;
grant execute on function public.radar_admin_set(uuid,boolean,text,text[]) to authenticated;
create or replace function public.radar_admin_overview() returns jsonb language plpgsql security definer set search_path='' as $$ begin
 if auth.uid() is distinct from '898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid then raise exception 'Accès interdit' using errcode='42501'; end if;
 return jsonb_build_object('users',(select count(*) from auth.users),'favorites',(select count(*) from public.radar_favorites),'devices',(select count(*) from public.radar_push_subscriptions),'accounts',coalesce((select jsonb_agg(jsonb_build_object('id',u.id,'email',u.email,'last_login',u.last_sign_in_at,'updated',r.updated_at,'ads',coalesce(jsonb_array_length(r.ads),0),'sources',p.sources,'allowed',coalesce(x.sources,array[]::text[]),'active',coalesce(x.active,false),'tier',coalesce(x.tier,'free'),'collected',coalesce((select jsonb_agg(distinct a->>'source') from jsonb_array_elements(r.ads) a),'[]'::jsonb)) order by u.created_at) from auth.users u left join public.radar_preferences p on p.user_id=u.id left join public.radar_results r on r.user_id=u.id left join public.radar_access x on x.user_id=u.id),'[]'::jsonb),'log',coalesce((select jsonb_agg(to_jsonb(l)) from (select at,target,action from public.radar_admin_log order by id desc limit 30) l),'[]'::jsonb));
end $$;
revoke all on function public.radar_admin_overview() from public,anon;
grant execute on function public.radar_admin_overview() to authenticated;
commit;
