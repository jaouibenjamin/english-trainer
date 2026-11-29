# CLAUDE.md: ניצני אופק (the platform), with Word Islands (איי המילים) as its English world

Practice games for one 5th-grade class (ה׳1). English (Fantastic 5, Unit 1 "All About Me") and math (fractions).
Built by a parent for his daughter's class, free, no profit. It may later grow to other classes in the grade.
Live: https://jaouibenjamin.github.io/english-trainer/

Read this file, `docs/PLAN.md` and `docs/LESSONS.md` before changing anything.

## Who works on this

- **Lead (main session, Fable):** owns the plan, splits the work, reviews every change, talks to the owner (Benji).
- **Subagents** in `.claude/agents/`:
  - `engineer`: code, backend, tests, security and privacy review. Runs before anything ships.
  - `kids-ui-designer`: screens, copy and flow for 10 to 11 year olds, Hebrew RTL, accessibility.
  - `motion-designer`: animation, illustration, sound and voice direction.
  - `learning-designer`: owns the learning experience (what is practised, how items come back over days, what counts as learned, what rewards are given for). Reviews every screen or level a child learns on before it ships. Decisions in `docs/LEARNING.md`.
- **The lead verifies before answering the owner (owner's rule, 2026-11-29).** A status, a forecast, a date or "what is left" goes to the owner only after the lead has checked it at the source: the repository and open PRs for what exists, and a direct question to the engineer or designer who owns the work for what is done but not pushed and for how long the rest takes. "Nothing was pushed" is not "nothing was done". If something could not be verified, the answer says so in plain words and separates what is known from what is assumed. A fixed slot (the daily ship) is never presented as an estimate of when the work is ready.
- The lead does not ship a change the engineer has not reviewed. The engineer's review always includes a security code review, not only tests (see `.claude/agents/engineer.md`), and the `security` GitHub workflow (secret scan) must be green.

## Hard rules (owner's, do not relax)

- **Free only.** No paid plans, no credit card, never raise a cap. If a free limit is hit, stop and tell the owner.
- **Own accounts only.** Use the owner's own GitHub, Google, Supabase and Higgsfield. Never anything of his client Amit (his paid Base44 workspace is off limits).
- **Kids' privacy.** First name (or nickname) and the first letter of the surname only, e.g. נועה כ. (the owner's decision of 2026-11-26); never a full surname. No email, no birth date, no photos of kids. No pupil names, codes, class codes or secrets in this public repo, ever.
- **The teacher's material is the source of truth.** Copy her words and translations exactly. Anything we write ourselves (stories, extra sentences) uses only the unit's vocabulary and is flagged for her review.
- **The goal is improvement, not scores.** Wrong answers never end a session; they explain, and the item comes back.
- No known characters, brands or real people in art or voices. Voices are generated presets, never clones.
- Don't break the live class. The class uses it daily; big changes go behind a flag or run side by side first.

## Stack today

- Static site on GitHub Pages. Vanilla JS ES modules, no build step, relative URLs. Hebrew RTL with LTR English runs.
- Portrait first (390x844, 360x740). Laptops show the portrait board centred.
- Minimum devices (owner, 2026-11-29): current Android phones (Chrome) and iPhone 14 and up; test sizes 360x740, 360x800, 390x844, 412x915, 430x932.
- Backend: Google Apps Script + Google Sheet (`backend/Code.gs`), URL in `config.js`. Actions register, login, save, board, teacher, reset. Salted SHA-256 PIN, lockouts, roster tab. The whole pupil state is stored as one JSON blob per pupil (`pack()` / `merge()` in `js/state.js`). Being replaced, see `docs/PLAN.md`.
- Pages:
  - `index.html` + `js/main.js`: the island game (English), Fraction Bay (math, `js/math.js`, `mdata.js`, `msling.js`, `mui.js`), and the mock exam (`js/mock.js`, `js/xdata.js`).
  - `run.html` + `js/run.js`: Beach Run, a three.js runner (vendored in `vendor/`). Looks: anime (default) and `?style=lowpoly`. The runner models are Higgsfield GLBs served from the repo (`assets/3d/`, built by `tests/assets_local.py` from `assets/sources.tsv`); the procedural crab Pitzi is the fallback.
  - `trainer.html`: the older quiz trainer.
  - `worksheet.html` + `js/worksheet.js`: a printable worksheet of an island, light paper. Behind a device switch (`?sheet=1` once, `?sheet=0` to remove); off by default.
- Voice: recorded clips (Higgsfield; English via seed_audio, Hebrew narration via ElevenLabs, preset voice Kaia). Never browser speech for content.

## Branches and deploy

- Work on `game`. `main` is what Pages serves.
- Ship: merge `game` into `main`, and keep the real `/exec` URL in `config.js` on `main`. Then wait about a minute for Pages.
- After each ship, set `PREV_SHIP` in `tests/cache_mix.py` to the new `main` commit: the next ship is checked against what the class then has in its browser cache (old and new files mixed).
- Commit messages end with the session's attribution lines.

## Tests (run before every ship)

```
python3 tests/all.py --quick    # every suite, short form; one line per suite, exit code non-zero on any failure
python3 tests/all.py            # the full forms (play.py alone takes about 10 minutes)
python3 tests/all.py --list     # what is run, with each suite's one-line description
```

New suites are picked up automatically: a file in `tests/` with a `# suite:` (or `// suite:`) line near its top is a
suite (see `tests/all.py`). Do not add test commands to this file; describe a suite in its own docstring.

Every suite starts its own servers on free ports and stops if it cannot; it never uses a server that is already running (`python3 tests/ports_check.py` proves it). So two runs on one machine do not mix.

Playwright with Chrome. Look at the screenshots (`--shots DIR`), don't only trust green.

## Owner

Benji. Busy, often on his phone, dictates by voice (read garbled words in context). Wants the answer first, short, no preamble. Push back when something is a bad idea. Hebrew in the UI; he reads Hebrew, English and French.
