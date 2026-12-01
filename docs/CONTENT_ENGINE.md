# The content engine: this week's material becomes this week's level (DESIGN, for the owner and the lead)

The owner's direction (2026-11-30): a teacher signs in, drops the week's material, our agents build a level from it,
and the whole grade plays it that week. Scope: Ofek school, grades ד׳, ה׳ and ו׳, 4 classes each: about 12 classes,
420 pupils and 12 or more teachers (א׳ to ג׳ later). This page is the design and the order of work. The detailed rules for the inbox, the file checks, the
tables and release are already written in `docs/PHASE4.md` section C; this page builds on them and says only what is
new or changed. Nothing here is built yet.

## 1. The flow, end to end

```
teacher.html: upload (grade, subject, week, 1-5 files) -> private bucket, checked copy
   -> builder agent (a scheduled cloud session) -> level DATA + a pull request in the owner's private repo
   -> lead reviews against the pages -> level uploaded as a version (not live)
   -> teacher previews it on teacher.html in the real game screen, confirms her words (or asks for a fix)
   -> owner releases it to a grade (or class), opening on a day -> pupils' game shows "this week" on next start
```

- **Upload.** On `teacher.html`, the request form of PHASE4 C: grade or class she teaches, subject, the week, pages,
  a note, 0 to 5 files. **PDF, JPEG, PNG**, 10 MB each. Word: "Save as PDF" (one tap in Word) for now; a `.docx`
  is converted to text in the builder's container in phase 3 (never opened in Office; `.docm` refused).
- **Storage.** A private Supabase bucket (free plan: 1 GB): `request-upload` gives signed upload URLs,
  `request-submit` checks a copy by its bytes and sha256 (PHASE4 C, "How a file is handled"). Caps: 5 requests a day,
  20 a month per teacher; a brake at 600 MB. Files are deleted 30 days after the request closes. Expected use: a few
  MB a week for the whole school.
- **What is produced: a level as data, never code**, for the kinds the game already plays (section 5). Each item keeps
  its source page and an `ours` flag; the database validates it (characters, lengths, at most 60 items).
- **Review and approval, three gates before a child sees anything:** the lead's review of the level PR against the
  pages; the teacher's preview and "המילים שלי נכונות" on `teacher.html`; the owner's release. Later, once a teacher
  has had a few clean weeks, the owner can let her release to her own class herself (one setting per teacher).
- **Publish per grade and week.** `content_releases` (PHASE4 C) with scope = grade or class, `opens_on` = the week's
  first day. The game asks `my_levels()` at start-up; a new release shows as a card on the hub, "המילים של השבוע".
  Withdraw is one tap and takes effect at the next start-up; answers and points on it stay.

## 2. Who runs the agents (decided by the owner: our own sessions, free)

**A scheduled task in the owner's Claude account starts a fresh team session each school day** (e.g. 17:31 Sun-Thu).
It asks Supabase for new checked requests, builds each level, opens a pull request with the level data in the owner's
private content repository, and marks the request `building`. No Claude API, no bill: it uses the owner's existing
plan (one short session a day). Latency: up to a day, plus the reviews; material sent on Sunday plays on Monday or
Tuesday.

- **One narrow builder token**, saved as a network secret of that session's environment: the proxy adds it, the
  session never sees it. It can call only `builder_next()` (the next checked request and a 5-minute signed read URL
  of its files) and `builder_attach(request, pr_url)`. It reads no pupil data and cannot write levels or releases.
- **The file may carry text aimed at the agent.** The session holds no other key, cannot merge, and has only the
  private content repository attached; its only output is level data that still passes the three gates of section 1.
- This replaces one line of PHASE4 C (the owner downloading each file by hand) and needs the security review.

## 3. What must change first: content as data, per grade and week

Today the units are code: `js/data.js` holds the word lists (`RAW`, `PARTS`) and the islands; `js/xdata.js` the mock;
`js/mdata.js` the fractions. The engine needs content the game loads at run time:

- **A level format** (JSON, versioned): `{v:1, kind:'words'|'sentences'|'fractions', grade, subject, week, title,
  items:[{id, en, he, sentence?, src:'p.12', ours:false}]}`, checked by one schema used in the builder, in the
  database and in the game.
- **Tables** as PHASE4 C: `content_levels`, `content_level_versions` (immutable once released), `content_releases`,
  plus a row in `public.levels` and `public.items` per version so answers, stars and points count as today.
- **The game:** a loader for released levels (cached by version), the "this week" card on the hub, and the existing
  level screens fed from data instead of `data.js`. Text from a level is always set with `textContent`.
- **The built-in units stay as they are** (hand-curated, with their recorded voice), so nothing the class has now
  changes.

## 4. Capacity on the free plan (12 classes, 420 pupils), from the code

