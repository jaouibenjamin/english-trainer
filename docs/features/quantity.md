# The quantity island: "השבר כחלק מכמות" (`?part=1`)

Made 2026-12-15 for the class's math test on Sunday 20.12. Teacher's note: workbook שבילים פלוס 13, fractions chapter, pages
78 to 94. We do not have the pages, so **every exercise and word problem is ours** and is listed for her review in
`docs/TEACHER_REVIEW.md` (section 11, rows 257 to 268).

## The switch

`?part=1` turns it on for this device and remembers it (localStorage `wi_part`); `?part=0` turns it off and forgets it.
Off (the live class): `js/mdata.js` adds nothing, no file of the island is requested, nothing is written to storage,
the math map, `M_MAX` (33) and every total are as before. On: a fifth island, "אי הכמויות", always open (`need:0`), with
three levels of 3 stars each, so `M_MAX` is 42 and the hub's math "X/Y" counts them (`js/avatar.js` energy reads `M_MAX` too).
Stars live in `S.m.st` under `5-qpart`, `5-qwhole`, `5-qword` like every other level; with the switch off they are kept, not counted.

## What is in it

| level | content | items |
|---|---|---|
| `qpart` חלק מכמות | `1/d` of N (3), then `n/d` of N (3) | 6 |
| `qwhole` מוצאים את השלם | "`1/d` of a number is b" (4), "`n/d` of a number is b" (2) | 6 |
| `qword` בעיות מילוליות | one step (2), a part and what is left (2), the whole from a part (2) | 6 |

Answers are whole numbers, typed on the keypad. Numbers: N at most 100 (`1/d`) or 120 (`n/d`), word problems at least 20.
`n/d` is always in simplest form. No names, no brands. Generators: `js/mqdata.js`, checked by `tests/mqty_check.mjs`.

## How a level behaves (`js/mqty.js`)

Wrong once: a known slip names itself ("מצאתם חלק אחד בלבד (6). צריך 3 חלקים"), else the first step as a hint (never the
answer). Wrong twice: the worked solution ("32 ÷ 4 = 8, ואז 8 × 3 = 24"), then on. An exercise with a miss comes back once at
the end of the level with new numbers (at most 3 per level) and does not count for the stars. Stars as everywhere:
`starsFor(first, 6, hint)`. The code of the island is fetched only when a level is played (`import()` in `js/math.js`).

## Known limits

- With the Supabase backend, a level event for a level the server does not know is flagged ("items") and ignored, and the
  skills `m:q-*` are not in `supabase/seed/catalog.sql`. The live class is on the Sheet, which stores the record as is.
  Before the island is shown on a Supabase device the catalog and the levels table need rows (sensitive level).
- The island's art is the English world's island 5 picture (a flower stall and a gift), and its background `sling2`.
- The daily review (`?learn=1`) does not pick these skills yet (`js/review.js` SKILLS).
- Teacher insights name the skills by their keys until `js/teacher.js` gets names for them.
