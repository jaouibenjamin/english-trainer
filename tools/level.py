#!/usr/bin/env python3
"""The owner's levels tool (docs/CONTENT_ENGINE.md, docs/CONTENT_API.md "The owner's steps"): the steps of the content
engine that need the server's rights. It runs on the owner's computer, with the database address (and its password)
in an environment variable for this run only, never on the command line:

    WI_DATABASE_URL=postgresql://... python3 tools/level.py list
    WI_DATABASE_URL=... python3 tools/level.py add content/levels/lvl_x.v1.json [--request ID]          [--apply]
    WI_DATABASE_URL=... python3 tools/level.py release lvl_x 1 (--class ID | --grade ID) --opens DAY    [--apply]
    WI_DATABASE_URL=... python3 tools/level.py withdraw RELEASE                                          [--apply]
    WI_DATABASE_URL=... python3 tools/level.py decline REQUEST --reason "..."                            [--apply]
    WI_DATABASE_URL=... python3 tools/level.py renew REQUEST                                             [--apply]

Without --apply nothing is written: it shows what would be done, with the version's grade next to the scope it goes
to (a level of grade 5 released to a grade-6 class is refused unless --grade-differs says it is meant).
  add       checks the file with tools/level_check.py first (nothing reaches the database when it fails), then
            private.level_add: a new version, never a change to one (the request, if given, moves to 'check' and its
            teacher can preview and confirm it on her page)
  release   private.level_release: a version the teacher confirmed, to a class or a grade, from a day
  withdraw  private.level_withdraw: a release stops; what pupils already answered stays theirs
  decline   private.request_set 'declined' with a reason the teacher sees (never a child's name in it: "the page shows
            a child's name", not the name). Its files are queued for the next content-sweep at once (0020).
  renew     private.request_set 'new': the builder takes the request again (a PR that was not right)
What it prints from the database (her pages and note, titles) is shown with control and format characters replaced,
so text from a request can never drive the terminal. Values reach SQL only as base64 or after a strict pattern check."""
import argparse, base64, datetime, json, os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import level_check, pgurl

