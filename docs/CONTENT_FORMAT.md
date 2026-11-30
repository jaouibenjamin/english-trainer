# The level format, v1 (content engine phase 0)

A level the teachers' material becomes (`docs/CONTENT_ENGINE.md`) is **data**, one JSON file per released version.
One definition, read by every side: the builder agent checks its output with it, the database will check the same
rules, and the game re-checks before it shows anything.

| File | What |
|---|---|
| `content/schema/level.v1.json` | the structure of a level (JSON Schema 2020-12): keys, types, lengths, the allowed characters |
| `content/schema/released.v1.json` | the release index the game asks first |
| `tools/level_check.py` | the checker (standard library only): reads the two schema files, then the rules a schema cannot hold |
| `content/fixtures/good/`, `content/fixtures/bad/` | the cases every implementation must agree on; a bad fixture's name starts with the rule it breaks |
| `content/fixtures/good/sample_unit1.json` | the hand-made sample: unit 1 of `js/data.js`, word for word |
| `content/released.json`, `content/levels/<id>.v<ver>.json` | the game's (engineer 1's, `js/content.js`): phase 0's index and levels; later `my_levels()` returns the same shape |
| `tests/level_format.py` | the suite: the checker, `jsonschema` and node agree on every fixture; the index; the sample; the game's index once it is on `game` |

```
python3 tools/level_check.py content/levels/*.json
python3 tools/level_check.py --index content/released.json
```

## A level

```json
{"v":1, "id":"lvl_sample_unit1", "ver":1, "kind":"words", "grade":5, "subject":"en", "week":"2026-11-29",
 "title":"אי התחביבים: המילים",
 "items":[{"id":"w1", "en":"goal", "he":"שער", "sentence":"…", "src":"p.12", "ours":false}]}
```

| Field | Rule |
|---|---|
| `id` | `lvl_` and 3 to 30 of `a-z 0-9 _` (the database key `<id>/<item id>` must fit 64) |
| `ver` | 1 to 9999. A released version never changes; a fix is a new version. The game caches by `id@ver`. |
| `kind`, `subject` | `words` and `en` only in v1 (`sentences`, `fractions` come later) |
| `grade` | 1 to 12 |
| `week` | the Sunday the school week starts on, `2026-11-29` (not an ISO week: those start on Monday and split a Sunday-to-Thursday school week) |
| `title` | 1 to 40 characters, Hebrew or Latin letters, digits, `' - . , ? ! / ( ) :` |
| `items` | 4 to 40 |
| item `id` | 1 to 20 of `a-z 0-9 _`, unique in the level |
| item `en` | 1 to 40: Latin letters, digits, space, `' - . , ? !`; unique in the level ignoring case |
| item `he` | 1 to 40: Hebrew letters and points, maqaf, geresh, gershayim, digits, space, `' - . , ? ! / ( )` |
| item `sentence` | optional, 1 to 120: as `en` plus `" : ;` |
| item `src` | optional, 1 to 20: where in her material (`p.12`) |
| item `ours` | required: `true` when we wrote it (shown to the teacher to check), `false` when it is her text exactly |

Everywhere: Unicode NFC, no space at either end or two in a row, nothing URL-like, no key the schema does not
name. The allowed characters leave out `< > &`, control, zero-width and direction characters by construction.

**The file itself** (`check_file`): at most 32 KB (a level of 40 items at every length cap is about 17 KB); strict
JSON in UTF-8 with no byte-order mark; **no key twice in one object** (a parser keeps one of the two silently, and
which one differs between parsers: the reviewer could read one value and the game show the other); no `NaN` or
`Infinity` (not JSON, though Python's `json` accepts them).

**For reviewers: mixed directions.** `he`, `title` and `src` may mix Hebrew with digits, and `title` with Latin
letters. Direction-control characters are refused, but a right-to-left line with digits or Latin still displays in
an order that can differ from the order of the characters. Review these fields in the teacher's preview (the real
game screen), not only in the raw JSON, and compare with her page.

## What the game must do with it
- Re-check before showing (the same limits); drop a level that fails, never show it half.
- **Level text is set only with `textContent`**: never with `innerHTML` or `insertAdjacentHTML`, never in an
  attribute (`title`, `aria-label`, `alt`, `data-*`, a style or a URL), never in a template string that becomes
  HTML. A test feeds a level whose text is markup and checks it shows as text.
- A teacher's words have no recorded clip: hide 🔊 and never call `say()` for them (no browser voice for content).
- History keys stay `w:<en>`, shared with the built-in units, so a word met in two places is one item.

## Later
The database gets the same rules in a check function (`content_level_versions`, `docs/PHASE4.md` C) with the same
fixtures in `tests/db.py`; `my_levels()` returns the index's shape and `level_items(id, ver)` the level's, so the
game's loader only changes where it fetches from. Teacher material never goes in this public repository: the
sample uses only words already in `js/data.js`.
