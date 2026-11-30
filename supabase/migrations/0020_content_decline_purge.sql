-- The content engine, slice C: the owner's tools/level.py (docs/CONTENT_ENGINE.md section 5, docs/CONTENT_API.md).
-- Append-only: 0015 and 0019 are not edited (docs/LESSONS.md entry 16).
--   A declined request's files go at once (section 5: "the request is declined with the reason, and its files are
--   deleted at once"): request_set marks it due for its purge and queues both of its prefixes, so the next
--   content-sweep empties them and content_swept blanks its pages and note. Before, a declined request waited
--   inbox_keep_days (30) like a released one, and a page with a child's name on it would have stayed that long.
--   The reason (shown to the teacher) is checked as text here too, not only by the tool.
-- And the teacher's side of a version to check (the lead's decision on #247, asked by engineer 2):
--   my_requests() gives the newest version at 'check' with `confirmed`, so her page can show "confirmed, waiting for
--   the release" (before, the level turned null once she confirmed).
--   teacher_level_fix(id, ver, note): she asks for a fix instead of confirming. Only a teacher of the request's class,
--   only the newest version, only while unconfirmed at 'check'. The request goes back to 'new' with her note kept as
--   an event ('fix'); builder_next hands it to the builder as `fix: {level, ver, note}` so it builds ver + 1. Her
--   note is a teacher's comment, data and never an instruction (docs/BUILDER.md); it is blanked with the rest when the
--   request is purged (content_swept clears every event's message).
-- A declined or cancelled request stays closed (the review of #247, S2): its level is not released, and its teacher
-- neither previews nor confirms it (before, a release brought a declined request back to 'released').

-- plain text: no control, direction or zero-width characters, no web address, the spaces of app.text_problem
create function app.plain_text(p text, p_max int) returns boolean language sql immutable set search_path = '' as $$
  select p is not null and char_length(p) between 1 and p_max and app.text_problem(p) is null
     and p !~ '[\x01-\x1f\x7f-\x9f\u00ad\u034f\u061c\u180b-\u180f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff\ufff9-\ufffb\U000e0000-\U000e01ef]' $$;

create or replace function private.request_set(p_id uuid, p_status text, p_message text, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('new', 'declined') then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- the reason is shown to the teacher (with textContent): plain text, no control, direction or zero-width characters
  if p_message is not null and not app.plain_text(p_message, 300) then
    return jsonb_build_object('ok', false, 'e', 'input'); end if;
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

-- ---------- the teacher's fix ----------
-- the event that carries her note: up to 500 characters, as her note on the request (a decline's reason stays <= 300,
-- request_set above)
alter table private.content_request_events drop constraint content_request_events_message_check;
alter table private.content_request_events add constraint content_request_events_message_check
  check (message is null or char_length(message) <= 500);

create function public.teacher_level_fix(p_id text, p_ver int, p_note text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid; v_status text; v_confirmed timestamptz; v_newest int;
begin
  select r.id, r.status, v.confirmed_at, (select max(w.ver) from private.content_level_versions w where w.level_id = v.level_id)
    into v_req, v_status, v_confirmed, v_newest
    from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id)
   for update of r;
  if v_req is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  if not app.plain_text(p_note, 500) then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  if v_status <> 'check' or v_confirmed is not null or p_ver <> v_newest then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  perform private.request_event(v_req, 'new', auth.uid(), null);
  insert into private.content_request_events (request_id, by, status, message) values (v_req, auth.uid(), 'fix', p_note);
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.my_requests() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id, 'created_at', r.created_at, 'scope_label', case r.scope_kind when 'grade' then coalesce(g.label, '') else c.name end,
           'subject', r.subject, 'week', r.week, 'pages', r.pages,
           'files', (select count(*) from private.content_request_files f where f.request_id = r.id and f.checked),
           'status', r.status, 'message', r.message, 'can_cancel', r.status in ('new', 'seen'),
           'level', case when r.status = 'check' then (
              select jsonb_build_object('id', v.level_id, 'ver', v.ver, 'confirmed', v.confirmed_at is not null)
                from private.content_levels l join private.content_level_versions v on v.level_id = l.id
               where l.request_id = r.id order by v.ver desc limit 1) end)
         order by r.created_at desc), '[]'::jsonb)
  from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
  where r.created_by = auth.uid() and r.status <> 'draft'
    and (r.status <> 'cancelled' or exists (select 1 from private.content_request_events e where e.request_id = r.id and e.status = 'new')) $$;