UUID = re.compile(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')
LEVEL_ID = re.compile(r'^lvl_[a-z0-9_]{3,30}$')
# the grade's Hebrew label (private.grades.label) as a number: ה׳ is 5; anything else is unknown (None)
GRADES = {'א': 1, 'ב': 2, 'ג': 3, 'ד': 4, 'ה': 5, 'ו': 6, 'ז': 7, 'ח': 8, 'ט': 9, 'י': 10, 'יא': 11, 'יב': 12}


def grade_number(label):
    if not isinstance(label, str):
        return None
    return GRADES.get(re.sub(r'[\s\'"׳״]', '', label))


def safe(x, n=80):
    """text from the database for the terminal: control and format characters (escape sequences, direction marks)
    become '?', and it is cut to n characters"""
    s = '' if x is None else str(x)
    s = ''.join('?' if unicodedata.category(c) in ('Cc', 'Cf', 'Zl', 'Zp') else c for c in s)
    return s if len(s) <= n else s[:n - 1] + '…'


def b64(text):
    """a value for SQL as base64 (only [A-Za-z0-9+/=]): nothing in it can end a literal or reach psql"""
    return "convert_from(decode('" + base64.b64encode(text.encode('utf-8')).decode('ascii') + "', 'base64'), 'UTF8')"


def uuid_arg(s):
    if not UUID.match(s or ''):
        raise argparse.ArgumentTypeError('not an id (a uuid)')
    return s.lower()


def day_arg(s):
    try:
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
            raise ValueError
        return datetime.date.fromisoformat(s).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError('not a day (YYYY-MM-DD)')


class Db:
    def __init__(self, url):
        self.url = url

    def one(self, sql):
        """one statement returning one json value"""
        out, err, rc = pgurl.run(self.url, sql)
        if rc:
            # the first line of psql's message only: never the statement, never the address
            raise SystemExit('the database refused: ' + safe((err.strip().splitlines() or ['?'])[0], 200))
        return json.loads(out.strip() or 'null')


def scope_sql(kind, sid):
    """the scope as the owner should read it: the class (its name, its grade) or the grade, with the school year"""
    if kind == 'class':
        return f"""(select jsonb_build_object('kind', 'class', 'exists', c.kind = 'class', 'name', c.name, 'grade', g.label, 'year', g.school_year)
                     from public.classes c left join private.grades g on g.id = c.grade_id where c.id = '{sid}'::uuid)"""
    return f"""(select jsonb_build_object('kind', 'grade', 'exists', true, 'name', g.label, 'grade', g.label, 'year', g.school_year,
                       'classes', (select count(*) from public.classes c where c.grade_id = g.id and c.kind = 'class'))
                 from private.grades g where g.id = '{sid}'::uuid)"""


def scope_text(s):
    if not s:
        return 'not found'
    if s['kind'] == 'class':
        return f"class {safe(s['name'], 30)} (grade {safe(s['grade'], 10)}, {s['year']})"
    return f"grade {safe(s['name'], 10)} ({s['year']}, {s['classes']} classes)"


def release_where(x):
    if x['kind'] == 'class':
        return f"class {safe(x['name'], 30)} (grade {safe(x['grade'], 10)}, {x['year']})"
    return f"grade {safe(x['name'], 10)} ({x['year']})"


# the school year a week belongs to, as the database counts it (private.year_start: the day after settings.year_end)
YEAR_OF = "extract(year from private.year_start(({w})::date::timestamp at time zone (select tz from private.settings)))::int"


def grade_problem(level_grade, level_year, week, scope):
    """why a level of this grade and week does not fit the scope (its grade label and school year), or None. A label it
    cannot read is a problem too: a check that cannot read its input refuses (review of #247, S1)."""
    n = grade_number(scope.get('grade'))
    if n is None:
        return f"the scope's grade label {safe(scope.get('grade'), 20)!r} cannot be read as a grade number"
    if n != level_grade:
        return f"the level is for grade {level_grade}, the scope is grade {safe(scope.get('grade'), 10)}"
    if scope.get('year') is not None and level_year != scope['year']:
        return f"the level's week {week} is in the {level_year} school year, the scope's grade is of {scope['year']}"
    return None


def cmd_list(db, a):
    r = db.one(f"""select jsonb_build_object(
      'requests', (select coalesce(jsonb_agg(jsonb_build_object('id', r.id, 'status', r.status, 'week', r.week, 'created', to_char(r.created_at, 'YYYY-MM-DD'),
                     'scope', case r.scope_kind when 'grade' then 'grade ' || coalesce(g.label, '?') else 'class ' || c.name end, 'grade', g.label,
                     'files', (select count(*) from private.content_request_files f where f.request_id = r.id and f.checked and f.deleted_at is null),
                     'pages', r.pages, 'pr', r.pr_url,
                     'fix', (select e.message from private.content_request_events e where e.request_id = r.id and e.status = 'fix'
                              order by e.at desc limit 1)) order by r.created_at), '[]'::jsonb)
                   from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
                   where r.status in ('new', 'seen', 'building', 'check')),
      'versions', (select coalesce(jsonb_agg(jsonb_build_object('id', v.level_id, 'ver', v.ver, 'grade', v.grade, 'week', v.week, 'title', v.title,
                     'confirmed', v.confirmed_at is not null, 'released', v.released, 'request', l.request_id) order by v.level_id, v.ver), '[]'::jsonb)
                   from private.content_level_versions v join private.content_levels l on l.id = v.level_id),
      'releases', (select coalesce(jsonb_agg(jsonb_build_object('id', x.id, 'level', x.level_id, 'ver', x.ver, 'level_grade', v.grade, 'level_week', v.week, 'level_year', {YEAR_OF.format(w='v.week')}, 'opens', x.opens_on,
                     'kind', x.scope_kind, 'name', coalesce(c.name, g2.label), 'grade', coalesce(g.label, g2.label), 'year', coalesce(g.school_year, g2.school_year))
                     order by x.opens_on desc, x.id), '[]'::jsonb)
                   from private.content_releases x join private.content_level_versions v on v.level_id = x.level_id and v.ver = x.ver
                   left join public.classes c on c.id = x.class_id left join private.grades g on g.id = c.grade_id
                   left join private.grades g2 on g2.id = x.grade_id
                   where x.withdrawn_at is null))""")
    print(f"Requests waiting ({len(r['requests'])}):")
    for q in r['requests']:
        print(f"  {q['id']}  {q['status']:<8} week {q['week']}  {safe(q['scope'], 30)}  files {q['files']}  pages: {safe(q['pages'], 40)}"
              + (f"  {safe(q['pr'], 100)}" if q['pr'] else ''))
        if q.get('fix'):
            print(f"      her fix note: {safe(q['fix'], 200)}")
    print(f"Versions ({len(r['versions'])}):")
    for v in r['versions']:
        state = 'released' if v['released'] else 'confirmed' if v['confirmed'] else 'waiting for the teacher'
        print(f"  {v['id']} v{v['ver']}  grade {v['grade']}  week {v['week']}  {safe(v['title'], 40)}  {state}")
    print(f"Releases open ({len(r['releases'])}):")
    for x in r['releases']:
        problem = grade_problem(x['level_grade'], x['level_year'], x['level_week'], x)
        mark = f'  <- check: {problem}' if problem else ''
        where = release_where(x)
        print(f"  #{x['id']}  {x['level']} v{x['ver']} (grade {x['level_grade']})  ->  {where}  from {x['opens']}{mark}")
    return 0


def cmd_add(db, a):
    # main() has checked the file with tools/level_check.py already
    with open(a.file, encoding='utf-8') as f:
        raw = f.read()
    lv = json.loads(raw)
    req = None
    if a.request:
        req = db.one(f"""select jsonb_build_object('status', r.status, 'week', r.week, 'grade', g.label, 'year', g.school_year,
                                                   'scope', case r.scope_kind when 'grade' then 'grade ' || coalesce(g.label, '?') else 'class ' || c.name end)
                         from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
                         where r.id = '{a.request}'::uuid""")
        if not req:
            raise SystemExit('no such request')
    exists = db.one(f"select to_jsonb(exists (select 1 from private.content_level_versions where level_id = {b64(lv['id'])} and ver = {int(lv['ver'])}))")
    print(f"{lv['id']} v{lv['ver']}: grade {lv['grade']}, week {lv['week']}, {len(lv['items'])} items, \"{safe(lv['title'], 40)}\"")
    if req:
        print(f"  for request {a.request} ({req['status']}): {safe(req['scope'], 30)}, week {req['week']}")
        problem = grade_problem(lv['grade'], db.one(f"select to_jsonb({YEAR_OF.format(w=repr(lv['week']))})"), lv['week'], req)
        if problem and not a.grade_differs:
            raise SystemExit(f'refused: {problem} (--grade-differs if that is meant)')
        if problem:
            print(f'  note: {problem} (--grade-differs)')
        if req['week'] != lv['week']:
            print(f"  note: the request asked for the week of {req['week']}")
    if exists:
        raise SystemExit('refused: this version is already in the database (a fix is a new version: ver + 1)')
    if not a.apply:
        print('dry run: nothing written (--apply to add it)')
        return 0
    r = db.one(f"select private.level_add({b64(raw)}::jsonb, {repr_uuid(a.request)})")
    if not r.get('ok'):
        raise SystemExit(f"refused by the database: {safe(r.get('e'), 40)}")
    print(f"added {lv['id']} v{lv['ver']}" + (' (the request is now at check: the teacher previews and confirms it)' if a.request else ''))
    return 0


def repr_uuid(u):
    return 'null' if u is None else f"'{u}'::uuid"


def cmd_release(db, a):
    if not LEVEL_ID.match(a.level):
        raise SystemExit('not a level id (lvl_...)')
    kind, sid = ('class', a.class_id) if a.class_id else ('grade', a.grade_id)
    r = db.one(f"""select jsonb_build_object(
        'version', (select jsonb_build_object('grade', v.grade, 'week', v.week, 'year', {YEAR_OF.format(w='v.week')}, 'title', v.title, 'confirmed', v.confirmed_at is not null,
                                              'newest', (select max(w.ver) from private.content_level_versions w where w.level_id = v.level_id),
                                              'released', v.released, 'open', (select count(*) from private.content_releases x
                                                where x.level_id = v.level_id and x.ver = v.ver and x.withdrawn_at is null),
                                              'request', (select r.status from private.content_levels l join private.content_requests r on r.id = l.request_id
                                                           where l.id = v.level_id))
                    from private.content_level_versions v where v.level_id = {b64(a.level)} and v.ver = {a.ver}),
        'scope', {scope_sql(kind, sid)})""")
    v, s = r['version'], r['scope']
    if not v:
        raise SystemExit(f'no version {a.level} v{a.ver}')
    print(f"{a.level} v{a.ver}: grade {v['grade']}, week {v['week']}, \"{safe(v['title'], 40)}\"" + (f", already released {v['open']} time(s)" if v['open'] else ''))
    print(f"  to {scope_text(s)}, from {a.opens}")
    if not s or not s['exists']:
        raise SystemExit('refused: no such ' + kind)
    problem = grade_problem(v['grade'], v['year'], v['week'], s)
    if problem and not a.grade_differs:
        raise SystemExit(f'refused: {problem} (--grade-differs if that is meant)')
    if problem:
        print(f'  note: {problem} (--grade-differs)')
    if v['request'] in ('declined', 'cancelled'):
        raise SystemExit(f"refused: its request was {v['request']}")
    if v['newest'] != a.ver and not a.not_newest:
        raise SystemExit(f"refused: v{v['newest']} is newer (the teacher may have asked to fix v{a.ver}); --not-newest if that is meant")
    if not v['confirmed']:
        raise SystemExit('refused: the teacher has not confirmed this version yet')
    if not a.apply:
        print('dry run: nothing written (--apply to release it)')
        return 0
    out = db.one(f"select private.level_release({b64(a.level)}, {a.ver}, '{kind}', '{sid}'::uuid, '{a.opens}'::date, null)")
    if not out.get('ok'):
        raise SystemExit(f"refused by the database: {safe(out.get('e'), 40)}")
    print(f"released: #{out['release']}")
    return 0


def cmd_withdraw(db, a):
    x = db.one(f"""select jsonb_build_object('level', x.level_id, 'ver', x.ver, 'opens', x.opens_on, 'withdrawn', x.withdrawn_at is not null,
                                             'kind', x.scope_kind, 'name', coalesce(c.name, g2.label), 'grade', coalesce(g.label, g2.label), 'year', coalesce(g.school_year, g2.school_year))
                   from private.content_releases x left join public.classes c on c.id = x.class_id left join private.grades g on g.id = c.grade_id
                   left join private.grades g2 on g2.id = x.grade_id where x.id = {a.release}""")
    if not x:
        raise SystemExit('no such release')
    print(f"#{a.release}: {x['level']} v{x['ver']} -> {release_where(x)}, from {x['opens']}")
    if x['withdrawn']:
        raise SystemExit('refused: already withdrawn')
    if not a.apply:
        print('dry run: nothing written (--apply to withdraw it)')
        return 0
    out = db.one(f'select private.level_withdraw({a.release}, null)')
    if not out.get('ok'):
        raise SystemExit(f"refused by the database: {safe(out.get('e'), 40)}")
    print('withdrawn')
    return 0


def request_line(db, rid):
    q = db.one(f"""select jsonb_build_object('status', r.status, 'week', r.week,
                                             'scope', case r.scope_kind when 'grade' then 'grade ' || coalesce(g.label, '?') else 'class ' || c.name end)
                   from private.content_requests r join public.classes c on c.id = r.class_id left join private.grades g on g.id = c.grade_id
                   where r.id = '{rid}'::uuid""")
    if not q:
        raise SystemExit('no such request')
    print(f"request {rid}: {q['status']}, week {q['week']}, {safe(q['scope'], 30)}")
    if q['status'] not in ('new', 'seen', 'building', 'check'):
        raise SystemExit(f"refused: the request is {q['status']}")
    return q


def cmd_decline(db, a):
    reason = unicodedata.normalize('NFC', ' '.join(a.reason.split()))
    if (not reason or len(reason) > 300 or any(unicodedata.category(c) in ('Cc', 'Cf', 'Zl', 'Zp', 'Co', 'Cs') for c in reason)
            or '://' in reason or 'www.' in reason.lower() or re.search(r'(?i)[a-z0-9-]+\.[a-z]{2,}/', unicodedata.normalize('NFKC', reason))
            or re.search('[\u034f\u180b-\u180f\ufe00-\ufe0f\U000e0100-\U000e01ef\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0]', reason)):
        raise SystemExit('the reason: 1 to 300 characters of plain text, no web address (the teacher reads it)')
    request_line(db, a.request)
    print(f'  reason for the teacher: {safe(reason, 300)}')
    if not a.apply:
        print('dry run: nothing written (--apply to decline it; its files are then deleted by the next content-sweep)')
        return 0
    out = db.one(f"select private.request_set('{a.request}'::uuid, 'declined', {b64(reason)}, null)")
    if not out.get('ok'):
        raise SystemExit(f"refused by the database: {safe(out.get('e'), 40)}")
    print('declined; its files are queued and go at the next content-sweep (the keepalive, daily)')
    return 0


def cmd_renew(db, a):
    request_line(db, a.request)
    if not a.apply:
        print('dry run: nothing written (--apply to give it back to the builder)')
        return 0
    out = db.one(f"select private.request_set('{a.request}'::uuid, 'new', null, null)")
    if not out.get('ok'):
        raise SystemExit(f"refused by the database: {safe(out.get('e'), 40)}")
    print('back to new: the builder takes it at its next run')
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog='level.py', description='The owner\'s levels tool (see the top of this file).')
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    s = sub.add_parser('add')
    s.add_argument('file')
    s.add_argument('--request', type=uuid_arg)
    s.add_argument('--grade-differs', action='store_true')
    s.add_argument('--apply', action='store_true')
    s = sub.add_parser('release')
    s.add_argument('level')
    s.add_argument('ver', type=int, choices=range(1, 10000), metavar='VER')
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument('--class', dest='class_id', type=uuid_arg)
    g.add_argument('--grade', dest='grade_id', type=uuid_arg)
    s.add_argument('--opens', type=day_arg, required=True)
    s.add_argument('--grade-differs', action='store_true')
    s.add_argument('--not-newest', action='store_true')
    s.add_argument('--apply', action='store_true')
    s = sub.add_parser('withdraw')
    s.add_argument('release', type=int)
    s.add_argument('--apply', action='store_true')
    s = sub.add_parser('decline')
    s.add_argument('request', type=uuid_arg)
    s.add_argument('--reason', required=True)
    s.add_argument('--apply', action='store_true')
    s = sub.add_parser('renew')
    s.add_argument('request', type=uuid_arg)
    s.add_argument('--apply', action='store_true')
    a = p.parse_args(argv)
    if a.cmd == 'add':
        # the file is checked before anything else, so a bad level never needs the database address. The messages
        # quote the file (a key, a value), which came from the builder's PR: printed through safe() (review of #247, S3)
        errs = level_check.check_file(a.file)
        if errs:
            for code, where, msg in errs:
                print(f'{safe(a.file, 200)}: {safe(code, 20)} {safe(where, 120)}: {safe(msg, 200)}', file=sys.stderr)
            raise SystemExit('the level does not pass tools/level_check.py: nothing was sent')
    url = os.environ.get('WI_DATABASE_URL')
    if not url:
        raise SystemExit('set WI_DATABASE_URL to the database address (with its password) for this run only')
    db = Db(url)
    return {'list': cmd_list, 'add': cmd_add, 'release': cmd_release, 'withdraw': cmd_withdraw,
            'decline': cmd_decline, 'renew': cmd_renew}[a.cmd](db, a)


if __name__ == '__main__':
    sys.exit(main())
