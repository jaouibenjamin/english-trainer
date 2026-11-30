## 12. Review findings and where they are answered

| Finding | Answer |
|---|---|
| B1 picture recovery | 3 E, F; 4.3 (two pictures in order, closed after 3, per-address and class caps, one-time code only while a reset waits, new pictures forced, once in 30 days) |
| B2 code spraying, weak codes | 3 A, D; 4.2 weak codes; 4.3 (30 per address per class, class alarm and brake); migrated pupils choose a new code |
| B3 auth user, settings | 4.1; sections 9 and 10 |
| B4 backup | section 6 Backup; 8; 9 items 13, 17 |
| S1 | 4.1 rate limits; 9 item 7; 10 items 1, 2, 12 |
| S2 | 4.3 known device |
| S3 | 4.3 address; class code 8 characters, an identifier (3 A, 7, 8) |
| S4 | 4.3 one-time code row and last bullet |
| S5 | 4.2 step 3; 3 B, C |
| S6 | 4.2 |
| S7 | section 2: explicit revokes and default privileges, `search_path = ''`, functions raise without a pupil. **Not FORCE:** forcing RLS on the owner would make the owner-rights views depend on the platform owner role having BYPASSRLS, which is unverified; unforced, the only role that skips RLS is the owner, which no browser can be. Re-examined at 10 item 8. |
| S8 | section 5, the blob |
| S9 | section 5, catalogue (the seed tool, the seed file and its staleness test come with the client PR that fixes the event keys) |
| S10 | section 5, time, "unusual" column, migrated points |
| S11 | section 6, privacy notes |
| S12 | client (PR D): sign-out with local scope; on refresh failure keep local progress and ask to sign in; plain `fetch`, no vendored client; the project host in `connect-src` |
| S13 | section 8 |
| S14 | 4.4; 6 keep-alive; 9 item 15 |
| Nice to have | timing-safe compare: argued in 4.2; names Hebrew/Latin NFC: 4.4; masked input and picture layout: for the UI designer; Realtime off: 9; lock per pupil at first sign-in: 4.3 (one lock per class and name); EU region: 9 |
