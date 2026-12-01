#!/usr/bin/env python3
"""The one-button setup of the Supabase project for the trial: docs/owner/DAY0.md without the laptop.

Run by .github/workflows/supabase-setup.yml (workflow_dispatch, the owner only), never by hand from a chat session.
The repository is public, so its Actions log is world-readable: nothing secret may reach stdout or stderr. Every key
this tool fetches, the pepper it makes and the trial class's code are announced to GitHub with ::add-mask:: before
anything else is done with them, and every line printed (also the CLI's output) goes through redact() as well.

In order, each step first reads what is there and changes only what differs (a second run changes nothing and says
so):
  0. the project: ACTIVE_HEALTHY, region eu-*, organization on the free plan; public empty with no auth users and no
     storage buckets (a new project), or holding exactly our own migrations (a run that stopped half way). Anything
     else: stop before writing anything.
  1. Auth: sign-ups OFF first (before any table exists), then the rest of A3, A5 to A8 through the Management API.
  2. the API exposes schema public only (A9); pg_graphql off; pg_cron on; no table in the realtime publication.
  3. supabase db push (every migration), the catalog seed, the history windows: raw_days = 14, daily_days = 60.
  4. function secrets: PUPIL_PEPPER (made here with openssl, set once, never shown, never replaced) and
     ALLOWED_ORIGINS.
  5. the five functions (not admin-wrap-legacy); already deployed ones are left alone unless --redeploy.
  6. the trial class "Trial" (through admin-class, the only code path that makes a class code), its code stored in the
     project's Vault for the owner to copy in the dashboard; the roster of made-up test names (TRIAL_PUPILS).
  7. live_check.py --stage 1 with the publishable key; the checklist of what only the dashboard can set; the reminder
     to revoke the access token.
  8. a sign-in round trip through the deployed functions (register, sign in, "I forgot my code") on a throwaway
     class, deleted after with its pupil, sign-in user and attempts; a failure makes the run red.

  --rotate-trial does only this: a new code for the trial class (admin-class rotate), put in the Vault. For when the
  code was lost (the Vault refused it, the answer never came, or it was deleted before it was copied).

    python3 tools/supabase_setup.py --confirm "setup trial" --cli /path/to/supabase
        needs SUPABASE_ACCESS_TOKEN and SUPABASE_DB_PASSWORD in the environment
    --dry-run --api http://127.0.0.1:PORT --project-url http://127.0.0.1:PORT --cli tests/setup_fake_cli.py
        what tests/setup_check.py runs against its stand-in of the Management API and a local database"""
import argparse, glob, hashlib, json, os, re, signal, subprocess, sys, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_FILE = os.path.join(ROOT, 'supabase', 'project_ref')   # the one place the project's ref is written (tools/project_ref.py)


def project_ref():
    try:
        return open(REF_FILE, encoding='utf-8').read().strip()
    except OSError:
        return ''
CONFIRM = 'setup trial'
FUNCTIONS = ['pupil-login', 'pupil-register', 'pupil-recover', 'teacher-reset', 'admin-class']
ORIGIN = 'https://jaouibenjamin.github.io'
GAME = ORIGIN + '/english-trainer/'
# made-up first names for adult testers, plainly not people (docs/owner/DEMO.md); a run adds the ones a trial lacks
TRIAL, TRIAL_PUPILS = 'Trial', ['Test', 'Tester', 'Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot']
VAULT_NAME = 'wi_trial_class_code'
OK_NAME = re.compile(r'[^\x00-\x1f\x7f\'"\\]{1,40}')     # a class or grade name: no control characters, no quotes, no backslash


def lit(v):
    """A checked name as an SQL literal (OK_NAME has already refused quotes and backslashes)."""
    if not OK_NAME.fullmatch(v):
        raise Stop('a name with characters that are not allowed')
    return "'" + v + "'"
# The settings of DAY0.md section 1 that the Management API can set. Every external_*_enabled other than email is
# switched off too, except Google: the owner switches it on in the dashboard for the teacher (docs/owner/TEACHER.md),
# and a run leaves it exactly as it finds it and says which (KEEP).
AUTH = {
    'external_email_enabled': True, 'mailer_autoconfirm': False, 'mailer_secure_email_change_enabled': True,
    'external_anonymous_users_enabled': False, 'external_phone_enabled': False,
    'security_manual_linking_enabled': False,
    'mfa_totp_enroll_enabled': False, 'mfa_phone_enroll_enabled': False, 'mfa_web_authn_enroll_enabled': False,
    'jwt_exp': 3600, 'refresh_token_rotation_enabled': True, 'security_refresh_token_reuse_interval': 10,
    'site_url': GAME, 'uri_allow_list': GAME + 'teacher.html',
}
KEEP = {'external_google_enabled'}   # left as the owner set it; its client id is checked, its secret masked, never printed
RAW_DAYS, DAILY_DAYS = 14, 60   # the history windows (step 3): raw answer rows, then the daily roll-up
RATE_VERIFY = 150          # token verifications per 5 minutes: at least this (A7); a higher value is left as it is


class Stop(Exception):
    pass


def ours():
    """Our migrations as the CLI records them (the version is the part before the first _), and the tables they make."""
    files = sorted(glob.glob(os.path.join(ROOT, 'supabase', 'migrations', '*.sql')))
    tables = set()
    for f in files:
        tables |= set(re.findall(r'create table (?:if not exists )?public\.([a-z_][a-z0-9_]*)', open(f, encoding='utf-8').read(), re.I))
    return [os.path.basename(f).split('_')[0] for f in files], tables


