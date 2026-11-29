# The learning track: the lead's decisions (2026-11-29)

The owner asked for an outside review of the learning experience (docs/LEARNING_BRIEF.md, kept as it was received) and
for one role that owns it (`.claude/agents/learning-designer.md`). The lead checked the review's claims about the code
(`pack()` has no `S.r`, `mark()` and `weakest()` have no dates, the Sheet refuses a record over 30,000 characters) and
they are right. This page says what we take from it, in what order, and where we differ. Where this page and the
brief disagree, this page wins.

## What we take as it is

- **G1, the per-item history `S.h`**, is the foundation and comes first: boxes, last day, due day, days answered
  right; the migration from old records; `merge()` monotone and order-independent; pruning and the size test; old
  cached JS that saves a record without `h` must not erase it for good.
- **G2, recall for mastery**: choice answers lift a word to box 2 at most; box 3 needs the child to build the word.
- **G4, part one: tags on the fraction distractors and the per-skill record.** The tags are what make the mistake
  memory and the teacher's view possible.
- **G5, "ערבוב"**: an unstarred mixed practice. Star totals (66 and 33) do not change.
- The global constraints of the brief (section 2), all of them.

## Where we differ

1. **Nothing is recorded for the live class yet.** The brief suggests switching `?hist=1` on for everyone early. The
   saved record of the live class is the owner's to decide ("anything that touches the live class data"). History is
   recorded only on devices given the switch (the owner, the Trial class) until the owner says otherwise; the lead asks
   him once PR-A and PR-B have run clean on Trial for a few days.
2. **No `backend/Code.gs` changes in this track.** Each one needs the owner to paste and redeploy by hand, and the
   Sheet is being replaced. The class goal (G3) and the teacher's summary (G6) are built for Supabase only; the Sheet
   screens stay as they are.
3. **Points and the board (G3) come last, and only with the owner's yes.** Changing what earns points in the middle of
   the class's weeks is a change the class feels. The weekly boards stay (the owner decided them); the study against
   leaderboards was on university students. The personal strip ("השבוע שלך") can come earlier because it changes
   nobody's points.
4. **Adaptive difficulty (G4, part two) waits for data.** Tags and the reminder card first; stepping tiers up and down
   inside a level only after we have seen real `mx` counts from Trial, because it changes how a level feels and
   interacts with the star rule.
5. **The number line and comparisons (G7) wait for the teacher.** Comparing unlike denominators may be outside the
   unit. Nothing of G7 is built before the owner has her answer.
6. **The device's calendar day** is used for `dayNo()` as the brief says, but the Supabase points rule keeps the
   Jerusalem day it has. The two are never compared.

## Defaults the lead chose for the brief's open questions

The owner can change any of them; they live in one table in `js/hist.js`.

| # | Question | Default |
|---|---|---|
| 1 | Intervals | `[0,1,3,7,14,30]` days; a wrong answer goes 2 boxes down, never below 0 |
| 2 | Daily review | at most 10 items, about 5 minutes; fewer when fewer are due |
| 3 | Recording for everyone | no; switch only (see "Where we differ", 1) |
| 4 | Point values | unchanged for now (see 3) |
| 5 | Board | ranking stays weekly; add the personal strip; the class goal with G3 |
| 6 | Gating by mastery | soft suggestions only, no island locked by mastery |
| 7 | Phrases and numbers in recall | choice-only at first, with the box-2 ceiling; word tiles later |
| 8 | Tier-0 items | decided with adaptive difficulty, later |
| 9 | Scope of G7 | the teacher's answer first |
| 10 | Teacher card | numbers on the main view, names only inside an opened row |

## Order of work

1. **PR-A**: `js/hist.js`, the `S.h` model, migration, `mergeHist`, pruning, `tests/hist_check.mjs`, the cache-mix
   case. Behind `?hist=1`. With the switch off `pack()` is byte-identical to today.
2. **PR-B**: every answer site calls `recordAnswer()` (islands, trainer, Beach Run, mock exam, math levels with skill
   keys and distractor tags).
3. **PR-C**: "החזרה של היום" (`js/review.js`, `?learn=1`), entered from the hub's tag and the map; `weakest()` due-aware.
4. **PR-D**: scored recall (the letter tiles of `scramble.js`), and the choice ceiling.
5. **PR-E**: the reminder card for a remembered fraction mistake, and the skill chips on the math island.
6. **PR-F**: "ערבוב".
7. Later, each with its own decision: the teacher's summary in Supabase (G6), points and the class goal (G3), adaptive
   tiers, the number line (G7).

## How it meets what is already built

- The hub's tag ("המיקוד להיום") becomes the door to the daily review when `?learn=1` is on.
- The walker on the island path and the energy bar keep their rules; later, mastery (not a first right answer) can be
  what moves them, as a separate decision.
- Every new screen uses the shared header, back and move of docs/UI_AUDIT.md.
