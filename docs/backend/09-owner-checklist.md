## 9. Owner's manual checklist (in click order)

Steps 12 to 16 need a computer with the Supabase CLI, `openssl` and `gpg`; the rest can be done in a browser.

Accounts first:

1. Supabase: sign up with GitHub, no card. One project, EU region (Frankfurt), a generated database password kept in
   the password manager.
2. 2FA on the Supabase account, the GitHub account and the Google account. Recovery codes on paper.
3. GitHub → repository settings → Code security: secret scanning and push protection on.

Project settings (each has a test in section 10):

4. Authentication → Sign In / Providers: **Allow new users to sign up: off.** Anonymous sign-ins: off. Phone: off.
   Email provider: on (needed for the server-side token), "Confirm email": on, "Secure email change": on. Every
   OAuth provider off except Google.
5. Authentication → Google: client id and secret from the owner's own Google Cloud project (free).
6. Authentication → Advanced / Multi-factor: enrolment off for all factor types. Manual identity linking: off.
7. Authentication → Sessions: JWT expiry 3600; refresh-token rotation on, reuse interval 10 s.
8. Authentication → Rate limits: token verifications raised to at least 150 per 5 minutes for one class. The limit
   is per calling address and all our functions share theirs, so five classes signing in in the same five minutes
   need five times that; raise it again before a second class joins. Sign-ups and email sends at the minimum. No
   custom SMTP.
9. Authentication → URL configuration: site URL and redirect list = the game's address only. With the teacher's page
   (Phase 3, `docs/PHASE3.md`): the redirect list holds exactly `<the game's address>/teacher.html` as well, and nothing
   else: it is the only address the Google sign-in may return to.
10. API settings: exposed schemas = `public` only. `pg_graphql` extension off. Realtime: off for every table.
11. Database → Extensions: `pgcrypto` (the encrypted export) and `pg_cron` (the nightly clean-up) on.
12. Run the migrations (`supabase db push`), then `supabase/seed/catalog.sql`. The output must say
    "maintenance is scheduled: every night at 02:17 UTC"; if it says "maintenance is NOT scheduled", stop.
    **Migrations are append-only:** `db push` runs each file once and never again, so a file already on `game` is never
    edited; a change is a new file after the last one (`tests/migrations_check.py`; docs/LESSONS.md entry 16).
13. Secrets for the functions: `PUPIL_PEPPER` generated on the owner's computer (`openssl rand -base64 32`), set with
    `supabase secrets set`, never pasted anywhere else. `ALLOWED_ORIGINS`. Deploy the functions.
14. Backup: generate an RSA 4096 key pair with `gpg` on the owner's computer; store the **public** key in
    `private.settings`; the private key stays on the computer and on one offline copy. Generate the export token
    (`openssl rand -hex 32`) and store its sha256 in `private.settings`.
15. Create the class: call the admin function `admin-class` with the server key (it needs the pepper, so it cannot be
    done in the SQL editor); it prints the 8-character class code once. Load the class list (first names) with the
    SQL editor or, later, the teacher screen.
16. Migration, when Phase 2 starts: `docs/BACKEND.md` 4.2 steps 1 and 2 (`tools/migrate_sheet.py`, then
    `admin-wrap-legacy`), then `shadow_mode` on.
17. Authentication → Users: create the teacher's user with her Google address, auto-confirmed, with a password of 64
    random characters that is thrown away at once (the form asks for one; it must not be usable). Insert her row in
    `teachers` with the SQL editor.
18. GitHub → repository secrets: the project URL, the public key, the export token. **Not** the server key, not the
    database password, not the pepper, not the backup private key.
19. Send the lead: project URL and public key. Nothing else.
20. After the restore drill: delete the drill project.
21. Calendar: last school week, "take a backup export, check the keep-alive".
