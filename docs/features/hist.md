# Learning history (behind a switch, off by default)

Each item a pupil answers (a word `w:goal`, a mock-exam or Beach Run item `x:pic:guitar`, later a fraction skill
`m:<skill>`) gets a small history in the saved record, `S.h`: its Leitner box, the last day it was answered, the day it
is due again, on how many different days it was answered right, and how often it was answered and missed. It is the
base of the daily review, recall for mastery and the fraction-mistake memory (`docs/LEARNING.md`, PR-B to PR-F). The
model, its settings (intervals `[0,1,3,7,14,30]` days, a wrong answer 2 boxes down) and the size limits are in
`js/hist.js`, in one table.

- **The switch:** open the game once with `?hist=1` on a device; `?hist=0` takes it away. Either leaves the address
  at once, so a copied link never switches another device. Only the owner's devices and
  the Trial class get it until the owner says otherwise. The live class's record is not touched.
- **Without the switch** the device loads nothing new, stores nothing new and saves exactly what it saved before
  (`pack()` byte for byte). One exception, on purpose: a record that already has a history (the same pupil plays on a
  second device that has the switch) keeps it on every save, so no device erases it.
- **The first time** (with the switch), the history starts from what the record already knows: words answered before
  start at their knowledge, never above box 2, and the unknown days they were answered on do not count: a word is
  mastered only after right answers on two real days. Beach Run misses start at box 0. The first reviews are spread
  over 5 days. The old fields are never changed.
- **The choice ceiling (PR-D):** picking the right one among 4 is recognising, not remembering. An answer chosen
  among options climbs to box 2 at most (`CHOICE_MAX`); only recall (`mode:'r'`: a typed answer in the mock exam, the
  Fraction Bay exam sheet's keypad, a word spelled on letter tiles in the daily review) climbs past it, so a word is
  mastered (box 3 on two days) only once it was written. A choice never lowers a box recall gave; a wrong answer
  drops 2 boxes either way. Any other or missing mode is a choice.
- **Two devices:** the histories are joined item by item, the same in any order. An old copy of the game (from the
  browser's cache) that saves a record without a history does not erase it: the next save from a device with the
  history puts it back.
- **Size:** all words and skills, the 100 most recently answered exam and runner items, mistake tags of the last 60
  days; entries hold offsets, not dates. The heaviest realistic record with the fullest history is 22,689 characters,
  under the 24,000 the brief asks for (the Sheet takes 30,000). The device keeps the same pruned history it saves. A
  record already heavy without it (many typed mock-exam answers) gets a smaller history so the whole stays under
  28,000: the oldest exam items go first, then the mistake tags; if even words and skills do not fit, the record is
  saved without a history (the device keeps its own).
- **Privacy:** keys are the content's own words (an English word, an item id, a skill), never a pupil's name. Nothing
  new is sent anywhere: the history travels inside the record the game already saves.
- **What records it** (PR-B): a word in the island's sling and listen levels (once per word, right the first time or
  not), every Beach Run gate, the first answer to each mock-exam question (paper and practice), and each Fraction Bay
  exercise (pizza, sling, exam sheet) under its skill, `m:add-mm-c` and the other 13 of the brief's G4; a wrong first
  answer that is a known slip also counts its tag (`add-dens`, `borrow-abs`, ...). Not yet: the story questions, the
  sentence bridge, the extra games and `trainer.html` (its own record has no history: it saves like an old device,
  and the game's next save puts the history back). Nothing is shown yet.

## In js/state.js (the comments live here, so the code the map loads stays light: tests/weight.py)

- `HON`: the switch, read once; `?hist=1` / `?hist=0` also leave the address (`history.replaceState`), so a copied link
  never switches another device (review of #194, S2).
- `hLoad()`: `js/hist.js` is imported only with the switch or once a record with a history is seen. `hPend` keeps the
  histories that came before it did, each with the record (`S`) it is for; `hReady()` joins them, migrates (switch only)
  and trims.
- `hJoin(r.h)` in `merge()`: a record without a history (an old device's save) is nothing, and this device's is kept.
- `hTrim()`: the device keeps the pruned history, the same that is saved; otherwise a device past the kept items
  differs from the server's copy at every pull and saves again each time (S4).
- `pack()`: without a history exactly what it always was; with one, `h` goes before `k`, in the room left under `HMAX`
  (28,000) by `hPack()` / `fitHist()` (S1). Without `js/hist.js` loaded yet, a carried history goes as it is if it fits.
- `recordAnswer(key, o)`: `key` a content key (`w:goal`, `x:pic:guitar`, `m:<skill>`), never a name; `o {ok, first,
  tag}`; nothing without the switch; the caller saves, as before.
- Every call into `js/hist.js` is inside `try`: an error there never blocks an answer, a save or a join (review of
  #199, S2). If `js/hist.js` did not load, the next answer asks for it again.
- `hSig()`: the history's part of `sig()` (items, answers, boxes, days), only for a record that has one.
- `fix()` drops a history that is not an object (an edited record).

`python3 tests/hist_play.py` plays the levels with the switch and counts one update per answer (and none without
it); `tests/run.py` does the same for Beach Run; `node tests/mdata_check.mjs` checks every exercise's skill and tags.
`node tests/hist_check.mjs` checks the boxes, the days over summer time, the merge (random cases), the migration, the
pruning and the worst-case size; `python3 tests/cache_mix.py` checks a device with the history next to a device
running the previous ship, and the game with the switch off.
