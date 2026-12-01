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
    check('to grade 6: refused', r.returncode != 0 and 'the scope is grade ו׳' in r.stderr and '--grade-differs' in r.stderr, r.stderr)
    g5x = one("insert into private.grades (school_id, label, school_year) values ('%s', 'כיתה ה', 2026) returning id" % school)
    r = tool(['release', 'lvl_sample_unit1', '1', '--grade', g5x, '--opens', '2026-11-30'], E)
    check('a grade label the tool cannot read as a number: refused, never let through (review of #247, S1)',
          r.returncode != 0 and 'cannot be read as a grade number' in r.stderr, r.stderr)
    g5old = one("insert into private.grades (school_id, label, school_year) values ('%s', 'ה׳', 2025) returning id" % school)
    r = tool(['release', 'lvl_sample_unit1', '1', '--grade', g5old, '--opens', '2026-11-30'], E)
    check("last year's grade 5: refused (the level's week is in the 2026 school year)", r.returncode != 0 and '2026 school year' in r.stderr, r.stderr)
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
    db.admin(f"update private.content_requests set pages = 'p.1 \u202e3 \u200b' where id = '{esc}'")
    r = tool(['list'], E)
    out = r.stdout
    check('list: the waiting request, the version, both releases with the grade next to the scope', r.returncode == 0 and esc in out
          and 'lvl_sample_unit1 v1  grade 5' in out and f'#{release_id}  lvl_sample_unit1 v1 (grade 5)  ->  class ה׳9 (grade ה׳, 2026)' in out
          and 'grade ו׳ (2026)  from 2026-12-06  <- check: the level is for grade 5, the scope is grade ו׳' in out, out + r.stderr)
    check('no control or format character from the database reaches the terminal', not any(c in out for c in '\x1b\x07\u202e\u200b'), repr(out[-400:]))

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
    for reason, what in [('', 'empty'), ('x' * 301, 'too long'), ('see https://example.invalid', 'a web address'), ('a\u202eb', 'a direction mark')]:
        r = tool(['decline', dec, '--reason', reason, '--apply'], E)
        check(f'decline with a reason that is {what}: refused', r.returncode != 0 and 'the reason' in r.stderr, r.stderr)
    eq('the database refuses such a reason too (0020)',
       [one(f"select private.request_set('{dec}', 'declined', {v}, null)->>'e'") for v in ["'a' || chr(27) || 'b'", "'a' || chr(8238) || 'b'", "repeat('x', 301)", "' padded '"]],
       ['input', 'input', 'input', 'input'])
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

    # ------------------------------------------------------------------ a declined request stays closed (review of #247, S2)
    dl = request(c5, status='seen')
    tool(['add', level_file('lvl_declined_t.v1.json', id='lvl_declined_t'), '--request', dl, '--apply'], E)
    tool(['decline', dl, '--reason', 'העמוד מכיל שם של ילד', '--apply'], E)
    eq('its teacher neither previews nor confirms it',
       (db.as_('authenticated', teacher, "select coalesce(public.teacher_level('lvl_declined_t', 1)::text, 'none')")[0][-1][0],
        db.rpc(('authenticated', teacher), 'teacher_level_confirm', dict(p_id='lvl_declined_t', p_ver=1))[0]), ('none', {'ok': False, 'e': 'state'}))
    db.admin("update private.content_level_versions set confirmed_at = now() where level_id = 'lvl_declined_t'")
    r = tool(['release', 'lvl_declined_t', '1', '--class', c5, '--opens', '2026-11-30', '--apply'], E)
    check('the tool refuses to release its level', r.returncode != 0 and 'its request was declined' in r.stderr, r.stderr)
    eq('so does the database, and the request stays declined',
       (json.loads(one(f"select private.level_release('lvl_declined_t', 1, 'class', '{c5}', '2026-11-30', null)::text")),
        one(f"select status from private.content_requests where id = '{dl}'")), ({'ok': False, 'e': 'state'}, 'declined'))
    eq('the database refuses the other invisible characters in a reason too: line separator, tag, variation selector, soft hyphen',
       [one(f"select private.request_set('{fxx}', 'declined', {v}, null)->>'e'") for fxx in [request(c5)]
        for v in ["'a' || chr(8232) || 'b'", "'a' || chr(917569) || 'b'", "'a' || chr(65039) || 'b'", "'a' || chr(173) || 'b'"]],
       ['input'] * 4)
    eq('and the invisible filler letters, and an address without its scheme (0022)',
       [one(f"select private.request_set('{fxx}', 'declined', {v}, null)->>'e'") for fxx in [request(c5)]
        for v in ["'a' || chr(12644) || 'b'", "'a' || chr(4447) || 'b'", "'a' || chr(10240) || 'b'", "'a' || chr(65440) || 'b'", "'see x.com/abc'", "'see EXAMPLE.org/x'"]],
       ['input'] * 6)
    eq('an address in fullwidth letters, or with a division slash: refused too (NFKC)',
       [one(f"select app.plain_text({v}, 300)") for v in ["'ｈｔｔｐｓ：／／ｘ．ｃｏｍ'", "'ｗｗｗ．ｘ．ｃｏｍ'", "'x.com' || chr(8725) || 'abc'"]], ['f', 'f', 'f'])
    eq('Hebrew with its marks, a page number and a time still pass', [one(f"select app.plain_text({v}, 300)") for v in
       ["'העמוד מכיל שם של ילד'", "'עמ׳ 12, p.12 ו־3.5 שעות'", "'\"goal\" היא \"שער\"'"]], ['t', 't', 't'])
    for bad, what in [('a\u3164b', 'a filler letter'), ('see x.com/abc', 'an address without its scheme')]:
        r = tool(['decline', fxx_d := request(c5), '--reason', bad], E)
        check(f'the tool refuses a reason with {what} too', r.returncode != 0 and 'the reason' in r.stderr, r.stderr)

    # ------------------------------------------------------------------ a level file that tries to drive the terminal (review of #247, S3)
    evil = os.path.join(tmp, 'evil.json')
    with open(SAMPLE, encoding='utf-8') as f:
        lv = json.load(f)
    lv['\x1b]0;PWN\x07\x1b[2J'] = 1
    with open(evil, 'w', encoding='utf-8') as f:
        json.dump(lv, f, ensure_ascii=False)
    r = tool(['add', evil], E)
    check("the checker's messages quote the file without its escape characters", r.returncode != 0 and 'is not a known key' in r.stderr
          and '\x1b' not in r.stderr and '\x07' not in r.stderr, repr(r.stderr[:300]))

    # ------------------------------------------------------------------ the teacher's side: confirmed, and a fix (0020)
    T = ('authenticated', teacher)
    stranger = one("insert into auth.users (email) values ('levels-s@test.invalid') returning id")
    db.admin(f"insert into public.teachers values ('{stranger}', '{c6}')")
    S = ('authenticated', stranger)
    fx = request(c5, status='seen')
    r = tool(['add', level_file('lvl_fix_test.v1.json', id='lvl_fix_test'), '--request', fx, '--apply'], E)
    check('a level for the fix test', r.returncode == 0, r.stdout + r.stderr)
    mine = lambda: next((x for x in db.rpc(T, 'my_requests')[0] if x['id'] == fx), None)
    eq('my_requests at check: the newest version, not confirmed', mine()['level'], {'id': 'lvl_fix_test', 'ver': 1, 'confirmed': False})
    fix = lambda who, ver, note: db.rpc(who, 'teacher_level_fix', dict(p_id='lvl_fix_test', p_ver=ver, p_note=note))
    eq("another class's teacher cannot ask a fix", fix(S, 1, 'x')[0], {'ok': False, 'e': 'forbidden'})
    check('the public key cannot call it', fix(('anon', None), 1, 'x')[1] is not None)
    eq('a note that is empty, too long, with an escape, a direction mark or a web address: refused',
       [fix(T, 1, n)[0].get('e') for n in ('', 'x' * 501, 'a\x1bb', 'a\u202eb', 'see https://example.invalid')], ['input'] * 5)
    note = 'מילה 3: "goal" היא "שער", לא "מטרה"'
    eq('her fix: ok', fix(T, 1, note)[0], {'ok': True})
    eq('the request is back at new, her note kept as a fix event',
       one(f"select r.status || '|' || (select message from private.content_request_events where request_id = r.id and status = 'fix') from private.content_requests r where r.id = '{fx}'"),
       f'new|{note}')
    eq('a second fix while it is not at check: refused', fix(T, 1, 'again')[0], {'ok': False, 'e': 'state'})
    eq('confirming the version she asked to fix (a page left open, another teacher of the class): refused (second review of #247, S1)',
       db.rpc(T, 'teacher_level_confirm', dict(p_id='lvl_fix_test', p_ver=1))[0], {'ok': False, 'e': 'state'})
    tok = 'builder-token-made-up-' + 'x' * 20
    db.admin(f"update private.settings set builder_token_hash = encode(extensions.digest('{tok}', 'sha256'), 'hex')")
    db.admin(f"update private.content_requests set status = 'cancelled' where status = 'new' and id <> '{fx}'")
    nx = db.rpc(('anon', None), 'builder_next', dict(p_token=tok))[0]
    eq('builder_next hands the builder her fix: the level, the version to fix, her note',
       (nx['request']['id'], nx['request'].get('fix')), (fx, {'level': 'lvl_fix_test', 'ver': 1, 'note': note}))
    r = tool(['add', level_file('lvl_fix_test.v2.json', id='lvl_fix_test', ver=2), '--request', fx, '--apply'], E)
    eq('v2 added: back at check, the newest version shown', (r.returncode, mine()['status'], mine()['level']),
       (0, 'check', {'id': 'lvl_fix_test', 'ver': 2, 'confirmed': False}))
    db.admin(f"update private.content_requests set status = 'new' where id = '{fx}'")
    eq('once a version came after her note, the builder no longer gets it as a fix',
       db.rpc(('anon', None), 'builder_next', dict(p_token=tok))[0]['request'].get('fix'), None)
    db.admin(f"update private.content_requests set status = 'check' where id = '{fx}'")
    eq('a fix on an older version: refused', fix(T, 1, 'x')[0], {'ok': False, 'e': 'state'})
    eq('confirming an older version: refused', db.rpc(T, 'teacher_level_confirm', dict(p_id='lvl_fix_test', p_ver=1))[0], {'ok': False, 'e': 'state'})
    db.admin(f"insert into private.content_request_events (request_id, status, message) values ('{fx}', 'fix', 'see' || chr(27) || '[2J here')")
    r = tool(['list'], E)
    check('list: her fix note, as text only', r.returncode == 0 and 'her fix note: see?[2J here' in r.stdout and '\x1b' not in r.stdout, r.stdout[-600:])
    eq('she confirms v2', db.rpc(T, 'teacher_level_confirm', dict(p_id='lvl_fix_test', p_ver=2))[0], {'ok': True})
    eq('my_requests: confirmed, waiting for the release', mine()['level'], {'id': 'lvl_fix_test', 'ver': 2, 'confirmed': True})
    eq('a fix after she confirmed: refused', fix(T, 2, 'x')[0], {'ok': False, 'e': 'state'})
    db.admin("update private.content_level_versions set confirmed_at = now() where level_id = 'lvl_fix_test' and ver = 1")
    r = tool(['release', 'lvl_fix_test', '1', '--class', c5, '--opens', '2026-11-30'], E)
    check('releasing v1 while v2 exists: refused unless --not-newest', r.returncode != 0 and 'v2 is newer' in r.stderr, r.stderr)
    r = tool(['add', level_file('lvl_other_t.v1.json', id='lvl_other_t'), '--request', fx, '--apply'], E)
    check('a second level for the same request: refused by the database (one level per request)', r.returncode != 0
          and 'content_levels_one_per_request' in r.stderr, r.stderr)
    eq('a fix on a declined request: refused', db.rpc(T, 'teacher_level_fix', dict(p_id='lvl_declined_t', p_ver=1, p_note='x'))[0], {'ok': False, 'e': 'state'})

    # ------------------------------------------------------------------ level_add waits for the request row (0022, N5)
    lk = request(c5, status='seen')
    holder = subprocess.Popen([os.path.join(db.bin, 'psql'), '-X', '-q', '-h', db.sock, '-p', str(db.port), '-U', 'postgres', '-d', pg.DB],
                              stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
    holder.stdin.write(f"begin; select 1 from private.content_requests where id = '{lk}' for update;\n"); holder.stdin.flush()
    import time as _t; _t.sleep(1.0)
    with open(level_file('lvl_lock_test.v1.json', id='lvl_lock_test'), encoding='utf-8') as f:
        body = f.read()
    _, err = db.psql(f"set lock_timeout = '500ms'; select private.level_add($b${body}$b$::jsonb, '{lk}');")
    check('a version for a request whose row another session holds (her fix, her confirm) waits for it: it never crosses them',
          err is not None and 'lock timeout' in err, err)
    holder.stdin.write('rollback;\n'); holder.stdin.close(); holder.wait(timeout=10)
    eq('and once the row is free it goes in', json.loads(one(f"select private.level_add($b${body}$b$::jsonb, '{lk}')::text")).get('ok'), True)

    # ---- and the other way round: a version being added while she fixes or confirms the one before (review of #254, S1)
    import threading as _th
    for what in ('fix', 'confirm'):
        rq = request(c5, status='seen')
        lid = 'lvl_race_' + what
        assert tool(['add', level_file(f'{lid}.v1.json', id=lid), '--request', rq, '--apply'], E).returncode == 0
        with open(level_file(f'{lid}.v2.json', id=lid, ver=2), encoding='utf-8') as f:
            body2 = f.read()
        holder = subprocess.Popen([os.path.join(db.bin, 'psql'), '-X', '-q', '-h', db.sock, '-p', str(db.port), '-U', 'postgres', '-d', pg.DB],
                                  stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        holder.stdin.write(f"begin; select private.level_add($b${body2}$b$::jsonb, '{rq}');\n"); holder.stdin.flush()
        _t.sleep(1.0)
        got = {}
        call = (lambda: db.rpc(('authenticated', teacher), 'teacher_level_fix', dict(p_id=lid, p_ver=1, p_note='word 3'))) if what == 'fix' else \
               (lambda: db.rpc(('authenticated', teacher), 'teacher_level_confirm', dict(p_id=lid, p_ver=1)))
        th = _th.Thread(target=lambda: got.update(r=call())); th.start(); _t.sleep(1.0)
        holder.stdin.write('commit;\n'); holder.stdin.close(); holder.wait(timeout=10); th.join(timeout=15)
        eq(f'her {what} of v1 that waited while v2 was being added: refused once v2 is in (state), never against the old version',
           (got.get('r') or [None])[0], {'ok': False, 'e': 'state'})

    # ---- 0023: a version gone while her call waited reads as null: refused, never let through by a null comparison
    for what in ('fix', 'confirm'):
        rq = request(c5, status='seen')
        lid = 'lvl_gone_' + what
        assert tool(['add', level_file(f'{lid}.v1.json', id=lid), '--request', rq, '--apply'], E).returncode == 0
        holder = subprocess.Popen([os.path.join(db.bin, 'psql'), '-X', '-q', '-h', db.sock, '-p', str(db.port), '-U', 'postgres', '-d', pg.DB],
                                  stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        holder.stdin.write(f"begin; select 1 from private.content_requests where id = '{rq}' for update; "
                           f"delete from private.content_level_versions where level_id = '{lid}';\n"); holder.stdin.flush()
        _t.sleep(1.0)
        got = {}
        call = (lambda: db.rpc(('authenticated', teacher), 'teacher_level_fix', dict(p_id=lid, p_ver=1, p_note='word 3'))) if what == 'fix' else \
               (lambda: db.rpc(('authenticated', teacher), 'teacher_level_confirm', dict(p_id=lid, p_ver=1)))
        th = _th.Thread(target=lambda: got.update(r=call())); th.start(); _t.sleep(1.0)
        holder.stdin.write('commit;\n'); holder.stdin.close(); holder.wait(timeout=10); th.join(timeout=15)
        eq(f'her {what} of a version deleted while it waited: refused (state), not let through by a null comparison (0023)',
           (got.get('r') or [None])[0], {'ok': False, 'e': 'state'})

    # ---- 0023: a sweep and a decline of the same request wait for each other, never deadlock
    rq = request(c5, status='seen')
    db.admin(f"insert into private.content_sweep (prefix, request_id) values ('incoming/{rq}/', '{rq}')")
    dec = subprocess.Popen([os.path.join(db.bin, 'psql'), '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-h', db.sock, '-p', str(db.port), '-U', 'postgres', '-d', pg.DB],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    dec.stdin.write(f"begin; select 1 from private.content_requests where id = '{rq}' for update;\n"); dec.stdin.flush()   # a decline: the request first
    _t.sleep(1.0)
    swept = {}
    th = _th.Thread(target=lambda: swept.update(r=db.psql(f"select private.content_swept('incoming/{rq}/')")))
    th.start(); _t.sleep(1.0)                                                       # the sweep starts and waits
    dec.stdin.write(f"insert into private.content_sweep (prefix, request_id) values ('incoming/{rq}/', '{rq}') on conflict (prefix) do nothing; commit;\n")
    out, err = dec.communicate(timeout=20); th.join(timeout=20)
    sw_rows, sw_err = swept.get('r') or ([], 'no answer')
    check('a decline that holds the request and then queues the same prefix, while the sweep of that prefix waits: no deadlock, both finish (0023)',
          dec.returncode == 0 and 'deadlock' not in (err or '') and sw_err is None and any('"ok": true' in c for r in sw_rows for c in r), (dec.returncode, err, sw_err, sw_rows))

    # ---- 0023: the request deleted outright while its sweep waits (the tombstone sets the row's request to null)
    rq = request(c5, status='seen')
    db.admin(f"insert into private.content_sweep (prefix, request_id) values ('incoming/{rq}/', '{rq}')")
    hold = subprocess.Popen([os.path.join(db.bin, 'psql'), '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-h', db.sock, '-p', str(db.port), '-U', 'postgres', '-d', pg.DB],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    hold.stdin.write(f"begin; select 1 from private.content_requests where id = '{rq}' for update;\n"); hold.stdin.flush()
    _t.sleep(1.0)
    swept = {}
    th = _th.Thread(target=lambda: swept.update(r=db.psql(f"select private.content_swept('incoming/{rq}/')"))); th.start(); _t.sleep(1.0)
    hold.stdin.write(f"delete from private.content_requests where id = '{rq}'; commit;\n")
    _, herr = hold.communicate(timeout=20); th.join(timeout=20)
    sw_rows, sw_err = swept.get('r') or ([], 'no answer')
    eq('the request deleted while its sweep waited: the sweep still ends ok, its prefix is done, the other prefix stays queued for the next run',
       (hold.returncode, sw_err, any('"ok": true' in c for r in sw_rows for c in r),
        one(f"select count(*) from private.content_sweep where prefix = 'incoming/{rq}/'"),
        one(f"select count(*) from private.content_sweep where prefix = 'checked/{rq}/' and request_id is null")),
       (0, None, True, '0', '1'))

    # ------------------------------------------------------------------ the password is never printed
    pw = 'made-up-password-' + 'q7'
    r = tool(['list'], {'WI_DATABASE_URL': f'postgresql://nosuchrole:{pw}@/{pg.DB}?host={db.sock}&port={db.port}'})
    check('a refused connection: says so, without the password', r.returncode != 0 and 'refused' in r.stderr and pw not in r.stdout + r.stderr, r.stderr)
    for bad_url in [f'postgresql://postgres:Sec/{pw}@localhost/x', f'postgresql://postgres:Sec#{pw}@localhost/x']:
        r = tool(['list'], {'WI_DATABASE_URL': bad_url})
        check('an address the parser cannot read: says how to write it, and no piece of the password (review of #247, S4)',
              r.returncode != 0 and 'cannot be read' in r.stderr and 'Sec' not in r.stdout + r.stderr and pw not in r.stdout + r.stderr, r.stderr)
finally:
    db.stop()

print(f'\n{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
