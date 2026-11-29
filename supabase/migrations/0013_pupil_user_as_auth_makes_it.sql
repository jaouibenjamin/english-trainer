-- The pupil's auth user as Supabase Auth really makes it (incident of 2026-11-29: every first sign-in on the
-- project failed with "this account cannot be changed"). Append-only: 0004 and 0009 are not edited; what changes is
-- replaced here.
--
-- What Auth does (github.com/supabase/auth, internal/api/admin.go, adminUserCreate, read 2026-11-29): a user made
-- with no password gets a random 64-character one, and its hash goes into encrypted_password in the INSERT; then, in
-- the same transaction, UPDATE ... role, raw_app_meta_data, and (email_confirm) confirmation_token,
-- email_confirmed_at, raw_user_meta_data, each of those columns only. 0004's guard refused ANY update of a label
-- user whose encrypted_password was not empty, so the very first UPDATE (the role) rolled the user back. The local
-- stand-in made users without a password and never updated them, so the tests could not see it.
--
-- The intent stays: a pupil's session calling the Auth API directly can never give its user a password, a phone,
-- another email, a factor or a second identity. The guard now refuses a CHANGE to any of those, not a value Auth
-- itself put there at creation; and the password nobody knows is removed the moment the user is linked to its pupil
-- (below), so the check at sign-in (auth_user_clean: no password) holds as before.

create or replace function private.pupil_user_frozen() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if old.email like 'p-%@pupils.invalid' and (
       new.email is distinct from old.email
    or (new.encrypted_password is distinct from old.encrypted_password and coalesce(new.encrypted_password, '') <> '')
    or (new.phone is distinct from old.phone and coalesce(new.phone, '') <> '')) then
    raise exception 'this account cannot be changed' using errcode = '42501';
  end if;
  return new;
end $$;

-- As in 0009, plus: the random password Auth gave the new user is removed before the user is linked (nobody ever
-- knew it; removing it is the one change the guard above allows). Where the platform refuses the update, the link
-- still happens, and auth_finish (0004) replaces the user at the next sign-in as it does for any user that is not clean.
create or replace function private.link_auth_user(p_pupil uuid, p_user uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare v uuid; p public.pupils;
begin
  select * into p from public.pupils where id = p_pupil;
  if p.id is null or private.is_limbo(p.class_id) then return null; end if;
  perform private.name_lock(p.class_id, p.name_key);
  begin
    update auth.users set encrypted_password = null
     where id = p_user and email like 'p-%@pupils.invalid' and coalesce(encrypted_password, '') <> '';
  exception when insufficient_privilege then null;
  end;
  -- only a user that still exists: a removal and an undo inside one sign-in delete the user it was going to link,
  -- and the sign-in then answers "pin", not a foreign-key error (review of #94, follow-up 3)
  update public.pupils set auth_user_id = p_user where id = p_pupil and auth_user_id is null and not private.is_limbo(class_id)
     and exists (select 1 from auth.users u where u.id = p_user);
  select auth_user_id into v from public.pupils where id = p_pupil and not private.is_limbo(class_id);
  return v;
end $$;

revoke all on function private.pupil_user_frozen(), private.link_auth_user(uuid, uuid) from public, anon, authenticated;
grant execute on function private.link_auth_user(uuid, uuid) to service_role;