-- as 0015, plus `fix`: her last fix note when no version was added after it (the builder then makes ver + 1)
create or replace function public.builder_next(p_token text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r private.content_requests;
begin
  if not coalesce(private.builder_ok(p_token), false) then return jsonb_build_object('ok', false, 'e', 'token'); end if;
  select * into r from private.content_requests
   where status = 'new' or (status = 'seen' and updated_at < now() - make_interval(hours => (select builder_lease_h from private.settings)))
   order by created_at limit 1 for update skip locked;
  if r.id is null then return jsonb_build_object('ok', true, 'request', null); end if;
  perform private.request_event(r.id, 'seen', null, null);
  return jsonb_build_object('ok', true, 'request', jsonb_build_object(
    'id', r.id, 'subject', r.subject, 'week', r.week, 'scope_kind', r.scope_kind, 'pages', r.pages, 'note', r.note,
    'grade', (select g.label from public.classes c join private.grades g on g.id = c.grade_id where c.id = r.class_id),
    'files', coalesce((select jsonb_agg(jsonb_build_object('n', f.n, 'type', f.type, 'bytes', f.bytes, 'sha256', f.sha256) order by f.n)
                        from private.content_request_files f where f.request_id = r.id and f.checked and f.deleted_at is null), '[]'::jsonb),
    'fix', (select jsonb_build_object('level', l.id, 'ver', (select max(v.ver) from private.content_level_versions v where v.level_id = l.id),
                                      'note', e.message)
              from private.content_request_events e join private.content_levels l on l.request_id = r.id
             where e.request_id = r.id and e.status = 'fix' and e.message is not null
               and not exists (select 1 from private.content_level_versions v where v.level_id = l.id and v.created_at > e.at)
             order by e.at desc limit 1)));
end $$;

-- ---------- one level per request (the second review of #247, N1: a fix names one level) ----------
create unique index content_levels_one_per_request on private.content_levels (request_id) where request_id is not null;

-- ---------- a declined or cancelled request stays closed ----------
create or replace function public.teacher_level(p_id text, p_ver int) returns jsonb
language sql stable security definer set search_path = '' as $$
  select v.body from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id) and r.status not in ('declined', 'cancelled') $$;

create or replace function public.teacher_level_confirm(p_id text, p_ver int) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid; v_status text; v_newest int;
begin
  -- the request row locked, as teacher_level_fix does: a confirm and a fix of the same version never both pass
  select r.id, r.status, (select max(w.ver) from private.content_level_versions w where w.level_id = v.level_id)
    into v_req, v_status, v_newest
    from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id)
   for update of r;
  if v_req is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  -- only the newest version, and only while it is hers to check: never after a fix was asked (the request is back
  -- with the builder) or once the request is declined or cancelled (the second review of #247, S1). A new version of
  -- a released request is still hers to confirm.
  if v_status not in ('check', 'released', 'withdrawn') or p_ver <> v_newest then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  update private.content_level_versions set confirmed_by = auth.uid(), confirmed_at = now()
   where level_id = p_id and ver = p_ver and confirmed_at is null;
  return jsonb_build_object('ok', true);
end $$;

create or replace function private.level_release(p_id text, p_ver int, p_scope_kind text, p_scope_id uuid, p_opens date, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v private.content_level_versions; v_rel bigint; v_req uuid;
begin
  select * into v from private.content_level_versions where level_id = p_id and ver = p_ver for update;
  if v.level_id is null then return jsonb_build_object('ok', false, 'e', 'missing'); end if;
  if v.confirmed_at is null then return jsonb_build_object('ok', false, 'e', 'unconfirmed'); end if;
  if exists (select 1 from private.content_levels l join private.content_requests r on r.id = l.request_id
              where l.id = p_id and r.status in ('declined', 'cancelled')) then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  if p_opens is null or p_scope_kind not in ('class', 'grade')
     or (p_scope_kind = 'class' and not exists (select 1 from public.classes where id = p_scope_id and kind = 'class'))
     or (p_scope_kind = 'grade' and not exists (select 1 from private.grades where id = p_scope_id)) then
    return jsonb_build_object('ok', false, 'e', 'input'); end if;
  update private.content_level_versions set released = true where level_id = p_id and ver = p_ver;
  insert into private.content_releases (level_id, ver, scope_kind, class_id, grade_id, opens_on, released_by)
  values (p_id, p_ver, p_scope_kind, case when p_scope_kind = 'class' then p_scope_id end,
          case when p_scope_kind = 'grade' then p_scope_id end, p_opens, p_by) returning id into v_rel;
  select request_id into v_req from private.content_levels where id = p_id;
  if v_req is not null then perform private.request_event(v_req, 'released', p_by, null); end if;
  return jsonb_build_object('ok', true, 'release', v_rel);
end $$;

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function public.teacher_level_fix(text, int, text), public.my_requests() from public, anon;
grant execute on function public.teacher_level_fix(text, int, text), public.my_requests() to authenticated;
-- as 0015: the builder calls it with the public key
revoke all on function public.builder_next(text) from public, authenticated;
grant execute on function public.builder_next(text) to anon, service_role;
revoke all on function app.plain_text(text, int) from public, anon, authenticated;
grant execute on function app.plain_text(text, int) to service_role;
