#!/usr/bin/env python3
# suite: needs=psql   # picked up by tests/all.py
"""The owner's levels tool, tools/level.py, against the local PostgreSQL (docs/CONTENT_API.md "The owner's steps"):

    python3 tests/level_tool.py

- no database address: refused; a level that fails tools/level_check.py: refused before any database is contacted
- add: a dry run writes nothing; --apply adds the version and moves the request to 'check'; the same version again is
  refused; a level for another grade than the request's class is refused unless --grade-differs
- release: refused while the teacher has not confirmed; the version's grade is shown next to the scope; a scope of
  another grade is refused unless --grade-differs; a dry run writes nothing; --apply releases from the given day
- list: requests, versions and open releases; text from a request reaches the terminal without control or format
  characters (an escape sequence in her note cannot drive the owner's terminal)
- withdraw: dry run, --apply, a second time refused
- decline (0020): a reason is required and checked (also by the database); the request's files are queued for the
  sweep at once, and the sweep then purges it; renew: back to 'new' for the builder
- the address's password is never printed, even when the database refuses
Every name, id and text here is made up."""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'db'))
import pg

passed = failed = 0


def check(what, cond, info=''):
    global passed, failed
    if cond:
        passed += 1; print('PASS', what)
    else:
        failed += 1; print('FAIL', what, ' <-', str(info)[:400])


def eq(what, got, want):
    check(what, got == want, f'got {got!r}, want {want!r}')


def tool(args, env=None):
    return subprocess.run([sys.executable, 'tools/level.py'] + args, capture_output=True, text=True, cwd=ROOT,
                          env=dict(os.environ, **(env or {})))


SAMPLE = os.path.join(ROOT, 'content/fixtures/good/sample_unit1.json')   # grade 5, week 2026-11-29
tmp = tempfile.mkdtemp(prefix='wi-level-')


