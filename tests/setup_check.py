#!/usr/bin/env python3
# suite: needs=psql   # picked up by tests/all.py
"""The one-button setup (tools/supabase_setup.py, .github/workflows/supabase-setup.yml), tested without Supabase:

    python3 tests/setup_check.py

A stand-in for the Management API (and the project's admin-class function) runs here on a local port, backed by the
same throw-away PostgreSQL as tests/db.py, started EMPTY (the stand-in for a new project: tests/db/stub.sql only, plus
a stand-in Vault); tests/setup_fake_cli.py stands in for the Supabase CLI. Nothing is sent to any real project. It
proves, on a fresh project:
  - sign-ups are switched off before anything else is written, and before any table exists;
  - migrations 0001 to 0009, the catalog, raw_days 14 and daily_days 60 end up in the database; the five functions are deployed,
    never admin-wrap-legacy; the pepper and ALLOWED_ORIGINS are set; the trial class with Test and Tester exists and its
    code is in the Vault;
  - no secret reaches the log: the access token, the database password (which the stand-in CLI echoes), the server
    keys, the pepper and the class code appear only on ::add-mask:: lines;
and that a second run changes nothing and says so; that a paused project, a region outside the EU, a paid plan, a
public schema that is not ours, or a wrong confirmation stops it before any write; that a refused legacy key falls
back to the secret key. It also reads the workflow: dispatch only, the owner and game/main only, contents: read,
actions pinned by commit, the CLI pinned by checksum, inputs passed through env, the secrets only in the setup step."""
import glob, hashlib, json, os, re, secrets, signal, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'db'))
import pg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = 'abcdefghijklmnopqrst'
fails = []


def check(label, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else f'   <- {str(detail)[:400]}'))
    if not ok:
        fails.append(label)


VAULT = """
create schema if not exists vault;
create table if not exists vault.secrets (id uuid primary key default gen_random_uuid(), name text unique, secret text, description text);
-- the hosted signatures (supabase_vault): more parameters than the three we pass, with defaults
create or replace function vault.create_secret(new_secret text, new_name text default null, new_description text default '',
                                               new_key_id uuid default null) returns uuid language sql as
  $$ insert into vault.secrets (secret, name, description) values (new_secret, new_name, new_description) returning id $$;
create or replace function vault.update_secret(secret_id uuid, new_secret text default null, new_name text default null,
                                               new_description text default null, new_key_id uuid default null) returns void language sql as
  $$ update vault.secrets set secret = coalesce(new_secret, secret), name = coalesce(new_name, name),
       description = coalesce(new_description, description) where id = secret_id $$;
"""


