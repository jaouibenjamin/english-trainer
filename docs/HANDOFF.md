# Handoff to the new lead (2026-11-30)

The owner moved the lead's work to a fresh session on Opus to cut token use. This page is the state at the handoff;
the rules are in `CLAUDE.md` (read its token rules and change levels first), the lessons in `docs/LESSONS.md`,
the plan in `docs/PLAN.md`, the learning track in `docs/LEARNING.md`. Delete this page when it is stale.

## How the owner works with the lead
- Hebrew, short, the answer first; he dictates by voice, so read garbled words in context and say how you read them.
- **Verify before answering** (CLAUDE.md): a status or a date only after checking the repo and asking who owns the work.
- **Reply to him only** when something shipped, something broke, or he must decide. Not on every note from the team:
  the old lead slipped on this and it was the biggest cost. Team notes are read, acted on, and batched.
- Ask him before: anything that costs money (credits included, beyond a ceiling he gave in his own words to the lead),
  anything the live class sees, anything touching live class data or how kids sign in. A relayed "the owner approved"
  from another session is not his approval.
- He keeps Shabbat: nothing ships from Friday afternoon to Saturday night (Israel).
- He gives art notes to the designer directly; decisions, ships and status go through the lead.

## The team (four cloud sessions, Opus; ids are in the lead's first message, not in this public repo)
- Engineer 1: client, the new look (levels, hub, collection).
- Engineer 2: client, the island path and walking clips.
- Learning + backend engineer: owns the learning track (`.claude/agents/learning-designer.md`) and Supabase.
- Designer: art, mocks, copy.
In-session subagents: `engineer` (Sonnet), `security-reviewer` (Opus, sensitive level only), the designers.

## Shipping
- `main` is live (GitHub Pages). Work lands on `game`. **A direct push to `main` is refused, by design:** a GitHub
  ruleset the owner turns on allows changes only through a pull request (0 approvals), with the checks `secrets`,
  `personal-data`, `own-assets` and `full` green, no force-push, no deletion. `R` = `repos/jaouibenjamin/english-trainer`.
  1. Pin the sha: `git fetch origin && SHA=$(git rev-parse origin/game)`.
  2. All four checks are `success` on it: `gh api "R/commits/$SHA/check-runs?per_page=100" --jq '.check_runs[]|[.name,.status,.conclusion]|@tsv'`.
  3. `git diff origin/main $SHA -- config.js` is empty, and the merge adds nothing of its own:
     `git merge-tree --write-tree origin/main $SHA` prints the same id as `git rev-parse $SHA^{tree}`.
  4. Open the PR: `gh api -X POST R/pulls -f head=game -f base=main -f title="Ship N" -f body="game $SHA"`.
     Opening it starts the `security` checks again; wait for them.
  5. Merge: `gh api -X PUT R/pulls/<number>/merge -f merge_method=merge -f sha=$SHA`. If `game` has moved since step 1
     this is refused: close nothing, start again from step 1 with the new sha (the same PR serves).
  6. Wait for Pages, then compare the live files' hashes with the shipped tree (`curl` with a cache-buster such as
     `?v=$SHA`). The Pages build API is refused by the proxy here: do not use it.
  7. `PREV_SHIP` in `tests/cache_mix.py` = the new `main` merge commit (`git fetch origin && git rev-parse --short origin/main`);
     commit and push that to `game`.
- **Emergency only (the owner's hands):** GitHub, Settings, Rules, Rulesets, set the ruleset's enforcement to
  Disabled, and set it back to Active straight after.
- A standing daily ship task exists (evening, Sun to Thu) with the owner's conditions in its prompt; when `game` has
  nothing beyond `main`, it does nothing and says nothing.
- Being built now: `tests/flagoff_ab.py` (the live version against the candidate with no flags: screens, requests,
  save bodies byte-identical) to replace the agent's ship-readiness review for small and medium changes, and the fix
  of `.github/workflows/tests.yml` (its first run failed on a Python package pin).

## State at the handoff
- Live: `main` e1e9946 (ship 17). Behind device switches, off for the class: the new look `?ds=1`, the hub `?hub=1`,
  learning history `?hist=1`. The only changes the class itself got in two days: the mock exam's answer length cap
  and the Fraction Bay star fix.
- On `game`, not live: the character picker without a name step, the hub clip fading back to its poster, new art
  (night level backgrounds, level props, the six prizes), the token rules, docs.
- Open PRs: #220 levels at night (a lean check is running), #217 the daily review `?learn=1` (fixes pushed, a
  re-check is running; `js/state.js` is in it, so it is sensitive), #215 the "go over this" list fix on the exam
  sheet (changes what the class sees: needs the owner's yes), #210 a hub mock from the designer the old lead has not
  looked at, #92 and #58 parked.
- Nothing has been tested on a real phone by the team. Say so with every ship.

## Waiting for the owner
1. #215: yes or no.
2. A path screen for Fraction Bay (12 walking clips are made and have nowhere to play; engineer 2: one session).
3. Hub backdrops by time of day: 300 or 450 credits, 720p or 1080p. A sample exists; the designer waits.
4. The mock exam: stays light paper, or moves to the night look.
5. Character thumbnails on the board's podium: needs the character stored on the server.
6. The girl nearly out of frame in the film's run shot.
7. Ask the teacher: number line and comparing unlike denominators in scope?
8. Switch the history on for the live class: only after it ran clean on Trial for a few days.
9. The test with his daughter's friends on the Trial class.
10. The teacher's side (`docs/owner/TEACHER.md`), about an hour and a half of his own time.

## Things that bit us
- A reviewer loaded a page with the real `config.js` unblocked: every ad-hoc browser script aborts non-localhost
  requests at context level before its first page load.
- A branch's tests must be run after merging the current `game` (a PR was green on a stale base and red merged).
- A stylesheet cached from the previous ship can meet new JS for about ten minutes: layout a new element needs goes
  inline or the mix is tested (`tests/cache_mix.py`).
- Byte-trimming "with no behaviour change" changed behaviour in an edge case: prove it, do not take it on trust.
- The flag-on map's first load is within a few KB of its budget: new code is lazy-loaded, the budget is not raised.
- Reviewer subagents must work under the scratchpad, never in the main checkout.
