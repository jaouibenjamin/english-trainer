-- The content engine's sweep queue (0015, private.content_sweep) is transient: object prefixes waiting for the Storage
-- API, nothing a restore needs. It goes on the list of tables the backup leaves out on purpose, which tests/ops.py
-- checks against every table (0015 added its tables to backup_tables() but not this one here). Append-only: 0007's
-- list is replaced, nothing earlier is edited (docs/LESSONS.md entry 16).
create or replace function private.backup_excluded() returns text[] language sql immutable set search_path = '' as $$
  select array['private.ip_salts', 'private.auth_buckets', 'private.class_misses', 'private.auth_attempts',
    'private.auth_lock_events', 'private.legacy_import', 'private.teacher_resets', 'private.content_sweep'] $$;
revoke all on function private.backup_excluded() from public, anon, authenticated;