class Fake:
    """The project as the Management API shows it, over a local database."""

    def __init__(self, db, **kw):
        self.db = db
        self.project = {'ref': REF, 'status': kw.get('status', 'ACTIVE_HEALTHY'), 'region': kw.get('region', 'eu-central-1'), 'organization_id': 'org-x'}
        self.plan = kw.get('plan', 'free')
        self.auth = {'disable_signup': False, 'external_email_enabled': True, 'external_google_enabled': False, 'external_github_enabled': True,
                     'external_anonymous_users_enabled': True, 'external_phone_enabled': False, 'mailer_autoconfirm': True,
                     'jwt_exp': 3600, 'rate_limit_verify': 30, 'site_url': 'http://localhost:3000', 'uri_allow_list': ''}
        self.reject = set(kw.get('reject', ()))          # Auth fields the stand-in refuses, like an API that does not know them
        self.postgrest = {'db_schema': 'public,graphql_public'}
        self.secrets = {}                                # name -> raw value (the API itself shows a digest)
        self.functions = set(kw.get('functions', ()))
        self.service = 'svc_' + secrets.token_hex(20)
        self.secret_key = 'sk_' + secrets.token_hex(20)
        self.publishable = 'pk_' + secrets.token_hex(20)
        self.accept = {self.secret_key} if kw.get('legacy_refused') else {self.service, self.secret_key}
        self.codes, self.log = [], []
        self.rt, self.rt_tokens, self.rt_fail = {}, [], None      # the sign-in round trip (step 8): code -> class, tokens handed out
        self.rt_hijack = None    # an id admin-class answers instead of the class it made (review of #157: the cleanup must refuse it)
        self.rt_stray = False    # the login fails after Auth made a user it never linked
        self.rt_pw = False       # the new sign-in user keeps a password (0013 could not remove it)
        self.rt_cancel = False   # the workflow is cancelled (SIGTERM to the tool) while the sign-in step waits
        self.child = None        # the tool's process during a run (setup_check's run())
        self.rt_cancel2 = False  # and a second SIGTERM while the cleanup runs (GitHub sends it 7.5 s after SIGINT)
        self.vault_broken = False
        self.requests = []
        self.garbage = kw.get('garbage', False)

    def ntables(self):
        return int(self.db.psql("select count(*) from pg_tables where schemaname = 'public'", user='supabase_admin')[0][0][0])

    def sql(self, q):
        if self.vault_broken and ('vault.create_secret(' in q or 'vault.update_secret(' in q):
            return 400, {'message': 'ERROR: the stand-in Vault is broken on purpose'}
        if self.rt_cancel2 and 'private.delete_pupil' in q and self.child:
            os.kill(self.child.pid, signal.SIGTERM)          # the second cancel, while the cleanup's request is under way
            time.sleep(0.5)
        rows, err = self.db.psql(q, user='supabase_admin')
        if err and 'ERROR' in err:
            return 400, {'message': err.strip().splitlines()[-1]}
        if q.lstrip().lower().startswith("select coalesce(json_agg(wi_row)"):
            return 201, [{'rows': '\n'.join(r[0] for r in rows) if rows else '[]'}]     # psql splits a multi-line value
        if any(c in q for c in self.rt.values()):    # step 8's own class, made and deleted in the same run: not a change
            return 201, []
        self.log.append(('sql', q.strip()[:60], self.ntables()))
        return 201, []

    def db_push(self):
        self.db.psql('create schema if not exists supabase_migrations; create table if not exists supabase_migrations.schema_migrations (version text primary key, name text)', user='supabase_admin')
        have = {r[0] for r in self.db.psql('select version from supabase_migrations.schema_migrations', user='supabase_admin')[0]}
        out = []
        for f in sorted(glob.glob(os.path.join(ROOT, 'supabase', 'migrations', '*.sql'))):
            v = os.path.basename(f).split('_')[0]
            if v in have:
                continue
            out.append(f'Applying migration {os.path.basename(f)}...')
            rows, err = self.db.psql(None, file=f)
            if err and 'ERROR' in err:
                return {'ok': False, 'out': '\n'.join(out + [err])}
            out += [ln for ln in (err or '').splitlines() if 'NOTICE' in ln]
            self.db.psql(f"insert into supabase_migrations.schema_migrations values ('{v}', '{os.path.basename(f)}')", user='supabase_admin')
        self.log.append(('db_push', len(out), self.ntables()))
        return {'ok': True, 'out': '\n'.join(out) or 'Remote database is up to date.'}

    def handle(self, method, path, body, headers):
        self.requests.append((method, path))
        if self.garbage and path.split('?')[0] == f'/v1/projects/{REF}':
            return 200, 'not json'                       # an answer the tool does not expect: an unexpected stop
        p = path.split('?')[0]
        base = f'/v1/projects/{REF}'
        if method == 'GET' and p == base:
            return 200, self.project
        if method == 'GET' and p == '/v1/organizations/org-x':
            return 200, {'id': 'org-x', 'plan': self.plan}
        if p == base + '/config/auth':
            if method == 'GET':
                return 200, dict(self.auth)
            if self.reject & set(body):
                return 400, {'message': 'unknown field'}
            self.auth.update(body)
            self.log.append(('auth', sorted(body), self.ntables()))
            return 200, dict(self.auth)
        if p == base + '/postgrest':
            if method == 'PATCH':
                self.postgrest.update(body); self.log.append(('postgrest', body, self.ntables()))
            return 200, self.postgrest
        if method == 'POST' and p == base + '/database/query':
            return self.sql(body['query'])
        if p == base + '/secrets':
            if method == 'POST':
                for s in body:
                    self.secrets[s['name']] = s['value']
                self.log.append(('secrets', [s['name'] for s in body], self.ntables()))
                return 201, None
            return 200, [{'name': k, 'value': hashlib.sha256(v.encode()).hexdigest()} for k, v in self.secrets.items()]
        if method == 'GET' and p == base + '/functions':
            return 200, [{'slug': f, 'status': 'ACTIVE'} for f in sorted(self.functions)]
        if method == 'GET' and p == base + '/api-keys':
            return 200, [{'name': 'anon', 'type': 'legacy', 'api_key': 'anon_' + self.publishable},
                         {'name': 'service_role', 'type': 'legacy', 'api_key': self.service},
                         {'name': 'default', 'type': 'publishable', 'api_key': self.publishable},
                         {'name': 'default', 'type': 'secret', 'api_key': self.secret_key}]
        if method == 'POST' and p == '/functions/v1/admin-class':
            key = headers.get('authorization', '').removeprefix('Bearer ')
            if key not in self.accept or 'admin-class' not in self.functions:
                return 403, {'ok': False, 'e': 'forbidden'}
            code = ''.join(secrets.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(8))
            if body.get('name', '').startswith('roundtrip '):        # step 8's throwaway class: made and deleted again
                cid = self.db.psql(f"select private.class_create('{body['name']}', '{body['grade']}', '{secrets.token_hex(32)}')", user='supabase_admin')[0][0][0]
                self.rt[code] = cid
                return 200, {'ok': True, 'class_id': self.rt_hijack or cid, 'class_code': code}
            self.codes.append(code)
            if body['action'] == 'rotate':
                self.db.psql(f"select private.class_rotate('{body['class_id']}'::uuid, '{secrets.token_hex(32)}')", user='supabase_admin')
                self.log.append(('rotate', body['class_id'], self.ntables()))
                return 200, {'ok': True, 'class_code': code}
            cid = self.db.psql(f"select private.class_create('{body['name']}', '{body['grade']}', '{secrets.token_hex(32)}')", user='supabase_admin')[0][0][0]
            self.log.append(('class', body['name'], self.ntables()))
            return 200, {'ok': True, 'class_id': cid, 'class_code': code}
        if method == 'POST' and p in ('/functions/v1/pupil-register', '/functions/v1/pupil-login', '/functions/v1/pupil-recover'):
            fn = p.rsplit('/', 1)[1]
            if headers.get('apikey') != self.publishable or 'authorization' in headers:
                return 401, {'message': 'the phone sends the publishable key as apikey only'}
            if self.rt_cancel and fn == 'pupil-login':
                os.kill(self.child.pid, signal.SIGTERM)      # this run's own child process, by its pid
                time.sleep(1)
                return 500, {'ok': False, 'e': 'server'}
            if self.rt_stray and fn == 'pupil-login':
                self.db.psql("insert into auth.users (email) values ('p-' || gen_random_uuid() || '@pupils.invalid')", user='supabase_admin')
                return 500, {'ok': False, 'e': 'server'}
            if self.rt_fail == fn:
                return 500, {'ok': False, 'e': 'server'}
            n = int(self.db.psql('select pic_count from private.settings', user='supabase_admin')[0][0][0])
            for k in ('pictures', 'new_pictures'):
                if k in body and len(body[k]) != n:
                    return 200, {'ok': False, 'e': 'input'}
            cid = self.rt.get(body.get('class_code'))
            if not cid:
                return 200, {'ok': False, 'e': 'class'}
            if fn == 'pupil-register':           # what the real function leaves behind: a pupil, its sign-in user, an attempt
                pw = "'$2a$10$kept'" if self.rt_pw else 'null'
                self.db.psql(f"""with u as (insert into auth.users (email, encrypted_password) values ('p-' || gen_random_uuid() || '@pupils.invalid', {pw}) returning id)
                    insert into public.pupils (class_id, display_name, auth_user_id) select '{cid}', 'Roundtrip', id from u;
                    insert into private.auth_attempts (class_id, kind, outcome) values ('{cid}', 'register', 'ok')""", user='supabase_admin')
            elif not self.db.psql(f"select 1 from public.pupils where class_id = '{cid}'", user='supabase_admin')[0]:
                return 200, {'ok': False, 'e': 'pin'}
            tok = ['rt-' + secrets.token_hex(12) for _ in range(3)]
            self.rt_tokens += tok
            return 200, {'ok': True, 'session': {'access_token': tok[0], 'refresh_token': tok[1]}, 'device_token': tok[2]}
        if method == 'POST' and p == '/_fake/db_push':
            return 200, self.db_push()
        if method == 'POST' and p == '/_fake/deploy':
            self.functions.add(body['name']); self.log.append(('deploy', body['name'], self.ntables()))
            return 200, {'ok': True}
        return 404, {'message': f'no route {method} {p}'}