def level_file(name, **change):
    with open(SAMPLE, encoding='utf-8') as f:
        lv = json.load(f)
    lv.update(change)
    p = os.path.join(tmp, name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(lv, f, ensure_ascii=False)
    return p


db = pg.start()
try:
    url = f'postgresql://postgres@/{pg.DB}?host={db.sock}&port={db.port}'
    os.environ['PSQL'] = os.path.join(db.bin, 'psql')
    E = {'WI_DATABASE_URL': url}
    one = db.one

    school = one("insert into private.schools (name) values ('test school, levels') returning id")
    g5 = one("insert into private.grades (school_id, label, school_year) values ('%s', 'ה׳', 2026) returning id" % school)
    g6 = one("insert into private.grades (school_id, label, school_year) values ('%s', 'ו׳', 2026) returning id" % school)
    c5 = one("insert into public.classes (name, grade_id, name_form) values ('ה׳9', '%s', 'first') returning id" % g5)
    c6 = one("insert into public.classes (name, grade_id, name_form) values ('ו׳9', '%s', 'first') returning id" % g6)
    teacher = one("insert into auth.users (email) values ('levels-t@test.invalid') returning id")
    db.admin(f"insert into public.teachers values ('{teacher}', '{c5}')")

    def request(cls, status='seen', note='made-up note'):
        rid = one(f"""insert into private.content_requests (created_by, class_id, scope_kind, subject, week, pages, note, status)
                      values ('{teacher}', '{cls}', 'class', 'en', '2026-11-29', 'Unit 1, p.12', '{note}', '{status}') returning id""")
        db.admin(f"insert into private.content_request_files (request_id, n, type, bytes, path, sha256, checked) values "
                 f"('{rid}', 1, 'image/png', 100, 'checked/{rid}/1', '{'a' * 64}', true)")
        return rid

    # ------------------------------------------------------------------ refusals before the database
    r = tool(['list'], {'WI_DATABASE_URL': ''})
    check('no database address: refused, with how to give it', r.returncode != 0 and 'WI_DATABASE_URL' in r.stderr, r.stderr)
    bad = level_file('bad.json', week='2026-11-30')   # a Monday
    r = tool(['add', bad, '--apply'], {'WI_DATABASE_URL': 'postgresql://nobody:pw@203.0.113.1:1/none'})
    check('a level that fails the checker: refused before any database is contacted', r.returncode != 0 and 'week' in r.stderr
          and 'nothing was sent' in r.stderr and 'refused:' not in r.stderr, r.stderr)

    # ------------------------------------------------------------------ add
    req = request(c5)
    good = level_file('lvl_sample_unit1.v1.json')
    r = tool(['add', good, '--request', req.upper()], E)
    check('add, dry run: says what it would add and for which request', r.returncode == 0 and 'dry run' in r.stdout and 'grade 5' in r.stdout
          and 'class ה׳9' in r.stdout, r.stdout + r.stderr)
    eq('and writes nothing', one("select count(*) from private.content_level_versions"), '0')
    r = tool(['add', good, '--request', req, '--apply'], E)
    check('add --apply: the version is in', r.returncode == 0 and 'added lvl_sample_unit1 v1' in r.stdout, r.stdout + r.stderr)
    eq('the request moved to check, the level is tied to it',
       one(f"select r.status || ' ' || (l.request_id = r.id) from private.content_requests r, private.content_levels l where r.id = '{req}' and l.id = 'lvl_sample_unit1'"),
       'check true')
    r = tool(['add', good, '--apply'], E)
    check('the same version again: refused (a fix is a new version)', r.returncode != 0 and 'already in the database' in r.stderr, r.stderr)
    req6 = request(c6)
    v2 = level_file('lvl_sample_unit1.v2.json', ver=2)
    r = tool(['add', v2, '--request', req6, '--apply'], E)
    check("a level of grade 5 for a grade-6 class's request: refused", r.returncode != 0 and 'grade 5' in r.stderr and 'ו׳' in r.stderr, r.stderr)
    eq('and nothing was added', one("select count(*) from private.content_level_versions"), '1')

    # ------------------------------------------------------------------ release
    rel = ['release', 'lvl_sample_unit1', '1', '--class', c5, '--opens', '2026-11-30']
    r = tool(rel, E)
    check('release before the teacher confirmed: refused', r.returncode != 0 and 'not confirmed' in r.stderr, r.stderr)
    db.admin(f"update private.content_level_versions set confirmed_at = now(), confirmed_by = '{teacher}' where level_id = 'lvl_sample_unit1' and ver = 1")
    r = tool(rel, E)
    check("release, dry run: the version's grade next to the scope (class, its grade, the year)", r.returncode == 0 and 'grade 5' in r.stdout
          and 'class ה׳9 (grade ה׳, 2026)' in r.stdout and 'from 2026-11-30' in r.stdout and 'dry run' in r.stdout, r.stdout + r.stderr)
    eq('and writes nothing', one('select count(*) from private.content_releases'), '0')
    r = tool(['release', 'lvl_sample_unit1', '1', '--grade', g6, '--opens', '2026-11-30', '--apply'], E)
    check('to grade 6: refused', r.returncode != 0 and 'grade differs' not in r.stderr and '--grade-differs' in r.stderr, r.stderr)
    r = tool(['release', 'lvl_sample_unit1', '1', '--class', c5, '--opens', '2026-02-30', '--apply'], E)
    check('a day that does not exist: refused', r.returncode != 0 and 'not a day' in r.stderr, r.stderr)
    r = tool(rel + ['--apply'], E)
    check('release --apply', r.returncode == 0 and 'released: #' in r.stdout, r.stdout + r.stderr)
    release_id = r.stdout.split('#')[-1].strip()
    eq('the release row: the class, from that day; the version released; the request released',
       one(f"select x.class_id || ' ' || x.opens_on || ' ' || v.released || ' ' || r.status from private.content_releases x "
           f"join private.content_level_versions v using (level_id, ver), private.content_requests r where x.id = {release_id} and r.id = '{req}'"),
       f'{c5} 2026-11-30 true released')
    r = tool(['release', 'lvl_sample_unit1', '1', '--grade', g6, '--opens', '2026-12-06', '--grade-differs', '--apply'], E)
    check('to another grade with --grade-differs: released (meant)', r.returncode == 0 and 'released: #' in r.stdout, r.stdout + r.stderr)

    # ------------------------------------------------------------------ list
    esc = request(c5, status='new', note='see \x1b[2J\x1b]0;x\x07 the list')
    db.admin(f"update private.content_requests set pages = 'p.1 ‮3 ​' where id = '{esc}'")
    r = tool(['list'], E)
    out = r.stdout
    check('list: the waiting request, the version, both releases with the grade next to the scope', r.returncode == 0 and esc in out
          and 'lvl_sample_unit1 v1  grade 5' in out and f'#{release_id}  lvl_sample_unit1 v1 (grade 5)  ->  class ה׳9 (grade ה׳, 2026)' in out
          and 'grade ו׳ (2026)  from 2026-12-06  <- grade differs' in out, out + r.stderr)
    check('no control or format character from the database reaches the terminal', not any(c in out for c in '\x1b\x07‮​'), repr(out[-400:]))

    # ------------------------------------------------------------------ withdraw
    r = tool(['withdraw', release_id], E)
    check('withdraw, dry run: shows the release and writes nothing', r.returncode == 0 and 'dry run' in r.stdout and 'class ה׳9' in r.stdout
          and one(f'select withdrawn_at is null from private.content_releases where id = {release_id}') == 't', r.stdout + r.stderr)
    r = tool(['withdraw', release_id, '--apply'], E)
    check('withdraw --apply', r.returncode == 0 and 'withdrawn' in r.stdout
          and one(f'select withdrawn_at is not null from private.content_releases where id = {release_id}') == 't', r.stdout + r.stderr)
    r = tool(['withdraw', release_id, '--apply'], E)
    check('a second time: refused', r.returncode != 0 and 'already withdrawn' in r.stderr, r.stderr)

    # ------------------------------------------------------------------ decline and renew
    dec = request(c5, status='seen')
    db.admin(f"insert into private.content_request_files (request_id, n, type, bytes, path, checked) values ('{dec}', 2, 'image/png', 100, 'incoming/{dec}/2', false)")
    for reason, what in [('', 'empty'), ('x' * 301, 'too long'), ('see https://example.invalid', 'a web address'), ('a‮b', 'a direction mark')]:
        r = tool(['decline', dec, '--reason', reason, '--apply'], E)
        check(f'decline with a reason that is {what}: refused', r.returncode != 0 and 'the reason' in r.stderr, r.stderr)
    eq('the database refuses such a reason too (0020)',
       [one(f"select private.request_set('{dec}', 'declined', {v}, null)->>'e'") for v in ["'a' || chr(27) || 'b'", "repeat('x', 301)", "' padded '"]],
       ['input', 'input', 'input'])
    r = tool(['decline', dec, '--reason', 'העמוד מכיל שם של ילד'], E)
    check('decline, dry run: writes nothing', r.returncode == 0 and 'dry run' in r.stdout
          and one(f"select status from private.content_requests where id = '{dec}'") == 'seen', r.stdout + r.stderr)
    r = tool(['decline', dec, '--reason', 'העמוד  מכיל שם של ילד', '--apply'], E)
    check('decline --apply', r.returncode == 0 and 'declined' in r.stdout, r.stdout + r.stderr)
    eq('declined with the reason (spaces made one), due for its purge, both prefixes queued at once',
       one(f"""select r.status || '|' || r.message || '|' || r.purge_due || '|' ||
                      (select string_agg(prefix, ',' order by prefix) from private.content_sweep where request_id = r.id)
               from private.content_requests r where r.id = '{dec}'"""),
       f'declined|העמוד מכיל שם של ילד|true|checked/{dec}/,incoming/{dec}/')
    sweep = json.loads(one("select private.content_maintenance()::text"))['sweep']
    check('content_maintenance hands both to content-sweep', f'incoming/{dec}/' in sweep and f'checked/{dec}/' in sweep, sweep)
    for pre in ('checked/', 'incoming/'):
        one(f"select private.content_swept('{pre}{dec}/')")
    eq('once both are swept: purged, pages and note blanked, every file row marked gone',
       one(f"""select (purged_at is not null) || ' ' || (pages = '' and note = '') || ' ' ||
                      (select bool_and(deleted_at is not null) from private.content_request_files where request_id = '{dec}')
               from private.content_requests where id = '{dec}'"""), 'true true true')
    r = tool(['decline', dec, '--reason', 'again', '--apply'], E)
    check('a declined request: refused', r.returncode != 0 and 'declined' in r.stderr, r.stderr)
    ren = request(c5, status='building')
    r = tool(['renew', ren, '--apply'], E)
    eq('renew --apply: back to new, the builder takes it again', (r.returncode, one(f"select status from private.content_requests where id = '{ren}'")), (0, 'new'))

    # ------------------------------------------------------------------ the password is never printed
    pw = 'made-up-password-' + 'q7'
    r = tool(['list'], {'WI_DATABASE_URL': f'postgresql://nosuchrole:{pw}@/{pg.DB}?host={db.sock}&port={db.port}'})
    check('a refused connection: says so, without the password', r.returncode != 0 and 'refused' in r.stderr and pw not in r.stdout + r.stderr, r.stderr)
finally:
    db.stop()

print(f'\n{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
