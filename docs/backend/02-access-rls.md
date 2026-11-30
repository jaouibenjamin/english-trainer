## 2. Row level security

Rules that hold everywhere:

- RLS is enabled on every table in `public` and `private`. With no matching policy, nothing is returned. It is not
  *forced* on the owner: the owner-rights views and functions below are the deliberate, narrow exceptions, and no
  browser role is ever the owner.
- Supabase gives the browser roles every right on new objects in `public` by default and relies on RLS alone. The
  migrations revoke all of that first and grant back only what is listed here.
- `anon` (a visitor who is not signed in) has no right on any table or view and may run one database function,
  `ping()`. Beyond that it can only call the Edge Functions over HTTPS.
- `authenticated` (a signed-in pupil or teacher) gets `select` where listed below and nothing else (the teacher's
  class list is the one table with a direct write). Every other write goes through a database function that checks
  the caller itself.
- `private` has no grant for `anon` or `authenticated`, and the schema is not in the API's exposed list. So "nobody
  reads code hashes from the client" holds twice: no grant, and no route.
- Helper functions (`security definer`, fixed `search_path`):

```sql
create function app.pupil_id() returns uuid language sql stable security definer set search_path = '' as
  $$ select id from public.pupils where auth_user_id = auth.uid() $$;
create function app.class_id() returns uuid language sql stable security definer set search_path = '' as
  $$ select class_id from public.pupils where auth_user_id = auth.uid() $$;
create function app.teaches(c uuid) returns boolean language sql stable security definer set search_path = '' as
  $$ select exists (select 1 from public.teachers where user_id = auth.uid() and class_id = c) $$;
```

| Object | Who may do what | SQL |
|---|---|---|
| `classes` | A pupil reads the row of their own class; a teacher reads the classes she teaches. No client writes. | `create policy classes_read on classes for select to authenticated using (id = app.class_id() or app.teaches(id));` |
| `roster` | The teacher of the class reads, adds and removes names. Pupils: nothing. | `create policy roster_teacher on roster for all to authenticated using (app.teaches(class_id)) with check (app.teaches(class_id));` |
| `teachers` | A teacher reads her own rows. No client writes (the owner adds a teacher by hand). | `create policy teachers_self on teachers for select to authenticated using (user_id = auth.uid());` |
| `pupils` | A pupil reads only their own row. A teacher reads her class. No client writes. Classmates' names are reachable only through `class_board`. | `create policy pupils_read on pupils for select to authenticated using (auth_user_id = auth.uid() or app.teaches(class_id));` |
| `items` | Nobody from a browser, read or write. Item keys are text a pupil's device sends, so a readable catalogue would be a notice board between children. The teacher sees her class's keys through `teacher_items`. | no policy, no grant |
| `answers` | A pupil reads their own; a teacher reads her class. **No insert, update or delete grant for any browser role.** Rows are written only by `record_events()`. | `create policy answers_read on answers for select to authenticated using (pupil_id = (select app.pupil_id()) or app.teaches_pupil(pupil_id));` |
| `points` | Same as `answers`: read own or own class (teacher). No client writes at all. | same shape as `answers_read` |
| `pupil_totals` | Read own, or own class as teacher. No client writes. Classmates' totals only through `class_board`. | same shape as `answers_read` |
| `answer_daily` | Same as `answers`. | same shape as `answers_read` |
| `progress` | A pupil reads only their own row; a teacher reads her class. Written only by `save_progress()`, which takes no pupil id. | same shape as `answers_read` |
| `levels` | Nobody from a browser (the server reads it to price events). | no policy, no grant |
| `level_best` | Same as `answers`: read own, or own class as teacher. No client writes. | same shape as `answers_read` |
| `flags` | Only the teacher of the class reads. A pupil cannot see or clear their own flags. | `create policy flags_teacher on flags for select to authenticated using (app.teaches_pupil(pupil_id));` |
| `class_board` (view) | A pupil sees name and points of every pupil **of their own class only**; a teacher sees her classes. | The view must show classmates, whom the `pupils` policy hides. So it runs with its owner's rights and carries the rule itself: `create view class_board with (security_barrier) as select … from pupils p join pupil_totals t … where p.class_id = app.class_id() or app.teaches(p.class_id);` It exposes four columns and no ids. |
| `teacher_view`, `teacher_items` (views) | Only a teacher, only her class. A pupil gets zero rows. | Same technique: `… where app.teaches(p.class_id)`. They also read the lock tables in `private`, which is why they are owner-rights views; only the listed columns leave. |

Database functions a signed-in pupil may call (each derives the pupil from `auth.uid()` and takes no pupil id):

- `record_events(batch_id uuid, events jsonb)`: section 5.
- `save_progress(state jsonb, base_updated_at timestamptz)`: the caller's own `progress` row, with the size check and
  the two-device rule of section 5.

`anon` may call exactly one function, `ping()`, which returns `true` (the keep-alive).

A teacher may call `teacher_delete_pupil(pupil uuid)` (her class only): deletes the pupil, their answers, points,
progress, secrets and their auth user. This is the "data a teacher or parent can ask to delete" path: immediate, also
for a pupil she took out of the class.

She may also take a pupil out of the class with 14 days to undo it (`0009_soft_delete.sql`):
`teacher_remove_pupil(pupil uuid)`, `teacher_restore_pupil(pupil uuid)` and `teacher_removed()` (her list, with the
day each is deleted). The pupil's row moves to a hidden class of its own (`private.limbo`: no code, no teacher), so
every rule scoped by class leaves them out without a change: the sign-in finds no such name, the board and her views
do not show them, and their session ends (the auth user is deleted). Their records stay for the way back; `undo`
is refused when a new pupil took the name meanwhile (`taken`) or the class is full. After `removed_days` (14),
`maintenance()` deletes them for good, as `teacher_delete_pupil` does, and records it in `private.deletions`.

`maintenance()` (the roll-up, the deletions with a short life, a totals check, the storage brake) runs for the server
role only, every night from pg_cron. pg_cron keeps only "1 row" of its answer, so each night's answer is written to
`private.maintenance_log` (kept 60 days), and the view `backend_health` shows the teacher and the owner the last one,
with `warn` set when it is not ok, is older than 36 hours, or the database is at the storage mark.

Tests: `python3 tests/db.py` runs every policy as written on a throw-away local PostgreSQL with a stand-in for what
Supabase provides (`tests/db/stub.sql`: the `auth` schema, the three API roles, `auth.uid()` from the JWT claims, and
Supabase's open default grants): pupil A against pupil B's rows and against another class, the secret tables, direct
writes to `answers`/`points`/`pupil_totals`, the board, a teacher against another class, `anon` against everything,
whole-catalogue checks that catch a table or function added later without its lock, and the load test (35 pupils,
three rounds, plus one pupil from two devices at once).
