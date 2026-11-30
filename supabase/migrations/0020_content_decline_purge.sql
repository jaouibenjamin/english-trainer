-- The content engine, slice C: the owner's tools/level.py (docs/CONTENT_ENGINE.md section 5, docs/CONTENT_API.md).
-- Append-only: 0015 and 0019 are not edited (docs/LESSONS.md entry 16).
--   A declined request's files go at once (section 5: "the request is declined with the reason, and its files are
--   deleted at once"): request_set marks it due for its purge and queues both of its prefixes, so the next
--   content-sweep empties them and content_swept blanks its pages and note. Before, a declined request waited
--   inbox_keep_days (30) like a released one, and a page with a child's name on it would have stayed that long.
--   The reason (shown to the teacher) is checked as text here too, not only by the tool.

create or replace function private.request_set(p_id uuid, p_status text, p_message text, p_by uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('new', 'declined') then return jsonb_build_object('ok', false, 'e', 'input'); end if;
  -- the reason is shown to the teacher (with textContent): plain text, no control, direction or zero-width characters
  if p_message is not null and (char_length(p_message) > 300 or app.text_problem(p_message) is not null
       or p_message ~ '[\x01-\x1f\x7f-\x9f­؜​-‏‪-‮⁠-⁩﻿]') then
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

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
