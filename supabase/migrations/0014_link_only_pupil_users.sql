-- A pupil is linked only to a pupil's own kind of sign-in user (review of #156). Append-only: 0013's link_auth_user
-- is replaced here, with one check more. link_auth_user is called by the functions alone (service role); it linked
-- any user id it was given, a teacher's included. Not reachable from a pupil or a teacher today, but closed: a user
-- whose address is not our label (p-<uuid>@pupils.invalid) is never linked, and the call answers null (the sign-in
-- then answers as for a pupil taken out of the class).
create or replace function private.link_auth_user(p_pupil uuid, p_user uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare v uuid; p public.pupils;
begin
  select * into p from public.pupils where id = p_pupil;
  if p.id is null or private.is_limbo(p.class_id) then return null; end if;
  if not exists (select 1 from auth.users u where u.id = p_user and u.email like 'p-%@pupils.invalid') then return null; end if;
  perform private.name_lock(p.class_id, p.name_key);
  begin      -- as 0013: the random password Auth gave the new user is removed before it is linked
    update auth.users set encrypted_password = null
     where id = p_user and email like 'p-%@pupils.invalid' and coalesce(encrypted_password, '') <> '';
  exception when insufficient_privilege then null;
  end;
  update public.pupils set auth_user_id = p_user where id = p_pupil and auth_user_id is null and not private.is_limbo(class_id)
     and exists (select 1 from auth.users u where u.id = p_user);
  select auth_user_id into v from public.pupils where id = p_pupil and not private.is_limbo(class_id);
  return v;
end $$;

revoke all on function private.link_auth_user(uuid, uuid) from public, anon, authenticated;
grant execute on function private.link_auth_user(uuid, uuid) to service_role;
