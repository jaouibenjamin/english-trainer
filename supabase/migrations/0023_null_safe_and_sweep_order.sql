-- The open follow-ups of the reviews of #254 (docs/LESSONS.md entries 16 and 25). Append-only.
--   1. teacher_level_fix and teacher_level_confirm compare NULL-safely: if the version they check is no longer there
--      (the newest version reads null), they answer 'state' instead of letting a null comparison through.
--   2. content_swept locks the request row before it deletes the sweep row. A decline (request_set) locks the request
--      row and then queues the same prefixes; the sweep took the two rows in the other order, so the two could
--      deadlock (PostgreSQL then aborts one of them). Now both take the request row first, and the sweep deletes only
--      the row whose request it locked (looked up again if a tombstone or a decline changed it meanwhile).

create or replace function public.teacher_level_fix(p_id text, p_ver int, p_note text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid; v_status text; v_confirmed timestamptz; v_newest int;
begin
  -- 1. the request row locked, in a statement of its own
  select r.id into v_req
    from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id)
   for update of r;
  if v_req is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  if not app.plain_text(p_note, 500) then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- 2. then what to check, in a new statement: it sees what a level_add that held the row has committed (a check in
  --    the same statement as the lock reads the other tables as they were before the wait; docs/LESSONS.md 25)
  select r.status, (select v.confirmed_at from private.content_level_versions v where v.level_id = p_id and v.ver = p_ver),
         (select max(w.ver) from private.content_level_versions w where w.level_id = p_id)
    into v_status, v_confirmed, v_newest from private.content_requests r where r.id = v_req;
  -- NULL-safe: a version that is no longer there (v_newest null) is refused, never let through by a null comparison
  if v_status is distinct from 'check' or v_confirmed is not null or p_ver is distinct from v_newest then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  perform private.request_event(v_req, 'new', auth.uid(), null);
  insert into private.content_request_events (request_id, by, status, message) values (v_req, auth.uid(), 'fix', p_note);
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.teacher_level_confirm(p_id text, p_ver int) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid; v_status text; v_newest int;
begin
  -- 1. the request row locked, in a statement of its own (as teacher_level_fix)
  select r.id into v_req
    from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id)
   for update of r;
  if v_req is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  -- 2. then its status and the newest version, in a new statement (docs/LESSONS.md 25)
  select r.status, (select max(w.ver) from private.content_level_versions w where w.level_id = p_id)
    into v_status, v_newest from private.content_requests r where r.id = v_req;
  -- only the newest version, and only while it is hers to check (0020)
  -- NULL-safe, as teacher_level_fix
  if v_status is null or v_status not in ('check', 'released', 'withdrawn') or p_ver is distinct from v_newest then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  update private.content_level_versions set confirmed_by = auth.uid(), confirmed_at = now()
   where level_id = p_id and ver = p_ver and confirmed_at is null;
  return jsonb_build_object('ok', true);
end $$;

create or replace function private.content_swept(p_prefix text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid;
begin
  -- the request row is locked before the sweep row, the order request_set (a decline) and every other writer of a
  -- request use: a sweep and a decline of the same request wait for each other instead of deadlocking
  -- Only the row whose request was locked is deleted: if the row's request changed meanwhile (a tombstone set it to
  -- null, or a decline queued it after the lookup), it is looked up and locked again, at most twice.
  for i in 1..3 loop
    select request_id into v_req from private.content_sweep where prefix = p_prefix;
    if not found then return jsonb_build_object('ok', false, 'e', 'unknown'); end if;
    if v_req is not null then perform 1 from private.content_requests where id = v_req for update; end if;
    delete from private.content_sweep where prefix = p_prefix and request_id is not distinct from v_req;
    exit when found;
    if i = 3 then return jsonb_build_object('ok', false, 'e', 'busy'); end if;
  end loop;
  if v_req is null then return jsonb_build_object('ok', true); end if;
  update private.content_request_files set deleted_at = coalesce(deleted_at, now())
   where request_id = v_req and path like p_prefix || '%';
  if p_prefix like 'incoming/%' then update private.content_requests set incoming_swept = true where id = v_req; end if;
  -- the last prefix of a request due for its purge: every file is gone, pages and note blanked
  if not exists (select 1 from private.content_sweep where request_id = v_req)
     and exists (select 1 from private.content_requests where id = v_req and purge_due and purged_at is null) then
    update private.content_request_files set deleted_at = coalesce(deleted_at, now()) where request_id = v_req;
    update private.content_requests set purged_at = now(), pages = '', note = '', incoming_swept = true where id = v_req;
    update private.content_request_events set message = null where request_id = v_req;
  end if;
  return jsonb_build_object('ok', true);
end $$;

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function public.teacher_level_fix(text, int, text), public.teacher_level_confirm(text, int) from public, anon;
grant execute on function public.teacher_level_fix(text, int, text), public.teacher_level_confirm(text, int) to authenticated;