def serve(fake):
    class H(BaseHTTPRequestHandler):
        def _go(self):
            n = int(self.headers.get('content-length') or 0)
            body = json.loads(self.rfile.read(n).decode()) if n else None
            s, j = fake.handle(self.command, self.path, body, {k.lower(): v for k, v in self.headers.items()})
            out = json.dumps(j).encode()
            self.send_response(s); self.send_header('content-type', 'application/json'); self.send_header('content-length', str(len(out))); self.end_headers()
            self.wfile.write(out)
        do_GET = do_POST = do_PATCH = _go

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def project(**kw):
    os.environ['WI_MIGRATIONS'] = tempfile.mkdtemp(prefix='wi-nomig-')       # an empty project: the stub only
    db = pg.start()
    rows, err = db.psql(VAULT, user='supabase_admin') if not kw.get('no_vault') else ([], None)
    if err and 'ERROR' in err:
        db.stop(); raise RuntimeError(err)
    fake = Fake(db, **kw)
    return db, fake, serve(fake)


def run(srv, fake, confirm='setup trial', extra=(), ref=REF):
    url = f'http://127.0.0.1:{srv.server_address[1]}'
    log = tempfile.mktemp(prefix='wi-cli-')
    env = dict(os.environ, WI_FAKE_API=url, WI_FAKE_CLI_LOG=log)
    env['SUPABASE_ACCESS_TOKEN'], env['SUPABASE_DB_PASSWORD'] = fake.token, fake.dbpw          # made-up values (fresh())
    env.pop('HTTPS_PROXY', None); env.pop('https_proxy', None)
    # Popen, so the stand-in can signal exactly this child (a cancel), never a process found by its name
    child = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'supabase_setup.py'), '--dry-run', '--confirm', confirm, '--ref', ref,
                              '--api', url, '--project-url', url, '--cli', os.path.join(ROOT, 'tests', 'setup_fake_cli.py')] + list(extra),
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    fake.child = child
    try:
        out, err = child.communicate(timeout=600)
    finally:
        fake.child = None
    r = subprocess.CompletedProcess(child.args, child.returncode, out, err)
    cli = [json.loads(ln) for ln in open(log, encoding='utf-8')] if os.path.exists(log) else []
    return r, cli


def made_up():
    """A made-up token and database password; the password has characters that URL- and JSON-encoding change."""
    return 'tok_' + secrets.token_hex(16), 'pw/+"=' + secrets.token_hex(12)


def leaks(out, values):
    """Every secret may appear only on its own ::add-mask:: line."""
    bad = []
    import urllib.parse
    for v in values:
        for f in ({v, urllib.parse.quote(v, safe=''), urllib.parse.quote_plus(v), json.dumps(v)[1:-1]} if v else ()):
            for ln in out.splitlines():
                if f in ln and not ln.startswith('::add-mask::'):
                    bad.append(ln[:80].replace(f, '<SECRET>'))
    return bad


def secrets_of(fake):
    return [fake.token, fake.dbpw, fake.service, fake.secret_key, fake.secrets.get('PUPIL_PEPPER', '')] + fake.codes + list(fake.rt) + fake.rt_tokens


