### 4.4 The functions

All: POST with JSON under 2 KB; every field validated (names, after NFC and squeezing spaces: an allow-list of Hebrew
letters, Latin letters including é, Ł, Ž (Latin-1 and Latin Extended-A), and space ' ’ ׳ ״ . - inside; 2 to 20;
starting with a letter and ending with a letter, a dot, or ' ’ ׳ right after a letter, so ג׳ורג׳ and ג'ורג' fit
(pre-live review S9). Look-alikes are refused: ı Ĳ ĳ ĸ ŉ ſ. The
same rule is a CHECK on the tables, written with \u escapes, so markup, digits, emoji, other scripts' look-alikes and
invisible or direction characters never reach a row); CORS to the game's origin (hygiene, not protection); never log names, codes or addresses; names
never in a query string; the same amount of work on every path.

| Function | Caller | Does |
|---|---|---|
| `pupil-register` | anyone with the public key | class → class list, free name, class not full, weak-code rule → pupil, code hash, picture hash → session and device token. |
| `pupil-login` | anyone with the public key | limits → verify → (migrated pupil: require the new code and pictures in the same request) → check the auth user is untouched, create one if missing → session, device token, the `progress` blob. |
| `pupil-recover` | anyone with the public key | pictures (or the teacher's one-time code) + new code + new pictures → everything applied in one transaction → new auth user → session. |
| `teacher-reset` (actions `reset`, `unlock`, `unlock_class`) | a signed-in teacher; the function verifies her token with Supabase Auth and the database checks again that she teaches that pupil's class; nothing in the body decides who she is | clears the code, replaces the auth user, clears the name's locks, stores the one-time code's hash, returns the code once. |
| `admin-wrap-legacy` | the server key only; used once at migration | wraps the Sheet's hashes with the pepper (4.2). |
| `admin-class` | the server key only | creates a class and its 8-character code (the lookup needs the pepper), shows the code once; also rotates a class's code. |

Teacher sign-in is Google through Supabase. No bridge from today's teacher code (review S14).
