# Implementation brief: learning-science upgrades for ניצני אופק / Word Islands

For: Claude (lead + `engineer`, `kids-ui-designer`, `motion-designer` subagents), repo `jaouibenjamin/english-trainer`.
From: Benji (owner). Prepared from a read-only review of `main` on 2026-11-29. Nothing in the repo was changed.

---

## סיכום לבנג'י (עברית)

- שבעה שיפורים, ומכולם הכי חשוב **מודל היסטוריה לכל פריט** (`S.h`): מתי הילד ראה כל מילה או מיומנות, ובאיזו "קופסה" היא. כל השאר נשען עליו: החזרה של היום, טעויות שהמשחק זוכר, ניקוד שמתגמל למידה ומסך המורה.
- סדר העבודה: (0) מודל ההיסטוריה, שנאסף בשקט מאחורי דגל → (1) "החזרה של היום" ושליפה מהזיכרון → (2) תיוג טעויות בשברים וקושי מסתגל → (3) ערבוב → (4) ניקוד ולוח → (5) מסך מורה → (6) ציר מספרים.
- כללי ברזל: אף ילד לא מאבד כוכבים, נקודות או אנרגיה. אין שום מידע אישי חדש. כל דבר נכנס קודם מאחורי מתג למכשיר בודק. כל הבדיקות הקיימות נשארות ירוקות ונוספות חדשות.
- בסוף יש **שאלות פתוחות שאתה מחליט**: מרווחי החזרה, ערכי נקודות, האם לנעול איים לפי שליטה, ומה מותר בתוכנית הלימודים (לבדוק עם המורה).
- כל המספרים כאן (מרווחים, ספים, נקודות) הם **הצעות עיצוב**, לא תוצאות מחקר. המחקר מצדיק את הכיוון, לא את המספר המדויק.

---

## 1. Context and goals

- **Who:** one 5th-grade class (ה׳1, ages 10–11), Israel, Hebrew RTL UI. The game is live and used daily. Content: English (Fantastic 5, Unit 1) and fractions (same denominator, mixed numbers, פריטה). Later: more classes, Hebrew, science (PLAN.md Phase 5).
- **Goal:** retention and transfer ("the child remembers it in two weeks and on the exam"), not session score. This is already an owner rule in `CLAUDE.md`: *"The goal is improvement, not scores. Wrong answers never end a session; they explain, and the item comes back."* Every change below extends that rule across days.
- **What is already good and must be kept:** explanatory feedback, wrong-answer re-queue (`run.js judge()`), worked steps after two wrong tries (`math.js` sheet), distractors built from misconceptions with Hebrew `why` (`mdata.js alts()`), runner pace choice (`run.js PACE`), weekly boards that never list the last place, the calm display, and today's focus (`avatar.js focus()`).

## 2. Global constraints (apply to every gap)

1. **Read `CLAUDE.md`, `docs/PLAN.md` and `docs/LESSONS.md` first.** Work on branch `game`. Ship = a pull request from `game` into `main` (`docs/HANDOFF.md`, Shipping), then update `PREV_SHIP` in `tests/cache_mix.py`. The change level in CLAUDE.md decides the review (the security review is required at the sensitive level), and the `security` workflow must be green.
2. **Two backends are live at once.** The class is on the **Sheet** (`config.js` `API_URL`; `backend/Code.gs` stores the whole `pack()` blob in one cell and **replaces** it on every save). **Supabase** (`mode:'supabase'`) is a trial only, for devices opened with `?new=1`; there is no `everyone:true`. All learning logic must therefore live **client-side in the saved record**. Server rules (points, teacher views) are optional extras for Supabase mode, added as **new** migrations (`0015_…`). Never edit a migration that already ran (LESSONS 16).
3. **Size budget.** The Sheet refuses a blob over **30,000 chars** (`Code.gs`, `e:'big'`). Supabase `save_progress` refuses over **40,000 chars**. `S.x.seen` alone can hold 400 keys. Every new field must be compact (arrays, not objects with long names) and pruned. Add a test that builds the worst-case record and asserts `JSON.stringify(pack()).length < 24000`, which leaves headroom.
4. **No progress lost (backward-compatible migration).**
   - Read old records as they are: `S.w`, `S.st`, `S.g.st`, `S.m.st`, `S.x`, `S.r`, `S.pts`, `S.day`, `S.streak`. New fields are **added**; old fields keep their meaning, and the code keeps writing them (`mark()` still updates `S.w` and `S.st`). Energy (`avatar.js`, "never goes down"), `wordsKnown()`, `k.words`, the teacher screens and `api.js events()` all read them.
   - `merge()` in `js/state.js` must stay monotone (nothing goes down) and order-independent (A⊕B = B⊕A, and A⊕A = A). Unit-test this.
   - **Cache mix:** a device with old cached JS will `pull()`, ignore `h`, and save a blob **without** `h`, which wipes it on the Sheet (save replaces the blob). The new `merge()` must treat a missing or invalid remote `h` as "nothing" and **keep the local `h`**, so the next save from a new-JS device restores it. Accept that history is soft: losing it resets the schedule only, never stars or points. Extend `tests/cache_mix.py` to cover this.
   - `S.r` (Beach Run: `miss`, `best`, `pace`, `dpts`) is **not in `pack()` today**, so runner misses stay on one device. Fold the runner's misses into `S.h` (Gap 1) instead of syncing `S.r` as it is.
5. **Feature flags.** Follow the device-switch pattern in `js/dsflag.js` and `docs/features/*.md` (`?x=1` once → `localStorage`, `?x=0` removes it). Suggested switches:
   - `?hist=1`: record `S.h`. No UI.
   - `?learn=1`: the visible learning features.
   - `?ptsv2=1`: the new point weights.
   Each gets its own file under `docs/features/` and its own test. Prove "flag off is identical" (LESSONS 4): with every flag off, `pack()` is byte-identical to today and no new request is made. Test the flags combined, too (LESSONS 8).
