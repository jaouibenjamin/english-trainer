# Backend design: Supabase (index)

The design is split by topic into `docs/backend/`. Read only the file the task needs; section numbers (as cited in
code comments, e.g. "docs/BACKEND.md section 4.3") are the numbers in the file names. Status and the list of words
used: `docs/backend/00-overview.md`.

| Section | File | Read it when |
|---|---|---|
| intro | `docs/backend/00-overview.md` | the status line and the words (code, pepper, server role, session) |
| 1 Schema | `docs/backend/01-schema.md` | tables, columns, the `public` and `private` schemas |
| 2 Row level security | `docs/backend/02-access-rls.md` | who may read or write what; grants, views, policies |
| 3 Pupil login | `docs/backend/03-pupil-login.md` | the screens' flows: register, sign in, forgot code, teacher reset |
| 4.1, 4.2 Sessions, hashing | `docs/backend/04a-sessions-and-codes.md` | a session without an email; how codes, pictures, one-time codes are stored |
| 4.3 Lockout | `docs/backend/04b-lockout.md` | tries, lock lengths, daily ceilings, per-device counts |
| 4.4 Functions | `docs/backend/04c-functions.md` | the Edge Functions and their validation |
| 5 Points and board | `docs/backend/05-points-board.md` | how points and the class board are computed in the database |
| 6 Free-plan limits, backup, privacy | `docs/backend/06-limits-backup-privacy.md` | limits, the encrypted export, deleting a child's data |
| 7 Threat model | `docs/backend/07-threat-model.md` | what an attacker can try, and what stops it |
| 8 Cutover | `docs/backend/08-cutover.md` | Sheet to Supabase, side by side, the way back |
| 9 Owner's checklist | `docs/backend/09-owner-checklist.md` | the owner's manual steps in click order |
| 10, 11 Verify | `docs/backend/10-verification.md` | what to check on a real project, what local tests cannot prove |
| 12 Review findings | `docs/backend/12-review-findings.md` | where each design-review finding is answered |

## Kept here: the weak-code rule

`supabase/functions/tests/auth.test.ts` reads this paragraph (the 14 keypad codes and the count 970), so it stays in
this file. It is section 4.2 of the design.

**Weak codes** are refused at registration and whenever a new code is set: four equal digits, ascending or descending
runs, also across 9-0 (`7890`, `8901`, `0987`), `abab`, `aabb`, `19xx` and `20xx` (408 codes), every code that reads
as a date (`DDMM` or `MMDD`, 588 codes: a classmate often knows the birthday; 40 of them are already in the first
group, so 956 together) and these 14 keypad lines, none of which is in the first two groups: `2580 0852 1470 0741
3690 0963 1357 2468 9753 8642 1379 7913 1397 2684`. Together 970 codes; 9,030 remain, so a pupil easily finds one.
The functions' list is this rule, and a test reads the keypad codes from this paragraph and counts 970
(`supabase/functions/tests`). The message is friendly: "pick one that is harder to guess".
