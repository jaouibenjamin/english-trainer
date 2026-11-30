## 3. The pupil's login, step by step (for the owner's approval)

What a pupil has to know: **the class code, their first name, a 4-digit code, and two secret pictures in order.**
Nothing else. No email, no phone, no birth date.

### A. First time: register

1. The pupil opens the game and taps "I'm new".
2. They type the class code the teacher gave the class (8 letters and digits, on the board).
3. They type their first name. It must be on the teacher's class list.
4. They choose a 4-digit code and type it twice. Codes that everybody tries first are refused with a friendly
   "pick a harder one": four equal digits, runs like 1234 or 4321, pairs like 1212, and years like 2015.
5. They are shown about 20 simple pictures (animals, fruit, objects; no characters, no brands) and tap **two, one
   after the other**: "first this one, then that one. They help you if you forget your code."
6. They are in. The device stays signed in.

### B. Signing in on another device (or after signing out)

1. Tap "I have a name already".
2. Type the class code, the first name and the 4-digit code.
3. They are in, with their progress. The device stays signed in.

Only for pupils who registered before the switch, the first time, in the same step: after their old code is accepted
they choose a **new** 4-digit code and their two pictures (A4, A5). Until that is done nothing is opened.

### C. Staying signed in

1. After A or B the device keeps a session. The pupil is not asked again on that device, also after closing the
   browser or restarting the phone.
2. The 4-digit code is **not kept on the device and is not sent again**. Saving progress uses the session only.
   (The new version keeps its own record on the device and never reads the old one; the old record, with the code
   the Sheet era kept, stays as it was for the way back (`docs/PHASE4.md` A) and goes when the Sheet is switched off.)
3. "Sign out" ends it for that device only (used on a shared computer).
4. A pupil who clears the browser's data, or gets a new phone, signs in again as in B.

### D. Wrong code

1. A wrong code says "the name or the code is not right". It says the same thing when the name does not exist.
2. After 5 wrong codes that device or network has to wait: 5 minutes, then 15 minutes, then 1 hour, then 4 hours.
3. No more than 20 wrong codes a day are accepted for one name from unknown devices, and no more than 30 a day from
   one network for all the names of a class together.
4. **A pupil who is already signed in is never thrown out by this.** They keep playing and saving. The pupil's own
   phone, if it signed in correctly in the last month, keeps a few tries of its own even when the name is closed for
   strangers.

### E. "I forgot my code"

1. On the sign-in screen the pupil taps "I forgot my code".
2. They type the class code and their first name.
3. They tap their two secret pictures in order.
4. They choose a new 4-digit code and **two new pictures**.
5. If the pictures were right: the new code is set, they are in, and every other device signed in as them is signed
   out at once.
6. If they were wrong: "that is not it". After **3 wrong tries** recovery for that name is closed until the teacher
   reopens it (F). Signing in with the code, and devices already signed in, are not affected.
7. A pupil can recover by pictures once in 30 days. A second time inside 30 days goes through the teacher.

### F. The teacher resets a code (the fallback)

1. The pupil tells the teacher they cannot get in.
2. The teacher opens the teacher screen (she signs in with Google), finds the name and taps "reset code".
3. The old code stops working at once, every device signed in as that pupil is signed out, and the locks on the name
   are cleared. The screen shows a **one-time code of 6 digits**, once. It works for 48 hours.
4. The pupil taps "I forgot my code", types the class code and their name, taps "I have a code from the teacher" and
   types the 6 digits. **While a reset is waiting, only the teacher's code works; the pictures do not.**
5. They choose a new 4-digit code and two new pictures.
6. Until step 5 is done nobody can sign in with that name. (Today the first person to type that name after a reset
   sets the new code, whoever they are. That hole is closed.)

### What the teacher sees

Next to each name: "locked N times today", "waiting for a new code" after a reset, "recovery closed". For the class:
"many wrong codes today" and "many wrong pictures today, recovery is paused until tomorrow". She never sees a code or
a picture.

### The numbers behind this, plainly

All of these assume secrets chosen at random. Children pick favourites (the cat, a birthday), so read every figure
as a **lower bound** on the attacker's chance; what really protects a class is that tries are few, counted across the
whole class, and shown to the teacher.

- Two pictures in order out of 20 are 380 possibilities. Three tries on one name: 0.79%. (One picture was 15%; two
  without order 1.6%. A swapped order uses one try, not three.)
- Pictures across a class: 5 wrong a day from one network, 10 wrong a day in the whole class, then recovery pauses for
  everybody until the count drops and the teacher is told. At most 2.6% a day that one account in the class falls;
  24.2% if she ignored it for 11 days, after which every name is closed.
- One targeted random code: from one network 10 wrong a day (0.1% a day, 3.1% a month); from many networks 20 a day
  (6.25% a month, 76% a year). So a code is not a secret for a year against someone determined; the teacher's
  "locked N times today" is what ends it.
- Spraying popular codes over a class is **not stopped, it is capped**: one network gets 30 wrong codes a day for the
  class, any number of networks 100 a day (the class brake). The expected accounts opened in a day are
  `wrong tries allowed x share of pupils whose code is among the codes tried / number of codes tried`. With 3 codes
  and 3% of pupils on them: about 1 account a day expected at the brake; from one network 0.3 expected a day, which
  is a 26% chance a day that at least one account opens. The weak-code rule
  exists to push that 3% towards zero: it refuses 970 of the 10,000 codes (below).
