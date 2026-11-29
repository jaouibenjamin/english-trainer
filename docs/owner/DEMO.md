# The demo: up to 8 adult testers in the Trial class (one page)

Adults try the new sign-in and boards on the live site, each on their own phone. Only a device opened once with
the trial link talks to Supabase; the class keeps playing on the Sheet as today, untouched. Testers use **made-up
names**, never their own and never a child's.

The Trial class's names are `Test`, `Tester`, `Alpha`, `Bravo`, `Charlie`, `Delta`, `Echo`, `Foxtrot`: first names
alone, one tester each.

## Once, before the demo (📱, about 20 minutes)

**Not before the lead says "ready for the demo"** (the eight names and the grades version are on `main`).

1. **Secrets for one run:** DAY0.md "The fast way", steps 2 to 5: a new access token (7 days), the database
   password, both as secrets of the `supabase-setup` environment.
2. **The run:** Actions → supabase-setup → Run workflow → branch `main`, confirm `setup trial`, mode **`real`**, tick
   **redeploy**; approve it. **Done when** green, and the log says `migrations 0001 to … applied; new in this run: …` (the last one
   is the newest on `main`; or "already applied"), `… deployed` for the five functions, `roster of Trial: Test, Tester, Alpha, …`, and under `8. a sign-in round trip`
   lines `register: PASS`, `the sign-in user holds no password: yes`, `sign in: PASS`, `I forgot my code: PASS`. A `FAIL` there makes the run red: send the
   lead its STOPPED line (it holds no secret). If it says `the sign-in user holds no password: no`, the run is red too:
   then a pupil signed in on two devices is signed out of the other one at each sign-in with the code; tell the lead
   before the demo.
3. **The Trial class's code:** it is in your password manager as "Trial" (copied after the first setup). If not, it
   may still be in the Vault from then: Supabase → Project Settings → Vault → `wi_trial_class_code` → reveal, copy it
   into the password manager as "Trial", **delete that secret**. Only if it is in neither: run the workflow with mode
   **`rotate-trial`** (a new code; the old one stops working), then the same Vault step.
4. **Close up:** revoke the token, delete both environment secrets (DAY0.md step 9).

## What each tester gets from you (in person or a private message to that one adult)

- the link: **https://jaouibenjamin.github.io/english-trainer/?new=1**
- the class code (from your password manager; never in a group chat, never in a screenshot);
- one name from the list above (write down who has which; each name works once).

## What each tester does (5 to 10 minutes)

1. Opens the link on their own phone (once; the phone then stays on the new backend).
2. Signs up in the class: the class code, their test name exactly as given, then picks their secret (a code or
   pictures) and remembers it.
3. Plays one island for a few minutes, then opens the class board (the testers, ranked by this week's points once the
   weekly boards ship; before that, all-time points). The grade board stays empty: the Trial class has no grade, on
   purpose.
4. Signs out and signs in again with the same name and secret.
5. Sends you what went wrong: what they tapped and what they saw. No screenshot with anyone's real name in it.

## If a sign-in fails

Supabase → Edge Functions → `pupil-register` (or `pupil-login`, `pupil-recover`) → Logs: each call writes one line
`timing register {"begin":…,"hash":…,"write":…,"auth_user":…,"link":…,"session":…,"total":…,"outcome":"ok"}`:
how many milliseconds each step took, and the answer's word. It holds no name, code or key, so it can be sent to the
lead as it is. A `total` above 30000 means the phone gave up before the server answered (it waits 30 s for the three sign-in calls, `FN_TIMEOUT` in `js/api.js`). A failed call also writes
`function error: AuthError <step> <status> <word>` (for example `AuthError create_user 401 bad_jwt`): which step of
Supabase Auth refused, its HTTP status and Auth's own error word; send that line too. A tester whose sign-up failed
after this point can simply sign up again with the same name and code within the hour: it signs them in.

## After the demo: reset the Trial class (💻 or 📱, 5 minutes)

1. **A new code** so the old one stops working: mode `rotate-trial` (needs step 1's secrets again), and the new code
   into the password manager, the Vault entry deleted.
2. **Remove the testers and their sign-ins** (the names stay on the list, free for the next demo): Supabase → SQL
   editor, run as one piece:

   ```sql
   begin;
   select private.delete_pupil(p.id, p.class_id, null) from public.pupils p
    where p.class_id = (select id from public.classes where name = 'Trial')
       or p.class_id in (select limbo_id from private.limbo where class_id = (select id from public.classes where name = 'Trial'));
   commit;
   ```

   **Done when** `select count(*) from public.pupils where class_id = (select id from public.classes where name = 'Trial');` shows `0`.
3. **Each tester's phone:** open https://jaouibenjamin.github.io/english-trainer/?new=0 once; the phone goes back to
   the Sheet and forgets the test sign-in.
4. Revoke the token and delete the environment secrets again.

Never during a demo: a child's name, the real class's code, a tester's own name as a pupil name, or the Trial code in
a group chat.