def fresh():
    db, fake, srv = project(functions={'admin-wrap-legacy'})
    fake.token, fake.dbpw = made_up()
    try:
        r, cli = run(srv, fake)
        out = r.stdout + r.stderr
        check('a fresh project: the setup ends without stopping', r.returncode == 0 and 'STOPPED' not in out, out[-1500:])
        writes = [e for e in fake.log]
        check('the first write is "sign-ups off", alone, with no table in public', writes and writes[0] == ('auth', ['disable_signup'], 0), writes[:2])
        first_table = next((i for i, e in enumerate(writes) if e[2] > 0), len(writes))
        check('sign-ups were off before any table existed', fake.auth['disable_signup'] is True and first_table > 0, writes[:first_table + 1])
        check('Auth as DAY0 section 1: email on, confirm email, no anonymous, other providers off, verify limit 150, site and redirect',
              fake.auth['external_email_enabled'] and not fake.auth['mailer_autoconfirm'] and not fake.auth['external_anonymous_users_enabled']
              and not fake.auth['external_github_enabled'] and fake.auth['rate_limit_verify'] == 150
              and fake.auth['uri_allow_list'].endswith('/english-trainer/teacher.html') and fake.auth['security_refresh_token_reuse_interval'] == 10, fake.auth)
        check('the API exposes schema public only', fake.postgrest['db_schema'] == 'public', fake.postgrest)
        v = db.psql('select string_agg(version, \',\' order by version) from supabase_migrations.schema_migrations', user='supabase_admin')[0][0][0]
        want = ','.join(os.path.basename(f).split('_')[0] for f in sorted(glob.glob(os.path.join(ROOT, 'supabase', 'migrations', '*.sql'))))
        check(f'migrations {want} applied through the CLI (link, then db push confirmed)', v == want and ['link', '--project-ref', REF] in cli, (v, cli[:2]))
        w = want.split(',')
        check('the log says which migrations this run added, after a stable start the docs quote',
              f'migrations {w[0]} to {w[-1]} applied; new in this run: {", ".join(w)}' in out, [l for l in out.splitlines() if 'migrations' in l])
        n = db.psql('select (select count(*) from public.items), (select count(*) from public.levels), (select raw_days from private.settings), (select daily_days from private.settings)', user='supabase_admin')[0][0]
        check('catalog seeded (102 items: 88 words and the 14 fractions skills; 39 levels); raw_days 14, daily_days 60 (docs/CONTENT_ENGINE.md section 4)', n == ['102', '39', '14', '60'], n)
        pep = fake.secrets.get('PUPIL_PEPPER', '')
        check('PUPIL_PEPPER set: 32 random bytes, base64', len(pep) == 44 and pep.endswith('='), len(pep))
        check('ALLOWED_ORIGINS is the game\'s origin only', fake.secrets.get('ALLOWED_ORIGINS') == 'https://jaouibenjamin.github.io', fake.secrets.get('ALLOWED_ORIGINS'))
        deployed = [c[2] for c in cli if c[:2] == ['functions', 'deploy']]
        check('exactly the five functions deployed (--use-api), never admin-wrap-legacy',
              sorted(deployed) == sorted(['pupil-login', 'pupil-register', 'pupil-recover', 'teacher-reset', 'admin-class'])
              and all('--use-api' in c for c in cli if c[:2] == ['functions', 'deploy']), deployed)
        check('admin-wrap-legacy found deployed: the owner is told to delete it', 'delete admin-wrap-legacy' in out)
        t = db.psql("select c.name, (select string_agg(display_name, ',' order by display_name) from public.roster r where r.class_id = c.id), "
                    "(select count(*) from private.class_codes k where k.class_id = c.id) from public.classes c", user='supabase_admin')[0]
        check('the class Trial, with its code lookup and the roster of 8 made-up test names', t == [['Trial', 'Alpha,Bravo,Charlie,Delta,Echo,Foxtrot,Test,Tester', '1']], t)
        vs = db.psql("select secret from vault.secrets where name = 'wi_trial_class_code'", user='supabase_admin')[0]
        check('step 6 says what it decided', 'making it through admin-class' in out)
        check('the class code is in the Vault (found by name, called with named arguments, as the hosted Vault needs), and it is the one admin-class made', vs == [[fake.codes[0]]] if fake.codes else False, vs)
        bad = leaks(out, secrets_of(fake))
        check('no secret in the log, as it is, URL-encoded or JSON-encoded: token, database password (echoed by the CLI in all three forms), '
              'server keys, pepper, class code only on ::add-mask:: lines',
              not bad and all(f'::add-mask::{s}' in out for s in (fake.token, fake.dbpw, fake.service, pep, fake.codes[0] if fake.codes else '-')), bad)
        check('the log ends with the revoke reminder', 'revoke the access token' in out)
        rt_left = lambda: db.psql("select (select count(*) from public.classes where name like 'roundtrip %'), (select count(*) from public.pupils where display_name = 'Roundtrip'), "
                "(select count(*) from private.grades where label = 'roundtrip'), (select count(*) from auth.users u where not exists (select 1 from public.pupils p where p.auth_user_id = u.id)), "
                "(select count(*) from private.auth_attempts a where not exists (select 1 from public.classes c where c.id = a.class_id))", user='supabase_admin')[0]
        check('step 8: register, sign in and "I forgot my code" through the functions, each PASS, with the publishable key alone',
              all(f'  {x}: PASS' in out for x in ('register', 'sign in', 'I forgot my code')) and len(fake.rt) == 1, out[out.find('8. a sign-in'):][:400])
        check('step 8 leaves nothing: no throwaway class, pupil, grade, sign-in user or attempt', rt_left() == [['0', '0', '0', '0', '0']], rt_left())
        check('step 8 says, yes or no only, that the new sign-in user holds no password (0013)', '  the sign-in user holds no password: yes' in out)
        check('step 8 shows no class code, session or device token (masked, never printed)', not [t for t in list(fake.rt) + fake.rt_tokens if t in out.replace('::add-mask::' + t, '')])
        n_writes = len(fake.log)
        r2, cli2 = run(srv, fake)
        out2 = r2.stdout + r2.stderr
        check('a second run changes nothing and says so', r2.returncode == 0 and 'nothing changed' in out2 and len(fake.log) == n_writes
              and not [c for c in cli2 if c[:1] != ['link']] and len(fake.codes) == 1, (out2[-800:], fake.log[n_writes:], cli2))
        check('the second run leaves the pepper as it was', fake.secrets.get('PUPIL_PEPPER') == pep)
        check('the second run says where the code is (still in the Vault)', 'its code is in the Vault' in out2, out2[-600:])
        fake.rt_fail = 'pupil-login'
        rf, _ = run(srv, fake)
        outf = rf.stdout + rf.stderr
        fake.rt_fail = None
        check('a sign-in that fails in step 8 makes the run red: the step, its HTTP status and answer word, a Next line; still cleaned up',
              rf.returncode == 1 and '  register: PASS' in outf and '  sign in: FAIL' in outf and 'failed at sign in (HTTP 500, answer server)' in outf
              and 'Next:' in outf and rt_left() == [['0', '0', '0', '0', '0']], (outf[-600:], rt_left()))
        # review of #157, blocker: admin-class answers with an id that is not the class it made (here the Trial's)
        trial = db.psql("select id from public.classes where name = 'Trial'", user='supabase_admin')[0][0][0]
        tstate = lambda: db.psql(f"select (select count(*) from public.roster where class_id = '{trial}'), (select count(*) from public.classes where id = '{trial}')", user='supabase_admin')[0]
        before_t = tstate()
        fake.rt_hijack = trial
        rh, _ = run(srv, fake)
        outh = rh.stdout + rh.stderr
        fake.rt_hijack = None
        check("admin-class answering another class's id: the cleanup checks it first and deletes nothing; the run is red and names the class left",
              rh.returncode == 1 and 'could not be deleted' in outh and 'Round-trip leftovers' in outh
              and tstate() == before_t, outh[-500:])
        rn, _ = run(srv, fake)
        outn = rn.stdout + rn.stderr
        check('the next run reports the class left behind, does not delete it, and its own round trip still passes',
              'a throwaway class of an earlier run is still there: roundtrip ' in outn and 'Round-trip leftovers' in outn and '  I forgot my code: PASS' in outn
              and rt_left()[0][0] == '1', (outn[-500:], rt_left()))
        # the owner's by-hand cleanup (docs/owner/DAY0.md, "Round-trip leftovers"), run as written: on the Trial it
        # refuses and deletes nothing; on the class left behind it deletes the class, its pupil, sign-in user, attempts, grade
        day0 = open(os.path.join(ROOT, 'docs', 'owner', 'DAY0.md'), encoding='utf-8').read()
        by_hand = re.search(r'## Round-trip leftovers.*?```sql\n(.*?)```', day0, re.S).group(1)
        leftover = db.psql("select name from public.classes where name like 'roundtrip %'", user='supabase_admin')[0][0][0]
        _, terr = db.psql(by_hand.replace('roundtrip 1a2b3c', 'Trial'), user='supabase_admin')
        check('the by-hand cleanup in DAY0, given the Trial\'s name: refused, nothing deleted', 'not a round-trip class' in (terr or '') and tstate() == before_t, terr)
        db.psql(by_hand.replace('roundtrip 1a2b3c', leftover), user='supabase_admin')
        check('the by-hand cleanup in DAY0, given the left class\'s name: everything of it is gone', rt_left() == [['0', '0', '0', '0', '0']], rt_left())
        # the picture settings are read, not assumed
        db.psql('update private.settings set pic_count = 3, pic_choices = 12', user='supabase_admin')
        rp, _ = run(srv, fake)
        db.psql('update private.settings set pic_count = 2, pic_choices = 20', user='supabase_admin')
        check("the pictures follow the project's settings (3 of 12 here)", rp.returncode == 0 and '  I forgot my code: PASS' in rp.stdout, rp.stdout[-400:])
        # a sign-in user Auth made and never linked: counted for the owner, not deleted
        fake.rt_stray = True
        rs, _ = run(srv, fake)
        fake.rt_stray = False
        strays = db.psql("select count(*) from auth.users u where u.email like 'p-%@pupils.invalid' and not exists (select 1 from public.pupils p where p.auth_user_id = u.id)", user='supabase_admin')[0]
        check('an unlinked sign-in user left by a failure: the run is red, the owner is told the count, it is not deleted',
              rs.returncode == 1 and 'unlinked pupil sign-in user' in rs.stdout and strays == [['1']], (rs.stdout[-500:], strays))
        db.psql("delete from auth.users u where u.email like 'p-%@pupils.invalid' and not exists (select 1 from public.pupils p where p.auth_user_id = u.id)", user='supabase_admin')
        # the workflow is cancelled in the middle of step 8 (GitHub sends SIGINT, then SIGTERM)
        fake.rt_cancel = True
        rc, _ = run(srv, fake)
        fake.rt_cancel = False
        check('a cancel in the middle of step 8: the throwaway class is still deleted, then the run ends as cancelled',
              rc.returncode != 0 and 'cancelled: the throwaway class was deleted' in rc.stdout and rt_left() == [['0', '0', '0', '0', '0']], (rc.stdout[-400:], rt_left()))
        fake.rt_cancel = fake.rt_cancel2 = True
        rc2, _ = run(srv, fake)
        fake.rt_cancel = fake.rt_cancel2 = False
        check('a second cancel while the cleanup runs is ignored: the cleanup finishes and its line is printed',
              rc2.returncode != 0 and 'cancelled: the throwaway class was deleted' in rc2.stdout and rt_left() == [['0', '0', '0', '0', '0']], (rc2.stdout[-400:], rt_left()))
        # the password Auth made is still there after the first sign-in
        fake.rt_pw = True
        rw, _ = run(srv, fake)
        fake.rt_pw = False
        check('a sign-in user that keeps its password: "no", and the run is red with a Next line; still cleaned up',
              rw.returncode == 1 and '  the sign-in user holds no password: no' in rw.stdout and 'still holds the password' in rw.stdout
              and rt_left() == [['0', '0', '0', '0', '0']], (rw.stdout[-500:], rt_left()))
        # the teacher's Google: switched on by the owner (docs/owner/TEACHER.md); a real run leaves it on, never prints its secret
        gsec = 'gsec_' + secrets.token_hex(16)
        fake.auth.update({'external_google_enabled': True, 'external_google_client_id': 'gid-12345.apps.example', 'external_google_secret': gsec,
                          'external_github_enabled': True})
        rg, _ = run(srv, fake)
        outg = rg.stdout + rg.stderr
        check('Google switched on for the teacher: a real run leaves it on, says "on, client id set", masks the secret; GitHub is still forced off',
              rg.returncode == 0 and fake.auth['external_google_enabled'] is True and fake.auth['external_github_enabled'] is False
              and 'Google sign-in (for the teacher): on, client id set, secret set' in outg and gsec not in outg.replace('::add-mask::' + gsec, ''), outg[-500:])
        fake.auth.update({'external_google_client_id': '', 'external_google_secret': ''})
        rg2, _ = run(srv, fake)
        check('Google on without a client id or secret: said (yes/no only), and on the owner\'s list (T3)',
              'client id MISSING, secret MISSING' in rg2.stdout and 'step T3' in rg2.stdout, rg2.stdout[-500:])
        fake.auth.update({'external_google_enabled': False, 'external_google_secret': ''})
        # a trial made before the 8 names (Test, Tester only, as on the real project): the next run adds the other six
        db.psql("delete from public.roster where display_name not in ('Test', 'Tester')", user='supabase_admin')
        r2b, _ = run(srv, fake)
        out2b = r2b.stdout + r2b.stderr
        ros = db.psql("select string_agg(display_name, ',' order by display_name), count(*) from public.roster", user='supabase_admin')[0]
        check('a trial with only Test and Tester: the next run adds the six other made-up names and says so; codes and pepper untouched',
              r2b.returncode == 0 and 'roster of Trial' in out2b and ros == [['Alpha,Bravo,Charlie,Delta,Echo,Foxtrot,Test,Tester', '8']]
              and len(fake.codes) == 1 and fake.secrets.get('PUPIL_PEPPER') == pep, (ros, out2b[-500:]))
        db.psql("delete from vault.secrets where name = 'wi_trial_class_code'", user='supabase_admin')
        r4, _ = run(srv, fake)
        out4 = r4.stdout + r4.stderr
        check('code copied and deleted from the Vault: the next run points to mode rotate-trial, and changes nothing',
              r4.returncode == 0 and 'rotate-trial' in out4 and 'nothing changed' in out4, out4[-600:])
        old = db.psql("select code_lookup from private.class_codes", user='supabase_admin')[0]
        r5, _ = run(srv, fake, extra=['--rotate-trial'])
        out5 = r5.stdout + r5.stderr
        new = db.psql("select code_lookup from private.class_codes", user='supabase_admin')[0]
        vs = db.psql("select secret from vault.secrets where name = 'wi_trial_class_code'", user='supabase_admin')[0]
        check('rotate-trial: a new code (a new lookup), the new code in the Vault, nothing else touched, no secret in the log',
              r5.returncode == 0 and old != new and vs == [[fake.codes[-1]]] and len(fake.codes) == 2
              and fake.log[-1][0] == 'sql' and not leaks(out5, secrets_of(fake)), (out5[-600:], fake.log[-3:]))
        fake.vault_broken = True
        r6, _ = run(srv, fake, extra=['--rotate-trial'])
        out6 = r6.stdout + r6.stderr
        check('the Vault refuses the code: the ending says the class got a new code before it stopped, and no revoke reminder',
              'Changed before it stopped: class Trial given a new code' in out6 and 'revoke' not in out6.lower(), out6[-500:])
        check('the Vault refuses the code: it stops and says the code is lost and to run rotate-trial again', r6.returncode == 1
              and 'could not be put in the Vault' in out6 and 'rotate-trial' in out6 and not leaks(out6, secrets_of(fake)), (leaks(out6, secrets_of(fake)), out6[-900:]))
        fake.vault_broken = False
        check('the trial class takes first names alone (Test, Tester), as the one made before migration 0010',
              db.psql("select name_form from public.classes where name = 'Trial'", user='supabase_admin')[0] == [['first']])
        n0 = len(fake.codes)
        r7, cli7 = run(srv, fake, extra=['--add-class', 'ה׳2', '--grade', 'ה׳'])
        out7 = r7.stdout + r7.stderr
        g = db.psql("select c.name_form, g.label, (select secret from vault.secrets where name = 'wi_class_code_ה׳2') from public.classes c "
                    "join private.grades g on g.id = c.grade_id where c.name = 'ה׳2'", user='supabase_admin')[0]
        check('add-class: the class in its grade, with first name + letter, its code in the Vault, nothing else run, no secret in the log',
              r7.returncode == 0 and g == [['first_initial', 'ה׳', fake.codes[-1]]] and len(fake.codes) == n0 + 1 and not cli7
              and not leaks(out7, secrets_of(fake)) and 'wi_class_code_ה׳2' in out7, (out7[-600:], g))
        r8, _ = run(srv, fake, extra=['--add-class', 'ה׳2', '--grade', 'ה׳'])
        check('add-class again: "already exists", nothing changed', r8.returncode == 0 and 'already exists' in r8.stdout and 'nothing changed' in r8.stdout
              and len(fake.codes) == n0 + 1)
        tid = db.psql("insert into auth.users (id) values (gen_random_uuid()) returning id", user='supabase_admin')[0][0][0]
        r9, _ = run(srv, fake, extra=['--add-teacher', tid, '--class', 'ה׳2'])
        t = db.psql(f"select c.name from public.teachers t join public.classes c on c.id = t.class_id where t.user_id = '{tid}'", user='supabase_admin')[0]
        check('add-teacher: by user id, the home teacher of that class', r9.returncode == 0 and t == [['ה׳2']], (r9.stdout[-400:], t))
        r9b, _ = run(srv, fake, extra=['--add-teacher', tid, '--class', 'ה׳2'])
        check('add-teacher again: "already", nothing changed', r9b.returncode == 0 and 'already the teacher' in r9b.stdout and 'nothing changed' in r9b.stdout)
        check('add-teacher says, yes or no only, whether her user is confirmed and her Google sign-in has landed on it, and the callback address',
              'her user is confirmed: no; her Google sign-in has landed on it: no' in r9.stdout and f'http://127.0.0.1:{srv.server_address[1]}/auth/v1/callback' in r9.stdout
              and 'confirm it' in r9.stdout, r9.stdout[-600:])
        db.psql(f"update auth.users set email_confirmed_at = now() where id = '{tid}'; "
                f"insert into auth.identities (user_id, provider, provider_id) values ('{tid}', 'google', 'g-teacher')", user='supabase_admin')
        r9c, _ = run(srv, fake, extra=['--add-teacher', tid, '--class', 'ה׳2'])
        check('after her first Google sign-in, add-teacher again shows it: confirmed yes, landed on it yes',
              'her user is confirmed: yes; her Google sign-in has landed on it: yes' in r9c.stdout, r9c.stdout[-400:])
        pup = db.psql("insert into auth.users (email) values ('p-' || gen_random_uuid() || '@pupils.invalid') returning id", user='supabase_admin')[0][0][0]
        n_t = db.psql('select count(*) from public.teachers', user='supabase_admin')[0]
        r9d, _ = run(srv, fake, extra=['--add-teacher', pup, '--class', 'ה׳2'])
        check("a pupil's sign-in user is never made a teacher: refused, nothing changed",
              r9d.returncode == 1 and "pupil's sign-in user" in r9d.stdout and db.psql('select count(*) from public.teachers', user='supabase_admin')[0] == n_t, r9d.stdout[-300:])
        db.psql(f"delete from auth.users where id = '{pup}'", user='supabase_admin')
        check('add-class and add-teacher say what they are about to do before doing it',
              'about to make ה׳2 in grade ה׳' in out7 and 'about to add the user' in r9.stdout)
        nreq0 = len(fake.requests)
        db.psql('update private.settings set raw_days = 0', user='supabase_admin')
        n_cls0 = db.psql('select count(*) from public.classes', user='supabase_admin')[0]
        r12, _ = run(srv, fake, extra=['--add-class', 'ה׳8', '--grade', 'ה׳'])
        r12b, _ = run(srv, fake, extra=['--add-teacher', tid, '--class', 'ה׳2'])
        saved = db.psql('select row_to_json(s)::text from private.settings s', user='supabase_admin')[0][0][0]
        db.psql('delete from private.settings', user='supabase_admin')
        r12c, _ = run(srv, fake, extra=['--add-class', 'ה׳8', '--grade', 'ה׳'])
        db.psql(f"insert into private.settings select * from json_populate_record(null::private.settings, $j${saved}$j$::json)", user='supabase_admin')
        check('no settings row: add-class fails closed, says raw_days could not be read and to tell the lead, nothing changed',
              r12c.returncode == 1 and 'could not be read' in r12c.stdout and 'tell the lead' in r12c.stdout
              and db.psql('select count(*) from public.classes', user='supabase_admin')[0] == n_cls0
              and db.psql('select count(*) from private.settings', user='supabase_admin')[0] == [['1']], r12c.stdout[-300:])
        db.psql('update private.settings set raw_days = 14', user='supabase_admin')
        check('raw_days below 7 (the weekly boards would miss points): add-class and add-teacher stop, say to run mode real, '
              'nothing changed', r12.returncode == 1 and r12b.returncode == 1 and 'raw_days is 0' in r12.stdout and 'mode real' in r12.stdout
              and 'raw_days is 0' in r12b.stdout and db.psql('select count(*) from public.classes', user='supabase_admin')[0] == n_cls0,
              (r12.stdout[-300:], r12b.stdout[-300:]))
        r13, _ = run(srv, fake, extra=['--add-class', 'trial', '--grade', 'ה׳'])
        check('add-class named like the trial: refused, nothing changed', r13.returncode == 1 and tail_ok(r13.stdout + r13.stderr)
              and db.psql("select count(*) from public.classes where lower(name) = 'trial'", user='supabase_admin')[0] == [['1']], r13.stdout[-300:])
        n_cls = db.psql('select count(*) from public.classes', user='supabase_admin')[0]
        r14, _ = run(srv, fake, extra=['--add-class', 'Removed', '--grade', 'ה׳'])
        r15, _ = run(srv, fake, extra=['--add-class', 'א' * 27, '--grade', 'ה׳'])
        check('add-class named "removed", or longer than 26 characters (its Vault name would lose the code): refused, '
              'nothing changed', r14.returncode == 1 and r15.returncode == 1 and '26' in r15.stdout
              and db.psql('select count(*) from public.classes', user='supabase_admin')[0] == n_cls, (r14.stdout[-200:], r15.stdout[-200:]))
        r10, _ = run(srv, fake, extra=['--add-teacher', tid, '--class', 'ה׳9'])
        check('add-teacher for a class that does not exist: stops, says what to do, nothing changed',
              r10.returncode == 1 and tail_ok(r10.stdout + r10.stderr) and 'add-class' in r10.stdout, r10.stdout[-400:])
        nreq = len(fake.requests)
        r11, _ = run(srv, fake, extra=['--add-teacher', 'someone@example.org', '--class', 'ה׳2'])
        check('add-teacher with anything but a user id (an address): refused before any request', r11.returncode == 1 and len(fake.requests) == nreq
              and tail_ok(r11.stdout + r11.stderr), r11.stdout[-300:])
        r12, _ = run(srv, fake, extra=['--add-class', "x'; drop table public.pupils; --", '--grade', 'ה׳'])
        check('add-class with a quote in the name: refused before any request', r12.returncode == 1 and len(fake.requests) == nreq, r12.stdout[-300:])
        r3, cli3 = run(srv, fake, extra=['--redeploy'])
        check('--redeploy deploys the five functions again, and nothing else', r3.returncode == 0
              and len([c for c in cli3 if c[:2] == ['functions', 'deploy']]) == 5 and not [c for c in cli3 if c[:2] == ['db', 'push']], cli3)
    finally:
        srv.shutdown(); db.stop()


