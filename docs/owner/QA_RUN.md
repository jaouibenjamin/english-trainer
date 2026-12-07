# QA run: 4 to 5 children on the new platform (Supabase only), Tue 1 and Wed 2 Dec 2026

The owner's plan, approved by him on 2026-11-30: on Tuesday he makes a separate **QA class** and signs in as its
teacher; from Wednesday 4 to 5 children of the class register in it **on their own phones**, from zero. Nothing is
imported from the Sheet. This is **not** the class's switch: `config.js` keeps the class on the Sheet, and only a
phone opened with `?new=1` talks to Supabase.

**What the owner accepted:** while a child's phone is in the test, what the child plays goes to the new system,
**not to the Sheet**: the teacher does not see those days in the regular game. The child's regular progress stays on
the phone, untouched, and comes back at the end (section 4).

**Never** put the class code, a child's name, a token, a password or your email address in a chat, a message to the
team, an issue, a commit or a workflow input (the inputs are public). They go only into the password manager and the
Supabase / Google dashboards.

Steps marked ⚠ change the project's data: the owner does them himself. 💻 = easier on the laptop; 📱 = phone is fine.

---

## 1. Tuesday: the QA class, you as its teacher, the keepalive (about 2.5 hours, 💻)

### 1.0 Before the button (10 minutes)
As `docs/owner/DAY0.md` "Before", steps 2 to 5: a new access token (7 days, this project only) and the database
password, both as secrets of the `supabase-setup` **environment** (never repository secrets).

### 1.1 Is the project on the latest database? (📱, 2 minutes, read-only)
Supabase → SQL editor:

```sql
select version from supabase_migrations.schema_migrations order by version desc limit 3;
```

- The top row is `0014`: go on. (The setup run of 29 Nov logged "migrations 0001 to 0014 applied" and region
  `eu-central-1`, Frankfurt; this confirms nothing changed since.)
- Lower: first bring it up to date, as `docs/owner/DAY0.md` G1: Actions → supabase-setup → Run workflow → branch
  `main`, confirm `setup trial`, mode `real`, tick **redeploy**. Green, and its step 8 says `register: PASS` and
  `sign in: PASS`. If it goes red, stop and send the lead the last line only.

### 1.2 ⚠ The QA class (5 minutes)
Actions → supabase-setup → Run workflow → branch `main`, confirm `setup trial`, mode **`add-class`**,
`class_name` **`QA`**, `grade` **`בדיקה`**. A grade of its own keeps the test off the board of grade ה׳.

**Done when** green and the log ends with "changes made". Its names are **first name + the surname's first letter**
("נועה כ."), as every class made since 0010. Then Supabase → Project Settings → Vault → `wi_class_code_QA` →
reveal, copy it into the password manager as "QA", then **delete that secret**. The 8-character code goes to the
children **on paper, in person**, never by message.

### 1.3 You as the teacher of QA (about 1 hour)
Follow `docs/owner/TEACHER.md` T1 to T6, with these changes:

| Step | Change |
|---|---|
| T1 step 3 | the test user is **your own** Google address |
| T4 | the user's email is **your own** Google address, exactly as Google spells it |
| T5 | `class_name` **`QA`** (not `Trial`) |
| T6 | you sign in yourself, at `https://jaouibenjamin.github.io/english-trainer/teacher.html?tsb=1` |

**Stop rule:** if Google asks for a credit card or a billing account at any step, **stop** and tell the lead (free
only). If T6 says "Signups not allowed" or "הכניסה לא הושלמה", **never switch sign-ups on**: use the fallback in 1.4
and send the lead that line; the children's test is not blocked by it.

### 1.4 ⚠ The children's names (10 minutes)
On the teacher page (T6), under "רשימת הכיתה", add each child: the first name and the surname's first letter, as
"נועה כ.". Two children with the same name and letter: a digit after the letter ("נועה כ2."). Never a surname.
Add one more for yourself: **`בודק ב.`** (for 1.5).

**Fallback** (the teacher page did not open): Supabase → SQL editor, the names typed there only:

```sql
insert into public.roster (class_id, name_key, display_name)
select c.id, app.name_key(n), n
from public.classes c, unnest(array['בודק ב.', 'נועה כ.']) n    -- your list here
where lower(c.name) = 'qa' and c.kind = 'class';
```

### 1.5 A rehearsal on your own phone (20 minutes)
Do on your phone exactly what a child does on Wednesday (section 2), as `בודק ב.`: register, play 10 answers, close
the tab, open it again, 1 more answer. Then the SQL of section 3: your row shows **11** today. Also try "שכחתי את
הקוד" once (the pictures). If anything is off, stop and send the lead what you saw (no names, no codes).