| Limit (free plan) | What uses it, from the code | 420 pupils, a month of school | First hit? |
|---|---|---|---|
| **Database 500 MB** (our brake 350 MB, `backend_health` warns) | Raw answers kept `raw_days` = 14 (set at setup; the numbers in this row were worked out at 30): about 12 MB a class (PHASE4 "Growth"); then `answer_daily`, folded into `pupil_carry` after `daily_days` = 60 (set at setup; 120 by default, `0010`): about 12 MB a class; item history deleted when the school year ends (`year_end_delete`, `0010`), so it does not grow year on year; each pupil's record (≤ 40,000 characters, `0001`): about 17 MB for 420; the content tables, a few MB a year; the save churn of PHASE4 "Growth", tens of MB on a bad day | about 24 MB a class: **about 290 MB for 12 classes, plus records and churn: 310 to 340 MB** | **Yes, first**: at the brake at about 12 classes |
| Edge Function calls 500,000 a month | Only sign-in and its kin go through functions (`js/api.js` `fn()`: `pupil-register`, `pupil-login`, `pupil-recover`; `teacher-reset`). Saves, the board and the record are database calls (`save_progress`, `record_events`, `grade_board`), which are not function calls. Pupils stay signed in; the hourly token refresh goes to Auth, not to a function | a registration each, then a few sign-ins a month each: **under 5,000** | no (1%) |
| Auth monthly active users 50,000 | every pupil and teacher is an Auth user (`0013`, `0014`) | **about 435** | no (1%) |
| File storage 1 GB | uploads only (the game's art is on GitHub Pages); 30-day retention; brake at 600 MB | 12 teachers × 2 requests a week × 2 files × 2 MB, kept about a month: **about 400 MB at the peak**, flat over the year | no; the brake refuses uploads first |
| Egress 5 GB a month | the record read at start-up (≤ 40 KB), small answers to saves and events, the board, a level download (5 to 20 KB once per version), token refreshes, upload reads | at most about 150 KB a pupil a school day: **about 1.4 GB** at the worst | no |

**What we do before the database limit is reached (free only, never a raised cap):**
1. **Before the grade's classes move** (two settings, no code; done: `tools/supabase_setup.py` sets them): `raw_days`
   14 instead of 30 and `daily_days` 60 instead of 120. That takes 12 classes to about **140 MB, plus records and churn about 200 MB**, well under the
   brake. What the game and the teacher need (weak items, totals) is kept in `answer_daily`, `pupil_carry` and the
   learning history inside each record.
2. The auth clean-up of PHASE4 (old `auth.audit_log_entries`) in the nightly maintenance.
3. Measured on the rehearsal and QA classes first: the save churn and the auth tables' size per pupil.
4. If it is still not enough: stop and tell the owner. A second free project per grade is the free way out (not a
   paid plan).

## 5. Privacy and safety

- **No pupil data in.** The upload screen says: blank pages only, no names, no photos of children, no handwriting.
- **The builder checks every page image** before using it: a page with a child's name, handwriting or a face is not
  used; the request is declined with the reason ("העמוד מכיל שם של ילד"), and its files are deleted at once.
- **Photos are re-encoded from pixels** (no EXIF, no location) before anything else reads them.
- **Her words, exactly.** Items copy the teacher's words and translations character for character. Anything we write
  (an example sentence, a distractor) uses only the unit's vocabulary, has `ours` set, and is marked in her preview
  for her check (`CLAUDE.md`).
- **Files never in a repository** (`.gitignore`, `tests/secret_guard.py`); the builder session's history holds the
  file until it is archived, on the bucket's 30-day rule.
- **Voice:** a new level has no recorded voice. Its 🔊 is hidden and it plays nothing: never the browser's voice for
  content. Recorded clips (generated preset voices, never clones) come in phase 2, within the owner's credit cap.

## 6. Phases (engineer days; each about two review rounds)

| # | Slice | Who | Days |
|---|---|---|---|
| 0 | Content as data: the level format and its checker, the game's loader and "this week" card, a hand-made level played end to end behind a switch | engineer 1 (client), backend engineer (format) | 4 |
| 1 | **First slice a teacher can use: a word list becomes a vocabulary level for English.** Upload and status on `teacher.html` (engineer 2); bucket, request tables, builder token, `builder_next`/`builder_attach`, `my_levels`, release (backend engineer); the builder's instructions and `tools/level_check.py`; the teacher's preview and confirm; security review | engineer 2, backend engineer, lead | 8 to 10 |
| 2 | Recorded voice for new words (and the listen level); sentence levels (choice cloze, the mock's kind); Fraction Bay worksheets as items of the existing skills | engineer 1, backend engineer, motion designer (voice) | 6 to 8 |
| 3 | Word files; teacher release for her own class; more subjects (Hebrew, science), each a normal feature with its own game kind | all | per subject |

Phase 0 and 1 together are about three weeks of work with reviews, before a teacher sends her first list.

## 7. The learning question, per level kind

| Kind | What is practised | When it comes back |
|---|---|---|
| Words (phase 1) | Meaning by choice (English to Hebrew and back, the sling), then **spelling by recall** (letter tiles) | Every answer writes the history under `w:<english>` (shared with the built-in units, so a word met twice is one item). The daily review brings it back at 1, 3, 7, 14, 30 days; choice alone stops at box 2, so a word is mastered only once spelled. A new week's words enter the review one or two a day as "new". |
| Sentences (phase 2) | Completing the teacher's sentence (choice), word order | `x:t<level>/<item>`; the review brings back the ones missed, the most fragile first. |
| Fraction worksheet (phase 2) | The worksheet's skills, with new numbers each time; the slip's own explanation, the worked steps on a second wrong | By skill (`m:<skill>`), not by item: the review gives a new exercise of a skill that is due. |

## Open for the owner
1. Whether a teacher may later release to her own class herself.
2. The first teacher and subject for phase 1 (English word lists of grade ה׳ is the smallest).
3. The private content repository (free, his account) and the builder's scheduled task (his account).