def tail_ok(out):
    """After a refusal: what stopped it, that nothing was changed, what to do next; no list, no revoke reminder."""
    end = out[out.rfind('\nSTOPPED:'):]
    return ('Nothing was changed.' in end and 'Next:' in end and 'revoke' not in out.lower() and 'what is left' not in out
            and 'already set up' not in out and 'changes made' not in out)


def refused(label, kw=None, prep=None, confirm='setup trial', ref=REF, silent=False):
    db, fake, srv = project(**(kw or {}))
    fake.token, fake.dbpw = made_up()
    try:
        if prep:
            db.psql(prep, user='supabase_admin')
        r, cli = run(srv, fake, confirm=confirm, ref=ref)
        out = r.stdout + r.stderr
        check(f'{label}: stops before any write', r.returncode == 1 and 'STOPPED' in out and not fake.log and not cli, (out[-600:], fake.log, cli))
        check(f'{label}: the log ends with what stopped it, "Nothing was changed.", what to do next; no revoke reminder', tail_ok(out), out[out.rfind('\nSTOPPED:'):][:500])
        if silent:
            check(f'{label}: not one request reached the stand-in', not fake.requests, fake.requests)
    finally:
        srv.shutdown(); db.stop()


def novault():
    db, fake, srv = project(no_vault=True)
    fake.token, fake.dbpw = made_up()
    try:
        r, _ = run(srv, fake)
        out = r.stdout + r.stderr
        six = out[out.find('6. the trial class'):out.find('7. live_check')]
        n = db.psql('select count(*) from public.classes', user='supabase_admin')[0][0][0]
        check('no Vault at all: step 6 says what it decided, makes no class (its code would be lost), the list says to make it by hand',
              r.returncode == 0 and 'the Vault is not there' in six and n == '0' and 'make the trial class by hand' in out, (six, n))
    finally:
        srv.shutdown(); db.stop()