### 1.6 After the button (2 minutes)
Revoke the token and delete both environment secrets (`docs/owner/DAY0.md` step 9).

### 1.7 ⚠ The keepalive and the backup (💻, about 25 minutes; `docs/LIVE_STAGE.md` B4 and B8)
So the project survives an idle week after the test (section 6). In a terminal on the laptop:

1. **The backup key pair** (gpg asks for a passphrase: into the password manager):
   `gpg --quick-generate-key "word-islands backup" rsa4096 encr never`
   then the public key into a file: `gpg --armor --export "word-islands backup" > wi_backup_pub.asc`.
   **The offline copy of the private key:** `gpg --armor --export-secret-keys "word-islands backup" > wi_backup_private.asc`,
   copy that file to a USB stick (or the password manager as an attachment), then delete it from the laptop. The
   private key never goes to GitHub, Supabase or a chat.
2. **The export token** (shown once on the screen, never typed on a command line):
   `T=$(openssl rand -hex 32); echo "$T"` → into the password manager as "WI backup token";
   its hash: `printf %s "$T" | sha256sum | cut -d' ' -f1` (64 letters and digits; not secret).
3. **Into the project** (Supabase → SQL editor; the public key and the hash are not secret):

   ```sql
   update private.settings set
     backup_pubkey = $k$<paste the whole of wi_backup_pub.asc, BEGIN and END lines included>$k$,
     backup_token_hash = '<the 64-character hash>';
   ```
4. **GitHub** → `english-trainer` → Settings → Secrets and variables → Actions → **Repository** secrets:
   `SUPABASE_URL` = `https://<ref>.supabase.co`, `SUPABASE_ANON_KEY` = the publishable key, `BACKUP_TOKEN` = the token.
   **Not** the server key, the database password, the pepper or the private key.
5. Actions → **keepalive** → Run workflow → `main`. **Done when** green, the log says `ping ok`, and the run has a
   `backup` file (encrypted; only your private key opens it). Then `unset T` and close the terminal.

If it goes red, send the lead the last line of the log (it holds no secret).

---

## 2. Wednesday: each child, on their own phone (10 minutes each, with a parent)

1. **Open once:** `https://jaouibenjamin.github.io/english-trainer/?new=1&ds=1&hub=1&hist=1`
   (`ds=1` the new look, `hub=1` the home screen, `hist=1` the learning history; add `&learn=1`, the daily review,
   only if the lead says it is live by then). The phone remembers each switch; the address drops them at once, so a
   copied link carries nothing.
2. The screen **"רגע, זה מכשיר ניסיון"**: tap **"להמשיך לניסיון"**, the quiet button **under** the gold one (the gold
   one, "חזרה למשחק הרגיל", leaves the test).
