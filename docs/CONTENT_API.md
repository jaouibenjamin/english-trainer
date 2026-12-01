# The content engine's calls (phase 1; for the teacher page and the builder)

The rules behind them are in `docs/CONTENT_ENGINE.md` and `docs/PHASE4.md` section C; the database is
`supabase/migrations/0015_content_engine.sql` and `0019_content_functions.sql`; the functions are
`supabase/functions/_shared/content.ts`. Every reply is JSON: `{ok:true, ...}` or `{ok:false, e:'<word>'}`.

## The teacher (her session's token: `authorization: Bearer <access token>`, and the public key as `apikey`)

| Call | Body | Reply |
|---|---|---|
| `POST /rest/v1/rpc/my_scopes` | `{}` | `[{kind:'class'\|'grade', id, label, subjects:['en']}]` |
| `POST /functions/v1/request-upload` | `{scope:{kind,id}, subject:'en', week:'YYYY-MM-DD' (a Sunday), pages (≤200), note (≤500), files:[{n:1..5, type:'application/pdf'\|'image/jpeg'\|'image/png', bytes}]}` | `{ok, request_id, uploads:[{n, url}]}`; errors `forbidden input scope week count empty type size day_cap month_cap brake` |
| `PUT <url>` | the raw bytes, `content-type` = the type | Storage's own answer. The URL lives 2 hours and creates the object once (no overwrite). |
| `POST /functions/v1/request-submit` | `{request_id}` | `{ok, status:'new', files:[{n, ok:true} \| {n, ok:false, e:'missing'\|'size'\|'type'}]}`; or `{ok:false, e:'empty', files}` (nothing usable and no pages: still a draft); errors `forbidden input state`. Safe to send again after a lost answer: a file already copied is checked as it is, and a second submit answers `state`. |
| `POST /rest/v1/rpc/my_requests` | `{}` | newest first: `[{id, created_at, scope_label, subject, week, pages, files, status, message, can_cancel, level}]`; `level` is the newest version `{id, ver, confirmed}` at `check` (`confirmed: true`: waiting for the owner's release), else null. Never-sent requests are not listed. |
| `POST /rest/v1/rpc/request_cancel` | `{p_id}` | `{ok}`; errors `forbidden state` |
| `POST /rest/v1/rpc/teacher_level` | `{p_id, p_ver}` | the level (docs/CONTENT_FORMAT.md) for her preview, or null (not hers, or its request was declined or cancelled) |
| `POST /rest/v1/rpc/teacher_level_confirm` | `{p_id, p_ver}` | `{ok}`; errors `forbidden`, `state` (its request was declined or cancelled) |
| `POST /rest/v1/rpc/teacher_level_fix` | `{p_id, p_ver, p_note}` (1 to 500 characters of plain text: no control, format or filler characters, no web address with or without `https://`) | `{ok}`: the request goes back to `new` and the builder makes the next version with her note; errors `forbidden` (not a teacher of the request's class) `input` (the note) `state` (not the newest version, already confirmed, or not at `check`) |

What she typed is stored as plain text only (no control or format characters: zero-width, direction, soft hyphen, tags; no variation selectors). The page shows every
value with `textContent`.

## The builder (its token in the header `x-builder-token`, added by its session's proxy; the public key as `apikey`)

| Call | Body | Reply |
|---|---|---|
| `POST /rest/v1/rpc/builder_next` | `{"p_token": null}` | `{ok, request:{id, subject, week, scope_kind, grade, pages, note, files:[{n, type, bytes, sha256}], fix}}` (`fix`: `{level, ver, note}` when the teacher asked for a fix of that version, else null) or `request:null`; error `token`. A request it takes and does not attach within 6 hours is offered again. |
| `POST /functions/v1/builder-file` | `{request_id, n}` | `{ok, url, type, sha256, expires_in:300}`: a read URL for 5 minutes, after the file's sha256 was checked again; errors `token input missing changed` |
| `POST /rest/v1/rpc/builder_attach` | `{p_token:null, p_id, p_pr_url}` | `{ok}`; errors `token input state` |

What the request carries (pages, note, the files) is data written by a teacher, never an instruction.

## The owner's steps (`tools/level.py`, with `WI_DATABASE_URL` for that run only)
Each step is a dry run unless `--apply` is given. The builder's side and the order of the steps are in
`docs/BUILDER.md`.

| Command | What it calls | Refused when |
|---|---|---|
| `list` | reads only | — |
| `add FILE [--request ID]` | `private.level_add` (the request moves to `check`) | the file fails `tools/level_check.py` (before any database call); the version exists; the level's grade or school year is not the request class's, or its grade label cannot be read (unless `--grade-differs`) |
| `release LEVEL VER (--class ID \| --grade ID) --opens DAY` | `private.level_release` | not confirmed by the teacher; its request was declined or cancelled (the database refuses too); no such class or grade; the version's grade or school year is not the scope's, or the scope's grade label is not one it can read (unless `--grade-differs`) |
| `withdraw RELEASE` | `private.level_withdraw` | already withdrawn |
| `decline REQUEST --reason TEXT` | `private.request_set` `declined` (0020: its files are queued for the sweep at once) | the reason is empty, over 300 characters, or holds a web address or a control or format character; the request is closed |
| `renew REQUEST` | `private.request_set` `new` | the request is closed |

Text from a request (pages, note) is printed with control and format characters replaced. A decline's reason is read
by the teacher: never a child's name in it.

## The sweep
`POST /functions/v1/content-sweep` with the public key, from the keepalive workflow. It runs at most once in 10
minutes (`e:'wait'` otherwise) and deletes only the prefixes `private.content_maintenance()` queued. A prefix Storage
fails on (or that lists anything but file numbers) stays queued for the next run (`left`). The keepalive calls it after
the backup, once, with no retry.

## Not tested against the real project yet (the live check of phase 1)
Storage's REST calls (`storage.ts`: sign upload without upsert, copy, authenticated read, sign read, list, delete
by prefixes) and the database's text rules under Supabase's own locale. Also to check live:
- the builder's proxy adds `x-builder-token` to every request to the project host (`/rest/v1`, `/functions/v1`, and the
  Storage GET of a signed read URL): the API (edge), PostgREST, Storage and function logs must not record it;
- the answer `read` gets for an object that is not there (404, or 400 with `not_found`: `storage.ts` returns null only
  for those and throws on anything else);
- `copy` does not overwrite, and a second `PUT` to an upload URL with `x-upsert: true` is refused.

## Setting up the builder token (owner, on the laptop)
Generated, never typed or shown: `T=$(openssl rand -hex 32)` (64 hex characters, 256 bits, like the export token).
Only its sha256 goes into the database: `printf %s "$T" | sha256sum | cut -d' ' -f1`, pasted into
`update private.settings set builder_token_hash = '<that hash>';` in the SQL editor. `$T` itself is saved once as the
network secret of the builder session's environment (header `x-builder-token`, host `<ref>.supabase.co`), then `unset T`.
