## 1. Schema

Two schemas. `public` is what the browser can reach through the API, always behind row level security. `private` is
not exposed by the API at all and no browser role has any right on it; only the functions (server role) touch it.
`app` holds a few helper functions the policies call.

### public

| Table | Columns | Notes |
|---|---|---|
| `classes` | `id uuid pk`, `name`, `grade`, `roster_only bool`, `max_pupils int default 60`, `created_at` | `roster_only`: only names on the roster may register (recommended on). |
| `roster` | `class_id`, `name_key`, `display_name`, pk (`class_id`,`name_key`) | The teacher's list of first names. |
| `teachers` | `user_id` (auth user), `class_id`, pk both | A row is added by the owner by hand. Google sign-in. |
| `pupils` | `id uuid pk`, `class_id`, `display_name` (2 to 20 letters, same rule as today), `name_key` (lower-cased, spaces squeezed), `auth_user_id` unique nullable, `created_at` | unique (`class_id`,`name_key`). `auth_user_id` is filled at the first sign-in, so migrated pupils need no auth user up front. |
| `items` | `id int pk`, `game`, `item_key`, `skill`, unique (`game`,`item_key`) | Catalogue of things that can be answered, seeded from the repo's content files (section 5). An unknown key is refused. Keeps `answers` rows small. |
| `levels` | `game`, `level_key`, `size int`, pk (`game`,`level_key`) | Catalogue of levels, reading texts (`game = 'read'`) and exam papers (`game = 'exam'`, `size` = number of questions), seeded the same way. |
| `level_best` | `pupil_id`, `game`, `level_key`, `stars`, `at`, pk (first three) | Best stars per level, kept by the server. The teacher's stars come from here, not from the blob. |
| `answers` | `id bigint pk`, `pupil_id`, `item_id`, `correct bool`, `first_try bool`, `pts smallint`, `flag smallint`, `at timestamptz` | Append only. One row per item answered. `pts` and `flag` are set by the server, never by the client. |
| `points` | `id bigint pk`, `pupil_id`, `delta int`, `reason` (`day`, `stars`, `read`, `exam`, `run`, `migrated`, `fix`), `ref text`, `at` | Append only ledger for points that are not one answer: daily bonus, level stars, the total carried over from the Sheet, a teacher's correction. Written by the server only. |
| `pupil_totals` | `pupil_id pk`, `points int`, `answers int`, `first_try int`, `wrong int`, `last_at` | Kept up to date by the same server function that writes `answers` and `points`. The board reads this, so it never scans `answers`. A check function recomputes it from the two ledgers and must match (tested). |
| `progress` | `pupil_id pk`, `state jsonb` (at most 40,000 characters of JSON; the game's own limit stays 30,000), `updated_at` | Transitional: today's `pack()` blob, so the game changes little. `state.pts` is ignored by the board. |
| `flags` | `id bigint pk`, `pupil_id`, `kind` (`rate`, `repeat`, `daycap`, `marathon`, `items`, `levels`, `unusual`, `bonus`), `day date`, `n int`, unique (`pupil_id`,`kind`,`day`) | Sanity-check findings for the teacher. One row per pupil, kind and day with a counter, so a cheater cannot fill the table. |
| `answer_daily` | `pupil_id`, `day`, `item_id`, `tries`, `correct`, `first_try`, `pts` | Roll-up of `answers` older than `raw_days` (14 at setup) (the raw rows are then deleted). Keeps the database inside the free 500 MB. |

Views (section 2 explains how they are protected):

- `class_board`: `display_name`, `points`, `words`, `streak`, `me bool` for the caller's own class. `points` comes
  from `pupil_totals`. `words` and `streak` are read from the pupil's `progress` blob for display only (self-reported,
  not used for the order).
- `teacher_view`: per pupil of the teacher's class: name, points, answers, first-try rate, error rate, stars and levels
  (from `level_best`), last active day, `locked_today` (how many times the name was locked today), code status
  (`set`, `waiting for the pupil` after a reset), recovery status (`open`, `locked until …`, `closed`), open flags.
- `teacher_items`: the class's weakest items (at least 3 tries, highest error rate first), today's "hard words".

### private (never reachable from a browser)

| Table | Columns | Purpose |
|---|---|---|
| `class_codes` | `class_id pk`, `code_lookup bytea unique` | `code_lookup = HMAC-SHA256(pepper, upper-cased class code)`. The class code is an identifier, not a secret: 8 characters from an alphabet without look-alikes (no 0/O, 1/I/L), new at the switch. |
| `pupil_secrets` | `pupil_id pk`, `code_algo`, `code_salt`, `code_hash`, `code_iter`, `code_set_at`, `pic_salt`, `pic_hash`, `pic_iter`, `pepper_id`, `pic_recovered_at` | The code and picture hashes (section 4). `code_hash` null = the teacher reset the code and the pupil has not set a new one yet. |
| `reset_codes` | `pupil_id pk`, `salt`, `hash`, `iter`, `expires_at`, `fails`, `created_by` | The one-time code after a teacher reset, hashed like a code. Valid 48 hours; limits in 4.3. While a row exists, recovery by pictures is refused. |
| `pupil_devices` | `pupil_id`, `device_hash`, `last_ok_at` | Devices that signed in correctly as this pupil. `device_hash = HMAC(pepper, the token the server issued to the device)`. Emptied when the code changes. |
| `legacy_import` | `pupil_id pk`, `salt text`, `hash text` | Staging for the Sheet's hashes during migration; emptied by `admin-wrap-legacy` (4.2). |
| `auth_attempts` | `id`, `class_id`, `name_key`, `kind` (`code`, `picture`, `otc`, `class`), `dev_bucket`, `ip_bucket`, `trusted bool`, `outcome` (`pending`, `ok`, `wrong`), `at` | One row per try. Keyed by class and name, not by pupil id, so a name that does not exist behaves exactly like one that does. Deleted after 30 days. |
| `auth_buckets` | `class_id`, `name_key`, `kind`, `bucket`, `fails`, `round`, `locked_until`, `last_fail_at` | The growing lock per device and per address (section 4). |
| `auth_lock_events` | `class_id`, `name_key`, `kind`, `at`, `until` | One row each time a lock starts. Feeds "locked N times today". |
| `ip_salts` | `day date pk`, `salt bytea` | A random salt per day for hashing addresses. Rows older than 2 days are deleted, after which the hashes cannot be linked to an address by anyone. |
| `answer_batches` | `pupil_id`, `batch_id uuid`, `at`, pk both | A batch of answers that is sent twice (retry on a bad network) is counted once. Deleted after 7 days. |
| `settings` | one row | The limits in sections 4 and 5, so they can be tuned without a migration; also `storage_brake` (section 6), `shadow_mode` (section 8, added with the functions), `backup_pubkey`, `backup_token_hash`, `backup_opened_at` (section 6, added with the backup). |

What changed from the first cut in `PLAN.md`: `class_codes` and all secrets moved to a schema the API cannot see;
`answers` points at a small `items` catalogue and carries its own points; `points` holds only non-answer awards;
`pupil_totals`, `flags`, `roster`, `answer_daily` and the attempt and lock tables are new.
