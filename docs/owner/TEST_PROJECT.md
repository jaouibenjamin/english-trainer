# The team's TEST project: what only Benji does (about 30 minutes, once)

A second, free Supabase project, used only by the team to try a ship before it reaches the real one (a new migration
such as 0012, a new function, the setup run itself). It never holds a child, a class code or anything copied from the
real project. Nothing here touches the real project, the Sheet or the class.

## Is a second free project possible? Yes, with one condition

Supabase's Free plan allows **2 active projects per person**, counted across all your organizations (paused projects
do not count) [supabase.com/pricing; docs: billing-on-supabase]. The real project is one; the test project is the
second. **The condition:** no other free project of yours is active. If an older one is (for example the first try,
made in Sydney), pause or delete it first; if the dashboard still refuses a new free project, stop and tell the lead.
Never pick a paid plan or add a card to get past the limit.

Free projects **pause after one week without use**. That is fine: a paused project costs nothing and does not count;
"Restore" (free) brings it back, and the team's run stops and says so if it finds it paused.

---

## T1. Make the project (📱, 5 minutes)

supabase.com → New project, in your own organization:
- name `wi-test`;
- database password: let Supabase generate it, save it in the password manager as **"WI test DB"** (a new one, never
  the real project's);
- region: **Central EU (Frankfurt), `eu-central-1`**, the specific one, not the general "Europe" (which may land in
  London or Zurich; a region can never be changed);
- plan: Free.

**Done when** the project is active. Its **ref** (Settings → General) is not a secret: send it to the lead, who
writes it in the repository as the test project's ref (as `supabase/project_ref` holds the real one).

## T2. A token that can reach only the test project (📱, 5 minutes)

supabase.com → Account → Access Tokens → Generate new token:
- name `wi-test-ci`;
- scope it to **one project: `wi-test`** (tokens can be scoped to projects and permissions; a scoped token starts
  with `sbp_fc`). Never a full-access token (shown as **Legacy**): that one can reach the real project too;
- permissions: only what the setup run uses, read-write where it writes: the database, Edge Functions, secrets, Auth
  settings; read for API keys and their secrets, and for project settings. If a permission's name on the page differs,
  pick the closest one and tell the lead its name;
- expiry: 30 days (renew it the same way when a run says it expired).

Copy it **straight into GitHub** (T3), never into a chat, a note, an issue or a commit.

## T3. A separate GitHub environment for it (📱, 5 minutes)

GitHub → `english-trainer` → Settings → Environments → New environment **`supabase-test`**:
- required reviewers: yourself (you approve each run; "Prevent self-review" off);
- deployment branches: **`main` and `game`** (the team tries a change on `game` before it ships; the token can only
  reach the test project, so this is safe);
- environment secrets, with names that are **not** the real ones, so no workflow can mix them up:
  `SUPABASE_TEST_ACCESS_TOKEN` (T2) and `SUPABASE_TEST_DB_PASSWORD` (T1).

Not a repository secret, ever: those are readable by a workflow on any branch.

**Done when** the environment shows the two secrets. Then tell the lead: "test project ready", and the ref. Nothing
else.

---

## What the team then runs against it (and never more)

Built in a separate, reviewed PR before first use (not in this one): a workflow `supabase-test` (dispatch only, the
`supabase-test` environment, pinned CLI, every value masked) that **refuses to run if its ref is the real project's
ref**. Each run waits for your approval in GitHub. (That PR also checks what a project-scoped token
can read: the setup tool's Free-plan check reads the organization, which such a token may not reach.) It runs, in order:
1. the setup tool against the test project: settings, migrations (the ones about to ship), the catalog, a pepper
   made inside the job, the functions, a trial class with the test names `Test` and `Tester` only;
2. `tests/live_check.py` against the test project's address with its publishable key (public by design);
3. a short sign-in check on the trial class (register, sign in, the boards), with made-up names only.

A ship goes to the real project only after the same run is green on the test project. The team never sees the
token, the database password, the secret keys or a class code: they live in the environment and the job hides them.

## Never copied from the real project into the test project (or back)

- any pupil, name, roster, teacher, sign-in, point or answer, and any backup or export of them;
- class codes, the pepper (`PUPIL_PEPPER`), Vault entries;
- the real project's keys (publishable, secret, `service_role`), its database password, its access token;
- the teacher's or anyone's Google sign-in settings (the test project has none: email only, sign-ups off).

The test project's names are made up (`Test`, `Tester`, `Dana T.`); its pepper and keys are its own; its
`ALLOWED_ORIGINS` is not the game's address, so the live game can never talk to it.

## Removing it

Supabase → `wi-test` → Settings → General → Delete project; revoke `wi-test-ci`; delete the `supabase-test`
environment. Nothing of the class depends on it.
