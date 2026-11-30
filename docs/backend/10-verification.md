## 10. Verify on a real project before the switch

Each is a check in `tests/live_check.py` (PR E), run against the project URL with keys from the environment; the
same assertions as the local suites where a local version exists. None can be answered without a project.

| # | What must be true | How it is tested |
|---|---|---|
| 1 | `generateLink` + `verifyOtp` issue a session with sign-up off and an `.invalid` address; `email_confirm` works on create | sign a test pupil in through `pupil-login` |
| 2 | 35 sign-ins in a minute pass the Auth rate limits (and no per-user spacing blocks a second device) | 35 parallel sign-ins, then one pupil twice in 10 s |
| 3 | A pupil token cannot change its user: `PUT /auth/v1/user` with password, with email; `POST /auth/v1/factors`; identity linking; `/otp` and `/recover` for the label address | each must fail, and the user row must be unchanged |
| 4 | Triggers on `auth.users` (update), `auth.mfa_factors` and `auth.identities` can be created and fire; the migrations' owner can read `auth.mfa_factors` and `auth.identities` (otherwise `auth_user_clean` cannot see a factor or a linked identity and passes it) | the migration's notices name no trigger "not created"; `select count(*) from auth.identities` as `postgres`; test 3 passes even with setting 5 of the checklist switched back on in a scratch project |
| 5 | Sign-up, anonymous and phone sign-in are refused with the public key | three calls |
| 6 | After a reset or recovery the old access token reads and writes nothing; the old refresh token is dead | use the old tokens right after |
| 7 | The server role (and the migrations' owner) may reference, read and delete `auth.users`, and delete old `auth.audit_log_entries` | `teacher_delete_pupil`, `maintenance()` |
| 8 | The owner-rights views return rows for a teacher and none for a pupil through the real API; RLS is on everywhere | the access tests of `tests/db.py`, run over HTTP |
| 9 | Only `public` is reachable: `private` and `app` through REST and GraphQL give nothing | calls with a pupil token |
| 10 | Which header holds the caller's address in a function, whether it carries a port or a proxy's address, and that a client-sent copy does not win; then `CLIENT_IP_FROM` is set to match | call with a forged header, read the bucket; `backend_health.unreadable_day` stays 0 after a day of use |
| 11 | One PBKDF2 of 600,000 rounds, and three in one request, fit the function CPU limit | timing through the function, 20 runs |
| 12 | `verify_jwt = false` works with the project's key format, and `teacher-reset` refuses a pupil token, an expired token and no token | calls |
| 13 | Google sign-in lands on the pre-created teacher user | by hand, once |
| 14 | `ping()` with the public key counts as activity against the pause | read the docs on the day; watch the dashboard's activity over a quiet week in the holidays |
| 15 | `backup_export()` decrypts with the owner's key and restores into a second project with the totals check green | the restore drill |
| 16 | Free-plan numbers of section 6 and the restore window of a paused project | read on the day |
| 17 | Load: 35 pupils, 3 rounds, through the real API | the load test of `tests/db.py` over HTTP |
| 18 | pg_cron is available on the free plan and the nightly `maintenance()` is scheduled and runs | read `cron.job` and `cron.job_run_details` the next morning; `audit_purged` is true |
| 19 | pgcrypto encrypts to the owner's RSA 4096 public key, and a whole-class export finishes inside the statement timeout of the public role | `backup_export` with the token, decrypt, count rows |
| 20 | The local tests ran on PostgreSQL 16; the project's version behaves the same | `tests/db.py` and `tests/functions.py` assertions through the API |
| 21 | The class's devices have Web Locks (`'locks' in navigator` is true in each browser the class uses; Safari 15.4 or later) | open the game once on each kind of device; without it, see section 8 (known limit) |

## 11. What the local tests cannot prove

The local harness is a plain PostgreSQL with a stand-in for what Supabase provides (`tests/db/stub.sql`); Docker, and
with it the Supabase CLI's local stack, is not available where this is built. The stand-in proves the SQL: policies,
grants, limits, pricing, concurrency. It does not prove: anything in Supabase Auth (items 1 to 6, 13), the platform's
own grants on the `auth` schema (7), the API layer and what it exposes (8, 9), the function runtime (10 to 12), the
platform's limits (14, 16) or real network load (17). The suites are written so the same assertions run against a
project URL later: the test code asks a small driver to "run this as pupil A"; locally the driver sets the role and
the JWT claims in a transaction, on a project it calls the REST API with that pupil's token.
