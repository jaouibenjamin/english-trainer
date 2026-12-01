-- The content engine, phase 1 (docs/CONTENT_ENGINE.md; the detailed rules in docs/PHASE4.md section C). Append-only:
-- nothing of 0001 to 0014 is edited (docs/LESSONS.md entry 16).
--
--   a teacher's request (+ files in the private bucket `inbox`)      private.content_requests, _files, _events
--   the builder (a scheduled team session, one narrow token)         builder_next(), builder_attach()
--   a level: versions that never change once released                private.content_levels, _level_versions
--   the teacher confirms her words; the owner releases               teacher_level_confirm(); private.level_release()
--   the game asks what is released for this pupil                    my_levels(), level_items()
--
-- The storage work (signed upload and read URLs, checking a file's bytes) is the Edge Functions' (request-upload,
-- request-submit, builder-file); they call the private.* functions here with the server key. A level's text is
-- checked here by app.level_problem(), the same rules as tools/level_check.py, on the same fixtures (tests/db.py).

-- ---------- settings ----------
alter table private.settings
  add column req_files_max     int  not null default 5   check (req_files_max between 0 and 10),
  add column req_file_bytes    int  not null default 10485760 check (req_file_bytes between 1 and 52428800),   -- 10 MB (the free plan's own cap is 50 MB)
  add column req_day_cap       int  not null default 5   check (req_day_cap between 1 and 50),     -- requests a teacher opens a day
  add column req_month_cap     int  not null default 20  check (req_month_cap between 1 and 500),
  add column inbox_brake_mb    int  not null default 600 check (inbox_brake_mb between 1 and 1000), -- the bucket: 1 GB on the free plan
  add column inbox_keep_days   int  not null default 30  check (inbox_keep_days between 1 and 365), -- files, after the request is closed
  add column inbox_max_days    int  not null default 60  check (inbox_max_days between 1 and 365),  -- files, at most, from the upload
  add column builder_lease_h   int  not null default 6   check (builder_lease_h between 1 and 72),  -- a request 'seen' this long ago is offered again
  add column draft_hours       int  not null default 24  check (draft_hours between 1 and 168),     -- a draft never submitted
  add column upload_link_min   int  not null default 120 check (upload_link_min between 5 and 1440), -- how long a signed upload URL stays valid
  add column builder_token_hash text check (builder_token_hash is null or builder_token_hash ~ '^[0-9a-f]{64}$');

-- ---------- the private bucket (on Supabase; the local test database has the stand-in of tests/db/stub.sql) ----------
-- Private (no public URL), its own size cap and types. No storage policy is made: no session can list, read, write or
-- delete an object; only the Edge Functions, with the server key, make signed URLs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('inbox', 'inbox', false, 10485760, array['application/pdf', 'image/jpeg', 'image/png'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

-- ---------- requests ----------
create table private.content_requests (
  id          uuid primary key default gen_random_uuid(),
  created_by  uuid not null,                                   -- the teacher's auth user (kept as an id: she may leave)
  class_id    uuid not null references public.classes on delete cascade,   -- her class the request is made from
  scope_kind  text not null check (scope_kind in ('class', 'grade')),
  subject     text not null check (subject in ('en')),
  week        date not null check (extract(dow from week) = 0),             -- the Sunday the school week starts on
  pages       text not null default '' check (char_length(pages) <= 200),
  note        text not null default '' check (char_length(note) <= 500),
  status      text not null default 'draft'
              check (status in ('draft', 'new', 'seen', 'building', 'check', 'released', 'declined', 'withdrawn', 'cancelled')),
  message     text check (message is null or char_length(message) <= 300),   -- to the teacher (a decline's reason)
  pr_url      text check (pr_url is null or pr_url ~ '^https://github\.com/[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}/pull/[0-9]{1,7}$'),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  closed_at   timestamptz,                                     -- released, declined, withdrawn or cancelled
  incoming_swept boolean not null default false,              -- the Storage API confirmed incoming/<id>/ is empty
  purged_at   timestamptz                                      -- every file gone (confirmed), pages and note blanked
);
create index content_requests_by on private.content_requests (created_by, created_at);
create index content_requests_status on private.content_requests (status, created_at);

create table private.content_request_files (
  request_id uuid not null references private.content_requests on delete cascade,
  n          int  not null check (n between 1 and 10),
  type       text not null check (type in ('application/pdf', 'image/jpeg', 'image/png')),
  bytes      int  not null check (bytes between 1 and 52428800),
  path       text not null check (path ~ '^(incoming|checked)/[0-9a-f-]{36}/[0-9]{1,2}$'),
  sha256     text check (sha256 is null or sha256 ~ '^[0-9a-f]{64}$'),
  checked    boolean not null default false,
  deleted_at timestamptz,                                      -- the object is gone from the bucket; the row stays
  primary key (request_id, n)
);

create table private.content_request_events (
  id         bigint generated always as identity primary key,
  request_id uuid not null references private.content_requests on delete cascade,
  at         timestamptz not null default now(),
  by         uuid,                                             -- null: the builder or maintenance
  status     text not null,
  message    text check (message is null or char_length(message) <= 300)
);
create index content_request_events_req on private.content_request_events (request_id, at);

-- What the Storage API must still delete, by prefix (review of #238, 4): a row is removed only when content-sweep
-- confirms the prefix is empty, so a failed sweep is tried again the next night. A request deleted outright (its class
-- deleted by hand) leaves its two prefixes here.
create table private.content_sweep (
  prefix     text primary key check (prefix ~ '^(incoming|checked)/[0-9a-f-]{36}/$'),
  request_id uuid,
  queued_at  timestamptz not null default now()
);
alter table private.content_requests enable row level security;
alter table private.content_request_files enable row level security;
alter table private.content_request_events enable row level security;
alter table private.content_sweep enable row level security;

create function private.request_tombstone() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if old.purged_at is null then
    insert into private.content_sweep (prefix, request_id) values ('incoming/' || old.id || '/', null), ('checked/' || old.id || '/', null)
      on conflict (prefix) do update set request_id = null;
  end if;
  return old;
end $$;
create trigger content_requests_tombstone before delete on private.content_requests
  for each row execute function private.request_tombstone();

create function private.request_event(p_req uuid, p_status text, p_by uuid, p_msg text) returns void
language sql security definer set search_path = '' as $$
  update private.content_requests set status = p_status, updated_at = now(), message = coalesce(p_msg, message),
         closed_at = case when p_status in ('released', 'declined', 'withdrawn', 'cancelled') then now() else closed_at end
   where id = p_req;
  insert into private.content_request_events (request_id, by, status, message) values (p_req, p_by, p_status, p_msg) $$;

-- Where a teacher may ask: each class she teaches, and that class's grade (phase 1: English only; subject teachers
-- come with PHASE4 4B).
create function public.my_scopes() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(x order by x->>'kind', x->>'label'), '[]'::jsonb) from (
    select jsonb_build_object('kind', 'class', 'id', c.id, 'label', c.name, 'subjects', jsonb_build_array('en')) x
      from public.teachers t join public.classes c on c.id = t.class_id
     where t.user_id = auth.uid() and c.kind = 'class'
    union
    select jsonb_build_object('kind', 'grade', 'id', g.id, 'label', g.label, 'subjects', jsonb_build_array('en'))
      from public.teachers t join public.classes c on c.id = t.class_id join private.grades g on g.id = c.grade_id
     where t.user_id = auth.uid() and c.kind = 'class') s $$;

-- Opens a request as a draft (the Edge Function request-upload, with the server key, after it checked her session).
-- p_scope_id: one of her classes, or the grade of one of them. p_files: [{n, type, bytes}]. Returns the paths to
-- make signed upload URLs for, or {ok:false, e}. The caps are counted on her requests that are not cancelled drafts.
create function private.request_open(p_user uuid, p_scope_kind text, p_scope_id uuid, p_subject text, p_week date,
  p_pages text, p_note text, p_files jsonb, p_now timestamptz default now()) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare s private.settings; v_class uuid; v_today date; v_id uuid := gen_random_uuid(); f jsonb; v_n int; v_used bigint;
begin
  select * into s from private.settings;
  v_today := (p_now at time zone s.tz)::date;
  if p_user is null or p_scope_kind not in ('class', 'grade') or p_subject is distinct from 'en' or p_week is null
     or char_length(coalesce(p_pages, '')) > 200 or char_length(coalesce(p_note, '')) > 500
     or p_files is null or jsonb_typeof(p_files) <> 'array' then
    return jsonb_build_object('ok', false, 'e', 'input');
  end if;
  -- her class for this scope (a class she teaches, or one of hers in that grade)
  select c.id into v_class from public.teachers t join public.classes c on c.id = t.class_id
   where t.user_id = p_user and c.kind = 'class'
     and ((p_scope_kind = 'class' and c.id = p_scope_id) or (p_scope_kind = 'grade' and c.grade_id = p_scope_id))
   order by c.name limit 1;
  if v_class is null then return jsonb_build_object('ok', false, 'e', 'scope'); end if;
  if extract(dow from p_week) <> 0 or p_week < v_today - 7 or p_week > v_today + 56 then
    return jsonb_build_object('ok', false, 'e', 'week');
  end if;
  if jsonb_array_length(p_files) > s.req_files_max then return jsonb_build_object('ok', false, 'e', 'count'); end if;
  if jsonb_array_length(p_files) = 0 and btrim(coalesce(p_pages, '')) = '' then return jsonb_build_object('ok', false, 'e', 'empty'); end if;
  for f in select * from jsonb_array_elements(p_files) loop
    if jsonb_typeof(f) is distinct from 'object' or coalesce(jsonb_typeof(f->'n'), '') <> 'number' or coalesce(jsonb_typeof(f->'bytes'), '') <> 'number'
       or coalesce(f->>'bytes', '') !~ '^[0-9]{1,9}$' or coalesce(f->>'n', '') !~ '^[0-9]{1,2}$' then   -- a missing key refuses, never throws
      return jsonb_build_object('ok', false, 'e', 'input'); end if;
    if (f->>'type') is null or (f->>'type') not in ('application/pdf', 'image/jpeg', 'image/png') then
      return jsonb_build_object('ok', false, 'e', 'type'); end if;
    if (f->>'bytes')::numeric < 1 or (f->>'bytes')::numeric > s.req_file_bytes then
      return jsonb_build_object('ok', false, 'e', 'size'); end if;
  end loop;
  if (select count(distinct (x->>'n')) from jsonb_array_elements(p_files) x) <> jsonb_array_length(p_files)
     or exists (select 1 from jsonb_array_elements(p_files) x where (x->>'n') !~ '^[0-9]{1,2}$'
                or (x->>'n')::int not between 1 and jsonb_array_length(p_files)) then
    return jsonb_build_object('ok', false, 'e', 'input');
  end if;
  -- one request at a time through the caps and the brake, for everyone (the brake is the whole bucket's)
  perform pg_advisory_xact_lock(hashtextextended('content/open', 42));
  -- every request counts, whatever became of it: a cancelled draft got upload URLs too (review of #238, 1)
  if (select count(*) from private.content_requests r where r.created_by = p_user and r.created_at >= p_now - interval '1 day')
     >= s.req_day_cap then return jsonb_build_object('ok', false, 'e', 'day_cap'); end if;
  if (select count(*) from private.content_requests r where r.created_by = p_user and r.created_at >= p_now - interval '30 days')
     >= s.req_month_cap then return jsonb_build_object('ok', false, 'e', 'month_cap'); end if;
  -- the brake: what the bucket really holds (the sizes Storage measured), plus the most every upload link still valid
  -- may add: the file cap for each file of each request opened within upload_link_min, whatever its status or what
  -- was declared (a signed upload URL binds neither the size nor the request's later status; review of #238, B1 twice)
  select coalesce((select sum((o.metadata->>'size')::bigint) from storage.objects o where o.bucket_id = 'inbox'
                    and (o.metadata->>'size') ~ '^[0-9]{1,12}$'), 0)
       + coalesce((select count(*) from private.content_request_files x join private.content_requests r on r.id = x.request_id
                    where r.created_at > p_now - make_interval(mins => s.upload_link_min)), 0) * s.req_file_bytes::bigint into v_used;
  if v_used + jsonb_array_length(p_files)::bigint * s.req_file_bytes > s.inbox_brake_mb::bigint * 1048576 then
    return jsonb_build_object('ok', false, 'e', 'brake');
  end if;
  insert into private.content_requests (id, created_by, class_id, scope_kind, subject, week, pages, note, created_at, updated_at)
  values (v_id, p_user, v_class, p_scope_kind, p_subject, p_week, btrim(coalesce(p_pages, '')), btrim(coalesce(p_note, '')), p_now, p_now);
  insert into private.content_request_files (request_id, n, type, bytes, path)
  select v_id, (x->>'n')::int, x->>'type', (x->>'bytes')::int, 'incoming/' || v_id || '/' || (x->>'n') from jsonb_array_elements(p_files) x;
  insert into private.content_request_events (request_id, at, by, status) values (v_id, p_now, p_user, 'draft');
  return jsonb_build_object('ok', true, 'request_id', v_id,
    'paths', coalesce((select jsonb_agg(jsonb_build_object('n', n, 'path', path, 'type', type) order by n)
                        from private.content_request_files where request_id = v_id), '[]'::jsonb));
end $$;

-- The checks of request-submit, recorded (the function copied each file to checked/ and checked the COPY's bytes).
-- p_checked: [{n, ok, sha256?, e?}]. A file that failed is marked deleted (the function deleted it). With no file
-- left and no pages, the request stays a draft: {ok:false, e:'empty'}.
create function private.request_submit(p_user uuid, p_id uuid, p_checked jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r private.content_requests; c jsonb;
begin
  select * into r from private.content_requests where id = p_id and created_by = p_user for update;
  if r.id is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  if r.status <> 'draft' then return jsonb_build_object('ok', false, 'e', 'state'); end if;
  if p_checked is null or jsonb_typeof(p_checked) <> 'array' then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- p_checked: [{n, ok, sha256, bytes}], bytes = the size of the checked copy. A file whose real size is not the size
  -- declared at request_open is refused (the brake counted the declared one; review of #238, 1).
  for c in select * from jsonb_array_elements(p_checked) loop
    if jsonb_typeof(c) is distinct from 'object' or coalesce(c->>'n', '') !~ '^[0-9]{1,2}$' then continue; end if;
    if jsonb_typeof(c->'ok') = 'boolean' and (c->>'ok')::boolean and (c->>'sha256') ~ '^[0-9a-f]{64}$'
       and (c->>'bytes') ~ '^[0-9]{1,9}$' then
      update private.content_request_files set checked = true, sha256 = c->>'sha256', path = 'checked/' || p_id || '/' || n
       where request_id = p_id and n = (c->>'n')::int and deleted_at is null and bytes = (c->>'bytes')::int;
    end if;
  end loop;
  -- a file that failed, was not reported, or changed size is not part of the request (its object, if any, goes with the
  -- sweep of incoming/<id>/ below, which runs whatever the function managed to delete)
  update private.content_request_files set deleted_at = now() where request_id = p_id and not checked and deleted_at is null;
  insert into private.content_sweep (prefix, request_id) values ('incoming/' || p_id || '/', p_id) on conflict (prefix) do nothing;
  if not exists (select 1 from private.content_request_files where request_id = p_id and checked and deleted_at is null) and r.pages = '' then
    return jsonb_build_object('ok', false, 'e', 'empty');
  end if;
  perform private.request_event(p_id, 'new', p_user, null);
  return jsonb_build_object('ok', true, 'status', 'new');
end $$;

-- Her requests, newest first. Never-sent ones (drafts, and drafts cancelled) are not shown.
create function public.my_requests() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', r.id, 'created_at', r.created_at, 'scope_label', case r.scope_kind when 'grade' then coalesce(g.label, '') else c.name end,
           'subject', r.subject, 'week', r.week, 'pages', r.pages,
           'files', (select count(*) from private.content_request_files f where f.request_id = r.id and f.checked),
           'status', r.status, 'message', r.message, 'can_cancel', r.status in ('new', 'seen'))
         order by r.created_at desc), '[]'::jsonb)
  from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
  where r.created_by = auth.uid() and r.status <> 'draft'
    and (r.status <> 'cancelled' or exists (select 1 from private.content_request_events e where e.request_id = r.id and e.status = 'new')) $$;
    -- a draft she (or the night) cancelled before sending is not hers to see: it was never sent

create function public.request_cancel(p_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r private.content_requests;
begin
  select * into r from private.content_requests where id = p_id and created_by = auth.uid() for update;
  if r.id is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  if r.status not in ('draft', 'new', 'seen') then return jsonb_build_object('ok', false, 'e', 'state'); end if;
  perform private.request_event(p_id, 'cancelled', auth.uid(), null);
  return jsonb_build_object('ok', true);
end $$;

-- ---------- the builder: one narrow token (its sha256 in settings; the token itself only in the builder session's
-- environment, added by the proxy). It reads the next request and attaches a pull request, nothing else. ----------
create function private.builder_ok(p_token text) returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select p_token is not null and char_length(p_token) between 32 and 128 and s.builder_token_hash is not null
     and encode(extensions.digest(convert_to(p_token, 'UTF8'), 'sha256'), 'hex') = s.builder_token_hash
  from private.settings s), false) $$;   -- no settings row: false, never null (review of #238, 2)

-- The oldest request waiting ('new'), marked 'seen'; or {ok:true, request:null}. Files: path, type and sha256 only
-- (builder-file makes the 5-minute read URL after checking the sha256).
create function public.builder_next(p_token text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r private.content_requests;
begin
  if not coalesce(private.builder_ok(p_token), false) then return jsonb_build_object('ok', false, 'e', 'token'); end if;
  -- a request taken more than builder_lease_h ago and not attached (the builder stopped) is offered again
  select * into r from private.content_requests
   where status = 'new' or (status = 'seen' and updated_at < now() - make_interval(hours => (select builder_lease_h from private.settings)))
   order by created_at limit 1 for update skip locked;
  if r.id is null then return jsonb_build_object('ok', true, 'request', null); end if;
  perform private.request_event(r.id, 'seen', null, null);
  return jsonb_build_object('ok', true, 'request', jsonb_build_object(
    'id', r.id, 'subject', r.subject, 'week', r.week, 'scope_kind', r.scope_kind, 'pages', r.pages, 'note', r.note,
    'grade', (select g.label from public.classes c join private.grades g on g.id = c.grade_id where c.id = r.class_id),
    'files', coalesce((select jsonb_agg(jsonb_build_object('n', f.n, 'type', f.type, 'bytes', f.bytes, 'sha256', f.sha256) order by f.n)
                        from private.content_request_files f where f.request_id = r.id and f.checked and f.deleted_at is null), '[]'::jsonb)));
end $$;

create function public.builder_attach(p_token text, p_id uuid, p_pr_url text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r private.content_requests;
begin
  if not coalesce(private.builder_ok(p_token), false) then return jsonb_build_object('ok', false, 'e', 'token'); end if;
  if p_pr_url is null or p_pr_url !~ '^https://github\.com/[A-Za-z0-9_.-]{1,39}/[A-Za-z0-9_.-]{1,100}/pull/[0-9]{1,7}$' then
    return jsonb_build_object('ok', false, 'e', 'input'); end if;
  select * into r from private.content_requests where id = p_id for update;
  if r.id is null or r.status not in ('seen', 'building') then return jsonb_build_object('ok', false, 'e', 'state'); end if;
  update private.content_requests set pr_url = p_pr_url where id = p_id;
  perform private.request_event(p_id, 'building', null, null);
  return jsonb_build_object('ok', true);
end $$;

-- The owner's steps on a request (command line with the server key): decline with a reason, or back to 'new'.
create function private.request_set(p_id uuid, p_status text, p_message text, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('new', 'declined') then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  if not exists (select 1 from private.content_requests where id = p_id and status in ('new', 'seen', 'building', 'check')) then
    return jsonb_build_object('ok', false, 'e', 'state'); end if;
  perform private.request_event(p_id, p_status, p_by, p_message);
  return jsonb_build_object('ok', true);
end $$;

-- ---------- a level's text: the rules of tools/level_check.py (docs/CONTENT_FORMAT.md), the first problem or null ----------
create function app.week_ok(p text) returns boolean language plpgsql immutable set search_path = '' as $$
begin
  return p ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' and extract(dow from p::date) = 0 and to_char(p::date, 'YYYY-MM-DD') = p;
exception when others then return false; end $$;

create function app.text_problem(p text) returns text language sql immutable set search_path = '' as $$
  select case when normalize(p, NFC) <> p then 'nfc'
              when p <> btrim(p, ' ') or p ~ '\s{2}' or p ~ '^\s|\s$' then 'spaces'
              when position('://' in p) > 0 or position('www.' in lower(p)) > 0 then 'url' end $$;

create function app.level_problem(b jsonb) returns text language plpgsql immutable set search_path = '' as $$
declare it jsonb; k text; v text; ids text[] := '{}'; ens text[] := '{}'; p text; n int;
  re_title constant text := '^[A-Za-z0-9ְ-ֽֿ-ׇׂׅׄא-ת׳״ '',.?!/():-]+$';
  re_en    constant text := '^[A-Za-z0-9 '',.?!-]+$';
  re_he    constant text := '^[0-9ְ-ֽֿ-ׇׂׅׄא-ת׳״־ '',.?!/()-]+$';
  re_sent  constant text := '^[A-Za-z0-9 '',.?!":;-]+$';
  re_src   constant text := '^[A-Za-z0-9א-ת ./-]+$';
begin
  if b is null or jsonb_typeof(b) <> 'object' then return 'schema'; end if;
  if octet_length(b::text) > 32768 then return 'size'; end if;
  -- keys: exactly the known ones, the required ones present
  if exists (select 1 from jsonb_object_keys(b) x where x not in ('v', 'id', 'ver', 'kind', 'grade', 'subject', 'week', 'title', 'items'))
     or not (b ?& array['v', 'id', 'ver', 'kind', 'grade', 'subject', 'week', 'title', 'items']) then return 'schema'; end if;
  if b->'v' <> '1'::jsonb or jsonb_typeof(b->'id') <> 'string' or (b->>'id') !~ '^lvl_[a-z0-9_]{3,30}$'
     or jsonb_typeof(b->'ver') <> 'number' or (b->>'ver') !~ '^[0-9]{1,4}$' or (b->>'ver')::int < 1
     or b->'kind' <> '"words"'::jsonb or b->'subject' <> '"en"'::jsonb
     or jsonb_typeof(b->'grade') <> 'number' or (b->>'grade') !~ '^[0-9]{1,2}$' or (b->>'grade')::int not between 1 and 12
     or jsonb_typeof(b->'week') <> 'string' or (b->>'week') !~ '^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$'
     or jsonb_typeof(b->'title') <> 'string' or char_length(b->>'title') not between 1 and 40 or (b->>'title') !~ re_title
     or jsonb_typeof(b->'items') <> 'array' or jsonb_array_length(b->'items') not between 4 and 40 then return 'schema'; end if;
  for it in select * from jsonb_array_elements(b->'items') loop
    if jsonb_typeof(it) <> 'object'
       or exists (select 1 from jsonb_object_keys(it) x where x not in ('id', 'en', 'he', 'sentence', 'src', 'ours'))
       or not (it ?& array['id', 'en', 'he', 'ours']) or jsonb_typeof(it->'ours') <> 'boolean'
       or jsonb_typeof(it->'id') <> 'string' or (it->>'id') !~ '^[a-z0-9_]{1,20}$'
       or jsonb_typeof(it->'en') <> 'string' or char_length(it->>'en') not between 1 and 40 or (it->>'en') !~ re_en
       or jsonb_typeof(it->'he') <> 'string' or char_length(it->>'he') not between 1 and 40 or (it->>'he') !~ re_he
       or (it ? 'sentence' and (jsonb_typeof(it->'sentence') <> 'string' or char_length(it->>'sentence') not between 1 and 120 or (it->>'sentence') !~ re_sent))
       or (it ? 'src' and (jsonb_typeof(it->'src') <> 'string' or char_length(it->>'src') not between 1 and 20 or (it->>'src') !~ re_src)) then
      return 'schema'; end if;
  end loop;
  -- the rules beyond a schema, in the checker's order
  for v in select x from jsonb_path_query(b, 'strict $.** ? (@.type() == "string")') x(j), lateral (select j #>> '{}') y(x) loop
    p := app.text_problem(v); if p is not null then return p; end if;
  end loop;
  for it in select * from jsonb_array_elements(b->'items') loop
    if (it->>'id') = any(ids) then return 'dup_id'; end if;
    ids := ids || (it->>'id');
    if char_length(b->>'id') + 1 + char_length(it->>'id') > 64 then return 'key_len'; end if;
    if lower(it->>'en') = any(ens) then return 'dup_en'; end if;
    ens := ens || lower(it->>'en');
  end loop;
  if not app.week_ok(b->>'week') then return 'week'; end if;
  return null;
end $$;

-- ---------- levels and versions ----------
create table private.content_levels (
  id         text primary key check (id ~ '^lvl_[a-z0-9_]{3,30}$'),
  request_id uuid references private.content_requests on delete set null,
  created_at timestamptz not null default now()
);
create table private.content_level_versions (
  level_id     text not null references private.content_levels on delete cascade,
  ver          int  not null check (ver between 1 and 9999),
  body         jsonb not null check (app.level_problem(body) is null),
  -- what my_levels serves is read from the body, so it can never differ from it (review of #238, 3)
  grade        int  generated always as ((body->>'grade')::int) stored,
  subject      text generated always as (body->>'subject') stored,
  week         date generated always as (make_date(substr(body->>'week', 1, 4)::int, substr(body->>'week', 6, 2)::int,
                                                   substr(body->>'week', 9, 2)::int)) stored,
  title        text generated always as (body->>'title') stored,
  confirmed_by uuid,                                           -- the teacher who confirmed her words
  confirmed_at timestamptz,
  released     boolean not null default false,                 -- once true, the body never changes (trigger below)
  created_at   timestamptz not null default now(),
  primary key (level_id, ver),
  check (body->>'id' = level_id and (body->>'ver')::int = ver)
);
create table private.content_releases (
  id           bigint generated always as identity primary key,
  level_id     text not null,
  ver          int  not null,
  scope_kind   text not null check (scope_kind in ('class', 'grade')),
  class_id     uuid references public.classes on delete cascade,
  grade_id     uuid references private.grades on delete cascade,
  opens_on     date not null,
  released_by  uuid,
  released_at  timestamptz not null default now(),
  withdrawn_at timestamptz,
  withdrawn_by uuid,
  foreign key (level_id, ver) references private.content_level_versions on delete cascade,
  check ((scope_kind = 'class' and class_id is not null and grade_id is null) or (scope_kind = 'grade' and grade_id is not null and class_id is null))
);
create index content_releases_open on private.content_releases (opens_on) where withdrawn_at is null;
alter table private.content_levels enable row level security;
alter table private.content_level_versions enable row level security;
alter table private.content_releases enable row level security;

-- A version's body never changes (a fix is a new version, so what the teacher confirmed is what is released); a
-- released version is never un-released or deleted, and nobody truncates the table (review of #238, 3 and 9).
create function private.version_frozen() returns trigger language plpgsql set search_path = '' as $$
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
  if old.confirmed_at is not null and new.confirmed_at is distinct from old.confirmed_at then
    raise exception 'a confirmation is not changed (%.v%)', old.level_id, old.ver; end if;
  return new;
end $$;
create trigger content_level_versions_frozen before update or delete on private.content_level_versions
  for each row execute function private.version_frozen();
create trigger content_level_versions_no_truncate before truncate on private.content_level_versions
  for each statement execute function private.version_frozen();
create trigger content_releases_no_truncate before truncate on private.content_releases
  for each statement execute function private.version_frozen();

-- A release row changes only by being withdrawn, once; it is deleted only when its class or grade is (the cascade of a
-- class deleted by hand); never otherwise (review of #238, second review S1).
create function private.release_frozen() returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' then
    if (old.class_id is not null and exists (select 1 from public.classes where id = old.class_id))
       or (old.grade_id is not null and exists (select 1 from private.grades where id = old.grade_id)) then
      raise exception 'a release is withdrawn, never deleted (%)', old.id;
    end if;
    return old;
  end if;
  if (new.id, new.level_id, new.ver, new.scope_kind, new.class_id, new.grade_id, new.opens_on, new.released_by, new.released_at)
     is distinct from (old.id, old.level_id, old.ver, old.scope_kind, old.class_id, old.grade_id, old.opens_on, old.released_by, old.released_at)
     or old.withdrawn_at is not null or new.withdrawn_at is null then
    raise exception 'a release only changes by being withdrawn, once (%)', old.id;
  end if;
  return new;
end $$;
create trigger content_releases_frozen before update or delete on private.content_releases
  for each row execute function private.release_frozen();

-- A new version (the owner's tools/level.py, with the server key, after tools/level_check.py). Also writes its rows in
-- public.levels and public.items (game 'tw', a teacher's words), so the answers' ledger counts them as any level's.
create function private.level_add(p_body jsonb, p_request uuid default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_problem text := app.level_problem(p_body); v_id text; v_ver int;
begin
  if v_problem is not null then return jsonb_build_object('ok', false, 'e', v_problem); end if;
  v_id := p_body->>'id'; v_ver := (p_body->>'ver')::int;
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

-- The teacher of the request's class reads a version to check (the preview) and confirms her words.
create function public.teacher_level(p_id text, p_ver int) returns jsonb
language sql stable security definer set search_path = '' as $$
  select v.body from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id) $$;

create function public.teacher_level_confirm(p_id text, p_ver int) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid;
begin
  select r.id into v_req from private.content_level_versions v join private.content_levels l on l.id = v.level_id
    join private.content_requests r on r.id = l.request_id
   where v.level_id = p_id and v.ver = p_ver and app.teaches(r.class_id);
  if v_req is null then return jsonb_build_object('ok', false, 'e', 'forbidden'); end if;
  update private.content_level_versions set confirmed_by = auth.uid(), confirmed_at = now()
   where level_id = p_id and ver = p_ver and confirmed_at is null;
  return jsonb_build_object('ok', true);
end $$;

-- The owner releases a confirmed version to a class or a grade, from a day (command line, server key).
create function private.level_release(p_id text, p_ver int, p_scope_kind text, p_scope_id uuid, p_opens date, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v private.content_level_versions; v_rel bigint; v_req uuid;
begin
  select * into v from private.content_level_versions where level_id = p_id and ver = p_ver for update;
  if v.level_id is null then return jsonb_build_object('ok', false, 'e', 'missing'); end if;
  if v.confirmed_at is null then return jsonb_build_object('ok', false, 'e', 'unconfirmed'); end if;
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

create function private.level_withdraw(p_release bigint, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid;
begin
  update private.content_releases set withdrawn_at = now(), withdrawn_by = p_by where id = p_release and withdrawn_at is null;
  if not found then return jsonb_build_object('ok', false, 'e', 'state'); end if;
  select l.request_id into v_req from private.content_releases x join private.content_levels l on l.id = x.level_id where x.id = p_release;
  if v_req is not null and not exists (select 1 from private.content_releases x join private.content_levels l on l.id = x.level_id
                                        where l.request_id = v_req and x.withdrawn_at is null) then
    perform private.request_event(v_req, 'withdrawn', p_by, null);
  end if;
  return jsonb_build_object('ok', true);
end $$;

-- ---------- what the game reads: the index of docs/CONTENT_FORMAT.md, for this pupil only ----------
create function app.released_for_me(p_today date) returns table (level_id text, ver int)
language sql stable security definer set search_path = '' as $$
  select distinct on (x.level_id) x.level_id, x.ver
  from private.content_releases x join public.classes c on c.id = app.class_id()
  where x.withdrawn_at is null and x.opens_on <= p_today
    and ((x.scope_kind = 'class' and x.class_id = c.id) or (x.scope_kind = 'grade' and x.grade_id = c.grade_id))
  order by x.level_id, x.ver desc $$;

create function public.my_levels() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('v', 1, 'levels', coalesce(jsonb_agg(jsonb_build_object(
           'id', v.level_id, 'ver', v.ver, 'grade', v.grade, 'subject', v.subject, 'week', to_char(v.week, 'YYYY-MM-DD'), 'title', v.title)
           order by v.week desc, v.level_id), '[]'::jsonb))
  from private.settings s, lateral app.released_for_me((now() at time zone s.tz)::date) m
  join private.content_level_versions v on v.level_id = m.level_id and v.ver = m.ver
  where app.pupil_id() is not null $$;

-- any version released to the pupil's class or grade and open (not only the newest: a pupil in the middle of v1 when
-- v2 comes out finishes v1; review of #238, 5)
create function public.level_items(p_id text, p_ver int) returns jsonb
language sql stable security definer set search_path = '' as $$
  select v.body from private.content_level_versions v, private.settings s, public.classes c
  where app.pupil_id() is not null and c.id = app.class_id() and v.level_id = p_id and v.ver = p_ver
    and exists (select 1 from private.content_releases x where x.level_id = v.level_id and x.ver = v.ver and x.withdrawn_at is null
                  and x.opens_on <= (now() at time zone s.tz)::date
                  and ((x.scope_kind = 'class' and x.class_id = c.id) or (x.scope_kind = 'grade' and x.grade_id = c.grade_id))) $$;

-- ---------- nightly: drafts never submitted, and the inbox's retention (review of #238, 4 and 12) ----------
-- content_maintenance() queues the prefixes to empty and returns the whole queue; the Edge Function content-sweep
-- lists and deletes the objects under each prefix through the Storage API (never by deleting rows of
-- storage.objects), then calls content_swept() for each prefix it found empty. Nothing is marked gone before that,
-- so a failed sweep is tried again the next night. A purged request keeps its status and dates; its pages and note
-- are blanked. A cancelled request is purged after a day; a draft never submitted is cancelled after draft_hours.
create function private.content_maintenance(p_now timestamptz default now()) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare s private.settings; v_drafts int;
begin
  select * into s from private.settings;
  with d as (update private.content_requests set status = 'cancelled', closed_at = p_now, updated_at = p_now
              where status = 'draft' and created_at < p_now - make_interval(hours => s.draft_hours) returning id)
  select count(*) into v_drafts from d;
  insert into private.content_sweep (prefix, request_id)
  select pre || r.id || '/', r.id from private.content_requests r, unnest(array['incoming/', 'checked/']) pre
   where r.purged_at is null
     and ((r.status = 'cancelled' and r.closed_at < p_now - interval '1 day')
          or (r.closed_at is not null and r.closed_at < p_now - make_interval(days => s.inbox_keep_days))
          or r.created_at < p_now - make_interval(days => s.inbox_max_days))
  on conflict (prefix) do nothing;
  return jsonb_build_object('ok', true, 'drafts_cancelled', v_drafts,
    'sweep', coalesce((select jsonb_agg(prefix order by queued_at, prefix) from private.content_sweep), '[]'::jsonb));
end $$;

-- content-sweep found nothing left under p_prefix: the queue forgets it; the files under it are marked gone; when the
-- request's last prefix is done (and it was queued for its retention, not only for its incoming/ copies) it is purged.
create function private.content_swept(p_prefix text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_req uuid;
begin
  delete from private.content_sweep where prefix = p_prefix returning request_id into v_req;
  if not found then return jsonb_build_object('ok', false, 'e', 'unknown'); end if;
  if v_req is null then return jsonb_build_object('ok', true); end if;
  update private.content_request_files set deleted_at = coalesce(deleted_at, now())
   where request_id = v_req and (path like p_prefix || '%' or p_prefix like 'checked/%');
  if p_prefix like 'incoming/%' then update private.content_requests set incoming_swept = true where id = v_req; end if;
  if p_prefix like 'checked/%' and not exists (select 1 from private.content_sweep where request_id = v_req) then
    update private.content_requests set purged_at = now(), pages = '', note = '', incoming_swept = true where id = v_req;
    update private.content_request_events set message = null where request_id = v_req;
  end if;
  return jsonb_build_object('ok', true);
end $$;

-- ---------- the backup (0005, 0010) takes the content tables too (review of #238, 7); the sweep queue is transient ----------
create or replace function private.backup_tables() returns text[] language sql immutable set search_path = '' as $$
  select array['private.schools', 'private.grades', 'public.classes', 'public.roster', 'public.teachers', 'public.pupils', 'private.limbo',
    'private.removed_pupils', 'public.items', 'public.levels',
    'public.answers', 'public.points', 'public.pupil_totals', 'public.progress', 'public.flags', 'public.level_best',
    'public.answer_daily', 'private.pupil_carry', 'private.class_codes', 'private.pupil_secrets', 'private.reset_codes',
    'private.pupil_devices', 'private.answer_batches', 'private.pupil_days', 'private.deletions', 'private.maintenance_log',
    'private.content_requests', 'private.content_request_files', 'private.content_request_events',
    'private.content_levels', 'private.content_level_versions', 'private.content_releases',
    'private.settings'] $$;

-- ---------- rights ----------
revoke all on private.content_requests, private.content_request_files, private.content_request_events, private.content_sweep,
  private.content_levels, private.content_level_versions, private.content_releases from public, anon, authenticated;
revoke truncate on private.content_level_versions, private.content_releases from service_role;   -- review of #238, 3
revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function public.my_scopes(), public.my_requests(), public.request_cancel(uuid), public.teacher_level(text, int),
  public.teacher_level_confirm(text, int), public.my_levels(), public.level_items(text, int) from public, anon;
grant execute on function public.my_scopes(), public.my_requests(), public.request_cancel(uuid), public.teacher_level(text, int),
  public.teacher_level_confirm(text, int), public.my_levels(), public.level_items(text, int) to authenticated;
-- the builder calls with the public key and its token: anon, and only these two
revoke all on function public.builder_next(text), public.builder_attach(text, uuid, text) from public, authenticated;
grant execute on function public.builder_next(text), public.builder_attach(text, uuid, text) to anon, service_role;
revoke all on function app.level_problem(jsonb), app.text_problem(text), app.week_ok(text), app.released_for_me(date) from public, anon, authenticated;
grant execute on function app.level_problem(jsonb), app.text_problem(text), app.week_ok(text) to service_role;
