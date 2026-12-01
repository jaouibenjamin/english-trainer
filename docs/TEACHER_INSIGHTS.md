# Teacher insights: what to strengthen, and a level for it (DESIGN, for the owner and the lead)

The owner's direction (2026-11-30): as pupils play, the teacher sees, per subject, "looking back two weeks, these
pupils need strengthening in these topics", and the system suggests a level for a group of them that she can send to
our team (the content engine, `docs/CONTENT_ENGINE.md`, PR #234). Nothing here is built. Where this page says
**(assumed)**, the code does not show it yet. Every number below is a design choice, not a research result; they live
in one table (section 6).

## 1. What the teacher sees

On `teacher.html`, a tab "מה כדאי לחזק", per subject (English first, then fractions), over a window of **14 days**
(she can pick 7 or 28).

- **The class view: topics, with numbers only.** One row per topic: how many pupils "could use more practice", how
  many are fine, how many have "not enough practice yet to tell". No names on this view (LEARNING.md default 10).
- **An opened row: the pupils, alphabetical**, each with the 2 to 4 items of that topic that kept going wrong.
- **A pupil's page:** her topics with a status each, and "getting stronger" where it applies.

**Topics.** English: the unit's part (`items.skill`, today `part-1`... in `supabase/seed/catalog.sql`), and inside it
the word. Fractions: the 14 skills of `js/review.js` (`m:add-mf-c`, `m:sub-mm-b`...) grouped under their island
(conversion, adding, subtracting), with the remembered kind of mistake (`S.h.mx`, e.g. `add-dens`) as "the common slip".

**Where the numbers come from (data we keep today).**
- English: `public.answers` (raw) and `public.answer_daily` (the roll-up) give, per pupil, day and word, tries and
  first-try answers. `teacher_items` (0002) already joins the two, so the window works whatever `raw_days` is.
  Caveat from the code: these events are rebuilt from the record's word counters (`events()` in `js/api.js`), so only
  word answers are there; the mock exam, Beach Run and reading are not per item.
- Fractions (1b, migration 0021): the 14 skills are `math` items (item key the skill, `skill` its island: `conv`, `add`,
  `sub`). `events()` sends a skill's answers out of `S.h` (`m:<skill>`: its n and wrong), so **only devices that record a
  history send them** (`?hist=1`; nothing is switched on for the class). `record_events` counts them per pupil, day and
  skill straight into `answer_daily`: no points, none of the words' caps (their own cap of `max_rows_day` a day,
  counted on the day they arrive; past it they raise `daycap`, the same flag as the words' row cap, so a `daycap` in
  her flag count can come from either), and
  not in `pupil_totals` (the teacher table's answers and error % stay the words'; `totals_check` and the yearly fold
  leave them out). `teacher_insights('math')`
  gives the islands as topics with `slip`: the pupil's most frequent mistake tag of that island seen in the window
  (`S.h.mx` in the record), only among the tags the game writes (`app.math_tags()`, compared with `js/mdata.js` by
  `tests/db.py`; a new tag needs a migration). "Enough practice" never asks for more different items than the topic
  has (this also applies to English parts with fewer than 4 words).
  Known gaps, by design: answers are never counted twice, but some can go uncounted. When two devices' histories are
  joined, the entry with the later day wins whole, so a device's `n` can go down and its next answers go unsent until
  it passes the old count (a right answer may then be sent as wrong). Answers past `n` = 999 (`CAP` in `js/hist.js`)
  are not sent.
- The learning history `S.h` (box, days answered right) when the record has one (`progress.state -> 'h'`): used as a
  second signal, never as the only one, since only switched devices record it.

**"Could use more practice" (per pupil and topic), computed in the window:**
1. **Enough evidence first**: at least 8 answers on at least 4 different items of the topic, on at least 2 different
   days. Otherwise the status is **"not enough practice yet"**, never weak. A child who was away three weeks is
   "not enough practice yet" for the topics of those weeks, and keeps everything she had before.
2. Then **any one of**: first-try rate under 60%; or 3 or more items that "keep coming back" (not right at the first
   try on 2 or more different days in the window); or (when `S.h` is there) 3 or more items answered 3+ times and
   still in box 0 or 1.
3. **"Getting stronger"**: the first-try rate of the second week is at least 15 points above the first week's, or an
   item reached box 3 in the window. Shown even when the topic still "could use more practice".
4. **Class level**: a topic is "worth a lesson" when at least 3 pupils and at least 30% of those with enough evidence
   could use more practice on it. Topics are ordered by that count, most first; pupils are never ordered.

## 2. The wording

- Words: "כדאי לחזק" (could use more practice), "בדרך הנכונה", "מתחזק/ת", "עוד אין מספיק תרגול כדי לדעת". Never
  חלש/ה, נכשל/ה, a grade, a rank, "the bottom", or a colour that reads as red/fail.
- No per-pupil percentage on the class view; inside a pupil's page, "6 of 10 right at the first try" in plain words.
- **Shown to the teacher only.** Nothing of it reaches the game, a pupil, a parent, the boards or the hub. No class
  average and **no comparison between classes**, grades or teachers on this page.
