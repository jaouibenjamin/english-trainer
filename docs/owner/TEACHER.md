# The teacher's first sign-in: what only Benji does (about 1 hour, once)

The teacher signs in to `teacher.html` with her own Google account. Before that, Google must know our sign-in page,
Supabase must know Google, and her user must exist with her as the teacher of a class. This page does it for the
**Trial** class first (made-up names only); her real class comes later (`docs/LIVE_STAGE.md` E8).

**Never** paste the Google client secret, her password or a token into a chat, a note, an issue, a commit or a screenshot. Her
email address goes only into the Google and Supabase dashboards, never into a workflow input (inputs are public).

Steps marked 💻 are easier on a laptop; 📱 works on the phone.

---

## T1. Google: the consent screen (💻, 10 minutes)

1. https://console.cloud.google.com, signed in with **your own** Google account (never the school's, never anyone
   else's). Top bar → the project picker → **New project** → name `word-islands-auth` → **Create**, then select it.
   It needs **no billing account**: if Google asks for a card or a billing account at any step, stop and tell the lead
   (the owner's rule: free only).
2. Menu → **APIs & Services** → **OAuth consent screen** (on newer pages: **Google Auth Platform**) → **Get started**:
   app name `ניצני אופק`, user support email: yours; audience: **External**; contact email: yours; agree; **Create**.
3. **Audience** → **Test users** → **Add users** → her Google address → **Save**. The publishing status stays
   **Testing**: only the addresses listed here can sign in.
4. Scopes / data access: add **nothing** (Supabase asks only for her email and name, which need no review).

**Done when** the consent screen says "Testing" and her address is under test users.

## T2. Google: the sign-in client (💻, 5 minutes)

1. **APIs & Services** → **Credentials** (or **Clients**) → **Create credentials / Create client** → **OAuth client ID**.
2. Application type: **Web application**; name `supabase`.
3. **Authorized redirect URIs** → **Add URI**, exactly this (the project's ref, `ibmhoqgpdbyfwrsnwqoy`, is public:
   it is in `supabase/project_ref`; the add-teacher run of T5 prints the same line as "Google sends her back to: …"):

   `https://ibmhoqgpdbyfwrsnwqoy.supabase.co/auth/v1/callback`

   Authorized JavaScript origins: leave empty.
4. **Create**. A window shows the **Client ID** and the **Client secret**. Keep that window open for T3.

**Done when** the client exists with exactly that one redirect URI.

## T3. Supabase: switch Google on (📱 or 💻, 5 minutes)

Supabase → your project → **Authentication** → **Sign In / Providers** → **Google** → **Enable**. Paste the Client ID
and the Client secret straight from the Google window (copy, paste, nothing in between) → **Save**. Leave every other
option as it is. Then close the Google window.

**Done when** Google shows "Enabled". From now on the setup run says `Google sign-in (for the teacher): on, client id
set` and leaves it on (every other sign-in provider stays off).

## T4. Supabase: her user (📱, 5 minutes)

**Authentication** → **Users** → **Add user** → **Create new user**:
- email: her Google address, exactly as her Google account spells it;
- password: let the password manager make a long random one and **do not keep it** (she never uses a password;
  Google is her way in);
- tick **Auto Confirm User** → **Create user**.

Then her row → copy the **User UID** (a long id with dashes).

**Done when** her row is there, confirmed, and you have her UID.

## T5. Make her the teacher of Trial (📱, 10 minutes)

The one button, as `docs/owner/DAY0.md` G3: the token and database password as environment secrets first, then
Actions → supabase-setup → Run workflow → branch `main`, confirm `setup trial`, mode **`add-teacher`**,
`class_name` **`Trial`**, `teacher_user_id` her UID (never her address).

**Done when** green, and the log says `the teacher of Trial added` and
`her user is confirmed: yes; her Google sign-in has landed on it: no` (the "no" is expected until T6). Revoke the
token and delete the secrets afterwards.

## T6. Her first sign-in, with her (📱, 15 minutes)

1. On her phone or laptop: https://jaouibenjamin.github.io/english-trainer/teacher.html?tsb=1 (the `?tsb=1` switch is
   needed once per device).
