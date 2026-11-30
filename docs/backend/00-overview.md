# Backend design: Supabase (Phase 1)

Status: design, revised 24.11.2026 after the independent design review (section 12 maps every finding). Nothing here is live. The Google Sheet stays the only backend the class uses until the
owner approves section 3 (the login flow) and says "switch". No Supabase project exists yet; everything is built and
tested against a local PostgreSQL.

Read with `docs/archive/PLAN-2026-11.md` (Phase 1 and "Weaknesses of the Sheet backend that Phase 1 must close").

Words used below:

- **code**: the pupil's 4-digit secret code. **class code**: the join code of the class. **pictures**: the two
  secret pictures, in order, a pupil picks at registration. **one-time code**: 6 digits the teacher hands over after a reset.
- **the function**: a Supabase Edge Function. It runs on the server; the browser cannot read its secrets.
- **pepper**: a long random secret that exists only in the functions' secrets. It is never in the database, the repo,
  the client or a chat.
- **server role**: the privileged database role the functions and the migration tool use. The browser never has it.
- **session**: Supabase access token (1 hour) plus refresh token, kept on the device after sign-in.