class Setup:
    def __init__(self, a):
        self.a = a
        self.ref = a.ref
        self.token = os.environ.get('SUPABASE_ACCESS_TOKEN', '')
        self.dbpw = os.environ.get('SUPABASE_DB_PASSWORD', '')
        self.hidden = []
        self.changed, self.manual = [], []
        self.next_said = False

    # ---------- output: nothing secret, ever ----------
    @staticmethod
    def forms(v):
        """A value as it may appear in output: as it is, URL-encoded (a connection string, a query) and JSON-encoded."""
        return {v, urllib.parse.quote(v, safe=''), urllib.parse.quote_plus(v), json.dumps(v)[1:-1]}

    def mask(self, v):
        if v:
            for f in sorted(self.forms(v), key=len, reverse=True):
                if f not in self.hidden:
                    sys.stdout.write(f'::add-mask::{f}\n'); sys.stdout.flush()
                    self.hidden.append(f)

    def redact(self, s):
        for v in sorted(self.hidden, key=len, reverse=True):
            if v and len(v) >= 6:
                s = s.replace(v, '***')
        return s

    def say(self, s=''):
        print(self.redact(str(s)), flush=True)

    def change(self, what):
        self.changed.append(what)
        self.say(f'  changed: {what}')

    # ---------- the Management API ----------
    def http(self, method, url, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={**(headers or {}), **({'content-type': 'application/json'} if data else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read().decode() or 'null'
                return r.status, json.loads(raw) if raw.strip()[:1] in '[{"' or raw.strip() in ('null', 'true', 'false') else raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode(errors='replace')
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw

    def api(self, method, path, body=None, ok=(200, 201, 204)):
        s, j = self.http(method, self.a.api + path, body, {'authorization': f'Bearer {self.token}'})
        if s not in ok:
            raise Stop(f'{method} {path.split("?")[0]}: HTTP {s} {self.redact(json.dumps(j) if not isinstance(j, str) else j)[:300]}')
        return j

    def sql(self, query):
        return self.api('POST', f'/v1/projects/{self.ref}/database/query', {'query': query}, ok=(200, 201))

    def rows(self, select):
        r = self.sql(f"select coalesce(json_agg(wi_row), '[]'::json) as rows from ({select}) wi_row")
        v = (r or [{}])[0].get('rows', [])
        return json.loads(v) if isinstance(v, str) else v

    def one(self, select):
        r = self.rows(select)
        return next(iter(r[0].values())) if r else None

    # ---------- 0. the project ----------
    def check_project(self):
        self.say('0. the project')
        p = self.api('GET', f'/v1/projects/{self.ref}')
        status, region, org = p.get('status'), p.get('region', ''), p.get('organization_id')
        self.say(f'  status {status}, region {region}')
        if status != 'ACTIVE_HEALTHY':
            raise Stop(f'the project is {status}, not ACTIVE_HEALTHY. Next: restore it in the Supabase dashboard (free), then run again')
        if not str(region).startswith('eu-'):
            raise Stop(f'the region is {region}, not in the EU (DAY0.md step 0), and a region cannot be changed. Next: create a new '
                       'project in Frankfurt (eu-central-1) on the Free plan and send the lead its ref; keep this one untouched')
        o = self.api('GET', f'/v1/organizations/{org}')
        plan = str(o.get('plan', '')).lower()
        self.say(f'  plan {plan or "(not given)"}')
        if plan != 'free':
            raise Stop(f'the organization\'s plan is "{plan}", not free (the owner\'s rule: free only). Next: tell the lead')
        versions, tables = ours()
        have = [r['t'] for r in self.rows("select tablename as t from pg_tables where schemaname = 'public'")]
        hist = []
        if self.one("select to_regclass('supabase_migrations.schema_migrations') is not null as e"):
            hist = [r['v'] for r in self.rows('select version as v from supabase_migrations.schema_migrations order by version')]
        if not have and not hist:
            users = self.one('select count(*) as n from auth.users')
            buckets = self.one('select count(*) as n from storage.buckets') if self.one("select to_regclass('storage.buckets') is not null as e") else 0
            if users or buckets:
                raise Stop(f'public is empty but the project is not new ({users} auth users, {buckets} storage buckets). '
                           'Next: tell the lead these two numbers')
            self.say('  public is empty, no auth users, no storage buckets: a fresh project')
        elif hist == versions[:len(hist)] and set(have) <= tables:
            self.say(f'  it holds our own migrations {", ".join(hist) or "(none recorded)"} and nothing else: carrying on')
        else:
            foreign = sorted(set(have) - tables)[:10]
            raise Stop(f'public is not empty and not ours ({len(have)} tables, e.g. {foreign or have[:10]}; migrations {hist[:10]}): '
                       'Next: tell the lead this line')
        self.versions = versions

    # ---------- 1. Auth ----------
    def auth(self):
        self.say('1. Auth settings')
        path = f'/v1/projects/{self.ref}/config/auth'
        cfg = self.api('GET', path)
        if cfg.get('disable_signup') is not True:
            self.api('PATCH', path, {'disable_signup': True})
            if self.api('GET', path).get('disable_signup') is not True:
                raise Stop('sign-ups could not be switched off. Next: switch them off in the dashboard (DAY0.md section 1, A3), then run again')
            self.change('sign-ups OFF')
        else:
            self.say('  sign-ups already OFF')
        cfg = self.api('GET', path)
        for k, v in cfg.items():                     # a provider's secret, whatever it is called, is hidden from the log
            if re.fullmatch(r'external_[a-z0-9_]+_secret', k) and isinstance(v, str) and v:
                self.mask(v)
        want = dict(AUTH)
        for k, v in cfg.items():
            if re.fullmatch(r'external_[a-z0-9_]+_enabled', k) and k not in want and k not in KEEP and v is True:
                want[k] = False
        google = cfg.get('external_google_enabled') is True
        has_id = bool(str(cfg.get('external_google_client_id') or '').strip())
        has_secret = bool(str(cfg.get('external_google_secret') or '').strip())      # yes or no only, the value never
        self.say(f'  Google sign-in (for the teacher): {"on" if google else "off"}'
                 + (f', client id {"set" if has_id else "MISSING"}, secret {"set" if has_secret else "MISSING"}' if google
                    else ' (docs/owner/TEACHER.md switches it on)'))
        if google and not (has_id and has_secret):
            self.manual.append('Authentication → Google is on but its client id or secret is missing: docs/owner/TEACHER.md, step T3')
        if not isinstance(cfg.get('rate_limit_verify'), int) or cfg['rate_limit_verify'] < RATE_VERIFY:
            want['rate_limit_verify'] = RATE_VERIFY
        diff = {k: v for k, v in want.items() if cfg.get(k) != v}
        if diff:
            s, _ = self.http('PATCH', self.a.api + path, diff, {'authorization': f'Bearer {self.token}'})
            if s not in (200, 201, 204):                  # one field the API does not take: set the others one by one
                for k, v in diff.items():
                    self.http('PATCH', self.a.api + path, {k: v}, {'authorization': f'Bearer {self.token}'})
            now = self.api('GET', path)
            for k, v in diff.items():
                if now.get(k) == v:
                    self.change(f'{k} = {v}')
                else:
                    self.manual.append(f'Authentication: set {k} to {v} by hand (the API did not take it)')
        else:
            self.say('  the other Auth settings are already right')

    # ---------- 2. API, extensions, realtime ----------
    def api_and_extensions(self):
        self.say('2. API schemas, extensions, realtime')
        pg = self.api('GET', f'/v1/projects/{self.ref}/postgrest')
        if str(pg.get('db_schema', '')).replace(' ', '') != 'public':
            self.api('PATCH', f'/v1/projects/{self.ref}/postgrest', {'db_schema': 'public'})
            self.change('exposed schemas: public only')
        else:
            self.say('  exposed schemas: public only already')
        ext = {r['e'] for r in self.rows('select extname as e from pg_extension')}
        if 'pg_graphql' in ext:
            try:
                self.sql('drop extension if exists pg_graphql')
                self.change('pg_graphql off')
            except Stop as e:
                self.manual.append(f'Database → Extensions: switch pg_graphql off ({e})')
        else:
            self.say('  pg_graphql already off')
        if 'pg_cron' not in ext:
            try:
                self.sql('create extension if not exists pg_cron with schema pg_catalog')
                self.change('pg_cron on')
            except Stop:
                # migration 0003 creates it too; after db push, database() stops if the nightly job is not there
                self.say('  pg_cron: not switched on here; migration 0003 tries again, and step 3 checks the nightly job'
                         + (' (not available in the dry run: local database)' if self.a.dry_run else ''))
        else:
            self.say('  pg_cron already on')
        if self.one("select count(*) as n from pg_publication_tables where pubname = 'supabase_realtime'"):
            self.manual.append('Database → Publications: take every table out of supabase_realtime (realtime off)')
        else:
            self.say('  realtime: no table published')

    # ---------- 3. the database ----------
    def cli(self, *args, input_=None):
        cmd = [self.a.cli] + list(args)
        env = dict(os.environ)
        env['SUPABASE_ACCESS_TOKEN'], env['SUPABASE_DB_PASSWORD'] = self.token, self.dbpw   # the CLI reads both from env
        r = subprocess.run(cmd, cwd=ROOT, env=env, input=input_, capture_output=True, text=True, timeout=1800)
        for line in (r.stdout + r.stderr).splitlines():
            self.say('  | ' + line)
        if r.returncode:
            raise Stop(f'supabase {" ".join(args[:2])} failed (exit {r.returncode})')
        return r.stdout + r.stderr

    def history(self):
        if not self.one("select to_regclass('supabase_migrations.schema_migrations') is not null as e"):
            return []
        return [r['v'] for r in self.rows('select version as v from supabase_migrations.schema_migrations order by version')]

    def database(self):
        self.say('3. migrations, catalog, history windows')
        if self.history() == self.versions:
            self.say(f'  migrations {self.versions[0]} to {self.versions[-1]} already applied')
        else:
            before = set(self.history())
            self.cli('link', '--project-ref', self.ref)
            self.cli('db', 'push', '--include-all', input_='y\n')
            if self.history() != self.versions:
                raise Stop(f'after db push the project records {self.history()}, not {self.versions}')
            # a stable start the owner's docs quote, then the ones this run added (review of the seventh ship)
            new = [v for v in self.versions if v not in before]
            self.change(f'migrations {self.versions[0]} to {self.versions[-1]} applied; new in this run: {", ".join(new)}')
        if self.one("select to_regclass('cron.job') is not null as e"):
            if not self.one("select count(*) as n from cron.job where jobname = 'wi-maintenance'"):
                raise Stop('the nightly maintenance is NOT scheduled (cron job wi-maintenance missing)')
            self.say('  maintenance is scheduled: every night at 02:17 UTC')
        elif not self.a.dry_run:
            raise Stop('pg_cron is missing: the nightly maintenance is NOT scheduled')
        seed = open(os.path.join(ROOT, 'supabase', 'seed', 'catalog.sql'), encoding='utf-8').read()
        m = re.search(r'--\s*(\d+) items, (\d+) levels', seed)
        n_items, n_levels = (int(m.group(1)), int(m.group(2))) if m else (None, None)
        have = (self.one('select count(*) as n from public.items'), self.one('select count(*) as n from public.levels'))
        if m and have == (n_items, n_levels):
            self.say(f'  catalog already seeded ({n_items} items, {n_levels} levels)')
        else:
            self.sql(seed)
            self.change(f'catalog seeded ({self.one("select count(*) as n from public.items")} items)')
        # the history windows (docs/CONTENT_ENGINE.md section 4, "before the grade's classes move"): raw answer rows
        # for 14 days, then one row per pupil, day and item for 60; that keeps 12 classes near 200 MB of the free
        # plan's 500. raw_days stays at 7 or more (the weekly boards, week_guard below); the insights' 28-day window
        # reads both stores, so it is whole with these
        for col, want in (('raw_days', RAW_DAYS), ('daily_days', DAILY_DAYS)):
            if self.one(f'select {col} as n from private.settings') != want:
                self.sql(f'update private.settings set {col} = {want}')
                self.change(f'{col} = {want}')
            else:
                self.say(f'  {col} already {want}')

    # ---------- 4. function secrets ----------
    def function_secrets(self):
        self.say('4. function secrets')
        have = {s.get('name'): s.get('value') for s in (self.api('GET', f'/v1/projects/{self.ref}/secrets') or [])}
        if 'PUPIL_PEPPER' in have:
            self.say('  PUPIL_PEPPER already set: left as it is (it is never replaced)')
        else:
            r = subprocess.run(['openssl', 'rand', '-base64', '32'], capture_output=True, text=True)
            pepper = r.stdout.strip()
            if r.returncode or len(pepper) < 40:
                raise Stop('openssl could not make the pepper')
            self.mask(pepper)
            self.api('POST', f'/v1/projects/{self.ref}/secrets', [{'name': 'PUPIL_PEPPER', 'value': pepper}])
            del pepper
            self.change('PUPIL_PEPPER set (made in this job; nobody has seen it)')
        if have.get('ALLOWED_ORIGINS') in (hashlib.sha256(ORIGIN.encode()).hexdigest(), ORIGIN):
            self.say('  ALLOWED_ORIGINS already set')
        else:
            self.api('POST', f'/v1/projects/{self.ref}/secrets', [{'name': 'ALLOWED_ORIGINS', 'value': ORIGIN}])
            self.change('ALLOWED_ORIGINS set')

    # ---------- 5. functions ----------
    def functions(self):
        self.say('5. functions')
        have = {f.get('slug') for f in (self.api('GET', f'/v1/projects/{self.ref}/functions') or [])}
        for f in FUNCTIONS:
            if f in have and not self.a.redeploy:
                self.say(f'  {f} already deployed')
                continue
            self.cli('functions', 'deploy', f, '--project-ref', self.ref, '--use-api')
            self.change(f'{f} deployed')
        if 'admin-wrap-legacy' in have:
            self.manual.append('Edge Functions: delete admin-wrap-legacy (the Sheet import, not used in the fresh start)')

    # ---------- 6. the trial class ----------
    def trial(self):
        self.say('6. the trial class')
        cid = self.one(f"select id::text as id from public.classes where name = '{TRIAL}' order by created_at limit 1")
        if cid:
            if self.one(f"select count(*) as n from vault.secrets where name = '{VAULT_NAME}'") if self.vault() else 0:
                self.say(f'  {TRIAL} already exists; its code is in the Vault as {VAULT_NAME}')
            else:
                self.say(f'  {TRIAL} already exists; its code is not in the Vault (copied and deleted, or never stored)')
                self.manual.append(f'if you do not have the {TRIAL} class code: run this workflow again with mode rotate-trial '
                                   f'(a new code, put in the Vault as {VAULT_NAME})')
        else:
            if not self.vault():
                self.say(f'  the Vault is not there (no vault.create_secret): {TRIAL} is NOT made here, so its code cannot be lost')
                self.manual.append('the Vault is not available: make the trial class by hand (docs/owner/DAY0.md step 7)')
                return
            self.say(f'  {TRIAL} does not exist yet: making it through admin-class, its code going to the Vault')
            code, cid = self.admin_class({'action': 'create', 'name': TRIAL, 'grade': '5'})
            self.change(f'class {TRIAL} made')                # recorded before the Vault, so a stop after it says so
            self.store_code(code, 'made')
            del code
            # the trial is as the one made before 0010 (docs/GRADES_V1.md): first names alone (Test, Tester), no grade, so
            # it is on no grade board
            if self.one("select count(*) as n from information_schema.columns where table_schema = 'public' and table_name = 'classes' and column_name = 'name_form'"):
                self.sql(f"update public.classes set name_form = 'first', grade_id = null where id = '{cid}'")
        names = ', '.join(f"'{x}'" for x in TRIAL_PUPILS)
        n = self.one(f"select count(*) as n from public.roster where class_id = '{cid}' "
                     f"and name_key in (select app.name_key(x) from unnest(array[{names}]) x)")
        if n != len(TRIAL_PUPILS):
            self.sql(f"insert into public.roster (class_id, name_key, display_name) select '{cid}', app.name_key(n), n "
                     f"from unnest(array[{names}]) n on conflict do nothing")
            self.change(f'roster of {TRIAL}: {", ".join(TRIAL_PUPILS)}')
        else:
            self.say(f'  roster of {TRIAL} already {", ".join(TRIAL_PUPILS)}')

    def vault(self):
        # by name, not by an exact signature: the hosted create_secret has more parameters, with defaults
        # (new_secret, new_name, new_description, new_key_id), so to_regprocedure('...(text,text,text)') found nothing
        return self.one("select exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
                        "where n.nspname = 'vault' and p.proname = 'create_secret') as e")

    def admin_class(self, body):
        """Calls the project's admin-class with a server key (the legacy service_role key first, then the secret key);
        returns (class_code, class_id), both checked, the code masked before anything else."""
        keys = self.api('GET', f'/v1/projects/{self.ref}/api-keys?reveal=true') or []
        cands = [k.get('api_key') for k in keys if k.get('name') == 'service_role'] + \
                [k.get('api_key') for k in keys if k.get('type') == 'secret']
        cands = [k for k in cands if k]
        for k in cands:
            self.mask(k)
        made = None
        for k in cands:
            s, j = self.http('POST', f'{self.a.project_url}/functions/v1/admin-class', body, {'authorization': f'Bearer {k}', 'apikey': k})
            if s == 200 and isinstance(j, dict) and j.get('ok'):
                made = j
                break
        del cands, keys
        if not made:
            raise Stop(f'admin-class refused every server key or did not answer ({body["action"]}): nothing was stored. '
                       f'If the class now exists, run again with mode rotate-trial; otherwise make it by hand (DAY0.md step 7)')
        code = str(made.get('class_code', ''))
        self.mask(code)
        cid = str(made.get('class_id', body.get('class_id', '')))
        if not re.fullmatch(r'[A-Z0-9]{8}', code) or not re.fullmatch(r'[0-9a-f-]{36}', cid):
            raise Stop('admin-class answered in an unexpected shape: run again with mode rotate-trial')
        return code, cid

    def store_code(self, code, how, vault_name=VAULT_NAME, label=TRIAL):
        note = 'A class code (docs/owner/DAY0.md): copy it into the password manager, then delete this secret'
        vn = lit(vault_name)
        try:                                            # named arguments: the hosted functions have more, with defaults
            if self.one(f"select count(*) as n from vault.secrets where name = {vn}"):
                self.sql(f"select vault.update_secret(id, new_secret => '{code}') from vault.secrets where name = {vn}")
            else:
                self.sql(f"select vault.create_secret(new_secret => '{code}', new_name => {vn}, new_description => '{note}')")
        except Stop:
            raise Stop(f'the {label} class code was {how} but could not be put in the Vault, so it is lost: '
                       'run this workflow again with mode rotate-trial for a new one' if label == TRIAL else
                       f'the {label} class code was {how} but could not be put in the Vault, so it is lost. Next: tell the lead '
                       '(admin-class rotate gives it a new one)')
        self.change(f'its code put in the Vault as {vault_name}')

    # ---------- add-class, add-teacher: the owner's steps for more classes (docs/GRADES_V1.md) ----------
    def week_guard(self):
        # the weekly boards (0012) sum this week's points from the ledger; the nightly roll-up merges rows older than
        # raw_days, and merged rows are left out of the week, so below 7 a week loses points without a word
        n = self.one('select raw_days as n from private.settings')
        if n is None:      # fail closed: no settings row (or no value) is not a safe window
            raise Stop('raw_days could not be read (private.settings has no row; the migrations make it). '
                       'Next: tell the lead this line; do not add classes or teachers until it is fixed')
        if n < 7:
            raise Stop(f'raw_days is {n}, below 7: the weekly boards would miss points of this week. '
                       f'Next: run mode real (it sets raw_days back to {RAW_DAYS}), then run this again')

    def add_class(self, name, grade):
        self.say(f'add a class: {name} in grade {grade}')
        self.week_guard()
        if name.strip().casefold() == TRIAL.casefold():
            raise Stop(f'"{name}" is the trial class\'s name. Next: give the real class its own name (e.g. ה׳2)')
        if self.one(f"select count(*) as n from public.classes where name = {lit(name)} and kind = 'class'"):
            self.say(f'  {name} already exists: nothing to do (its code was put in the Vault as wi_class_code_{name} when it was made)')
            return
        if not self.vault():
            raise Stop('the Vault is not available, so the new class\'s code could not be kept. Next: tell the lead')
        self.say(f'  about to make {name} in grade {grade}; its code goes into the Vault as wi_class_code_{name}')
        code, _ = self.admin_class({'action': 'create', 'name': name, 'grade': grade})
        self.change(f'class {name} made in grade {grade}')
        self.store_code(code, 'made', f'wi_class_code_{name}', name)
        del code

    def add_teacher(self, user_id, class_name):
        self.say(f'add the home teacher of {class_name}')
        self.week_guard()
        if self.one(f"select count(*) as n from auth.users where id = '{user_id}' and email like 'p-%@pupils.invalid'"):
            raise Stop('that user id is a pupil\'s sign-in user, not a teacher\'s. Next: copy the id of the user made with her address '
                       '(docs/owner/TEACHER.md, step T4)')
        self.say(f'  about to add the user {user_id} as the home teacher of {class_name} (if she is not already)')
        r = self.one(f"select private.teacher_add('{user_id}', {lit(class_name)}) as r")
        if r == 'class':
            raise Stop(f'there is no class named {class_name}. Next: check the name, or make it first with mode add-class')
        if r == 'user':
            raise Stop('there is no user with that id. Next: Supabase → Authentication → Add user (her address), then copy its user id')
        if r == 'already':
            self.say(f'  she is already the teacher of {class_name}: nothing to do')
        elif r != 'ok':
            raise Stop(f'teacher_add answered {r!r}')
        else:
            self.change(f'the teacher of {class_name} added (by user id)')
        self.teacher_state(user_id)

    def teacher_state(self, uid):
        """What the owner can check about the teacher's sign-in, yes or no only (never her address): her user is
        confirmed, and her Google sign-in has landed on it. The second is the one thing no local test can show
        (sign-ups are off, so Google must find the user made for her); it turns yes at her first sign-in, and running
        add-teacher again then says so."""
        st = (self.rows(f"""select u.email_confirmed_at is not null as confirmed,
            exists (select 1 from auth.identities i where i.user_id = u.id and i.provider = 'google') as google
            from auth.users u where u.id = '{uid}'""") or [{}])[0]
        yn = lambda v: 'yes' if v is True else 'no'
        self.say(f'  her user is confirmed: {yn(st.get("confirmed"))}; her Google sign-in has landed on it: {yn(st.get("google"))}'
                 + ('' if st.get('google') is True else ' (yes after her first sign-in at teacher.html?tsb=1; run add-teacher again to see it)'))
        self.say(f'  Google sends her back to: {self.a.project_url}/auth/v1/callback (the redirect URI of the OAuth client in Google Cloud)')
        if st.get('confirmed') is not True:
            self.manual.append('her user is not confirmed: Supabase → Authentication → Users → her row → confirm it (docs/owner/TEACHER.md, T4)')

    # ---------- rotate-trial: a new code for the trial class ----------
    def rotate_trial(self):
        self.say('the trial class: a new code')
        cid = self.one(f"select id::text as id from public.classes where name = '{TRIAL}' order by created_at limit 1")
        if not cid:
            raise Stop(f'there is no class {TRIAL}: run the setup (mode real) first')
        if not self.vault():
            raise Stop('the Vault is not available: rotate by hand (admin-class rotate, DAY0.md step 7)')
        code, _ = self.admin_class({'action': 'rotate', 'class_id': cid})
        self.change(f'class {TRIAL} given a new code (the old one no longer works)')
        self.store_code(code, 'given a new code')
        del code

    # ---------- 7. check, checklist ----------
    def stage1(self):
        self.say('7. live_check.py --stage 1')
        if self.a.dry_run:
            self.say('  skipped in the dry run')
            return
        keys = self.api('GET', f'/v1/projects/{self.ref}/api-keys?reveal=true') or []
        pub = next((k.get('api_key') for k in keys if k.get('type') == 'publishable'), None) or \
            next((k.get('api_key') for k in keys if k.get('name') == 'anon'), None)
        for k in keys:                                  # the reveal lists every key: hide all but the public one
            if k.get('api_key') and k.get('api_key') != pub:
                self.mask(k.get('api_key'))
        del keys
        env = {k: v for k, v in os.environ.items() if not k.startswith('SUPABASE_')}
        env.update(SUPABASE_URL=self.a.project_url, SUPABASE_ANON_KEY=pub or '')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'tests', 'live_check.py'), '--stage', '1'], env=env,
                           capture_output=True, text=True, timeout=600)
        for line in (r.stdout + r.stderr).splitlines():
            self.say('  | ' + line)
        if r.returncode:
            self.manual.append('live_check stage 1 is not all green: fix the FAIL lines above in the dashboard')

    # ---------- 8. a sign-in round trip on a throwaway class ----------
    RT_GRADE = 'roundtrip'

    def roundtrip(self):
        """Register, sign in and "I forgot my code" through the deployed functions, as a pupil's phone calls them (the
        publishable key only), on a class made for it and deleted after, with its pupil, the pupil's sign-in user and
        the attempts. Prints PASS or FAIL per step and nothing an answer holds (its session and tokens are masked).
        A failure stops the run red: until it passes, no pupil can sign in on the project (incident of 2026-11-29)."""
        self.say('8. a sign-in round trip: register, sign in, "I forgot my code" on a throwaway class, deleted after')
        keys = self.api('GET', f'/v1/projects/{self.ref}/api-keys?reveal=true') or []
        pub = next((k.get('api_key') for k in keys if k.get('type') == 'publishable'), None) or \
            next((k.get('api_key') for k in keys if k.get('name') == 'anon'), None)
        for k in keys:
            if k.get('api_key') and k.get('api_key') != pub:
                self.mask(k.get('api_key'))
        del keys
        if not pub:
            raise Stop('the project has no publishable key to call the functions with. Next: tell the lead')
        # leftovers of an earlier run that was stopped half-way (a killed job): reported, never deleted by name here
        left = self.rows(f"""select c.name from public.classes c join private.grades g on g.id = c.grade_id
            where g.label = '{self.RT_GRADE}' and c.name like 'roundtrip %' and c.kind = 'class'
              and not exists (select 1 from public.teachers t where t.class_id = c.id) order by c.name""")
        for r in left:
            self.say(f'  a throwaway class of an earlier run is still there: {r["name"]}')
            self.manual.append(f'a throwaway class of an earlier round trip is left: "{r["name"]}". Delete it by hand: '
                               'docs/owner/DAY0.md, "Round-trip leftovers"')
        st = (self.rows('select pic_count, pic_choices from private.settings') or [{}])[0]
        n, m = int(st.get('pic_count') or 0), int(st.get('pic_choices') or 0)
        if not (1 <= n <= m):
            raise Stop(f'the picture settings are {n} of {m}: no sign-up could pass. Next: tell the lead')
        pics, new_pics = list(range(1, n + 1)), list(range(m, m - n, -1))   # as the settings allow, two different sets
        t0 = self.one('select now()::text as t')
        name = 'roundtrip ' + os.urandom(3).hex()
        code, cid = self.admin_class({'action': 'create', 'name': name, 'grade': self.RT_GRADE})
        failed, pw_ok, err, gid, cut = None, None, None, None, None
        # a cancelled workflow (SIGINT, then SIGTERM) must still clean up: SIGTERM is turned into KeyboardInterrupt while
        # the class exists, and every exception, KeyboardInterrupt and SystemExit included, goes through the cleanup
        def _term(*_):
            raise KeyboardInterrupt
        old_term = signal.signal(signal.SIGTERM, _term)
        try:
            self.sql(f"update public.classes set roster_only = false, name_form = 'first' where id = '{cid}' and name = {lit(name)}")
            gid = self.one(f"select grade_id::text as g from public.classes where id = '{cid}' and name = {lit(name)}")
            steps = [('register', 'pupil-register', {'class_code': code, 'name': 'Roundtrip', 'code': '4827', 'pictures': pics}),
                     ('sign in', 'pupil-login', {'class_code': code, 'name': 'Roundtrip', 'code': '4827'}),
                     ('I forgot my code', 'pupil-recover', {'class_code': code, 'name': 'Roundtrip', 'pictures': pics, 'new_code': '5938', 'new_pictures': new_pics})]
            head = {'apikey': pub, **({'authorization': f'Bearer {pub}'} if pub.startswith('eyJ') else {})}
            for label, fn, body in steps:
                s, j = self.http('POST', f'{self.a.project_url}/functions/v1/{fn}', body, head)
                j = j if isinstance(j, dict) else {}
                sess = j.get('session') if isinstance(j.get('session'), dict) else {}
                for v in (sess.get('access_token'), sess.get('refresh_token'), j.get('device_token')):
                    if isinstance(v, str) and v:
                        self.mask(v)
                ok = s == 200 and j.get('ok') is True and isinstance(sess.get('access_token'), str)
                self.say(f'  {label}: {"PASS" if ok else "FAIL"}')
                if not ok:
                    word = j.get('e') if isinstance(j.get('e'), str) and re.fullmatch(r'[a-z]{1,12}', j.get('e')) else '-'
                    failed = f'{label} (HTTP {s}, answer {word})'
                    break
                if fn == 'pupil-register':
                    # 0013: the password Auth made for the new user is gone once it is linked (yes or no, nothing else)
                    pw_ok = self.one(f"""select coalesce(bool_and(coalesce(u.encrypted_password, '') = ''), false) as v from public.pupils p
                        join auth.users u on u.id = p.auth_user_id where p.class_id = '{cid}'""") is True
                    self.say(f'  the sign-in user holds no password: {"yes" if pw_ok else "no"}')
        except BaseException as e:                   # a stop, an error, or a cancel: the cleanup below still runs
            err = str(e) if isinstance(e, Stop) else type(e).__name__
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                cut = e
        # the cleanup deletes only this run's class: it checks first that cid is the class made just now (its name,
        # a real class, no teacher), else nothing is deleted at all
        cleanup_err = None
        # the grade by its id, read from this class, and only when no other class has it
        gline = (f"delete from private.grades g where g.id = '{gid}' and not exists (select 1 from public.classes c where c.grade_id = g.id);"
                 if gid and re.fullmatch(r'[0-9a-f-]{36}', gid) else '')
        # while the cleanup runs, a second cancel (GitHub sends SIGTERM 7.5 s after SIGINT) is ignored, so the delete
        # finishes and its line, "deleted" or "NOT deleted", is always printed
        old_int = signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        try:
            self.sql(f"""begin;
do $$ begin
  if not exists (select 1 from public.classes c where c.id = '{cid}' and c.name = {lit(name)} and c.kind = 'class'
                   and not exists (select 1 from public.teachers t where t.class_id = c.id)) then
    raise exception 'not the round trip class: nothing deleted';
  end if;
end $$;
select private.delete_pupil(p.id, p.class_id, null) from public.pupils p
 where p.class_id = '{cid}' or p.class_id in (select limbo_id from private.limbo where class_id = '{cid}');
delete from private.auth_attempts where class_id = '{cid}';
delete from private.auth_buckets where class_id = '{cid}';
delete from private.auth_lock_events where class_id = '{cid}';
delete from public.classes where id in (select limbo_id from private.limbo where class_id = '{cid}');
delete from public.classes where id = '{cid}' and name = {lit(name)};
{gline}
commit;""")
            self.say('  the throwaway class, its pupil, the pupil\'s sign-in user and the attempts are deleted')
        except BaseException as e:
            cleanup_err = (str(e) if isinstance(e, Stop) else type(e).__name__)[:200]
        finally:
            signal.signal(signal.SIGINT, old_int)
            signal.signal(signal.SIGTERM, old_term)
        del code
        if cut is not None:                          # cancelled: cleaned up, then the cancel goes on
            self.say('  cancelled: the throwaway class was ' + ('NOT deleted (see "Round-trip leftovers" in docs/owner/DAY0.md)' if cleanup_err else 'deleted'))
            raise cut
        # a sign-in user Auth made that never got linked (a failure after the user was made) is not reached by the
        # cleanup; it is counted, not deleted (a pupil signing in at this very moment could own it)
        stray = self.one(f"""select count(*) as n from auth.users u where u.email like 'p-%@pupils.invalid' and u.created_at >= '{t0}'::timestamptz
            and not exists (select 1 from public.pupils p where p.auth_user_id = u.id)""") if not cleanup_err else None
        note = f' ({stray} unlinked pupil sign-in user(s) made during the round trip were left: they open nothing; tell the lead)' if stray else ''
        if stray:
            self.manual.append(note.strip(' ()'))
        if cleanup_err:
            raise Stop(f'the throwaway class "{name}" could not be deleted ({cleanup_err})'
                       + (f'; before that the round trip failed at {failed}' if failed else '') + (f'; and: {err[:200]}' if err else '')
                       + '. Next: send the lead this line, and delete the class by hand: docs/owner/DAY0.md, "Round-trip leftovers"')
        if err:
            raise Stop(f'the sign-in round trip stopped: {err[:300]}. The throwaway class was deleted{note}. Next: send the lead this line')
        if failed:
            raise Stop(f'the sign-in round trip failed at {failed}: no pupil can sign in on this project yet{note}. Next: send the lead '
                       'this line and the lines of Supabase -> Edge Functions -> pupil-* -> Logs from this minute (they hold no secret)')
        if pw_ok is False:
            raise Stop('the round trip passed, but the sign-in user still holds the password Auth made (0013 could not remove it), '
                       f'so each sign-in would replace it{note}. Next: send the lead this line')

    def run(self):
        if self.a.confirm != CONFIRM:
            raise Stop(f'the confirmation was not "{CONFIRM}". Next: run it again and type exactly: {CONFIRM}')
        if not re.fullmatch(r'[a-z]{20}', self.ref or ''):
            raise Stop('supabase/project_ref holds no project ref yet. Next: the lead sets it (tools/project_ref.py set <ref>) '
                       'and ships it to main; then run again')
        if not self.a.dry_run and (not self.token or not self.dbpw):
            raise Stop('SUPABASE_ACCESS_TOKEN and SUPABASE_DB_PASSWORD must be set (GitHub secrets)')
        if not self.a.dry_run and not (self.a.api.startswith('https://') and self.a.project_url == f'https://{self.ref}.supabase.co'):
            raise Stop('a real run talks only to https://api.supabase.com and the project itself')
        self.mask(self.token); self.mask(self.dbpw)
        if self.a.add_class or self.a.add_teacher:
            # 26: the Vault name wi_class_code_<name> must stay within 40, checked here, before anything is made
            if self.a.add_class and not (OK_NAME.fullmatch(self.a.add_class or '') and len(self.a.add_class) <= 26
                                         and OK_NAME.fullmatch(self.a.grade or '') and len(self.a.grade) <= 20):
                raise Stop('a class needs a name (1 to 26 characters) and its grade (1 to 20), with no quotes. Next: run again with both')
            if self.a.add_class and self.a.add_class.strip().casefold() in (TRIAL.casefold(), 'removed'):
                raise Stop(f'"{self.a.add_class}" is a name the system uses (the trial, or the hidden classes). Next: give the class its own name, e.g. ה׳2')
            if self.a.add_teacher and not (re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', self.a.add_teacher)
                                           and OK_NAME.fullmatch(self.a.class_name or '')):
                raise Stop('add-teacher needs the teacher\'s user id (a uuid from Authentication → Users) and the class name. Next: run again with both')
            p = self.api('GET', f'/v1/projects/{self.ref}')
            if p.get('status') != 'ACTIVE_HEALTHY':
                raise Stop(f'the project is {p.get("status")}, not ACTIVE_HEALTHY. Next: restore it in the Supabase dashboard (free), then run again')
            if self.a.add_class:
                self.add_class(self.a.add_class, self.a.grade)
            else:
                self.add_teacher(self.a.add_teacher, self.a.class_name)
            return
        if self.a.rotate_trial:
            p = self.api('GET', f'/v1/projects/{self.ref}')
            if p.get('status') != 'ACTIVE_HEALTHY':
                raise Stop(f'the project is {p.get("status")}, not ACTIVE_HEALTHY')
            self.rotate_trial()
            return
        self.check_project()
        self.auth()
        self.api_and_extensions()
        self.database()
        self.function_secrets()
        self.functions()
        self.trial()
        self.stage1()
        self.roundtrip()


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--confirm', default='')
    p.add_argument('--ref', default=None, help='default: the ref in supabase/project_ref')
    p.add_argument('--api', default='https://api.supabase.com')
    p.add_argument('--project-url', default=None)
    p.add_argument('--cli', default='supabase')
    p.add_argument('--redeploy', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--rotate-trial', action='store_true', help='only give the trial class a new code, into the Vault')
    p.add_argument('--add-class', default='', help='only make this class (with --grade), its code into the Vault')
    p.add_argument('--grade', default='', help='the grade of --add-class, e.g. ה׳')
    p.add_argument('--add-teacher', default='', help='only add this user id as the home teacher of --class')
    p.add_argument('--class', dest='class_name', default='', help='the class of --add-teacher')
    a = p.parse_args()
    a.ref = a.ref or project_ref()
    a.project_url = a.project_url or f'https://{a.ref}.supabase.co'
    s = Setup(a)
    try:
        s.run()
        code = 0
    except Stop as e:
        s.say(f'\nSTOPPED: {s.redact(str(e))}')
        s.next_said = 'Next:' in str(e)
        code = 1
    except Exception as e:                          # no traceback: it could quote a value; the type and a redacted line only
        s.say(f'\nSTOPPED: {type(e).__name__}: {s.redact(str(e))[:300]}')
        code = 1
    if code:
        # A refusal or a stop: what stopped it (above), what was changed, what to do next. No list, no revoke reminder:
        # the token is still needed for the next run.
        if not s.changed:
            s.say('Nothing was changed.')
            if not s.next_said:                     # an unexpected stop (a timeout, an odd answer) carries no next step
                s.say('Next: run it again; if it stops the same way, send the lead the STOPPED line (it holds no secret).')
        else:
            s.say('Changed before it stopped: ' + '; '.join(s.changed) + '.')
            s.say('Next: fix what stopped it, then run again; the run carries on from where it stopped.')
        sys.exit(code)
    s.say('\n== what is left for the owner ==')
    for m in ['A1: 2FA on the Supabase, GitHub and Google accounts; recovery codes on paper',
              'A2: GitHub → Settings → Code security: secret scanning and push protection on'] + s.manual:
        s.say(f'  - {m}')
    if s.a.add_class and s.changed:
        s.say(f'  - the class code: Supabase → Project Settings → Vault → wi_class_code_{s.a.add_class}: copy it into the password '
              'manager, give it to the class\'s teacher in person, then delete that secret')
    if s.a.rotate_trial or any('class Trial' in c for c in s.changed):
        s.say(f'  - the trial class code: Supabase → Project Settings → Vault (or Integrations → Vault) → {VAULT_NAME}: '
              'copy it into the password manager, then delete that secret')
    s.say('  - send the lead only "setup done" and the publishable key (sb_publishable_…)')
    s.say('\n' + ('nothing changed: the project was already set up' if not s.changed else f'{len(s.changed)} changes made'))
    if s.token:                                     # a run that used the access token, and finished
        s.say('\nNOW: revoke the access token (supabase.com → Account → Access Tokens → the setup token → Revoke), and delete '
              'both secrets from the supabase-setup environment (GitHub → Settings → Environments → supabase-setup).')
    sys.exit(code)


if __name__ == '__main__':
    main()
