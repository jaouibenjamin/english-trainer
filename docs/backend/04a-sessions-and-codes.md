## 4. How it works underneath

### 4.1 A session without an email

Supabase Auth issues sessions only to an auth user, and an auth user needs an email, a phone or to be anonymous.

**Chosen:** one auth user per pupil with a synthetic label, `p-<random uuid>@pupils.invalid`. `.invalid` is a
reserved top-level domain that can never receive mail; the label holds no name. The user is created by the function
(admin API), with no password. Public sign-up is off. To sign a pupil in, the function, after its own checks, asks
the admin API for a one-use sign-in token for that user (`generateLink`; nothing is sent anywhere), redeems it on the
server (`verifyOtp`) and returns the session. The browser refreshes the session by itself afterwards. These calls go
to Supabase Auth's HTTP API with plain `fetch` (`supabase/functions/_shared/gotrue.ts`): no client library to pin or
trust (pre-live review S10); a test checks each request against a stand-in, and section 10 against the project.

Rejected:

| Option | Why not |
|---|---|
| The 4-digit code as the Supabase password | Too short, and the public token endpoint would let anyone guess outside our lockout. |
| Password = code mixed with the pepper | Sign-in would also work straight at the public endpoint for anyone who ever gets the pepper. Our lock must be the only door. |
| A random password per pupil stored in `private` | Stores a live credential. Fallback only, if `generateLink` stops fitting. |
| Anonymous sign-in, then bind the anonymous user to the pupil | Anyone with the public key mints auth users; every device leaves one behind; every policy needs one more join. |
| A token signed by the function | The signing secret would live in the function; no refresh or revocation; Supabase is moving to asymmetric keys. |

**The auth user is not trusted to stay as we made it (review B3).** A pupil's session can call the Auth API directly
(change the email, set a password, enrol a second factor). Three layers:

1. **Project settings** make most of it impossible (section 9, the owner's checklist).
2. **A trigger on `auth.users`** refuses any change of email, phone or password on a `@pupils.invalid` user unless it
   comes from the server role, a trigger on `auth.mfa_factors` refuses a factor for such a user, and a trigger on
   `auth.identities` refuses any identity but its one email identity (no linked Google or GitHub: pre-live review
   S6). (Supabase allows triggers on `auth.users`; to be confirmed for updates, `mfa_factors` and `identities`,
   section 10.)
3. **Every sign-in checks** in the database that the auth user still has the label we gave it, no password, no phone,
   no second factor and no other identity. If not, that user is thrown away and a new one is made (tested with each
   trigger switched off).

**Signing out everywhere = a new auth user.** On every teacher reset and every recovery, `pupils.auth_user_id` is set
to null in the same transaction and the old auth user is deleted through the admin API; the next session belongs to a
brand-new user. This does not depend on an admin "sign out by user id" call existing, and it is immediate: the
policies find no pupil for the old user, so even an access token that has not expired yet reads and writes nothing
(tested). A password or factor someone managed to attach dies with the old user.

Sign-up being off, the teacher's auth user is **created by the owner beforehand** with her Google address; her first
Google sign-in then lands on it. No teacher-code bridge is built: teacher Google sign-in is a prerequisite of the
read switch (section 8).

Rate limits (review S1): all sign-ins reach Supabase Auth from the functions' addresses, so 35 pupils signing in
within a minute share one limit. The owner raises the token-verification limit (section 9) and the live test signs in
35 pupils in parallel (section 10).

### 4.2 How the code, the pictures and the one-time code are stored

```
inner  = HMAC-SHA256(key = pepper, message = purpose | pupil id | secret)     purpose: "code", "pic", "otc"
stored = PBKDF2-HMAC-SHA256(password = inner, salt = 16 random bytes, 600,000 rounds, 32 bytes)
```

The two pictures are one secret, `"7>12"` (first, then second).

Honest strength (review S6):

- **Table leaked, pepper not:** nothing can be tested. This is the case the design is built for. The pepper (32
  random bytes, `PUPIL_PEPPER`) lives only in the functions' secrets; never in the database, a backup, the repo, the
  migration tool or a chat.
- **Table and pepper both leaked:** PBKDF2 is not a defence at this size. 10,000 codes and 380 picture pairs per
  pupil fall to one GPU in well under a minute for a whole class. The response is fixed: rotate the pepper, the
  teacher issues one-time codes to everyone, every pupil sets a new code and pictures. `pepper_id` is stored per row.
- Measured locally: 600,000 rounds take 0.11 s. A sign-in is 1 derivation, the first sign-in of a migrated pupil 3
  (old code, new code, pictures), recovery 3. The function CPU limit and whether Web Crypto counts against it are
  checked on the real project (section 10); `kdf_iter` is a setting and is stored per row.
- Rejected: Argon2id or scrypt (a WebAssembly dependency, and memory hardness changes little at 10,000 values);
  bcrypt inside the database (the pepper would travel into SQL and its logs).
- The comparison happens in the database, so the stored hash never leaves it. The review suggests a timing-safe
  compare in the function instead; we keep it in the database because what is compared are two PBKDF2 outputs the
  caller cannot choose or see, so comparison time tells an attacker nothing, and moving the stored hash into the
  function would widen what a function bug can leak.

**Weak codes**: this paragraph is kept in `docs/BACKEND.md` (the index), because `supabase/functions/tests/auth.test.ts` reads it from there.

**Hashes from the Sheet** (`SHA-256(salt + ":" + code)`, fast, so dangerous alone):

1. The migration tool runs on the owner's computer and never has the pepper. It writes the old salt and hash into
   `private.legacy_import`, which nothing but the server role can read.
2. A one-off admin function (`admin-wrap-legacy`, callable only with the server key) wraps each one as
   `PBKDF2(HMAC(pepper, "code-legacy" | pupil id | old hash))` into `pupil_secrets` (`code_algo = 'legacy-sha256'`)
   and deletes the staging row. The tool then checks the staging table is empty. Bare hashes exist in the new
   database for minutes, once.
3. First sign-in (**verify**): the function computes the old SHA-256 from the typed code, wraps it and compares.
   Right: the pupil must choose a new code and pictures in that same request (**upgrade**, 3B); the old form is then
   deleted. Nothing is opened before that, so nobody holding only a Sheet-era code that was left on a shared computer
   can enrol pictures quietly; and there is no "set my pictures" call for a signed-in session at all (review S5).
4. The CSV export stays outside the repo and is deleted after use; at retirement the Sheet's salt and hash columns
   are cleared (section 8).
