## 8. Cutover (Phase 2), with the way back

1. **Shadow.** The game writes to the Sheet first, then to Supabase. Reads, sign-in, the teacher screen and reset
   stay on the Sheet. The server setting `shadow_mode` (default off) is on during this step only: a correct
   Sheet-era code then opens a session **without** a new code or pictures, under our lockout, so the copy has
   something to write with. A shadow session can only receive copies (`save_progress`, `record_events`): recovery,
   pictures, one-time codes and registration are refused while the setting is on, and nothing it writes is shown to
   a pupil: such a session reads nothing back, not its own rows, the board, its total or the stored blob. These rules live in the functions and the database, and are tested there (`tests/functions.py`).
   Turning the setting off replaces every pupil's `auth_user_id`, which ends every shadow session at once; after it a
   Sheet-era code opens nothing but the one upgrade step (new code and pictures, 4.2). A nightly, idempotent re-sync
   (`tools/migrate_sheet.py`) repairs anything a device missed: the Sheet's blob replaces the copy. What shadow
   sessions wrote is reconciled before the board switches: the per-source comparison (step 2) must be zero; any
   pupil whose ledger differs gets a `fix` row from the comparison tool, or the copy is discarded and re-imported.
2. **Compare daily**, per pupil: number of answers, stars per level, equality of the blob; and points **per source**
   (answers, stars, daily bonus, reading, exam, Beach Run), so a gap names its cause. Not point totals alone.
3. **Before the switch** (all must be true): section 10 green on the real project; the owner's checklist done; the
   teacher signed in with Google and saw her class; a restore drill done; the client reports every event type and
   the per-source gap is zero for 3 school days; the owner approved section 3.
   Before `dual` is switched on (review of #21, S-c): the page's Content-Security-Policy must allow the project,
   `connect-src 'self' https://script.google.com https://script.googleusercontent.com https://<project>.supabase.co`,
   or every copy is blocked by the browser (the game itself goes on, on the Sheet). The adapter refuses the half-built
   `supabase` mode unless `config.js` also says `unfinished: true` (S-b). On a shared device the adapter keeps only a
   hash of class code and name; a different pupil's request first revokes and forgets the previous pupil's session
   (B1), and a pupil Supabase does not know is tried once a day, not at every sign-in (S-a).
   One guard for every late answer (reviews of #39, #41 and #50): the device's session has an id (`sid`, random, kept
   by a token refresh, seen by every tab), the device an owner mark and the page a generation counter; every operation
   takes an `op()` when it starts, and every token read, every call with a token and every write of the session, base,
   pending batch, stale record, sent record, owner marks or queue goes through it and is refused once any of the three
   changed. Data is bound to the pupil too: the queue and the sent record carry their owner, a Sheet answer that comes
   after a logout is not copied, and tabs take turns for sign-in and the copy (Web Locks, where the browser has them;
   a tab that waits 20 s for its turn keeps its state for later). Every object handed in or out is copied before it is
   kept (the game edits its own). A tab whose pupil lost the device to another tab (another pupil signed in there)
   stops copying, so two tabs never take the device from each other: it sends the pupil's last save to the Sheet at
   once, shows a calm message ("מישהו אחר נכנס במכשיר הזה", one button "המשך"; ours, for the teacher's review), and
   reloads to show the device's pupil only when the child taps, never under a child mid-level (D1). **Known limit:**
   that pupil's answers since their last copy reach the Sheet but are not counted on the server (the device belongs
   to the other pupil now); they are counted again from the next copy after that pupil signs in. A sign-in paused for
   the address ('locked') is tried again after its wait, not the next day.
   One test device first (`docs/LIVE_STAGE.md`): with a project in `window.BACKEND`, the default is a trial: every
   device stays on the Sheet except one that opened the game with `?dual=1`; `?dual=0` turns that device off again and
   ends its session. The class is turned on only by `everyone: true`, that exact key with that exact value; a typo, a
   nested key or any other value keeps the class off (review of #73, K2b).
   **Known limit (no Web Locks: Safari before 15.4, about 2022):** two tabs of the same pupil may copy at the same
   time. Nothing crosses between pupils (the guard does not need the locks), and a base never goes down, but answers
   can be counted twice, and not only a few: one test run in three counted 11 for 6 answers (review of #73). Current Safari, Chrome, Edge and Firefox
   have Web Locks; the school's devices should be checked once (section 10). So a late answer of one pupil (a save, a
   token refresh, a sign-in, a logout) can never write into, send with, or end the next pupil's session, in this tab or
   another one. Logout first sends what was played since the last copy, including the copy still on its way and the
   save waiting behind it (within 8 s), then revokes the session with a fresh token and forgets everything of the
   pupil, owner marks included; another pupil who signs in meanwhile waits for it, and a logout that comes late leaves
   the new session alone. Answers that built up during a long wait go in parts of 200 under ids derived from the
   pending batch (the part size is kept with it), so none is cut and none is counted twice. One pupil with two devices:
   a Sheet sign-in brings the record joined from both, and what it holds beyond what this device itself sent (kept on
   the device as soon as the Sheet took it, so a closed tab does not forget it) is added to this device's base, so each
   answer is counted by the device it was played on (S3); a save counts as sent the moment it goes, so a tab closed
   before the Sheet's answer does not lose it. The first save after a sign-in is counted from the record
   the Sheet had at sign-in (an empty one at registration); a base never goes down, so two tabs of one pupil do not
   count twice. At hide time the copies share the 64 KiB keepalive budget with the game's own save to the Sheet; what does not fit
   waits for the next visit. A logout is not a closing page: its copy is whole, not cut to that budget.
4. **The switch** (the point of no return for sign-in): new class code (8 characters) handed out; the client's config
   points at Supabase; the Sheet backend starts answering every request with an error the old client already treats
   as "sign in again", so a stale tab cannot keep writing to the Sheet. Pupils sign in once with their old code and
   choose a new code and pictures.
5. **Way back.** Before step 4: turn dual-write off in the config; nothing else changes. After step 4, within the
   first days: point the config back at the Sheet and re-enable it; progress made meanwhile is pushed back from each
   device by the existing `merge()` (blobs), points earned meanwhile are in the blob too; new codes chosen in
   Supabase are lost and the old ones work again. After the Sheet's hash columns are cleared (a month later) there is
   no way back; the encrypted exports are then the only second copy.