3. **"נרשמים בפעם הראשונה"**: the class code (from the paper), the first name and the surname letter exactly as on
   your list, a 4-digit code (not 1234, not the phone's code), two secret pictures, the short story, the two pictures
   again from memory. **"נרשמתם!"**: the phone stays signed in.
4. Play as usual. The child's name shows as "נועה כ." on the QA board only.
5. **Forgot the code:** "שכחתי את הקוד" → class code and name → the two pictures in order (3 tries) → a new code and
   two new pictures. If the pictures do not work either: on your teacher page, a new 6-digit code for that child
   (shown once); the child taps "קיבלתי קוד מהמורה" and types it.

Do not post the link or the class code in the class's group: the code is what keeps others out.

---

## 3. Each evening (📱, 2 minutes, read-only)

Supabase → SQL editor. One row per child, numbered, no names:

```sql
select row_number() over (order by p.created_at) as row,
       (select count(*) from public.answers a where a.pupil_id = p.id and a.at >= date_trunc('day', now())) as today,
       coalesce((select sum((v->>0)::int) from public.progress g, jsonb_each(g.state->'st') e(k, v)
                 where g.pupil_id = p.id), 0) as played,
       (select count(*) from public.answers a where a.pupil_id = p.id) as counted
from public.pupils p
where p.class_id = (select id from public.classes where lower(name) = 'qa' and kind = 'class');
```

- `today` is how many answers each child gave today: does it match what they say they played?
- `played` against `counted`, as `docs/LIVE_STAGE.md` G1. A row that does not match, or a child who says progress
  was lost: send the lead the **row number** and the two numbers, never a name.
- Also Supabase → Reports / Usage once: everything far below the free limits (5 children are a tiny load).

---

## 4. The end of the test: back to the regular game (each phone, 1 minute)

Open once: `https://jaouibenjamin.github.io/english-trainer/?new=0&ds=0&hub=0&hist=0&learn=0`

- The phone forgets the test sign-in and every switch; the regular game opens with the child's **own progress as it
  was before the test** (the phone kept it, untouched).
- What was played during the test does **not** move to the regular game: it stays in the QA class until 5.
- A child who wants to go back into the test: `?new=1` again and "כבר נרשמתי".

---

## 5. ⚠ Cleanup: delete the QA class (💻, 5 minutes, on the date in the parents' note)

Deletes every child of QA with their sign-ins (also any removed to its hidden class), then the class and its test
grade. Supabase → SQL editor, **as one piece**:

```sql
begin;
select private.delete_pupil(p.id, p.class_id, null) from public.pupils p
 where p.class_id = (select id from public.classes where lower(name) = 'qa' and kind = 'class')
    or p.class_id in (select limbo_id from private.limbo
                      where class_id = (select id from public.classes where lower(name) = 'qa' and kind = 'class'));
delete from public.classes
 where id = (select id from public.classes where lower(name) = 'qa' and kind = 'class')
    or id in (select limbo_id from private.limbo
              where class_id = (select id from public.classes where lower(name) = 'qa' and kind = 'class'));
delete from private.grades g
 where g.label = 'בדיקה' and not exists (select 1 from public.classes c where c.grade_id = g.id);
commit;
```

**Done when** `select name from public.classes;` no longer lists `QA`. Then: in Authentication → Users, delete your
own teacher user if you will not need it (the real teacher gets her own later); the Google sign-in can stay on for
her. Each phone opens section 4's address once, if it has not yet.

---

## 6. Keeping the project awake

A free project pauses after 7 days with no activity. **Today the keepalive does not keep it awake:** its only run
(26 Nov, before the project existed) logged "not set up yet: nothing contacted", because the repository secrets of
`docs/LIVE_STAGE.md` B8 are not set. Its schedule, twice a week (Monday and Thursday), is enough once it is set up.

- **Step 1.7 on Tuesday sets it up** (B4 and B8). From then on it pings the project and takes an encrypted backup
  every Monday and Thursday, so an idle week after the test does not pause it.
- Setting only `SUPABASE_URL` and `SUPABASE_ANON_KEY` makes the ping work but the job red (the backup step wants its
  token too): do all of 1.7.
- If it ever pauses: Supabase → the project → **Restore** (free); nothing is lost, the children just cannot play
  until it is up.

---

## 7. What was not tested before this run

The flows are tested only against local stand-ins (`tests/supabase_mode.py`, `tests/signin.py`, `tests/teacher.py`).
On the real project only your own sign-in of 29 Nov. A teacher's Google sign-in has never happened for real (T6 is
the first). Phones: iOS 15.4 or later, or an up-to-date Chrome (`docs/LIVE_STAGE.md` E6).

## 8. After ship 19: the database up to 0021 (📱, about 10 minutes)

Only after the lead says ship 19 is on `main`: the button runs only from `main`, and before ship 19 `main` stops at
`0017`.

1. ⚠ Actions → supabase-setup → Run workflow → branch `main`, confirm `setup trial`, mode `real`. (If you want a look
   first, run the same with mode `dry-run`: it touches nothing.)
2. Wait for green (5 to 8 minutes). In the log, look for these four lines:
   - `migrations 0001 to 0021 applied; new in this run: …` (the ones that were missing, ending with `0021`);
   - `catalog seeded (102 items)`;
   - `raw_days = 14`;
   - `daily_days = 60`.
3. In step 8: `register: PASS`, `sign in: PASS`, `I forgot my code: PASS`, and "the throwaway class … deleted".
4. Anything red: stop. Send the lead the red line and the `Next:` line under it, nothing else. Do not run it again,
   and do not fix anything by hand.
5. Afterwards: a QA phone signs in and plays one level; `teacher.html` opens and shows the class.

**Not now: the content functions.** The button does not deploy the four Edge Functions of the content engine
(`request-upload`, `request-submit`, `builder-file`, `content-sweep`), and until they are deployed the keepalive's
sweep step answers 404, which is fine. When the lead says the content engine goes live, deploy them from the laptop,
in the repository folder: `for f in request-upload request-submit builder-file content-sweep; do supabase functions
deploy "$f"; done`. `supabase/config.toml` already turns their JWT check off, as their own code checks the caller.
