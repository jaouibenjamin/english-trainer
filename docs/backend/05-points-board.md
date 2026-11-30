## 5. Points and the board, computed in the database

The browser never sends points. It reports **typed events**; the database prices them with its own rules and caps.
Every way points are earned today is covered, so the number in the pupil's header can equal the board before reads
switch (the header then shows the server's total).

`record_events(batch_id, events)`, at most 200 a call, one transaction, one lock per pupil; a `batch_id` seen before
is ignored.

| Event | Today in the game | Server price | Hard cap (0 points and a flag beyond) | "Unusual" flag (points still given) |
|---|---|---|---|---|
| `answer` {game, item, correct, first_try, t} | 10 first try, 4 later | same | 20 a minute; 600 a day; the same item right 6 times a day; the item must be in the catalogue | 300 a day |
| `level` {game, level, stars} | 15 a star | same; also keeps the best stars per level | 20 levels a day; level in the catalogue; stars 0 to 3 | 12 a day |
| `read` {text} | 50 for a perfect text, once | 50, once per text ever | text in the catalogue | — |
| `exam` {paper, right} | 5 per right answer of a finished paper | same, `right` at most the paper's size | 3 papers a day | — |
| `run` {points} | Beach Run, at most 60 a day | the points sent | 60 a day | — |
| daily bonus | 20 on the first points of a day | 20, decided by the server (Israel time) | once a day | — |

Storage is finite (500 MB for everybody), so what one pupil's device can add in a day is capped too (re-check of
PR 12): 300 answer rows (honest play is about 80), 1,500 calls and 300 kept batch ids (a batch id is kept only when
the call stored something), one Beach Run ledger row a day grown in place; past that nothing is written but a counter
on one flag row, and a call over 64 KB is refused unread (tested: 50,000 answers from one pupil store at most 300
rows). The blob: `save_progress` writes nothing when the blob is unchanged, refuses a write within 5 seconds of the
last (`retry_after`), and stops at 300 writes or 4 MB a pupil a day (each write leaves a dead copy until vacuum;
tested: 5,000 saves of a 39 KB blob as fast as possible write 105 and grow the table by about 4 MB; before, 28,000
made it 428 MB). A refused save loses nothing: the device keeps its progress and the next save carries it.
The client paces itself to fit (pre-live review S8, `js/api.js`): the game saves 2.5 s after every change, so the
adapter keeps only the newest state and sends it at most every 30 s (`saveEveryS`) and at once, with keepalive, when
the page is hidden; on `wait`, `daycap` or `brake` it keeps the state (and the pending batch) and tries again after
the time the server names. An honest pupil playing all day sends well under 300 writes.
The storage brake: when `maintenance()` finds the database at 350 MB it switches `storage_brake` on, and events are
then counted but not stored for everybody (saves still work) until the owner frees space; the teacher's
`backend_health` warns. `record_events` then answers `{ok: false, e: 'brake'}`, so the device keeps the batch and
sends it again later with the same id; nothing is lost silently (pre-live review S4). Under the brake the nightly
roll-up waits too: it writes new rows before vacuum can reuse the space of the deleted ones (S3). Nothing is bought. Housekeeping deletes devices not seen for 30 days, flags older than a
year, and folds daily-bonus and Beach Run rows older than the raw window into one row per pupil and reason; a text's
`read` row stays (it pays once, ever). At 35 pupils all at every cap the database still reaches the brake in weeks,
not days, and the brake holds it there.

Time (review S10): the client's `t` is used for the order of answers and the day they belong to (never in the
future, at most 48 hours back), so a pupil who played offline, also on a second device that delivers an earlier
hour late, is credited fairly and not flagged. But **every cap is also counted by the server's arrival time**: 600 answers with points per arrival day
whatever the client claims, so back-dating buys nothing.

Catalogue (review S9): `items`, `levels` and `texts` keys are generated from the repo's content files
(`tools/seed_catalog.mjs` → `supabase/seed/catalog.sql`; a test fails when it is stale). An unknown key earns nothing
and is flagged, and is not stored, so pupils cannot write free text into the database. New content must ship its seed
before the game that uses it.

What "cannot inflate the board" means, honestly: game logic runs in the browser, so a pupil with the console can
send events for answers they did not give. They cannot name a number, they cannot pass the caps (about 7,000 points
on a day of forging at full speed), reaching half of a cap already shows on the teacher screen, and nothing they send
can touch another pupil. Today one request sets 1,000,000.

The blob (`progress`, review S8): 40,000 characters as a table CHECK; every value the board or the teacher view
reads from it goes through a typed, clamped extraction, so one bad blob cannot break the class board (tested with
hostile blobs). `save_progress(state, base_updated_at)`: if the row changed since `base_updated_at` (another device),
nothing is written and the current row is returned; the client joins the two with its existing `merge()` and saves
again. The teacher's stars and levels come from the level ledger (`level_best`), not from the blob.

Points carried over from the Sheet enter as one `migrated` ledger row per pupil, capped at 50,000; the migration
prints every pupil above three times the class median for the teacher to look at.
