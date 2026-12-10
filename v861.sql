begin;
-- Auth creation and initialization are atomic; serialize Radar-created accounts.
create or replace function public.radar_initialize_created_user() returns trigger
language plpgsql security definer set search_path='' as $$
declare plan text;
begin
 if coalesce(new.raw_app_meta_data->>'radar_created','false') <> 'true' then return new; end if;
 perform pg_catalog.pg_advisory_xact_lock(861001);
 if (select count(*) from auth.users) > 10 then raise exception 'Limite beta : 10 comptes'; end if;
 plan:=coalesce(new.raw_app_meta_data->>'radar_initial_tier','free');
 if plan not in ('free','premium') then raise exception 'Offre invalide'; end if;
 insert into public.radar_access(user_id,tier) values(new.id,plan);
 insert into public.radar_preferences(user_id,radius_km,price_max,sources) values(new.id,100,1500,array['autoscout24','paruvendu_auto','paruvendu_moto']);
 insert into public.radar_admin_log(target,action) values(new.id,'Création du compte — '||plan);
 return new;
end $$;
revoke all on function public.radar_initialize_created_user() from public,anon,authenticated;
drop trigger if exists radar_initialize_created_user on auth.users;
create trigger radar_initialize_created_user after insert on auth.users for each row execute function public.radar_initialize_created_user();
commit;
