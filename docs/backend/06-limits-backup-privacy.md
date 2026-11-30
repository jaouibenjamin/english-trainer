## 6. Free-plan limits

Numbers as published for the free plan, to be re-read on the day the project is created. Assumptions: 35 pupils a
class, 80 answers per pupil per school day, 5 classes in the grade.

| Limit (free plan) | One class | Whole grade | Comment |
|---|---|---|---|
| Database 500 MB | about 12 MB a month raw; about 40 MB steady with the 90-day roll-up | about 60 MB a month; about 200 MB steady | The limit that matters. At 350 MB: stop and tell the owner. |
| Edge Function calls 500,000 a month | under 1,000 | under 5,000 | Saves and the board do not use functions. An outsider can burn the quota; signed-in pupils would not notice, new sign-ins would stop until the next month. Accepted, visible in the dashboard. |
| Auth users 50,000 monthly active | 36 | about 185 | |
| Egress 5 GB a month | under 100 MB | under 500 MB | |
| Database connections | a few | a few | Functions use the pooled port. |
| Pause after 7 days without activity | — | — | Keep-alive twice a week with the **public** key (`ping()`); the server key is never in GitHub Actions. What counts as activity is checked on the real project. |

Nothing here needs a card. If a limit is reached the project is restricted, not billed.

### Backup (review B4; a Phase 1 deliverable, before the Sheet is retired)

- The free plan has no backup we can restore from, a project paused for long may not come back, and an Actions
  artifact of a public repo can be downloaded by any signed-in GitHub user. So: the database itself produces an
  **encrypted** export. `backup_export()` returns every table as one document encrypted with pgcrypto to a public key
  whose private key only the owner holds (on his computer and one offline copy; never in GitHub, Supabase or a chat).
- Fetching it: `backup_export(p_token)` may be called with the public key. It compares `sha256(p_token)` with a hash
  stored in `private.settings` and returns ciphertext only. **One export** is one opening call (the table list) plus
  its parts, `backup_export(p_token, table, offset)`, all within 30 minutes of the opening; a new export can be
  opened at most once in 6 hours. Only a call with the right token opens one, so wrong-token calls block nothing
  and cost the caller a cheap refusal. Whoever holds a leaked token can take the slot (and gets ciphertext); the
  owner then stores a new hash. The token is a random
  string the owner generates; GitHub holds the token, the database holds its hash. A leaked token yields ciphertext
  and is revoked by storing a new hash. Supabase has no key type for this; it is our own function.
- The twice-weekly workflow keeps each export as an artifact for **7 days** (a public repository's artifacts can be
  downloaded by any signed-in GitHub user, and if the owner's private key ever leaked, every export still stored
  would open). The owner also saves one a month outside GitHub.
- The key is RSA 4096 with an encryption subkey (what pgcrypto's public-key encryption supports, to be confirmed,
  section 10). Each part is one table chunk (2,000 rows) so that no statement timeout cuts it; a table that changes
  between two parts may be a few rows off, and the restore's totals check says so.
- **What is not in a backup**, on purpose (pre-live review S-d; `private.backup_excluded()`, and a test that the two
  lists cover every table): the address salts and buckets (`ip_salts`, `auth_buckets`, `class_misses`: with the day's
  salt an address hash could be reversed), the typed names of sign-in tries (`auth_attempts`, `auth_lock_events`), and
  the Sheet's bare fast hashes (`legacy_import`). A restored database starts with every lock open.
- **Nothing of a pupil reaches the server's log** (pre-live review B3): the tools send rows as COPY data, never inside
  a statement, because a statement that fails is written whole into the log (on Supabase, the dashboard). A dry run
  of the import is the same work rolled back. `tests/ops.py` greps the test server's log for every name, salt and hash.
- **Restore drill** before the switch: the owner decrypts one export and `tools/restore.py` loads it into a second
  free project; the totals check must pass there. Repeated once a term.
- **Summer:** GitHub switches schedules off after 60 days without repository activity and mails the owner; the
  checklist has a calendar reminder for the last school week to take one export by hand and to press "enable" if the
  mail comes. A paused project is restored from the dashboard within the period Supabase allows (to be read on the
  day, section 10); after it, the export is the only copy.

### Privacy notes (review S11)

- We store: first name, class, game events, hashes that need the pepper. No email, surname, birth date or photo.
- Supabase itself keeps the caller's address in `auth.sessions`, the Auth audit log and gateway logs. We cannot turn
  that off on the free plan; `maintenance()` deletes audit-log rows older than 30 days and reports `audit_purged:
  false` when the platform refuses (section 10), and sessions die with the rotated auth users. `maintenance()` runs
  every night from pg_cron inside the database, not from GitHub. This goes into the note for parents.
- Typed names of failed sign-ins stay 30 days in `private.auth_attempts` (needed for the limits), then are deleted.
- `teacher_delete_pupil` removes the pupil row and everything keyed by the pupil or by class and name (events,
  ledgers, blob, secrets, devices, one-time code, tries, locks) and the auth user. Tested table by table.
- A pupil taken out of the class (`teacher_remove_pupil`) is still personal data held: kept up to 14 days for the way
  back, then deleted by `maintenance()` the same way. A parent's request to delete is `teacher_delete_pupil`, at once,
  also during those 14 days. Encrypted exports taken before a deletion keep the child until they age out (7 days in
  the workflow; the owner's offline copy until he replaces it). This goes into the note for parents.