- Under the tab, one line: "תמונה של התרגול במשחק, לא ציון. ילד שתרגל מעט עוד לא נמדד."

## 3. "Suggest a tailored level"

On a topic row that is "worth a lesson" (or chosen by her), a button "הציעו לי שלב". The suggestion shows:
- **Subject and topic**, and **the items**: the 6 to 12 items of that topic with the most non-first-try answers in
  the group, taken only from what the class has (the teacher's words and translations; for fractions, the skills and
  their slips). Nothing we write.
- **The group**: the pupils who could use more practice on it, by the name already stored (first name and surname
  initial). 2 to 8 pupils; when more than half the class qualifies, it suggests the whole class and lists no group.
- **The kind and the plan**: words: meaning by choice, then spelling on letter tiles (recall); fractions: new
  exercises of those skills, the slip's explanation, the worked steps on a second wrong.

She can remove items or pupils, then:
- **"Make it from our words" (phase 2, no building):** when every item already exists in the game, the level is
  assembled from existing keys as a content-engine level (`kind:'words'` or `'fractions'`, `ours:false`). It still
  passes her preview and the owner's release.
- **"Send to the team" (phase 3):** a content-engine request with no files: `source:'insight'`, subject, topic, the
  item keys, the kind, her note. **The request carries no pupil names or ids**; the builder token reads no pupil data
  (CONTENT_ENGINE section 2). The group is attached only at release, by the teacher, on `teacher.html`. Anything the
  team writes (sentences with the words) uses only the unit's vocabulary, is `ours`, and goes to
  `docs/TEACHER_REVIEW.md`.

**The learning question.** What is practised: the group's own missed items, choice then recall. How the game knows it
was learned: answers write the same keys (`w:<word>`, `m:<skill>`), so mastery is the existing rule (box 3, right on
2 different days, words only by recall). When it comes back: the daily review at 1, 3, 7, 14, 30 days, as any item.
The reward: the level's stars and points by the existing rules; no extra for being in the group, nothing for
repeating what is known. For the child it is just a level on the hub, titled by its topic, never "חיזוק"; classmates
cannot see who has it. Two weeks later the teacher sees the same topic again: "getting stronger" is the measure.

## 4. Data and privacy

- **Computed in the database, for her class only**: one security-definer function `teacher_insights(subject, days)`
  that filters by `app.teaches(class)` (0002), as `teacher_view` does. A pupil, another teacher or another class gets
  nothing; `tests/db.py` proves it, as for `teacher_items`.
- **No new personal data, nothing stored**: computed on read from `answers`, `answer_daily`, `items` and the record.
  The only new stored link is the group of a released level (existing pupil ids), deleted with the release.
- History keys are content keys; thresholds and code are in the repo, data never. Test pupils are invented names.
- **Subject teachers**: `app.reads_subject` (PHASE4 4B) is not built and, as designed, gives no raw answers. Giving a
  subject teacher this tab for her subject is an addition to 4B for the owner to decide. Until then: home-class
  teacher only.

## 5. Phases (engineer days, each about two review rounds; all at the sensitive level: `supabase/`)

| # | Slice | Depends on | Days |
|---|---|---|---|
| 1 | **English words, read-only.** `teacher_insights` for `en` (topics = unit parts, words inside), the tab on `teacher.html` behind `?ins=1`, the thresholds as settings, RLS and threshold tests, security review | the class on Supabase (until then the Trial class); nothing from the content engine | **3 to 4** |
| 1b | **Fractions skills.** Seed the 14 skills as `math` items (skill = key), `events()` sends a skill's answers from the `S.h` counters, the slip from `mx` | `S.h` recorded for the class (the owner's yes, LEARNING.md "Where we differ" 1); `js/api.js` is sensitive | 2 to 3 |
| 2 | **The suggestion, assembled from existing items**, released to a group | content engine phase 0 (level format, loader, hub card) and its releases with a new `group` scope | 4 to 5 |
| 3 | **"Send to the team"**: an insight becomes a request | content engine phase 1 (requests, builder) | 2 |
| 4 | Subject teachers; science and Hebrew as their games report items | PHASE4 4B step 9; each subject's game | per subject |

Phase 1 is about a week and a half on the calendar with reviews; 1 and 1b together about two and a half.

## 6. The numbers (design choices; the owner or the teacher may change any)

| Setting | Default |
|---|---|
| Window | 14 days (7 or 28 on request) |
| Enough evidence, per pupil and topic | 8 answers, 4 items, 2 days |
| Could use more practice | first-try rate < 60%, or 3+ items wrong on 2+ days, or 3+ items in box 0-1 after 3+ answers |
| Getting stronger | +15 points week over week, or an item reaching box 3 |
| Worth a lesson (class) | 3+ pupils and 30%+ of those with enough evidence |
| Suggested group / items | 2 to 8 pupils (more than half: whole class); 6 to 12 items |

## Open for the owner (and the teacher)
1. Recording `S.h` for the class (needed for fractions and for the boxes).
2. Whether subject teachers get this tab (an addition to PHASE4 4B).
3. Whether the teacher, not only the owner, may release an assembled level to her group.
