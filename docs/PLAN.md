# Plan (current)

Updated 2026-11-30. Everything older (the November plan: phases 0 to 5, the Sheet backend's weaknesses, the Phase 4
backlog, the comparison with navemath.com) is in `docs/archive/PLAN-2026-11.md`, unchanged. Read it only when a task
names a phase or an item of it.

## Where we are

- The class plays daily on the Google Sheet backend (`backend/Code.gs`). It stays until the way back closes.
- The Supabase backend is no longer only local: since 2026-11-29 the real free-plan project exists (migrations applied,
  the five functions deployed) with one made-up Trial class for testers; the owner signed in on his phone. Design:
  `docs/BACKEND.md` (an index into `docs/backend/`); runbook `docs/LIVE_STAGE.md`; version-1 plan `docs/PHASE4.md`;
  teacher side `docs/PHASE3.md`; sign-in screens `docs/SIGNIN.md`.
- The live class is still on the Sheet and stays there until the owner says "switch". Trial devices opt in with `?new=1`.
- Device switches, off for the live class: the new look (`?ds=1`), the home hub (`?hub=1`), the learning history
  (`?hist=1`) and the daily review (`?learn=1`). Details in `docs/features/` and `docs/LEARNING.md`.
- `js/api.js` is the one adapter; the game screens do not change with the backend. `config.js` picks the mode.

## Owner's decisions still in force

- **Look:** "Arcade Lagoon" (night sea, neon glow). Art credit caps: `docs/ART_LEDGER.md`. Behind `?ds=1` until the flag flips.
- **Name:** the platform is "ניצני אופק" (English, math, Hebrew language, science). "איי המילים" stays as the name of the
  English world only. The live site keeps "איי המילים" until the new look goes live; the manifest name changes with the
  flag flip, not before. Repository and site address stay as they are until there is a domain.
- **Welcome text** under the name (behind `?ds=1`): "אנגלית, חשבון ועוד: כל יום קצת" (ours, for the teacher's review).
  The school's name and the grade are not shown on the public site.
- **Intro film** (~30 s, first launch only, skip button) and avatar micro-animations: generated preset voices, never
  clones; cost estimated and approved before generation.
- **School world:** illustrated, never photographed. No photos of the real school or of children, ever.
- **Pupils:** class code + first name + 4-digit code; stay signed in on their own device; forgotten code recovered with
  a secret picture; teacher reset as the fallback. No email for pupils, ever. Kids do not sign in with Google.
- **Content engine, phase 1 (2026-12-01):** English, grade ה׳ first. Other subjects and grades follow once it runs clean.
- **Teacher:** Google sign-in, sees only her class. Parents' accounts are a later, separate proposal.
- **Not copying:** browser speech for content; stars only (we keep answers); email as a condition for children.
- **Content engine** (2026-11-30): a teacher's weekly material becomes a level for her grade (`docs/CONTENT_ENGINE.md`);
  built by our own team sessions (free, through the owner's plan), never the paid API. Scope: grades ד׳ to ו׳.
- **Fractions learning history** (2026-11-30): yes, per skill (`m:<skill>`), behind its switch, starting on the QA
  class; the live Sheet class untouched until he says "switch".
- **Subject teachers** (2026-11-30): yes, they see insights for their own subject only (`docs/TEACHER_INSIGHTS.md`).
- **Pupils signing in with Gmail** (2026-11-30): parked until the end; class code, name and pictures stay.

## Open decisions for the owner

- Our own domain: adds trust, costs money every year, breaks "free only". Not to be advanced without his explicit approval.

## Later (not scheduled)

More classes and subjects as data, not code; a content engine from the teacher's material, with her review; an exam
calendar per class; a game contract in a sandboxed iframe. Details in the archive, Phase 5.

**Parked: a jump lost on the Beach Run's first frame** (found 2026-12-01 in #262; no code until the lead schedules it,
because it changes the live class's game). `begin()` and `setPause(false)` set `last=0` in `js/run.js`, so the first
frame after Start, "run again" or Resume has dt 0. A jump pressed before that frame sets `vy`, but `y` stays 0 and the
physics step resets `vy` to 0, so the jump is lost. Lane keys are not affected. A pupil would see one ignored jump
in the first ~16 ms, which is harmless but real. The fix would be one line: skip the physics step while dt is 0, or keep
`vy` when `y` is 0 and dt is 0. It needs the flag-off A/B (`tests/flagoff_ab.py`) and `tests/run.py` green, and a
check pressing Space in the same task as the Start click. Until then, `tests/run.py` waits for `G.dist > 0`
before pressing keys.

## Done means

Tests green on phone and laptop sizes, screenshots looked at, the security review passed where the change level
needs it (CLAUDE.md), nothing personal in the repo, and the owner told what was not tested on real devices.
