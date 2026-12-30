# CLAUDE.md: ניצני אופק (the platform), with Word Islands (איי המילים) as its English world

Practice games for one 5th-grade class (ה׳1). English (Fantastic 5, Unit 1 "All About Me") and math (fractions).
Built by a parent for his daughter's class, free, no profit. It may later grow to other classes in the grade.
Live: https://jaouibenjamin.github.io/english-trainer/

Read this file, `docs/PLAN.md` and `docs/LESSONS.md` before changing anything.

## Who works on this

- **Lead (main session, Opus):** owns the plan, splits the work, reviews every change, talks to the owner (Benji).
- **Subagents** in `.claude/agents/`:
  - `engineer` (Sonnet): code, backend, tests, and a privacy/reliability/cost self-check.
  - `security-reviewer` (Opus): the security code review. Only at the sensitive level (below).
  - `kids-ui-designer`: screens, copy and flow for 10 to 11 year olds, Hebrew RTL, accessibility.
  - `motion-designer`: animation, illustration, sound and voice direction.
  - `learning-designer`: owns the learning experience (what is practised, how items come back over days, what counts as learned, what rewards are given for). Reviews every screen or level a child learns on before it ships. Decisions in `docs/LEARNING.md`.
- **The lead verifies before answering the owner (owner's rule, 2026-11-29).** A status, a forecast, a date or "what is left" goes to the owner only after the lead has checked it at the source: the repository and open PRs for what exists, and a direct question to the engineer or designer who owns the work for what is done but not pushed and for how long the rest takes. "Nothing was pushed" is not "nothing was done". If something could not be verified, the answer says so in plain words and separates what is known from what is assumed. A fixed slot (the daily ship) is never presented as an estimate of when the work is ready.
- The lead ships nothing a subagent has not tested and reviewed at the change's level (next section). The security code review is the `security-reviewer`'s job, required at the sensitive level, not the engineer's. The `security` GitHub workflow (secret scan) runs on every push and must be green at every level.

## Token rules (owner's, 2026-11-30)

- **Lead (Opus) plans, briefs and decides.** It does not read files over 20 KB, run tests, or review small diffs itself; subagents do and return a summary of a few lines.
- **Effort and handoff:** from the next fresh lead, the lead runs on Opus 5.6 at medium effort. When its context passes about 200K tokens or a milestone closes, whichever comes first, it rewrites `docs/HANDOFF.md` with the current state and a fresh lead takes over.
- **Files over 20 KB: search, then read a range, never the whole file.** Code: `js/main.js`, `js/api.js`, `js/signin.js`, `js/state.js`, `css/game.css`, `css/ds-game.css`. Tests: `tests/play.py`, `tests/world.py`, `tests/db.py`, `tests/signin.py`, `tests/api_check.mjs`, `supabase/functions/tests/auth.test.ts`. Docs: `docs/PHASE4.md`, `docs/LEARNING_BRIEF.md`, `docs/TEACHER_REVIEW.md`, `docs/DESIGN.md`, `docs/ART_LEDGER.md`, `assets/CREDITS.md`, `assets/**/sources.tsv`. `docs/BACKEND.md` is an index: open one file of `docs/backend/`.
- **Never read** `vendor/`, `.glb`, audio or video (denied in `.claude/settings.json`). Images only when the task is about that art.
- **Change levels:**
  - small (copy, CSS, word lists): one Sonnet agent, quick tests only.
  - medium (new screen or game): engineer, quick tests, screenshots of the changed screens only.
  - sensitive (`backend/`, `supabase/`, `js/api.js`, `js/state.js`, auth, anything that renders names): the full process, with the `security-reviewer`'s review written in the PR.
- **Ship-readiness for small and medium changes:** a green `python3 tests/flagoff_ab.py` (the live version and this one side by side, no flags: screens, files requested, save bodies, storage keys) replaces the agent's ship-readiness review; run it in-session until `tests.yml` has been green twice, then read it in Actions. The sensitive level keeps the `security-reviewer`.
- A difference the change makes on purpose goes in the `EXPECTED` table at the top of `tests/flagoff_ab.py`, with its PR; it is removed with the next ship.
- **Heavy tests:** `.github/workflows/tests.yml` runs the full suite on every push to `game`. Until two runs of it are green, test in-session as today (the Tests section). After two green runs: in-session `--quick` only, the full suite in Actions, and agents read only its pass/fail line and the screenshots of the changed screens.
- **Testing cap:** run the tests for what you changed once, and the full suite once at the end (the Actions run on `game` counts as that run). Don't re-run tests that passed unless the code changed since; after a failure, re-run only what failed.

## When to stop, and how to report

- **Stop rule:** when a step doesn't need Benji, keep going. Stop only when blocked, or before anything that costs money, changes what the live class sees, or touches live class data or how kids sign in. The standing daily ship keeps its own conditions.
- **End every report with three headings:** Blocked on Benji, Changed, Found. Write "none" under an empty one. This sets how a report ends, not when to send one.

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
- Backend: Google Apps Script + Google Sheet (`backend/Code.gs`), URL in `config.js`. Pupil state is one JSON blob per pupil (`pack()` / `merge()` in `js/state.js`). Being replaced by Supabase: `docs/PLAN.md`, `docs/BACKEND.md`.
- Pages:
  - `index.html` + `js/main.js`: the island game (English), Fraction Bay (math, `js/math.js`, `mdata.js`, `msling.js`, `mui.js`), and the mock exam (`js/mock.js`, `js/xdata.js`).
  - `run.html` + `js/run.js`: Beach Run, a three.js runner (vendored in `vendor/`). Models are GLBs in `assets/3d/` (built by `tests/assets_local.py`); the procedural crab Pitzi is the fallback.
  - `trainer.html`: the older quiz trainer.
  - `worksheet.html` + `js/worksheet.js`: a printable island worksheet, behind a device switch (`?sheet=1`), off by default.
- Voice: recorded clips (Higgsfield; English via seed_audio, Hebrew narration via ElevenLabs, preset voice Kaia). Never browser speech for content.

## Branches and deploy

- Work on `game`. `main` is what Pages serves.
- Ship: merge `game` into `main`, keep the real `/exec` URL in `config.js` on `main`, wait about a minute for Pages. Then set `PREV_SHIP` in `tests/cache_mix.py` to the new `main` commit (the next ship is checked against the class's cached old files mixed with new).
- Commit messages end with the session's attribution lines.

## Tests (run before every ship)

```
python3 tests/all.py --quick    # every suite, short form; one line per suite, exit code non-zero on any failure
python3 tests/all.py            # the full forms (play.py alone takes about 10 minutes)
python3 tests/all.py --list     # what is run, with each suite's one-line description
```

New suites are picked up automatically: a file in `tests/` with a `# suite:` (or `// suite:`) line near its top is a
suite (see `tests/all.py`). Do not add test commands to this file; describe a suite in its own docstring.

Every suite starts its own servers on free ports and never uses one already running (`tests/ports_check.py`). Playwright with Chrome. Look at the screenshots (`--shots DIR`), don't only trust green.

## Owner

Benji. Busy, often on his phone, dictates by voice (read garbled words in context). Wants the answer first, short, no preamble. Push back when something is a bad idea. Hebrew in the UI; he reads Hebrew, English and French.