def fallback():
    db, fake, srv = project(legacy_refused=True, reject={'mfa_web_authn_enroll_enabled'})
    fake.token, fake.dbpw = made_up()
    try:
        r, cli = run(srv, fake)
        out = r.stdout + r.stderr
        check('the legacy service_role key refused: the secret key makes the class', r.returncode == 0 and len(fake.codes) == 1, out[-800:])
        check('an Auth field the API refuses: the others are set one by one, and that one is left to the owner by hand',
              'mfa_web_authn_enroll_enabled' in out and 'by hand' in out and fake.auth.get('jwt_exp') == 3600 and fake.auth['disable_signup'] is True, out[-800:])
        check('no secret in the log on that path either', not leaks(out, secrets_of(fake)))
    finally:
        srv.shutdown(); db.stop()


def workflow():
    path = os.path.join(ROOT, '.github', 'workflows', 'supabase-setup.yml')
    w = open(path, encoding='utf-8').read()
    on = w.split('\non:', 1)[1].split('\npermissions:', 1)[0]
    check('workflow: started by hand only (workflow_dispatch; no push, pull_request, schedule or workflow_run)',
          'workflow_dispatch:' in on and not re.search(r'^\s{2}(push|pull_request\w*|schedule|workflow_run|workflow_call|repository_dispatch):', on, re.M), on[:200])
    check('workflow: permissions contents: read, and no job asks for more', re.search(r'^permissions:\n  contents: read\n', w, re.M) is not None
          and w.count('permissions:') == 1)
    jobs = dict(re.findall(r"^  ([a-z-]+):\n    if: (.+)$", w, re.M))
    check('workflow: each job only for the owner (actor and triggering actor)', set(jobs) == {'dry-run', 'setup'} and all(
        "github.actor == 'jaouibenjamin'" in j and "github.triggering_actor == 'jaouibenjamin'" in j for j in jobs.values()), jobs)
    check('workflow: the real job (real, rotate-trial) only on main, never game; the step checks the branch again',
          "github.ref == 'refs/heads/main'" in jobs.get('setup', '') and 'game' not in jobs.get('setup', '')
          and 'if [ "$GITHUB_REF" != "refs/heads/main" ]' in w, jobs.get('setup'))
    check('workflow: the dry run on game or main', "refs/heads/game" in jobs.get('dry-run', '') and "refs/heads/main" in jobs.get('dry-run', ''))
    check('workflow: it fails early when a secret is empty, reading only whether it is there',
          "${{ secrets.SUPABASE_ACCESS_TOKEN != '' }}" in w and "${{ secrets.SUPABASE_DB_PASSWORD != '' }}" in w)
    uses = re.findall(r'uses:\s*(\S+)', w)
    check('workflow: every action pinned by a 40-character commit', uses and all(re.fullmatch(r'[\w.-]+/[\w.-]+@[0-9a-f]{40}', u) for u in uses), uses)
    check('workflow: the CLI pinned by version and sha256, checked before use', re.search(r'cli-linux-x64-\d+\.\d+\.\d+\.tgz', w) is not None
          and re.search(r'echo "[0-9a-f]{64}  cli\.tgz" \| sha256sum -c -', w) is not None)
    runs = re.findall(r'run: \|\n((?:          .*\n?)+)', w)
    check('workflow: no ${{ }} inside a script (inputs and secrets reach the shell through env only)', runs and not any('${{' in r for r in runs))
    check('workflow: no set -x, no verbose curl', not re.search(r'set -[a-z]*x|curl [^\n]*(-v\b|--verbose)', w))
    vals = [m.start() for m in re.finditer(r'\$\{\{ secrets\.\w+ \}\}', w)]
    check('workflow: the secrets\' values appear only in the setup step\'s env, and the real job uses the supabase-setup environment',
          len(vals) == 2 and all(v > w.index('name: Set up the project') for v in vals) and 'environment: supabase-setup' in w)
    check('workflow: persist-credentials false on every checkout', w.count('actions/checkout@') == w.count('persist-credentials: false'))


def main():
    workflow()
    fresh()
    refused('a paused project', {'status': 'INACTIVE'})
    refused('a project outside the EU', {'region': 'us-east-1'})
    refused('an organization on a paid plan', {'plan': 'pro'})
    refused('a public schema with someone else\'s table', prep='create table public.orders (id int)')
    refused('an empty public but auth users', prep="insert into auth.users (id) values (gen_random_uuid())")
    refused('an empty public but a storage bucket', prep='create schema if not exists storage; create table if not exists storage.buckets (id text primary key, name text); insert into storage.buckets (id, name) values (\'b\', \'b\')')   # the stand-in's storage (tests/db/stub.sql) may be there already
    refused('a wrong confirmation', confirm='setup', silent=True)
    refused('no project ref yet (supabase/project_ref not set, or not a ref)', ref='notaref', silent=True)
    refused('an unexpected answer (an unexpected stop, like a timeout)', {'garbage': True})
    fallback()
    novault()
    print('\nALL PASSED' if not fails else f'\n{len(fails)} FAILED')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
