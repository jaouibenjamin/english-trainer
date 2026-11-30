### 4.3 The lockout

Every try is recorded **before** the slow hash is computed (`pending`), under a lock on that class and name, and
marked `ok` or `wrong` afterwards. Parallel guesses cannot slip past a limit; a try that crashes half way counts as
wrong. Names that do not exist go through the same steps, the same hash work and the same limits, and get the same
answer.

Who is asking (review S2, S3):

- **Known device:** after a correct sign-in the server hands the device a random token (256 bits). Only its HMAC is
  stored. A device counts as known for a pupil if it signed in correctly as that pupil in the last 30 days **and is
  not known for any other pupil** (a shared class computer is a stranger for everyone). A known device is judged
  only by its own wrong codes (10 a day), never by what strangers or unlocks did to the name, so the pupil's own phone
  always keeps its reserve (pre-live review S2; tested after strangers reached the ceiling of 29 through two unlocks).
- **Address:** `HMAC(today's random salt, address)`, 8 bytes kept; the raw address is never stored or logged by us
  and the salt is deleted after 2 days. The address is the **last** entry of `X-Forwarded-For` (the one the
  platform's proxy appends; the first is whatever the caller wrote), or a single-address header the platform sets,
  chosen with the function secret `CLIENT_IP_FROM` once section 10 item 10 shows which header the project uses
  (pre-live review S5). An IPv6 address counts by its /64 (a home or school has a whole /64), and a port is dropped.
  A request whose address cannot be read gets a bucket of its own, never one shared by all, and is counted in the
  teacher's `backend_health` (`unreadable_day`), so a wrong `CLIENT_IP_FROM` shows instead of quietly switching the
  per-address limits off.
  No guarantee rests on the address alone: the per-name and per-class limits below hold even if every request claims
  a new address.
- **All at once** (pre-live review S1): every limit is a count followed by a write, so the counts are taken under
  database advisory locks held to the end of the request: the address first, then the class and kind, then the name,
  each in its own key namespace (so a pupil called "Code" never shares the class's lock), and `auth_finish` takes the
  name lock before the attempt row, in the same order as a teacher's reset (no deadlock; both tested).
  Tested with 35 tries at the same moment: exactly 10 wrong picture pairs compared for the class (17 without the
  locks) and exactly 30 wrong codes from one address.

| Limit | Value | Counts |
|---|---|---|
| Wrong codes before a bucket locks | 5; then 5 min, 15 min, 1 h, 4 h, 4 h … Back to the start after 24 quiet hours or a correct sign-in. | per known device; per address and name for strangers |
| Wrong codes in 24 h, one address, one name | 10 | strangers |
| Wrong codes in 24 h, one address, **all names of a class** | 30 | strangers (review B2) |
| Wrong codes in 24 h, one name, strangers | **20** | every address together |
| Wrong codes in 24 h, one name, strangers including lifted tries | **29**: the daily ceiling, whatever was unlocked | known devices are not counted here and keep their own 10 |
| Wrong codes in 24 h, one class, strangers | 60 → the teacher sees "many wrong codes today"; 100 → sign-in from unknown devices is paused for the class until the count drops **or the teacher lifts it** | class brake; known devices are never paused |
| Wrong picture pairs, one name | **3 → recovery closed until the teacher reopens it** (review B1) | no decay |
| Wrong picture pairs in 24 h, one address, all names | 5 | |
| Wrong picture pairs in 24 h, one class | 10 → recovery by pictures is paused for the class until the count drops, teacher sees it | class brake |
| Recovery by pictures | once per pupil in 30 days; not at all while a teacher reset is waiting | |
| Wrong one-time codes | 5 per address, then that address is refused for this code; 30 in total, then the code is cancelled and the teacher sees it (review S4) | a bully with one network cannot burn it |
| Wrong class codes per address | 30 an hour, kept as one counter per address and hour, not a row per try | |
| Wrong class codes, all addresses together | 2,000 an hour, then everyone waits for the next hour | so forged addresses cannot grow the database (pre-live review S3) |
| Calls per address, any kind | 120 an hour | |
| Registrations per address | 60 an hour (a class registering from the school's one address must fit) | |
| New one-time codes, one teacher | 15 in 24 hours (`reset_teacher_day`), counted before the slow hash and again under her own lock; her count and cap are in `backend_health` (review of #86, S7) | each reset costs 600,000 hash rounds and signs the pupil out everywhere |

The teacher has two remedies, both in `teacher-reset` (review N1, N2): **unlock a pupil** clears that name's locks
and counters without touching the code or the pictures (for the pupil kept off the school computers by someone's
wrong guesses), and **lift the class brake** does the same for the class-wide pauses, so wrong codes before school
cannot cost a lesson. Each use is on record and counted. A lift must not hand whoever caused the lock a fresh day:
after an unlock the name gets a smaller allowance (5 wrong codes from strangers until the next day, not 20) and the
wrong codes before the unlock still count towards the name's daily ceiling of 29; a name can be unlocked at most 2
times a day. After a brake lift the class gets 30 more wrong codes from strangers that day, not another 100, and
the brake can be lifted at most 2 times a day (pre-live review S7).
Exempting "addresses that signed in correctly for this class in the last 30 days", as the review suggests, would
need the address kept 30 days (a per-class keyed hash could do it); we chose not to keep addresses longer than two
days.

What this gives, and what it does not:

- A lock stops **new sign-ins only**. Nothing in the save path reads these tables, so an open session keeps playing
  and saving (tested: a name closed by a bully, the pupil keeps saving).
- A classmate burning tries from one phone locks that phone and that network first, then at most the name for
  unknown devices for a day. The pupil's own known phone still gets in.
- A hard ceiling means a determined person with several networks can keep new devices out of one name, or pause
  unknown-device sign-in for a class, for a day. Open sessions and known devices are not affected, the teacher sees
  it, and her reset clears a name.
- A bully with many networks can still cancel a one-time code with 30 wrong tries (review N3). That only denies: the
  teacher sees it and issues another. Tries arriving together cannot pass 30: the 30th ends the code, and nothing
  after it is compared (tested with 45 at once).
- The one-time code is consumed in the same transaction that sets the new code, and the auth user is replaced before
  the session is issued.

Answers of the functions: `ok`, `class`, `pin` (name or code not right; also "no such pupil" and "code was reset"),
`locked` (with seconds to wait, or -1 for "ask the teacher", and `by`, whom it is for: `name` this name only,
`device` the pupil's own known device, `address` everyone at this network, `class` the whole class, `everyone` every
class this hour, `system` the copy phase; and `help`: `teacher` when her unlock, her class lift or a new code ends
it, `wait` when only time does (calls, wrong class codes and registrations per network per hour, every class this
hour, the copy phase), so a screen never promises a lift that cannot happen; `0008_lock_scope.sql`), `setup` (old code right, now choose the new code and
pictures), `weak` (code on the deny-list), `picture`, `otc`, `taken`, `roster`, `full`, `input`, `forbidden`, and for
the teacher `limit` (a third unlock of a name, or a third brake lift, in a day). `teacher-reset` checks that the pupil
is hers before any slow hashing, so a stranger's token makes it do no work (pre-live review N3).
