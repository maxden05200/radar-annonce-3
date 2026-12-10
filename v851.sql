begin;
create or replace function public.radar_admin_overview()
returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is distinct from '898be2b3-aa1b-4256-a30a-a47ea4927c75'::uuid then
    raise exception 'Accès interdit' using errcode = '42501';
  end if;
  return jsonb_build_object(
    'users',(select count(*) from auth.users),
    'favorites',(select count(*) from public.radar_favorites),
    'devices',(select count(*) from public.radar_push_subscriptions),
    'accounts',coalesce((select jsonb_agg(jsonb_build_object('email',u.email,'created',u.created_at,'last_login',u.last_sign_in_at,'updated',r.updated_at,'ads',coalesce(jsonb_array_length(r.ads),0),'sources',p.sources) order by u.created_at) from auth.users u left join public.radar_preferences p on p.user_id=u.id left join public.radar_results r on r.user_id=u.id),'[]'::jsonb));
end; $$;
revoke all on function public.radar_admin_overview() from public, anon, authenticated;
grant execute on function public.radar_admin_overview() to authenticated;
commit;
