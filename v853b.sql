begin;
create or replace function public.radar_my_tier() returns text language sql stable security definer set search_path='' as $$
 select case when user_id='898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid then 'admin' else tier end from public.radar_access where user_id=auth.uid() and active
$$;
create or replace function public.radar_limit_preferences() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if new.user_id <> '898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid and coalesce((select tier from public.radar_access where user_id=new.user_id),'free')='free' then
 new.price_max:=least(new.price_max,5000); new.price_min:=least(new.price_min,new.price_max); new.radius_km:=least(new.radius_km,100); new.notification_price_max:=least(new.notification_price_max,5000); new.mileage_max:=null; new.year_min:=null; new.min_score:=0;
 if new.notification_frequency<>'off' then new.notification_frequency:='daily'; end if;
 end if; return new;
end $$;
drop trigger if exists radar_limit_preferences on public.radar_preferences;
create trigger radar_limit_preferences before insert or update on public.radar_preferences for each row execute function public.radar_limit_preferences();
update public.radar_preferences set radius_km=radius_km;
create or replace function public.radar_access_normalize() returns trigger language plpgsql security definer set search_path='' as $$ begin update public.radar_preferences set radius_km=radius_km where user_id=new.user_id; return new; end $$;
drop trigger if exists radar_access_normalize on public.radar_access;
create trigger radar_access_normalize after insert or update on public.radar_access for each row execute function public.radar_access_normalize();
create or replace function public.radar_my_results() returns setof jsonb language sql stable security definer set search_path='' as $$
 select jsonb_build_object('ads',case when public.radar_my_tier()='free' then coalesce((select jsonb_agg(a - array['score','deal_score','cost_per_1000km'] order by (a->>'price')::numeric) from jsonb_array_elements(r.ads) a),'[]'::jsonb) else r.ads end,'updated_at',r.updated_at,'criteria',r.criteria,'notes',r.notes) from public.radar_results r where r.user_id=auth.uid() and public.radar_my_tier() is not null
$$;
create or replace function public.radar_my_favorites() returns setof jsonb language sql stable security definer set search_path='' as $$
 select case when public.radar_my_tier()='free' then jsonb_build_object('ad_id',f.ad_id,'ad',f.ad-array['score','deal_score','cost_per_1000km']) else to_jsonb(f) end from public.radar_favorites f where f.user_id=auth.uid() and public.radar_my_tier() is not null
$$;
create or replace function public.radar_favorite_add(adid text) returns void language plpgsql security definer set search_path='' as $$ declare u uuid:=auth.uid(); t text:=public.radar_my_tier(); a jsonb; begin
 if t is null then raise exception 'Accès interdit'; end if;
 perform 1 from public.radar_access where user_id=u for update;
 t:=public.radar_my_tier(); if t is null then raise exception 'Accès interdit'; end if;
 if exists(select 1 from public.radar_favorites where user_id=u and ad_id=adid) then return; end if;
 if t='free' and (select count(*) from public.radar_favorites where user_id=u)>=10 then raise exception 'Limite Free : 10 favoris'; end if;
 select x into a from public.radar_results r cross join lateral jsonb_array_elements(r.ads) x where r.user_id=u and x->>'id'=adid limit 1;
 if a is null then raise exception 'Annonce absente'; end if;
 insert into public.radar_favorites(user_id,ad_id,ad,history) values(u,adid,a,jsonb_build_array(jsonb_build_object('price',a->'price','at',now())));
end $$;
create or replace function public.radar_favorite_edit(adid text, newnote text, newstatus text) returns void language plpgsql security definer set search_path='' as $$ begin
 if coalesce(public.radar_my_tier(),'free') not in ('premium','admin') then raise exception 'Réservé Premium'; end if;
 update public.radar_favorites set note=newnote,status=newstatus where user_id=auth.uid() and ad_id=adid;
end $$;
revoke select on public.radar_results from authenticated;
revoke select,insert,update on public.radar_favorites from authenticated;
-- DELETE needs SELECT on identifiers for PostgREST filtering; use RPC instead.
revoke delete on public.radar_favorites from authenticated;
create or replace function public.radar_favorite_remove(adid text) returns void language plpgsql security definer set search_path='' as $$ begin if public.radar_my_tier() is null then raise exception 'Accès interdit'; end if; delete from public.radar_favorites where user_id=auth.uid() and ad_id=adid; end $$;
do $$ declare f text; begin foreach f in array array['radar_my_tier()','radar_my_results()','radar_my_favorites()','radar_favorite_add(text)','radar_favorite_edit(text,text,text)','radar_favorite_remove(text)'] loop execute 'revoke all on function public.'||f||' from public,anon'; execute 'grant execute on function public.'||f||' to authenticated'; end loop; end $$;
commit;
