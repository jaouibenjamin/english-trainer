## 7. Threat model

| Who | What they try | What stops it | What is left |
|---|---|---|---|
| A curious 11-year-old with the console, signed in as themselves | Read or write another pupil's data | RLS: own rows only; no pupil id is ever taken from a request | Nothing. |
| | Give themselves points | No write grant on any ledger; the server prices typed events; caps and flags | Forged events up to the caps, visible to the teacher. |
| | Read codes or pictures | `private`: no grant, no API route; useless without the pepper | Nothing. |
| | Change their own auth user (password, email, second factor) to keep a back door | Project settings, triggers, a check at every sign-in, a new auth user at every reset and recovery | To be proven on the real project (section 10) before the switch. |
| | Reach the teacher screen | Teacher views return rows only for a user in `teachers`, added by the owner | Nothing. |
| | Find the code on a shared device | The code is never stored; the old version's copy is deleted on first run | An unlocked, signed-in phone can be played by whoever holds it. |
| A classmate who knows the class code and the names | Guess one pupil's code | 20 a day per name, growing locks | 6.25% a month against one name from many networks (76% a year); 3.1% a month from one network. Lower bounds. |
| | Try the popular codes on everybody | Weak-code rule; 30 a day per network for the class; class alarm at 60, brake at 100 | A code that is weak in a way the rule misses. |
| | Guess pictures, on one name or on all | 3 tries per name then closed; 5 a day per network; class pause at 10 a day; teacher told | 0.79% per name; at most 2.6% a day for the class, every day visible. Lower bounds: children pick favourites. |
| | Take over, then keep the account | Recovery forces new pictures; the real pupil's devices are signed out and they tell the teacher; reset gives a one-time code only the teacher hands out | Until the pupil or teacher notices. |
| | Lock a classmate out | Locks stop new sign-ins only; known devices exempt; one-time code cannot be burnt from one network | New devices kept out of a name for a day. |
| | Register under a classmate's name | Class list required; teacher can delete a wrong registration | A not-yet-registered pupil can be impersonated until noticed. Register in class, together. |
| An outsider with the public repo and the public key | Read anything | `anon` may only call `ping()` | Nothing. |
| | Find the class code | It is an identifier, not a secret: 8 characters, limits per address | It gives nothing without a listed name and that name's secrets. |
| | Learn first names | Sign-in and recovery answer the same for existing and missing names | "Name taken" at registration, for a class-code holder. |
| | Forge the address header to dodge per-address limits | Per-name and per-class limits do not depend on the address | Per-address limits may be weaker than written until verified. |
| | Steal the database or a backup | Hashes need the pepper; backups are encrypted to the owner's key | First names, class names, game results (database only). |
| | Steal the functions' secrets too | Nothing cryptographic at this size | Rotate, one-time codes for everyone (4.2). |
| | Burn the function quota | Early cheap refusals | New sign-ins stop until next month; signed-in pupils play on. |
| | Find a server key in the repo or CI | The server key is in the functions' secrets and on the owner's computer only; gitleaks and `secret_guard` on every push | Human error: rotate first. |
| The owner's own accounts taken over | Everything | 2FA on Supabase, GitHub and Google (section 9) | — |