2. Google sign-in → her account. Google shows "Google hasn't verified this app": that is the Testing status of T1;
   she taps **Continue**.
3. She lands on the teacher page with "מחוברים בתור" and the Trial class: its pupils (the made-up test names) and the
   class list. In Trial she adds no real names.

**Done when** she sees the Trial class. Then run T5 again with the same inputs: it should now say
`her Google sign-in has landed on it: yes`.

---

## T7. Her week's material: a request, then her check of the level (📱 or 💻, 5 minutes each time)

Behind a second switch: the first time on each device she opens
https://jaouibenjamin.github.io/english-trainer/teacher.html?tsb=1&tup=1 (`?tup=0` takes it away). The section
**"בקשה לשלב חדש מהחומר של השבוע"** appears under her class.

**Sending the material** (she does this):

1. **כיתה או שכבה**, **מקצוע** (English only for now), **לאיזה שבוע**.
2. **עמודים**: e.g. "Fantastic 5, עמודים 12 עד 14". Pages alone are enough; files are optional.
3. **בחירת קבצים**: up to 5 files, PDF, JPEG or PNG, up to 10 MB each. A Word file: "Save as" → PDF first.
   **Blank pages only**: no children's names, no photos of children, no handwriting. A page like that is refused
   and deleted.
4. She ticks **"בדקתי: הדפים ריקים…"** and taps **שליחת הבקשה**. If the connection drops, she taps it again: the
   same request is used and it does not count again against her 5 a day (20 a month).
5. **הבקשות שלי** shows each request and its status: נשלחה → נקראה → בבנייה → **מוכנה לבדיקה שלך**. Until it
   is being built she can cancel it (**ביטול הבקשה**, asked twice).

**Checking the level** (she does this, when the status is **מוכנה לבדיקה שלך**):

1. **לבדוק את השלב**: the title and every word, exactly as the class will get them. Lines **we** wrote (an
   example sentence, an extra word) are highlighted and marked **"נכתב על ידינו"**: those are the ones to read
   most carefully.
2. Every word and translation exactly as in her material → **המילים שלי נכונות** (tap twice). The request then says
   it waits for you; nothing reaches the children yet.
3. Something to change → **יש מה לתקן** → she writes what (plain words, no links) → **שליחת התיקון**. The request
   goes back to נשלחה; a new version comes back to her to check again.

**Then you** release the confirmed level to the class (the third gate, `docs/CONTENT_ENGINE.md`). A level she has
not confirmed is never released.

**If something looks wrong:** "השלב עוד לא מוכן לבדיקה" means it is being built; "השלב הזה כבר עודכן…" means a newer
version came (the list refreshes by itself); any other message: she sends you a screenshot of it, never of the
pages themselves.

---

## Not verified yet, and how the first try shows it

Sign-ups are off on the project. Her Google sign-in must therefore find the user made for her in T4 (same address)
and attach her Google account to it. No local test can show this; T6 is the first time it happens. What T6 can show:

- **It works**: she is on the teacher page, and the T5 rerun says `landed on it: yes`.
- **"Signups not allowed" / back on the page with "הכניסה לא הושלמה"**: Google did not find her user. Check that the
  address in T4 is exactly her Google address. If it is, stop and send the lead that line. **Never switch sign-ups on**
  to get past it.
- **"Access blocked" / "not a test user"**: her address is missing in T1 step 3.
- **"redirect_uri_mismatch"**: the redirect URI in T2 is not exactly the line above.

## Undoing it

Supabase → Authentication → Google → disable; Google Cloud → delete the client (or the whole project); Supabase →
Authentication → Users → delete her user (her teacher row goes with it).