6. **Privacy (owner's hard rule).** No new PII. History keys are content keys (`w:goal`, `m:add-mm-c`), never names. Teachers see misconception data only for their own class (RLS or `app.teaches()` in Supabase; the teacher code in Sheet mode). Nothing pupil-related goes into logs (LESSONS 6, 10).
7. **Teacher's material is the source of truth.** New items (fraction comparisons, number-line tasks, rule cards) are written in the unit's vocabulary and listed for the teacher's review, as `xdata.js` already does with `src`.
8. **Devices:** portrait first, at 360×740, 360×800, 390×844, 412×915 and 430×932. Current Android Chrome and iPhone 14+. Calm display and reduced motion respected. Hebrew copy uses one neutral form, no gender slashes, as the existing copy does.
9. **Tests:** `python3 tests/all.py --quick` green before every ship. A new suite is a file with a `# suite:` or `// suite:` marker (`tests/all.py`). Look at screenshots (`--shots`), don't only trust green.

## 3. Implementation order and dependencies

```
G1 Per-item history S.h + spacing + daily review   ← foundation (everything below reads S.h)
 ├─ G2 Retrieval / recall mode       (uses S.h boxes to decide choice vs recall)
 ├─ G4 Math misconception memory + adaptive tiers  (writes S.h.mx, reads skill boxes)
 │    └─ G7 Number line / magnitude  (new math item kinds, same tagging)
 ├─ G5 Interleaving                  (daily review is interleaved by construction; plus mixed levels)
 ├─ G3 Points that reward learning + boards   (needs "due / weak / mastered" from S.h)
 └─ G6 Teacher view                  (reads k.* summaries derived from S.h)
```

Suggested PR sequence, each small and behind a flag:

1. **PR-A:** `S.h` model, `dayNo()`, `recordAnswer()`, migration from old data, `merge()`, size pruning, unit tests. Recording behind `?hist=1`.
2. **PR-B:** wire every answer site to `recordAnswer()` (sling, listen, trainer, run, mock, math levels).
3. **PR-C:** daily review screen (`js/review.js`) + hub/map entry (`?learn=1`).
4. **PR-D:** scored recall mode (promote `scramble.js`) + choice/recall rule.
5. **PR-E:** misconception tags in `mdata.js` + adaptive tiers in math levels.
6. **PR-F:** interleaved levels (English mix, math mix with strategy-first prompt).
7. **PR-G:** point weights (client), plus Supabase migration `0015` (server), plus personal/class-goal board strip.
8. **PR-H:** teacher summaries (Sheet teacher screen + Supabase view).
9. **PR-I:** number line and comparison items (after the teacher approves the content).
10. **Then:** turn `?hist=1` on for everyone first (no UI, so the data starts accumulating), and later the UI flags, one at a time.

---

## G1. No spacing across days: add per-item history and a daily review (highest impact)

**Why.** Practice spread over days beats massed practice for long-term recall (Cepeda, Pashler, Vul, Wixted & Rohrer, 2006, *Distributed practice in verbal recall tasks: A review and quantitative synthesis*, Psychological Bulletin 132(3), https://doi.org/10.1037/0033-2909.132.3.354). Repeated retrieval matters even after an item has been answered correctly once (Karpicke & Roediger, 2008, *The critical importance of retrieval for learning*, Science 319(5865), https://doi.org/10.1126/science.1152408).

**Current behavior (exact).**
- `js/state.js mark(w,ok)`: `S.w[w.en]` = knowledge 0..3, +1 when right, 0 when wrong. `S.st[w.en] = [tries, wrong]`. No date anywhere.
- `wordsKnown()`: a word is "known" when `S.w ≥ 2`, i.e. two right in a row, possibly 10 seconds apart.
- `weakest(ws,n)`: shuffle, then sort by `S.w`. It ignores time, and the pool is a single part (`wordsOf(cfg.part)`, 11–18 words).
- Math: `math.js MS()` keeps only `S.m.st` (best stars per level) and `plays`. Exercises are random (`mdata.js set()`), with no per-skill record.
- Runner: `run.js R().miss` keeps the last 40 missed item keys, device-only (`S.r` is not in `pack()`).
- Mock exam: `S.x.seen` (≤400 keys) avoids repeats, but it is not a schedule.
- `avatar.js focus()` already picks "words got wrong and not known" for today's focus. Good hook, no time component.

**Target behavior.**
- Every answerable item has a small history: a Leitner box, last-seen day, due day, and the number of distinct days answered right.
- An item counts as **mastered** only after it has been answered right on ≥2 different days with a gap, at box ≥3 (suggested).
- A daily **"החזרה של היום"** session of about 5 minutes: due items first, then weak, then a few new. It is interleaved across parts and subjects.
- Existing levels keep their pools but prefer due items (`weakest()` becomes due-aware).

**Data model (suggested; keep it compact).**
```js
// in the saved record, next to w, st, g, m, x
S.h = {
  v: 1,                       // schema version
  i: {                        // items: key -> [box, last, due, okDays, lastOk, n, wrong]
    "w:goal":      [2, 331, 334, 2, 331, 9, 3],
    "x:pic:guitar":[1, 330, 331, 1, 330, 2, 1],
    "m:add-mm-c":  [3, 329, 336, 3, 329, 14, 4]
  },
  mx: { "add-dens": [3, 330], "borrow-abs": [1, 322] }   // misconception tag -> [count, lastDay]  (G4)
};
```
- `dayNo(date=new Date())`: an integer day in the **device's local calendar**, `Math.round((Date.UTC(y,m,d) - Date.UTC(2026,0,1)) / 864e5)`. That is a small int, safe across DST, and consistent with `dstr()` / `S.day`.
- Keys: `w:<en>` for words (the `WORDS[].en` text, as `S.w` uses); `x:<k>` for `xdata.js` items (`pic:guitar`, `he:Israel`, `spell:present`, …); `m:<skill>` for math skill buckets (G4 lists them). Future subjects: `<subject>:<key>`.
- **Box schedule (design parameter, suggestion only):** interval in days by box `[0, 1, 3, 7, 14, 30]`. Box 0 means due now or in the same session.
  - Right on first try: `box = min(5, box+1)`, but only if `day > lastOk` or `box < 1`. A second right answer on the same day does not climb, which stops same-day cramming from counting as mastery.
  - Right after a mistake: the box is unchanged.
  - Wrong: `box = max(0, box-2)` (gentler than a reset to 0, so weak kids don't lose everything over one slip). `due = today`.
  - `due = last + interval[box]`.
- **Pruning (size):**
  - Keep all `w:` and `m:` entries (fewer than 120 in total).
  - For `x:` keep the 220 most recently touched.
  - Drop `mx` tags whose last day is more than 60 days ago.
  - Store `n` and `wrong` capped at 999.

**Migration (one time, on load, idempotent).** If `S.h` is missing, or `S.h.v` is older:
- For each word with `S.st[en][0] > 0`: `box = min(S.w[en]||0, 2)` (never above 2, since we can't prove separate days), `okDays = box ? 1 : 0`, `last = today-1`, `n` and `wrong` taken from `S.st`.
- Set `due = today + (hash(key) % 5)` so the first daily review is not a flood. This is a suggestion; any deterministic spread works.
- For each runner miss in `S.r.miss`: create or update `x:<k>` with box 0, due today.
- Math: nothing to backfill (no per-skill data exists). Start empty.
- Never touch the old fields.

**Implementation steps.**
1. Add a new module `js/hist.js` with no DOM: `dayNo`, `hget(key)`, `recordAnswer(key, {ok, first, mode})` (`mode`: `'c'` choice, `'r'` recall), `isDue(key, day)`, `isMastered(key)`, `dueList(prefixes, n)`, `migrateHist(S)`, `mergeHist(local, remote)`, `pruneHist(h)`, `summary()`. `summary()` returns `{mastered, mastered7, due}` for `pack().k`.
2. `state.js`:
   - `blank()` gains `h: {v: 1, i: {}, mx: {}}`.
   - `pack()` gains `h: pruneHist(S.h)` (only when `?hist=1`, until rollout).
   - `merge()` calls `mergeHist`.
   - `sig()` includes the item count of `h`, so a remote with new history counts as "learned something new".
3. `mergeHist` rule per item: keep the entry with the larger `last`. On a tie, keep the one with the larger `n`. For `mx`, take the per-field max. Write unit tests for commutativity, idempotence and monotonicity.
4. Call sites (PR-B):
   - `state.js mark()` → also `recordAnswer('w:'+w.en, {ok, first: ok})`. Note: `mark(w, ok)` is only called once per item, with `ok` meaning first try. Keep that.
   - `trainer.js` (its own `mark` at line ~27) → the same.
   - `run.js judge()` → `recordAnswer('x:'+q.it.k, {ok, first: !q.e.again})`. Keep `R().miss` for now, but read due items from `S.h`.
   - `mock.js` paper and practice answers → `x:` keys.
   - Math levels via `scorer` in `math.js` and in `msling.js` → `m:<skill>` (G4).
5. `weakest(ws, n)` becomes due-aware: sort by (due ≤ today first, then box ascending, then shuffle). Keep the signature, so `sling.js` and `listen.js` change nothing.
6. **Daily review** (`js/review.js`, flag `?learn=1`):
   - Build up to 10 items (suggestion) from: due `w:` / `x:` / `m:` items, then weak, then 1–2 new from open islands. Interleave the types, never 3 of the same type in a row.
   - Presentation reuses existing mechanics:
     - words: choice card (like `tf.js` or trainer quiz), or recall (G2) when box ≥2;
     - `x:` items: render as `run.js`/`mock.js` do (`it.opts()`, `it.a`, `it.tip`);
     - math: generate from the skill bucket (G4) and show the exam-sheet input with worked steps on the second wrong try.
   - Wrong answer: show the right answer and its `tip`/`why`, and re-queue the item 3 positions later (same as `run.js`).
   - Finishes in about 5 minutes. No hearts, no timer.
7. Entry points:
   - In the hub (`hub.js`, "today's focus") and on the map dock: a card **"החזרה של היום · 8 פריטים"**. When nothing is due: **"אין חזרות היום. אפשר לשחק חופשי!"**
   - `avatar.js focus()` may count due items instead of "ever wrong and S.w<2". Keep the old logic when `?learn` is off.

**UI/UX notes (Hebrew copy suggestions).**
- Title: **החזרה של היום**. Subtitle: **"5 דקות, כדי שהמילים יישארו בראש"**.
- After a correct answer on an item that is due: **"זוכרים! המילה עולה לקופסה הבאה"** with a small box icon going up (motion-designer; respects calm display).
- After a wrong answer: **"לא נורא, נחזור עליה עוד מעט"**. Never "נכשלת".
- Mastery moment: **"המילה goal נלמדה, וזכרת אותה גם אחרי כמה ימים 🌟"**.
- Show progress as "8 / 10", never as a score against others.

**Edge cases.**
- A device clock that is wrong or changed: clamp `last` to ≤ today. If today < `last` (clock went back), treat today as `last`.
- A pupil absent 3 weeks: due count can be huge. Cap the daily session at 10 and order by box ascending, so the most fragile items come first.
- Shared device between pupils: `S` is per pupil already (`state.js` K1/D1 guards). History lives in `S` and must follow the same "gone" guards.
- Words with two meanings (`play | לנגן / לשחק`): one key per `en`, as `S.w` uses.
- No backend (`config.js` empty): everything works locally.

**Acceptance criteria.**
- With all flags off, `pack()` is identical to today (byte compare in a test).
- With `?hist=1`, every answer in every level writes exactly one history update, and `pack()` stays under 24,000 chars for a worst-case record.
- Two devices: playing on A then B, in either order of sync, gives the same `S.h`. An old-JS device saving without `h` doesn't erase it once a new-JS device syncs again.
- A word answered right twice on the same day stays at box ≤2 and is **not** "mastered". Right on day D and again on D+3 → box 3 → mastered.
- The daily review shows due items first, interleaved, at most 10, and can't end in failure.

**Tests to add.**
- `tests/hist_check.mjs` (`// suite:`): box transitions, `dayNo` across DST, migration from real-shaped old records (taken from `tests/mock.js` fixtures, not pupil data), `mergeHist` properties (randomized), pruning, worst-case size.
- `tests/review.py` (`# suite: quick=--quick`): play the daily review at two phone sizes and a laptop size, with flag on and off; screenshots.
- Extend `tests/cache_mix.py` (old JS + new JS on two devices) and `tests/seen_sync.py`-style sync for `h`.
- Extend `tests/play.py` / `tests/math.py` / `tests/run.py`: assert history writes per answer.

**Effort:** Medium (PR-A + PR-B about 2–3 focused sessions; PR-C another 2).

---

## G2. Recognition dominates: add scored recall (retrieval) and use it for mastery

**Why.** Retrieving an answer from memory strengthens it more than re-studying (Roediger & Karpicke, 2006, *Test-enhanced learning: Taking memory tests improves long-term retention*, Psychological Science 17(3), https://doi.org/10.1111/j.1467-9280.2006.01693.x). Generating an answer beats reading or recognizing it (Slamecka & Graf, 1978, *The generation effect: Delineation of a phenomenon*, JEP: Human Learning and Memory 4(6), https://doi.org/10.1037/0278-7393.4.6.592). The exam asks pupils to write.

**Current behavior.**
- Choice (recognition) everywhere scored: `sling.js` (4 balloons), `listen.js`, `run.js` (3 lanes, `BANK` filtered to `type==='choice'`), `msling.js`.
- Production exists only in:
  - `bridge.js` (word order);
  - the math exam sheet (`math.js`, typed digits);
  - the mock exam `write_spell` (10 words, `xdata.js`);
  - `scramble.js` letter tiles, but **behind `?games=1`, practice only** ("calls none of the functions that keep score", `docs/features/extra-games.md`).

**Target behavior.** Each word moves through **choice → recall**. Choice answers can raise a word only up to box 2. Box 3 and above (mastery) needs a correct **recall** answer: Hebrew prompt plus audio → build or type the English.

**Data model.** No new fields. `recordAnswer(key, {ok, first, mode: 'r'|'c'})`. Rule in `hist.js`: when `mode==='c'` and `box >= 2`, the box does not climb.

**Implementation steps.**
1. `scramble.js`: add an option `{scored: true, onAnswer(w, ok1)}`. In scored mode, call `recordAnswer('w:'+w.en, {ok: ok1, first: ok1, mode: 'r'})` and `award()` per G3. Keep the practice-only mode for `?games=1` unchanged, and keep its no-save guarantee (`tests/extra.py`).
2. Eligible words: `scramble.js` today uses single words of 3–9 letters only.
   - Phrases (`a lot of`, `dining room`, `I'm sorry`) and numbers (`twenty-five`): either word tiles (reuse `bridge.js` planks) or keep them choice-only. Choice-only items then get a lower mastery ceiling; decide (open question).
   - Months: capitalized words. Case-insensitive check, but show the correct capitalization in feedback.
3. In the daily review (G1) and on a new "אותיות" button per island when `?learn=1`: words at box ≥2 are presented as recall.
4. Accepted answers: lowercase compare, trim, and accept the alternative spellings already listed in `xdata.js` (`acc`).
5. Optional (later): a typed mode with the on-screen keyboard for confident kids. The tile mode stays the default.

**UI/UX.**
- Prompt: **"איך כותבים באנגלית: שער?"** plus the 🔊 button (recorded clip via `say()`).
- After two wrong letters the right tile glows (exists).
- Success: **"כתבת בעצמך! זה הכי חזק לזיכרון"**.
- Weak-kid safety: no timer; a "תראו לי" (show me) button after 3 wrong letters places the word, scores it as not-first-try, and the word returns later in the session.

**Edge cases.** Words the tile font confuses (`I`/`l`, already lowercased). The voice missing (`hasClip()` false): show the Hebrew only and say so, as `listen.js` does.

**Acceptance criteria.**
- A word answered right only by choice never exceeds box 2.
- One correct recall on a later day than the last correct answer raises it to 3.
- `?games=1` practice mode still saves nothing (existing test).
- Recall items appear in the daily review once box ≥2.

**Tests.**
- Extend `tests/extra.py`: scored versus practice mode.
- `tests/hist_check.mjs`: the choice ceiling.
- `tests/review.py`: recall items render at all five sizes, RTL with LTR English runs.

**Effort:** Low–Medium (the mechanics exist).

---

## G3. Points and the board reward volume, not learning

**Why.** In a controlled classroom study, a leaderboard plus badges lowered intrinsic motivation over time, and lower motivation went with lower final-exam scores (Hanus & Fox, 2015, *Assessing the effects of gamification in the classroom*, Computers & Education 80, https://doi.org/10.1016/j.compedu.2014.08.019). Expected, tangible rewards tied to doing a task can undermine intrinsic motivation (Deci, Koestner & Ryan, 1999, Psychological Bulletin 125(6), https://doi.org/10.1037/0033-2909.125.6.627). Note: Hanus & Fox studied university students, so treat it as a caution, not a measured effect for 10-year-olds.

**Current behavior.**
- Client (Sheet mode):
  - `data.js T`: `ptsFirst:10, ptsLater:4, ptsStar:15, ptsReadPerfect:50, ptsDay:20`;
  - `state.js award()` adds `ptsDay` on the first award of a day;
  - `mark()` awards 10 for any first-try right answer, **including words already known**;
  - `run.js`: 3/1 points, `DAY_CAP=60`.
- Sheet board: `Code.gs` `board` sorts all-time `pts` and `main.js board()` shows the podium plus top 5 plus own place.
- Supabase: points are decided **server-side** in `record_events()` (`0003_points.sql`). `private.settings`: `pts_first 10, pts_later 4, pts_star 15, pts_day 20, max_item_day 6, pts_read 50, pts_exam_right 5`. Weekly boards (`0012_weekly_boards.sql`, `js/boards.js`): top 10 by this week's points plus own row plus "עוד N נקודות למקום הבא".
- Energy (`avatar.js`) is already learning-based (stars, words known, stories). Keep it.

**Target behavior.**
- Points favor practicing what is due or weak; repeating what is already mastered today pays little.
- Next to the rank, the pupil sees **personal progress** (mastered this week, personal best) and a **class goal** (a cooperative aggregate).
- Ranking stays weekly. Whether to show it at all is an open question.

**Data model.**
- `pack().k` gains `mastered` (total) and `m7` (newly mastered in the last 7 days), from `hist.summary()`. The Sheet `save` already copies `k.words` and `k.reads` into columns.
- No change to the Sheet columns is needed for the class goal if `Code.gs board` sums `k` from the state cell. That is a `Code.gs` change: **Benji must paste and redeploy it** (README "After changing backend/Code.gs").

**Implementation steps.**
1. **Client weights** (flag `?ptsv2=1`), in one function `ptsFor(key, ok, first)` in `hist.js`. Values are suggestions:
   - first-try right on an item that is **due or box ≤1**: `ptsFirst + 5`;
   - first-try right on an item **already answered right today at box ≥3**: `2`;
   - otherwise: as today.
   Use it from `mark()`, `run.js judge()` (keep `DAY_CAP`) and the math scorer.
2. **Supabase (new migration `0015_learning_points.sql`; append-only):**
   - Add `pts_spaced int default 5` to `private.settings`.
   - In `record_events`, a first-try correct answer whose **previous correct answer for the same item was on an earlier day** (look in `public.answers`, then `answer_daily` for the rolled-up days) gets `+ pts_spaced`.
   - Optionally lower `max_item_day` from 6 (a settings row, no code).
   - The server stays the authority: the client never sends points (`record_events` ignores point fields). Update `tests/migrations_check.py`, `tests/db.py`, `tests/supabase_mode.py`.
3. **Math answers as events (Supabase):** `api.js events()` only derives `en` answers from `S.st`. To score math per skill server-side, either:
   (a) derive math answer events from `S.h.i['m:*'].n/wrong` deltas, the same way `S.st` is done (`lift()` and `mx()` need the same treatment); or
   (b) leave math per-answer points client-only until Phase 5's event contract.
   Recommend (a) **after** G4. It also needs the `m:` skill keys in `public.items`, generated by `tools/seed_catalog.mjs` from `mdata.js`.
4. **Board UI:**
   - Above the table, add a personal strip: **"השבוע שלך: 6 מילים נלמדו · השיא שלך: 9"**.
   - Add a class-goal bar: **"הכיתה יחד: 112 / 300 מילים נלמדו השבוע"**.
   - Supabase: a new view or function returning **only the aggregate** for the caller's class, e.g. `class_goal() returns (mastered_week int, goal int)`. No per-pupil rows.
   - Sheet: compute it in `Code.gs board` from each row's state `k.m7`; return `goal` alongside `rows`.

**UI/UX.**
- Show the "+5" for review answers explicitly: **"+15 · חזרה בזמן!"**, so kids learn that reviewing pays.
- Never show a pupil's rank on the result screen. Keep the board one tap away.
- Keep "nobody is listed as last".

**Edge cases.**
- Point totals must never go down for anyone (the merge takes the max of `pts`). New weights only affect future awards.
- Weekly board fairness during rollout: turn `?ptsv2` on for the whole class at once (one flag flip), at the start of a week (Sunday), so no week mixes the rules.
- Farming via the runner: `DAY_CAP` stays.

**Acceptance criteria.**
- Under `?ptsv2=1`, replaying a mastered level on the same day earns ≤ 1/3 of what a due-item review earns (with the suggested values).
- Supabase `record_events` awards `pts_spaced` only for a genuine earlier-day correct answer (test with back-dated `t`; `backfill_hours` clamps it).
- The class goal endpoint returns no per-pupil data.

**Tests.**
- `tests/points_check.mjs` (client weights).
- Extend `tests/boards.py` (strip and goal render; RTL; no last place).
- `tests/db.py` / `tests/migrations_check.py` (0015).
- `tests/mock.js` unit for the `Code.gs` board change.

**Effort:** Low (client) / Medium (with server and board).

---

## G4. Math: diagnose the misconception, remember it, and adapt difficulty

**Why.** Mastery-based progression (move on when a skill is secure, with corrective practice) raised achievement in a meta-analysis of mastery learning programs (Kulik, Kulik & Bangert-Drowns, 1990, *Effectiveness of mastery learning programs: A meta-analysis*, Review of Educational Research 60(2), https://doi.org/10.3102/00346543060002265). Feedback works best when it addresses the specific gap (Hattie & Timperley, 2007, *The power of feedback*, RER 77(1), https://doi.org/10.3102/003465430298487).

**Current behavior.**
- `mdata.js`:
  - generators `m2i`, `i2m`, `add(kind, carry, d)`, `sub(kind, borrow, d)`;
  - distractors via `alts()` with Hebrew `why`. Examples: the "classic slip" `F(w1+w2, s, 2*d)` (adds the denominators), `'מהחלקים יצא עוד שלם'` (carry lost), `'אי אפשר להוריד…פורטים'` (borrow reversed);
  - `set(mode, n)` is random within a mode; denominators come from `D_ALL=[2..12]` regardless of performance.
- `math.js` sheet: the first wrong answer shows the matching `why` (`p.alts.find(a => same(a.f, f) && a.why)`); the second shows the worked steps.
- `msling.js hitBad()` shows `b.w.why`. The pizza level shows `o.why`.
- **Nothing about which mistake was made is stored.** `S.m` = best stars only. Islands open on total stars (`isOpen: mTotal() >= i.need`).

**Target behavior.**
- Every distractor carries a stable **tag**. When a pupil picks or types it, the tag is counted in `S.h.mx`.
- The next session starts with 2–3 items built to **trigger** that misconception, preceded by a one-line reminder card.
- Within a level, difficulty steps down after repeated misses and up after a run of successes.
- Each math skill bucket has a box (G1). "שליטה" (mastery) is shown per skill.

**Data model.**
- Skill buckets (keys `m:<skill>`):
  - `m2i`, `i2m`;
  - `add-ff`, `add-ff-c`, `add-mf`, `add-mf-c`, `add-mm`, `add-mm-c`;
  - `sub-ff`, `sub-mf`, `sub-mf-b`, `sub-mm`, `sub-mm-b`, `sub-wm`.
  Each generator returns `skill`, e.g. `add('mm', true)` → `'add-mm-c'`.
- Tags (stable ids; Hebrew text stays in `why`):
  - `m2i`: `m2i-no-mult` (w+n), `m2i-sub` (w·d−n), `den-change` (denominator multiplied), `w-off` (wrong number of wholes), `m2i-mult-n` (w·n+d);
  - `i2m`: `i2m-too-many-w`, `i2m-too-few-w`, `i2m-rem-flip` (d−n), `i2m-swap` (n and w swapped), `i2m-rem-off`;
  - `add`: `add-dens` (the classic), `carry-lost`, `w-count`, `n-count`;
  - `sub`: `borrow-abs` (subtracted the smaller from the larger), `borrow-keep-w` (forgot to reduce the wholes), `w-count`, `n-count`.
- `alts()` entries become `{f, why, tag}`.
- `S.h.mx[tag] = [count, lastDay]`.
- A math item in a level carries `tier` (0..2).

**Implementation steps.**
1. `mdata.js`: add `tag` to every candidate tuple in `m2i`, `i2m`, `add`, `sub` (fills from `fill()` get `''`). Add `skill` to every returned item. Keep every current invariant: `node tests/mdata_check.mjs` checks 30,000 items for the right answer, the right form, and no distractor equal to the answer.
2. **Tiers** (design suggestion):
   - tier 0: `d` in `[2,3,4,5]`, no carry/borrow, `ff`/`mf`;
   - tier 1: `d` in `D_PIZZA`, with carry/borrow;
   - tier 2: `D_ALL`, `mm`/`wm`.
   Add `next(mode, tier, focus)` that returns one item. Make `set()` a thin wrapper, so the exam island and existing tests keep working.
3. **Adaptive loop** in `math.js scorer` (shared by sheet and pizza) and in `msling.js`:
   - 2 consecutive not-first-try → the next item is one tier down, plus the pizza picture as a hint (reuse `mui.js pizza()`);
   - 3 consecutive first-try → one tier up.
   The level length (`M_COUNT`) and the star rule (`starsFor`) are unchanged. Stars count first-try only, as today, so adaptation never makes stars easier to farm. Decide whether tier-0 items count fully (open question).
4. **Record:**
   - on a wrong pick or typed answer that matches an alt with a tag → `S.h.mx[tag]++`;
   - each answer → `recordAnswer('m:' + p.skill, …)`.
   - In the sheet, an answer matching no alt → tag `other`, not stored per item (keeps the size small).
5. **Targeted start:** when a level opens, if any tag in the level's mode has `count ≥ 2` and `lastDay` within 14 days (suggestions), the first 2 items are generated to provoke it. Examples: `carry-lost` → `add(kind, true)`; `borrow-abs` → `sub(kind, true)`; `add-dens` → any `add`. Show a reminder card first: **"זוכרים: את המכנה לא מחברים. רק את המונים."** (the card text comes from a `TAG_RULE` table in `mdata.js`).
6. **Clearing a tag:** 3 later first-try successes on items that target it → `count = max(0, count-1)` each time, so the reminder stops when it's no longer needed.
7. **Mastery display:** in the math island screen, show each skill as a chip that turns green at box ≥3, e.g. "חיבור עם המרה לשלם ✓". **Do not lock islands by mastery** in the first version. That is a soft gate only: the exam island suggests **"כדאי קודם לחזק: חיסור עם פריטה"**. Open question.

**UI/UX.**
- Weak-kid safe: stepping down a tier is never announced as "easier". The pizza hint appears as **"בואו נראה את זה בפיצה"**.
- Stepping up: **"עולים רמה! 🔥"** (calm display: no flame animation).
- The reminder card is shown once per session per tag, with a "הבנתי" button.

**Edge cases.**
- The pizza level limits (`pizzasFor(p) <= 4`, `D_PIZZA`) also apply at tier 2 on pizza screens.
- `sub()` recursion (`return sub(kind, borrow, d)`) must also respect the tier.
- The exam date `MATH_EXAM` (20.11.26) has passed; `daysToExam()` copy must not show negative days.

**Acceptance criteria.**
- Every non-filler distractor has a non-empty tag (asserted over 30,000 generated items).
- Choosing an `add-dens` distractor twice makes the next math session open with the reminder card and 2 addition items.
- Adaptation: a scripted run of misses yields tier-0 items; a run of successes yields tier 2. Stars for the same answers equal today's.

**Tests.**
- Extend `tests/mdata_check.mjs` (tags, skills, tier ranges, invariants per tier).
- Extend `tests/math.py` (scripted wrong picks → reminder card; tier step; screenshots at three sizes).
- `tests/hist_check.mjs` (mx counting and clearing).

**Effort:** Medium.

---

## G5. Practice is blocked by topic: add interleaving

**Why.** Mixing problem types forces the learner to choose the strategy. In a 7th-grade classroom experiment, interleaved practice beat blocked practice on immediate and 30-day tests (Rohrer, Dedrick & Stershic, 2015, *Interleaved practice improves mathematics learning*, Journal of Educational Psychology 107(3), https://doi.org/10.1037/edu0000001).

**Current behavior.**
- English: every level draws from one part (`sling.js` / `listen.js`: `wordsOf(cfg.part)`).
- Math islands are one operation each (`M_ISLANDS` modes `conv`, `add`, `sub`). Only `exam` mixes (`set('exam')`).
- Mixed elsewhere: the mock exam and the runner (7 words + 5 grammar from `xdata.js`).

**Target behavior.**
- The daily review (G1) is interleaved by construction.
- A **"ערבוב"** practice on every island from 2 onward mixes due and weak items from all open islands.
- Math: a mixed set across conv/add/sub, with a **strategy-first** step on some items.

**Data model.** None beyond G1/G4.

**Implementation steps.**
1. **English:** `sling.js start(host, cfg, api)` accepts `cfg.parts` (an array). `pool = cfg.parts ? WORDS.filter(w => cfg.parts.includes(w.p)) : wordsOf(cfg.part)`. Distractors are drawn from the same island as the target word, so wrong options stay plausible.
2. **Don't change `ISLANDS` / `M_ISLANDS` levels or `MAX_STARS` (66) / `M_MAX` (33).** Energy thresholds (`docs/features/energy-math.md`, `world_data.js ENERGY`), the teacher's "stars out of 66" and `tests/world.py` depend on them. Add "ערבוב" as an **unstarred** button on the island screen (as `extra.js` adds buttons). It earns per-answer points (G3) and history, no stars.
3. **Math:** `mdata.js set('mix', n, openModes)`: a round-robin of `m2i`/`i2m`/`add`/`sub` from the opened islands, never 2 of the same skill in a row. For `sub` and `add` items in mix mode, add a one-tap **strategy question** before the answer:
   - **"צריך כאן לפרוט שלם?"** (sub) or **"יוצא כאן עוד שלם?"** (add), כן / לא;
   - the answer is `p.borrow` / `p.carry`;
   - wrong → a short `why`, then continue to the computation.
4. Suggested mix: 6 items, at most 2 strategy prompts per set.

**UI/UX.**
- Button: **"ערבוב · כל מה שלמדנו"**.
- Strategy prompt: two big buttons, no timer.
- Copy when all items are mastered: **"הכול חזק! נחזור לזה בעוד כמה ימים"**.

**Edge cases.**
- Only one island open: hide "ערבוב".
- Bonus island 6 (months/numbers, parts 6–7): include it only if open. Distractors for numbers stay numbers, months stay months.

**Acceptance criteria.**
- In mix mode, no 3 consecutive items share a part or a skill.
- Totals of stars and `MAX_STARS`/`M_MAX` are unchanged (assert).
- The strategy prompt answer matches `carry`/`borrow` for 30,000 generated items.

**Tests.**
- `tests/mdata_check.mjs` (mix ordering, strategy truth).
- Extend `tests/play.py` and `tests/math.py` (the mix button and flow).
- `tests/world.py` stays green (no star change).

**Effort:** Low.

---

## G6. The teacher can't see what the class misunderstands

**Why.** Formative assessment, where evidence of learning is used to adapt teaching, is one of the strongest classroom levers in Black & Wiliam's review (Black & Wiliam, 1998, *Assessment and classroom learning*, Assessment in Education 5(1), https://doi.org/10.1080/0969595980050102).

**Current behavior.**
- Sheet teacher screen (`main.js` `#teacher`, data from `Code.gs` `teacher`): per pupil, stars out of 66, levels, words, a red tag at ≥30% wrong or after 3 idle days, hardest words from `st`, and the mock exam (`mockOf`).
- Supabase teacher (`teacher.html` + `js/teacher.js`): `teacher_view` (points, answers, error_pct, stars) and `teacher_items` (hardest items: `item_key`, tries, wrong).
- README: *"the teacher screen still shows English only"*. `teacher.js` has no math at all.

**Target behavior.**
- A **class summary card** at the top:
  - "Common mistakes this week": tag → number of pupils, in Hebrew, e.g. **"מחברים גם את המכנים: 9 תלמידים"**;
  - **"5 המילים שהכי נשכחות"**: items with the most box drops;
  - **"מוכנים לחזרה היום"**: the count of pupils with due items.
- Per pupil: math stars, mastered skills, top misconception.

**Data model.**
- `pack().k` gains `mx`: the top 3 tags `[[tag, count], …]`, `mastered`, and `m7`.
- The `k` summary keeps teacher reads cheap and avoids parsing full history server-side.

**Implementation steps.**
1. **Sheet:** in `Code.gs`, the teacher action returns, per pupil, the `k.mx` / `k.mastered` it reads from the state cell, with the same defensive parsing as `mockOf()` (`nv()`, clamps, try/catch → null). The client aggregates per class. **Benji must paste and redeploy `Code.gs`.**
2. **Supabase:** a new migration with a view `teacher_skills` (`security_barrier`, `where app.teaches(p.class_id)`, same pattern as `teacher_view` in `0006`). It reads `progress.state -> 'k' -> 'mx'` with `app.safe_int` clamps and returns per pupil `(pupil_id, tag, count)`, plus a class aggregate. Grant it to `authenticated`, as the existing teacher views are.
3. `js/teacher.js` and the Sheet teacher screen: render the card. Map tag → Hebrew label from one table shared with `mdata.js` (`TAG_RULE`).
4. Each line gets a "what to do" hint for the teacher, e.g. `add-dens` → "כדאי להדגים בפיצה: חלקים באותו גודל, המכנה לא משתנה". The text is flagged for the teacher's review.

**UI/UX.** Teacher-facing, compact, printable. No ranking of pupils by misconceptions. List pupil names only inside an expandable row.

**Edge cases.**
- Pupil-written JSON is untrusted: clamp every number and drop unknown tags (allow-list).
- A pupil with no math yet: show "—".

**Acceptance criteria.**
- The teacher sees the math summary in both modes.
- Unknown or garbage tags in a record are ignored without breaking the screen.
- No data from another class is visible (RLS test).

**Tests.**
- Extend `tests/teacher.py`, `tests/teacher_mock.py`, `tests/teacher_check.mjs`.
- `tests/mock.js` unit for `Code.gs`.
- `tests/db.py` for the view's RLS.

**Effort:** Medium.

---

## G7. Fractions are procedural only: add magnitude (number line, comparison, estimation)

**Why.** The U.S. practice guide recommends helping students see fractions as numbers with magnitudes, using number lines as a central representation (Siegler et al., 2010, *Developing Effective Fractions Instruction for Kindergarten Through 8th Grade*, IES Practice Guide NCEE 2010-4039, https://ies.ed.gov/ncee/wwc/PracticeGuide/15). An intervention for at-risk 4th graders built on the number line beat a part-whole and procedures control, and gains in number-line accuracy mediated the effect (Fuchs et al., 2013, *Improving at-risk learners' understanding of fractions*, Journal of Educational Psychology 105(3), https://doi.org/10.1037/a0032446).

**Current behavior.**
- The area model exists: the pizza table (`math.js` + `mui.js pizza()`).
- All items are same-denominator operations and conversions (`mdata.js`, matching the teacher's notice for the 20.11 exam).
- There is no placement, comparison or estimation task, so the "bigger denominator = bigger fraction" belief is never tested.

**Target behavior.** New math item kinds, first as unstarred practice inside "ערבוב" and the daily review, later as a level if the teacher approves:
1. **Place on the line:** drag a marker on a 0..N line (N = ⌈value⌉+1, ticks every 1/d) to show `2 3/4` or `11/4`. It snaps to ticks.
2. **Estimate first** (on some sheet items): before computing, **"התוצאה גדולה מ־2 או קטנה מ־2?"**.
3. **Compare** (needs teacher approval of scope): two fractions with the same numerator and different denominators, or the same denominator. Distractor tag `bigger-den`. Also usable as runner gates later.

**Data model.**
- Skill keys `m:line-imp`, `m:line-mixed`, `m:est`, `m:cmp-same-d`, `m:cmp-same-n`.
- Tags: `bigger-den`, `line-count-ticks` (counted ticks from 1 instead of 0), `line-whole-off`.

**Implementation steps.**
1. `mdata.js`: generators `line(d, form)`, `est(item)` (wraps an add/sub item; the answer is `top(ans)/d > k`), and `cmp(kind)`. Each carries `steps` (Hebrew worked explanation) and tagged distractors, like the rest.
2. A new UI module `js/mline.js`:
   - an SVG line, pointer-drag marker, snapping, keyboard arrows for accessibility, RTL-safe (the line itself stays left-to-right, 0 on the left, as in Israeli math books; confirm with the teacher);
   - feedback shows the correct point and counts the parts aloud in text: **"כל שלם מחולק ל־4 חלקים. סופרים 11 חלקים מה־0"**.
3. Tolerance: an exact tick (it snaps). A wrong tick next to the target counts as "close": **"קרוב! עוד חלק אחד"**, and it is not first-try.
4. Wire it into "ערבוב" and the daily review behind `?learn=1`. A starred level comes later (it changes `M_MAX`; see G5 note 2).

**UI/UX.** Large touch targets (ticks ≥ 24px apart; reduce N or d if the screen is narrow, 360px). Pizza ↔ line link: after placing, show the same value as pizzas for one second (calm display: static).

**Edge cases.**
- d=12 on 360px with N=5 is too dense. Cap the value range or zoom to the relevant whole.
- Comparison of unlike denominators may be beyond the unit. **Ask the teacher before shipping `cmp`** (CLAUDE.md: the teacher's material is the source of truth).

**Acceptance criteria.**
- The marker lands on the exact tick at five phone sizes.
- Keyboard and screen-reader labels work.
- A generator check covers 30,000 items (answer in range, distractors distinct).
- The teacher has approved the item list (record it in a doc).

**Tests.**
- Extend `tests/mdata_check.mjs`.
- New `tests/mline.py` (drag at phone sizes, snapping, RTL page with LTR line, screenshots).

**Effort:** Medium.

---

## 4. Open questions for Benji

1. **Leitner intervals:** the suggestion is `[0,1,3,7,14,30]` days, wrong = 2 boxes down. Gentler (wrong = 1 down) or stricter (wrong = back to 0)?
2. **Daily review length:** 10 items / about 5 min (suggested)? Or should it adapt to how many are due?
3. **Rollout:** start recording history (`?hist=1`, no UI) for **everyone now**, so data exists when the UI ships? This changes the saved record for all pupils, but with no visible change.
4. **Point values:** due/weak bonus +5, mastered-same-day = 2 (suggested)? Apply on the Sheet only, or also server-side in Supabase (migration 0015)?
5. **Board:** keep the ranking (weekly), add the personal strip and class goal (recommended)? Or replace the ranking with the class goal plus personal best only? What weekly class goal number?
6. **Mastery gating:** soft suggestions only (recommended for v1), or lock the math exam island until the key skills are mastered?
7. **Phrases and numbers in recall:** word tiles, or keep them choice-only with a lower mastery ceiling?
8. **Tier-0 items** (adaptive step-down): count fully toward stars, or count but cap the level at 2 stars (like the hint rule)?
9. **Curriculum scope for G7** (comparison of unlike denominators, number line up to 5): check with the teacher.
10. **Teacher card:** show pupil names under each misconception, or numbers only on the main view?

## 5. Sources (all real; verify links when citing in UI or docs)

- Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. (2006). Distributed practice in verbal recall tasks: A review and quantitative synthesis. *Psychological Bulletin, 132*(3). https://doi.org/10.1037/0033-2909.132.3.354
- Karpicke, J. D., & Roediger, H. L. (2008). The critical importance of retrieval for learning. *Science, 319*(5865). https://doi.org/10.1126/science.1152408
- Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning. *Psychological Science, 17*(3). https://doi.org/10.1111/j.1467-9280.2006.01693.x
- Slamecka, N. J., & Graf, P. (1978). The generation effect: Delineation of a phenomenon. *JEP: Human Learning and Memory, 4*(6). https://doi.org/10.1037/0278-7393.4.6.592
- Hanus, M. D., & Fox, J. (2015). Assessing the effects of gamification in the classroom. *Computers & Education, 80*. https://doi.org/10.1016/j.compedu.2014.08.019
- Deci, E. L., Koestner, R., & Ryan, R. M. (1999). A meta-analytic review of experiments examining the effects of extrinsic rewards on intrinsic motivation. *Psychological Bulletin, 125*(6). https://doi.org/10.1037/0033-2909.125.6.627
- Kulik, C.-L. C., Kulik, J. A., & Bangert-Drowns, R. L. (1990). Effectiveness of mastery learning programs: A meta-analysis. *Review of Educational Research, 60*(2). https://doi.org/10.3102/00346543060002265
- Hattie, J., & Timperley, H. (2007). The power of feedback. *Review of Educational Research, 77*(1). https://doi.org/10.3102/003465430298487
- Rohrer, D., Dedrick, R. F., & Stershic, S. (2015). Interleaved practice improves mathematics learning. *Journal of Educational Psychology, 107*(3). https://doi.org/10.1037/edu0000001
- Black, P., & Wiliam, D. (1998). Assessment and classroom learning. *Assessment in Education, 5*(1). https://doi.org/10.1080/0969595980050102
- Siegler, R., et al. (2010). *Developing Effective Fractions Instruction for Kindergarten Through 8th Grade* (NCEE 2010-4039). IES / What Works Clearinghouse. https://ies.ed.gov/ncee/wwc/PracticeGuide/15
- Fuchs, L. S., Schumacher, R. F., Long, J., Namkung, J., Hamlett, C. L., Cirino, P. T., Jordan, N. C., Siegler, R., Gersten, R., & Changas, P. (2013). Improving at-risk learners' understanding of fractions. *Journal of Educational Psychology, 105*(3). https://doi.org/10.1037/a0032446
