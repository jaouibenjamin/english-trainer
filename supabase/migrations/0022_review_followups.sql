-- Follow-ups of the reviews of #247 and #248 (docs/CONTENT_API.md, docs/TEACHER_INSIGHTS.md). Append-only: 0015 and
-- 0020 are not edited (docs/LESSONS.md entry 16).
--   1. app.plain_text (her fix note, a decline's reason) also refuses the invisible filler letters (Hangul fillers,
--      the Khmer inherent vowels, the Braille blank) and an address written without its scheme (the second review of
--      #247, N2). They were shown only with textContent: this was look-alike text, never markup.
--   2. level_add locks the request row before it checks its status, as teacher_level_fix and teacher_level_confirm do,
--      so a version added while the teacher asks for a fix can no longer cross her fix (N5).

create or replace function app.plain_text(p text, p_max int) returns boolean language sql immutable set search_path = '' as $$
  select p is not null and char_length(p) between 1 and p_max and app.text_problem(p) is null
     and p !~ '[\x01-\x1f\x7f-\x9f\u00ad\u034f\u061c\u180b-\u180f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff\ufff9-\ufffb\U000e0000-\U000e01ef\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0]'
     -- and no address without its scheme either ("x.com/abc"): a name with a dot and a letter-only ending, then a slash
     and p !~* '[a-z0-9-]+\.[a-z]{2,}/' $$;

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

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
revoke all on function app.plain_text(text, int) from public, anon, authenticated;
grant execute on function app.plain_text(text, int) to service_role;
