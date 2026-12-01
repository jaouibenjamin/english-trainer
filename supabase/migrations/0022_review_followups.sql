-- Follow-ups of the reviews of #247 and #248 (docs/CONTENT_API.md, docs/TEACHER_INSIGHTS.md). Append-only: 0015 and
-- 0020 are not edited (docs/LESSONS.md entry 16).
--   1. app.plain_text (her fix note, a decline's reason) also refuses the invisible filler letters (Hangul fillers,
--      the Khmer inherent vowels, the Braille blank) and an address written without its scheme (the second review of
--      #247, N2). They were shown only with textContent: this was look-alike text, never markup.
--   2. level_add locks the request row before it checks its status, so a version added while the teacher asks for a
--      fix can no longer cross her fix (N5); and teacher_level_fix and teacher_level_confirm read what they check in a
--      statement after their lock, so a version added while they waited is seen (the review of #254, S1: in the
--      same statement as the lock, the newest version came from the snapshot taken before the wait). request_set locks
--      the row before it reads the status, as the others do.
--   3. The address checks (www., ://, and one without its scheme) also read the text in its compatibility form
--      (NFKC), so fullwidth letters do not get an address past them; the division slashes (U+2215, U+2044, which NFKC
--      keeps) count as slashes.

create or replace function app.plain_text(p text, p_max int) returns boolean language sql immutable set search_path = '' as $$
  select p is not null and char_length(p) between 1 and p_max and app.text_problem(p) is null
     and p !~ '[\x01-\x1f\x7f-\x9f\u00ad\u034f\u061c\u180b-\u180f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff\ufff9-\ufffb\U000e0000-\U000e01ef\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0]'
     -- and no address without its scheme either ("x.com/abc"): a name with a dot and a letter-only ending, then a slash
     and normalize(p, NFKC) !~* '(www\.|://|[a-z0-9-]+\.[a-z]{2,}[/\u2215\u2044])' $$;

create or replace function private.level_add(p_body jsonb, p_request uuid default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_problem text := app.level_problem(p_body); v_id text; v_ver int;
begin
  if v_problem is not null then return jsonb_build_object('ok', false, 'e', v_problem); end if;
  v_id := p_body->>'id'; v_ver := (p_body->>'ver')::int;
  -- the request row locked first, as teacher_level_fix and teacher_level_confirm lock it: a version added while she
  -- asks for a fix waits for her fix (then finds the request back at 'new' and answers 'state'), or goes first (then
  -- her fix finds a newer version and answers 'state'); they never cross (the second review of #247, N5)
  if p_request is not null then perform 1 from private.content_requests where id = p_request for update; end if;
  if p_request is not null and not exists (select 1 from private.content_requests where id = p_request and status in ('seen', 'building', 'check', 'released')) then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;   -- a cancelled, declined or withdrawn request is not reopened
  if exists (select 1 from private.content_level_versions where level_id = v_id and ver = v_ver) then
    return jsonb_build_object('ok', false, 'e', 'exists'); end if;
  insert into private.content_levels (id, request_id) values (v_id, p_request)
    on conflict (id) do update set request_id = coalesce(private.content_levels.request_id, excluded.request_id);
  insert into private.content_level_versions (level_id, ver, body) values (v_id, v_ver, p_body);
  insert into public.levels (game, level_key, size) values ('tw', v_id, jsonb_array_length(p_body->'items'))
    on conflict (game, level_key) do update set size = excluded.size;
  insert into public.items (game, item_key, skill)
  select 'tw', v_id || '/' || (i->>'id'), '' from jsonb_array_elements(p_body->'items') i
    on conflict (game, item_key) do nothing;
  if p_request is not null then perform private.request_event(p_request, 'check', null, null); end if;
  return jsonb_build_object('ok', true, 'id', v_id, 'ver', v_ver);
end $$;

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
  if v_status <> 'check' or v_confirmed is not null or p_ver <> v_newest then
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
  if v_status not in ('check', 'released', 'withdrawn') or p_ver <> v_newest then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  update private.content_level_versions set confirmed_by = auth.uid(), confirmed_at = now()
   where level_id = p_id and ver = p_ver and confirmed_at is null;
  return jsonb_build_object('ok', true);
end $$;

create or replace function private.request_set(p_id uuid, p_status text, p_message text, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('new', 'declined') then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- the reason is shown to the teacher (with textContent): plain text, no control, direction or zero-width characters
  if p_message is not null and not app.plain_text(p_message, 300) then
    return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- the row locked first, then its status read: a renew racing her cancel cannot reopen a cancelled request
  perform 1 from private.content_requests where id = p_id for update;
  if not exists (select 1 from private.content_requests where id = p_id and status in ('new', 'seen', 'building', 'check')) then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  perform private.request_event(p_id, p_status, p_by, p_message);
  if p_status = 'declined' then
    update private.content_requests set purge_due = true where id = p_id and purged_at is null;
    insert into private.content_sweep (prefix, request_id)
    select pre || p_id || '/', p_id from unnest(array['incoming/', 'checked/']) pre
    on conflict (prefix) do nothing;
  end if;
  return jsonb_build_object('ok', true);
end $$;

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function app.plain_text(text, int) from public, anon, authenticated;
grant execute on function app.plain_text(text, int) to service_role;
revoke all on function public.teacher_level_fix(text, int, text), public.teacher_level_confirm(text, int) from public, anon;
grant execute on function public.teacher_level_fix(text, int, text), public.teacher_level_confirm(text, int) to authenticated;
