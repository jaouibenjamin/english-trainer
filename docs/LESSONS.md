# Lessons: read before writing or reviewing code

Each entry is a bug class that cost us more than one review round. An engineer reads this before starting; a reviewer checks the change against it. When a review finds a new class (not just a new instance), add an entry in the same PR that fixes it.

## 1. An await that outlives the pupil (PRs #21, #39, #41, #50; gate 5)

- **What happened:** on a shared device, pupil A's request was still in flight when A logged out and B signed in. When it came back, the code went on as if nothing had changed: it sent A's data with B's token, wrote A's state as B's base, or stored A's session again. Three rounds each closed one await and the review found the next. Gate 4 bound every operation to the session (`op()`: generation and session id); the review of #50 still found three paths, because the data was not bound to the pupil: the Sheet's late answer still carried A's request (with A's code), the in-memory queue was handed to whatever session was current when a timer or a page listener fired in another tab, and "no session yet" is the same for every pupil.
- **Rule:** after every `await`, and in every timer and event listener, the world may have changed. Bind the operation to the session **and the data to the pupil**: anything that reads "who is signed in" (token, session, owner, base, queue) captures an identity before the await and checks it after, before any write or send; anything held for later (a queued state, a waiting request, a record of what was sent) carries its owner and is used only for that owner. An empty identity ("no session") is not an identity: check the owner too.
- **How to build it:** one guard that every storage write and every tokened call goes through. Do not patch call sites one by one. In the PR, list every `await` in the file and which guard covers it, **and every timer, listener and callback that re-dispatches work** (they run with whatever is current when they fire).
- **How to test it:** hold a response, switch pupil, release the response. Hold the answer of the request that starts the work too (here the Sheet's), not only the later ones. Also: a second tab on the same storage, with its timers and page listeners firing after the other tab changed pupil; two tabs signing in at the same time; logout right after the last answer; a response that arrives after logout.
- **In memory too:** a logout must clear everything held in variables (a queued save, a code waiting for a retry), not only what is in storage; and what must survive a closed tab (what was already sent) must be in storage, not in a variable, written **when it happens** (the save is sent), not when its answer comes: a page that closes never sees the answer (review of #55, G2).

## 2. A test that passes because it waits

- **What happened:** the "logout copies first" test passed with a 5 ms pause between saves; the real game flow copied 0 of 8 answers.
- **Rule:** test through the real entry point (`state.js`'s `logout()`, the real screen), with the timings a child produces: taps 200 to 500 ms apart, logout straight after the last answer.

## 3. The tests do not reach what the live class uses

- **What happened:** suites run against `tests/mock.js` on localhost. The real backend is another host with a redirect, and a real phone has a slow network.
- **Rule:** for any change that is not behind a flag, say in the PR what the tests cannot prove and what must be checked by hand on a real phone after deploy.

## 4. "Flag off is identical" is a claim to prove

- **Rule:** run the same scripted session on `game` and on the branch and compare every request (URL, method, body, order) and every storage key. This has caught a real difference more than once (#47: a route that fell through to the wrong screen).

## 5. Suites that share a port or a checkout lie

- **What happened:** two suites run in parallel tested each other's checkout (#20).
- **Rule:** free ports only, paths relative to the suite's own checkout, run through `tests/all.py`.

## 6. A pupil's data must not reach a log

- **What happened:** an import tool leaked pupil rows (names, salts, code hashes) into the database server log, first through the logged statement on an error, then through COPY's CONTEXT line on a bad row; it also printed names to stdout (#27: B3, B3-bis, S-f).
- **Rule:** logs carry counts and kinds only. Check every `print`, `console.log` and error message on a path that handles a pupil row, and also what the database logs on its own: statements logged on error, COPY CONTEXT, "Failing row contains". Test with strict log settings and a malformed row.

## 7. Crossed messages cause duplicate work

- **What happened:** two sessions fixed the same thing (#34 and #36).
- **Rule:** before starting, list the open PRs and the files they touch; stay inside the scope the lead gave; say which files you touched when you report.

## 8. Switches that are fine alone and broken together (#28)

- **What happened:** with the new look plus `?games=1` the text was white on cream (1.04:1). Later the same thing on the teacher screen's toast (#43), which sat outside the element the test scanned.
- **Rule:** test a flag-on screen together with the other switches (games, sheet, help, card). Check contrast and 48 px targets on each combination, and scan the whole page, including toasts and overlays, not only the screen's own container.

## 9. Free-plan pacing, and a refusal that skips the next step (#21)

- **What happened:** saves went out every 4 s, half were refused `wait`, and an early `return` after `wait` or `daycap` skipped `record_events`, so a day's events were lost.
- **Rule:** count the calls a child produces in 2 minutes and in 2 hours against the free caps. Check that a refusal never skips the work that comes after it.

## 10. Exports, backups and probes hold only what is needed (#27)

- **What happened:** the backup included address salts, typed names and old hashes, and the live check could have created users.
- **Rule:** every export has an explicit, tested exclusion list. A check against the live backend never writes.

## 11. A difference of merged records counts someone else's work (gate 4, S3)

- **What happened:** the adapter derives events from the difference between the last record it copied and the next one. On a second device, the game joins the other device's record into its own at sign-in, so the next difference held the other device's answers too, and they were counted twice. Lifting the base to the whole joined record would have been wrong too: it also held this device's own answers that were not copied yet, which would then never be counted.
- **Rule:** when a count is derived from a record that is merged from several sources, subtract what the other sources brought (what the merged record holds beyond what this source itself sent), not the merged record. A base never goes down.
- **How to test it:** two devices on two storages, one pupil: play on one, sign in on the other, play there. Also a pull that arrives while this device still holds answers it has not sent. Total counted = answers actually played.

## 12. An object you were handed is not yours: copy it before you keep it (review of #55, G1)

- **What happened:** the adapter kept the Sheet's answer to use later as a pupil's starting point. The game kept the same object as its own state (`S.st` is the answer's `s.st`) and added the pupil's new answers to it. When the delayed copy finally stored it, the new answers were already inside, so they were never counted (A→B→A: 0 of 2).
- **Rule:** anything kept past the current synchronous step (a request, an answer, a record handed in or out) is copied at the moment it is taken: `JSON.parse(JSON.stringify(x))`, or `structuredClone`. That applies both ways: what you hand back (the game's own object stays the game's) and what you were given (a caller may keep editing it).
- **How to test it:** take the object the call returned and change it in place right after the call, before any background work runs; then check that what was stored or counted is what was sent or answered, not the edited object.

## 13. An audio filter that resamples and lifts the pauses (welcome film, #58)

- **What happened:** the welcome film's voice crackled and hissed on the owner's phone. The `loudnorm` filter outputs 192 kHz; nothing resampled it, so the AAC came out at 96 kHz and only 48 kbps. Its dynamic mode also raised the quiet pauses, so the room noise of the take sat under the whole film. The numbers looked fine (duration, pauses counted); nobody listened before it was sent.
- **Rule:** after every audio step, check the output's sample rate and codec, and measure the noise floor in the pauses (silencedetect, astats). Encode once at 44.1 or 48 kHz with a fixed bitrate; use a plain linear gain, not a dynamic loudness filter, on speech. A person listens before it ships.
- **How to test it:** `ffprobe` shows 44100 or 48000 Hz; silencedetect at -45 dB finds every pause; the pauses' RMS is far below the voice.

## 14. Measure the thing you are trying to remove (#78, closed)

- **What happened:** #78 moved the game page's Latin font preload out of `index.html` so the new look (`?ds=1`) would stop downloading the old look's 191 KB font. The request timing and the safety checks were measured carefully, and the test checked the `<link>` list. But with the flag on, `game.css` (and the boot's `document.fonts.load`) still asked for that font, so it was downloaded anyway, the new look's font came on top. With the flag on the old look's font request started later in both engines; with the flag off, in WebKit, it started one round trip later than with the static tag. The benefit was never measured, only the safety.
- **Rule:** a test for a cut asserts that the resource is NOT requested, counted where it arrives (the test server's log: `WI_REQLOG`, `tests/static_server.py`) as well as where the browser reports it, in every engine the class uses (Chromium and WebKit). A list of links or attributes is not proof that a byte was saved.
- **How to test it:** for each cut, a check that the file is not served on the screens where it should not be, plus a control that the log does see it where it should be (otherwise "not served" may only mean "not logged"). Where WebKit is not available, say so in the PR as something the tests could not prove.

## 15. A made-up key that looks like a vendor's turns the whole repo red (#82)

- **What happened:** a test stand-in used `sb_publishable_test_0123456789abcdef` as its key. It was invented, but gitleaks read it as a real key. Gitleaks scans the history of every branch, so the `secrets` check went red on every open pull request and on `game`, and fixing the file did not clear it: the string stays in the branch's history.
- **Rule:** in tests, never write a fake value with a real credential's prefix or shape (`sb_publishable_`, `sb_secret_`, any `eyJ…` token whatever its role, `sk_`/`rk_live_` and `_test_`, `ghp_`/`gho_`/`ghs_`, `github_pat_`, `AKIA…`, `AIza…`, `xoxb-`), also glued after other letters. Write it so it cannot pass for one: `public-key-for-tests-0123456789`, as `tests/api_check.mjs` does. Where a test really needs the real shape (a JWT for the gateway), build it from pieces at run time.
- **How it is checked:** `tests/secret_guard.py` rule 10 fails a test file with a vendor-shaped value, before it is ever committed; run `python3 tests/secret_guard.py` before pushing.

## 16. A migration that already ran is never edited (review of #87)

- **What happened:** a fix to `teacher_view` (the class's day from `settings.tz`) was written into `0002_access.sql` in place. `supabase db push` runs each migration file once and records it; a project that had already run `0002` would never run the edited file, and would keep the old view without any error. From gate 8 on, the owner may run the runbook's B1 at any time, so any file on `game` may already be on the project.
- **Rule:** migrations on `game` are append-only. A change to a table, a view or a function is a new file after the last one (`create or replace …`, `alter table …`), never an edit of an older file, also before the project exists.
- **How it is checked:** `tests/migrations_check.py`: every file on `game` is unchanged byte for byte, new files sort after it, and a database built fresh from all the files has the same schema, grants included, as one built from `game`'s files first and then the new ones.

## 17. A regular expression run on a secret leaves it in RegExp statics (review of #86, B4)

- **What happened:** the teacher's page checked the six-digit one-time code with `/^[0-9]{6}$/.test(code)`. After the dialog was closed, after sign-out and after a return from the back-forward cache, `RegExp.$_` and `RegExp.lastMatch` still held the six digits, readable from the console by the next person at the computer. A heap snapshot showed this as the only thing keeping the code in memory (`RegExpMatchInfo`, held by the page's global context).
- **Rule:** never run a regexp (`test`, `match`, `replace`, `split` with a regexp) on a secret: a code, a token, a PIN. Check it with plain code instead (length and character codes). Clearing the field you read it from is not enough.
- **How to test it:** after every path that should forget the secret, read `RegExp.$_`, `RegExp.lastMatch` and `RegExp.input`, and take a heap snapshot after a garbage collection and search its strings for the secret (`tests/teacher.py`, `traces()`).

## 18. The lead answered the owner from an assumption (2026-11-29)

- **What happened:** after a two-day stop the lead saw no new commits and told the owner the weekly boards screen and the clean-up would be done "today", with a ship at 21:30. Both engineers had in fact finished on Friday and only not pushed; the work could ship hours earlier. The 21:30 in the table was the daily ship slot, shown as if it were the time the work would be ready. The owner planned around a wrong forecast.
- **Rule:** before a status or a forecast goes to the owner, ask the people who own the work and read the repository; say what is verified and what is assumed; never show a fixed slot as an estimate. It is in `CLAUDE.md` ("Who works on this").
- **How it is checked:** after any stop (a night, Shabbat, a usage limit), the lead's first step is one message to each session asking where it stopped, and the answer to the owner waits for the replies.


## 19. A key from a saved record read as a property finds what every object inherits (review of #194, S3)

- **What happened:** `mergeHist` joined two devices' mistake tags with `mx[t] ? max(mx[t], e) : e` on a fresh `{}`. The tag names come from the saved record, which anyone can edit. A tag named `constructor` found `Object.prototype.constructor` (a function, so truthy) and the merge wrote `[NaN, NaN]`, which JSON saves as `[null, null]`.
- **Rule:** a key that comes from data (a saved record, a server answer, an address) is looked up with `Object.prototype.hasOwnProperty.call(o, k)` (or on an `Object.create(null)` map), never by truthiness or `in`. Keys that could be `__proto__` are refused by their format before they are used at all.
- **How to test it:** put `constructor` (and any name the key format allows that an object inherits) into the random inputs of the merge test, and check a merge of one side with such a key and of two sides without it (`tests/hist_check.mjs`).

## 20. A cap counted on a status or a size the caller controls (review of #238, B1)

- **What happened:** the content inbox counted a teacher's requests per day only when not `cancelled`, and she could cancel her own draft: open, cancel, open again, without end. The bucket's brake added the sizes the teacher *declared*, while the signed upload URL does not bind a size. Both caps were one call away from meaning nothing, and the free plan's 1 GB bucket could be filled.
- **Rule:** a cap counts what the caller cannot undo (every request opened, whatever became of it) and what the server measured (Storage's own object sizes), never a status the caller can change or a number the caller sent. A size the caller declared is compared with the size measured, and a mismatch is refused.
- **How to test it:** for every cap, the test first does what the caller can do to lower the count (cancel, delete, declare less) and then checks the cap still stops the next call.

## 21. A migration's suites picked by guess (#238 broke tests/ops.py on game)

- **What happened:** #238 added a table and ran the database suites its author thought it touched (`db`, `functions`, `migrations_check`, `setup_check`), not `ops`, which checks every table is backed up or left out on purpose. The new sweep queue was in neither list, and `game` went red until #243.
- **Rule:** a change under `supabase/` runs every suite that starts the local database: `grep -l "db/pg\|import pg" tests/*.py` (today `db`, `functions`, `migrations_check`, `ops`, `setup_check`).

## 22. An error read as absence, then a delete (review of #244, S1)

- **What happened:** the content inbox's Storage `read()` answered `null` for any failed call (a 503, a 429), and `request-submit` took `null` for "the file is not there" and deleted the copy. A Storage hiccup during a retried submit would have deleted her good, already recorded file, and nobody would have been told.
- **Rule:** "not there" comes only from the answer that says so (404, or Storage's `not_found`); every other failure throws and the whole call is retried. A delete follows only a positive finding (the bytes were read and judged bad), never a failure to look.
- **How to test it:** for every read whose "not found" leads to a delete or a purge, a stand-in answers 503 and 429: the call fails, and nothing is deleted.

## 23. A safety check that cannot read its input let it through (review of #247, S1)

- **What happened:** `tools/level.py` compared a level's grade with the scope's grade label (ה׳ is 5) before a release. A label it could not read ("כיתה ו", "5") gave "unknown", and unknown counted as "the same": a grade-5 level was released to a grade-6 class without a word. The year was not compared at all, so last year's grade of the same name passed too.
- **Rule:** a guard that cannot read what it checks refuses, and says why. A flag such as `--grade-differs` is how the owner says "meant"; silence never is. A check covers every part of the identity (grade and school year), not only the one that is easy to read.
- **How to test it:** for every guard, one case per thing it compares, plus one input it cannot parse. The unparseable one must be refused.

## 24. A new kind of answer joined views that never filtered by game (review of the fractions history, B1 and B2)

- **What happened:** fractions skill answers were added as answers like the words'. Two places that had only ever seen English summed every answer: the pupil's totals (the teacher table's answers and error %) and `teacher_items` (her hard-words list). Fraction skills would have shown up as English words, and fractions practice would have moved the English error %.
- **Rule:** before a new source writes into a shared table (`answers`, `answer_daily`, `pupil_totals`), list every reader of that table (`grep -rn <table> supabase/migrations js`) and decide for each one whether it should see the new rows. A reader that should not see them filters by game in so many words.
- **How to test it:** with rows of the new source present, every existing reader's output is the same as before (the totals check, the teacher table, the hard-words list), plus one test that shows the new rows are there.

## 25. A check in the same statement as its lock read the other tables from before the wait (review of #254, S1)

- **What happened:** `teacher_level_fix` and `teacher_level_confirm` locked the request row with `for update` and, in the same `select`, read the newest version of the level. While the owner's `level_add` of version 2 held the row, her fix of version 1 waited; when it got the row, PostgreSQL (READ COMMITTED) re-read only the locked row, and the rest of the statement still used the snapshot taken before the wait. Version 1 still looked like the newest, so the fix passed against a version that was no longer current.
- **Rule:** take the lock in a statement of its own, then read what you check in a new statement: each statement gets a fresh snapshot after the wait. Every writer of one row takes the same lock first.
- **How to test it:** hold the competing write open in a second session, start the call, then commit the write; the waiting call must answer as if the write had come first (here: `state`).


## 26. A client copy of a database rule drifted (the class list's key, review of #267)

- **What happened:** the teacher page sent the class list's `name_key` as its own copy of `app.name_key` (`toLowerCase()`). Migration 0010 changed the database's function (a Hebrew final letter is written as its plain one) and nobody changed the copy, so every name with a final letter was refused. The page also added the class's "<first> <letter>." dot in every class, while sign-in adds it only in a class of first name and letter.
- **Rule:** a rule computed in two places drifts. Either the database computes it (the client sends what it must and the server derives the rest), or the client copy is pinned by a parity test that runs the client's own function and the database's on the same shared names, including the edge cases (final letters, NFD, accented capitals, the dotted capital I). A rule that differs by class (`name_form`) is read from the class, never assumed.
- **How to test it:** `tests/db.py` `test_key_parity` runs `js/teacher.js` `nameKey` in node against `app.name_key` on shared invented names; removing one part of the copy fails it. `tests/teacher.py` adds a name in each class form and checks the exact request.
