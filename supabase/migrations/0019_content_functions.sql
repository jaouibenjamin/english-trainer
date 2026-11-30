-- The content engine, slice B: what the Edge Functions request-upload, request-submit, builder-file and content-sweep
-- need from the database (docs/CONTENT_ENGINE.md). Append-only: 0015 is not edited (docs/LESSONS.md entry 16).
--   1. The builder's token arrives as a header (x-builder-token): the proxy of the builder session adds it, so the
--      session never sees it. builder_ok() takes the argument or, when it is empty, that header (PostgREST puts the
--      request's headers in request.headers).
--   2. A confirmation is frozen with who made it, not only when (the review of #238, nice-to-have).
--   3. upload_link_min is never below the life of Storage's signed upload URLs (2 hours): the brake (0015) reserves the
--      file cap for that long, so a shorter setting would free a reservation while its link still works.
--   4. content-sweep is callable with the public key (it only does what the queue says), at most once in 10 minutes.
--   5. my_requests() gives the level to check (id and version) when a request is at 'check'.
--   6. A request is purged when the last of its queued prefixes is swept, in whichever order they are swept (0015 purged
--      only when checked/ came last; the queue lists checked/ before incoming/, so a request could stay unpurged).

create or replace function private.builder_ok(p_token text) returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((
    select t is not null and char_length(t) between 32 and 128 and s.builder_token_hash is not null
       and encode(extensions.digest(convert_to(t, 'UTF8'), 'sha256'), 'hex') = s.builder_token_hash
    from private.settings s,
         lateral (select coalesce(nullif(p_token, ''),
                                  nullif(current_setting('request.headers', true), '')::json ->> 'x-builder-token') as t) x), false) $$;

create or replace function private.version_frozen() returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'TRUNCATE' then raise exception 'level versions are never truncated'; end if;
  if tg_op = 'DELETE' then
    if old.released then raise exception 'a released version is never deleted (%.v%)', old.level_id, old.ver; end if;
    return old;
  end if;
  if new.body is distinct from old.body or new.level_id <> old.level_id or new.ver <> old.ver then
    raise exception 'a version never changes (%.v%)', old.level_id, old.ver;
  end if;
  if old.released and not new.released then raise exception 'a released version stays released (%.v%)', old.level_id, old.ver; end if;
  if new.released and new.confirmed_at is null then raise exception 'only a confirmed version is released (%.v%)', old.level_id, old.ver; end if;
  if old.confirmed_at is not null and (new.confirmed_at, new.confirmed_by) is distinct from (old.confirmed_at, old.confirmed_by) then
    raise exception 'a confirmation is not changed (%.v%)', old.level_id, old.ver; end if;
  return new;
end $$;

alter table private.settings add constraint settings_upload_link_min_storage check (upload_link_min >= 120);

alter table private.settings add column last_sweep_at timestamptz;
-- true at most once in 10 minutes (the caller then runs the sweep); content-sweep calls it first
create function private.sweep_slot(p_now timestamptz default now()) returns boolean
language sql security definer set search_path = '' as $$
  with u as (update private.settings set last_sweep_at = p_now
              where last_sweep_at is null or last_sweep_at < p_now - interval '10 minutes' returning 1)
  select exists (select 1 from u) $$;

create or replace function public.my_requests() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id, 'created_at', r.created_at, 'scope_label', case r.scope_kind when 'grade' then coalesce(g.label, '') else c.name end,
           'subject', r.subject, 'week', r.week, 'pages', r.pages,
           'files', (select count(*) from private.content_request_files f where f.request_id = r.id and f.checked),
           'status', r.status, 'message', r.message, 'can_cancel', r.status in ('new', 'seen'),
           'level', case when r.status = 'check' then (
              select jsonb_build_object('id', v.level_id, 'ver', v.ver) from private.content_levels l
                join private.content_level_versions v on v.level_id = l.id
               where l.request_id = r.id and v.confirmed_at is null order by v.ver desc limit 1) end)
         order by r.created_at desc), '[]'::jsonb)
  from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
  where r.created_by = auth.uid() and r.status <> 'draft'
    and (r.status <> 'cancelled' or exists (select 1 from private.content_request_events e where e.request_id = r.id and e.status = 'new')) $$;

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function public.my_requests() from public, anon;
grant execute on function public.my_requests() to authenticated;

-- ---------- 6. purge when the last prefix is swept, in any order ----------
alter table private.content_requests add column purge_due boolean not null default false;

create or replace function private.content_maintenance(p_now timestamptz default now()) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare s private.settings; v_drafts int; v_due int;
begin
  select * into s from private.settings;
  with d as (update private.content_requests set status = 'cancelled', closed_at = p_now, updated_at = p_now
              where status = 'draft' and created_at < p_now - make_interval(hours => s.draft_hours) returning id)
  select count(*) into v_drafts from d;
  with due as (update private.content_requests r set purge_due = true
                where r.purged_at is null and not r.purge_due
                  and ((r.status = 'cancelled' and r.closed_at < p_now - interval '1 day')
                       or (r.closed_at is not null and r.closed_at < p_now - make_interval(days => s.inbox_keep_days))
                       or r.created_at < p_now - make_interval(days => s.inbox_max_days))
               returning r.id)
  select count(*) into v_due from due;
  insert into private.content_sweep (prefix, request_id)
  select pre || r.id || '/', r.id from private.content_requests r, unnest(array['incoming/', 'checked/']) pre
   where r.purged_at is null and r.purge_due
  on conflict (prefix) do nothing;
  return jsonb_build_object('ok', true, 'drafts_cancelled', v_drafts, 'newly_due', v_due,
    'sweep', coalesce((select jsonb_agg(prefix order by queued_at, prefix) from private.content_sweep), '[]'::jsonb));
end $$;

create or replace function private.content_swept(p_prefix text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid;
begin
  delete from private.content_sweep where prefix = p_prefix returning request_id into v_req;
  if not found then return jsonb_build_object('ok', false, 'e', 'unknown'); end if;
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
