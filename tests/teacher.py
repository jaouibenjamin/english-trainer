#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The teacher's page (teacher.html) in a real browser, against a stand-in Supabase on the project's address.

    python3 tests/teacher.py              # phone and laptop
    python3 tests/teacher.py --shots DIR  # also save PNGs

The page's own logic is tested without a browser in tests/teacher_check.mjs; this suite checks the wiring in Chrome:
the sign-in trip (to the project's /authorize and back with a code, PKCE checked by the stand-in), the screen behind
?tsb=1 (her class, the hard words, the health warning), a pupil's name that is HTML shown as text, nothing of the
session in storage, sign-out, and the back button after leaving the page. Step 3, her actions: each asked first
(cancel sends nothing), a new code shown once (six digits, in no storage, address or console, wiped on close, sign-out
and leaving), unlock and its daily limit, unlock the class, the class list (add, a name already there, remove), a
refusal from the server, one action at a time, and an answer that comes back after she signed out (dropped). The Content-Security-Policy is bypassed here
only, because the stand-in answers on the project's address (tests/csp_check.py holds the page to its policy)."""
import asyncio, base64, hashlib, json, os, re, sys, urllib.parse
HERE_T = os.path.dirname(os.path.abspath(__file__))
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails

SB, KEY = 'https://abcdefghijklmnop.supabase.co', 'public-key-for-tests-0123456789'
PAGE = f'http://127.0.0.1:{P.PORT}/teacher.html'
EVIL = '<img src=x onerror="window.__pwned=1">'
C1, P1, P2, P3 = '11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222', '33333333-3333-4333-8333-333333333333', '44444444-4444-4444-8444-444444444444'
OTC = '482913'
ROWS = {'teacher_view': [dict(pupil_id=P1, class_id=C1, display_name='פלונית', points=44, answers=4, error_pct=25, stars=3, locked_today=2, code_status='set', recovery_status='open', flags_week=0),
                         dict(pupil_id=P3, class_id=C1, display_name=None, points=0, answers=0, error_pct=0, stars=0, locked_today=0, code_status='set', recovery_status='open', flags_week=0),
                         dict(pupil_id=P2, class_id=C1, display_name=EVIL, points=10, answers=1, error_pct=0, stars=0, locked_today=0, code_status='waiting', recovery_status='closed', flags_week=1)],
        'classes': [dict(id=C1, name='ה׳1')],
        'teacher_items': [dict(item_key='hobby', tries=9, wrong=6, error_pct=67), dict(item_key='kick', tries=5, wrong=1, error_pct=20)],
        'backend_health': [dict(warn=True, resets_day=2, resets_cap=15)]}
# teacher_insights (migration 0018), as the database returns it: one row per pupil and topic. part-1: two pupils who could
# use more practice (one of them getting stronger, one with an HTML name), one fine; part-2: worth a lesson; a status the
# page does not know is shown as "not enough practice yet"
INS_ROWS = [dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill='part-1', status='more', n=10, right_first=5, stronger=True, items=['hobby', 'kick'], lesson=False),
            dict(class_id=C1, pupil_id=P2, display_name=EVIL, skill='part-1', status='more', n=12, right_first=6, stronger=False, items=[EVIL], lesson=False),
            dict(class_id=C1, pupil_id=P3, display_name='אלמוני', skill='part-1', status='fine', n=10, right_first=6, stronger=True, items=[], lesson=False),
            dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill='part-2', status='more', n=9, right_first=3, stronger=False, items=['goal'], lesson=True),
            dict(class_id=C1, pupil_id=P2, display_name=EVIL, skill='part-2', status='more', n=8, right_first=2, stronger=False, items=['song'], lesson=True),
            dict(class_id=C1, pupil_id=P3, display_name='אלמוני', skill='part-2', status='more', n=8, right_first=4, stronger=False, items=['kick'], lesson=True),
            dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill='part-3', status='weird', n=2, right_first=1, stronger=False, items=[], lesson=False),
            dict(class_id=C1, pupil_id=P2, display_name=EVIL, skill='part-3', status='unknown', n=0, right_first=0, stronger=False, items=[], lesson=False),
            dict(class_id=C1, pupil_id=P3, display_name='אלמוני', skill='part-3', status='fine', n=9, right_first=9, stronger=False, items=[], lesson=False)]
# teacher_insights('math') (migration 0021): the islands as topics, the skills as items, `slip` a mistake tag. One tag the
# page does not know (shown as nothing) and one that is HTML (never markup)
MATH_ROWS = [dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill='add', status='more', n=12, right_first=5, stronger=False, items=['add-mf-c', 'add-mm-c'], lesson=False, slip='carry-lost'),
             dict(class_id=C1, pupil_id=P2, display_name=EVIL, skill='add', status='more', n=9, right_first=3, stronger=True, items=['add-ff'], lesson=False, slip=EVIL),
             dict(class_id=C1, pupil_id=P3, display_name='אלמוני', skill='add', status='fine', n=10, right_first=8, stronger=False, items=[], lesson=False, slip=None),
             dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill='conv', status='unknown', n=3, right_first=1, stronger=False, items=['m2i'], lesson=False, slip='no-such-tag'),
             # an island and a skill the page has no name for, holding HTML: shown as the server's text, never markup (review of #251, nice-to-have 1)
             dict(class_id=C1, pupil_id=P1, display_name='פלונית', skill=EVIL, status='more', n=8, right_first=2, stronger=False, items=[EVIL], lesson=False, slip=None)]
CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': 'apikey, authorization, content-type, prefer', 'access-control-allow-methods': 'GET, POST, DELETE, OPTIONS'}


def standin(log, st):
    codes, live = {}, set()
    roster = [dict(class_id=C1, name_key='פלונית', display_name='פלונית'), dict(class_id=C1, name_key='<b>x</b>', display_name=EVIL)]

    async def route(r):
        req = r.request; u = urllib.parse.urlparse(req.url); q = urllib.parse.parse_qs(u.query)
        if req.method == 'OPTIONS':
            return await r.fulfill(status=204, headers=CORS)
        log.append(dict(path=u.path + ('?' + u.query if u.query else ''), method=req.method, auth=req.headers.get('authorization', ''), apikey=req.headers.get('apikey', ''),
                        prefer=req.headers.get('prefer', ''), body=req.post_data))
        if u.path == '/auth/v1/authorize':                     # Google said yes: back to the page with a code
            code = f'code-{len(codes) + 1}'
            codes[code] = dict(challenge=q['code_challenge'][0], method=q['code_challenge_method'][0], redirect=q['redirect_to'][0])
            return await r.fulfill(status=302, headers={'location': q['redirect_to'][0] + '?code=' + code})
        body = json.loads(req.post_data or 'null')
        if u.path == '/auth/v1/token' and q.get('grant_type') == ['pkce']:
            if st.get('slow'):
                await asyncio.sleep(st['slow'])
            c = codes.pop(body['auth_code'], None)
            ok = c and c['method'] == 's256' and base64.urlsafe_b64encode(hashlib.sha256(body['code_verifier'].encode()).digest()).rstrip(b'=').decode() == c['challenge']
            if not ok:
                return await r.fulfill(status=400, headers=CORS, json={'error': 'invalid_grant'})
            tok = f'acc-{len(log)}'; live.add(tok)
            return await r.fulfill(status=200, headers=CORS, json=dict(access_token=tok, refresh_token='ref-' + tok, expires_in=3600, user=dict(id='u1', email='teacher.one@example.org')))
        if u.path == '/auth/v1/logout':
            live.discard(req.headers.get('authorization', '').replace('Bearer ', ''))
            return await r.fulfill(status=204, headers=CORS)
        if u.path.startswith('/rest/v1/') or u.path.startswith('/functions/v1/'):
            if req.headers.get('authorization', '').replace('Bearer ', '') not in live:
                return await r.fulfill(status=401, headers=CORS, json={'message': 'JWT expired'})
        if u.path == '/functions/v1/teacher-reset':             # the Edge Function: her pupil or her class, re-checked there
            if st.get('delay'):
                await asyncio.sleep(st['delay'])
            a, rep_ = body.get('action'), st.get('reply')
            if rep_:
                return await r.fulfill(status=200, headers=CORS, json=rep_)
            if a == 'reset' and body.get('pupil_id') in (P1, P2):
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=True, otc=OTC, expires_at='2026-11-26T15:00:00Z', name='פלונית' if body['pupil_id'] == P1 else EVIL))
            if a == 'unlock' and body.get('pupil_id') in (P1, P2):
                st['unlocks'] = st.get('unlocks', 0) + 1
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=True) if st['unlocks'] <= 2 else dict(ok=False, e='limit'))
            if a == 'unlock_class' and body.get('class_id') == C1:
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=True))
            return await r.fulfill(status=200, headers=CORS, json=dict(ok=False, e='forbidden'))
        if u.path == '/rest/v1/roster' and req.method == 'POST':  # the database's rules: her class, the key, no repeat
            key = ' '.join(body.get('display_name', '').split()).lower().translate(str.maketrans('ךםןףץ', 'כמנפצ'))   # app.name_key (0010)
            if body.get('class_id') != C1 or body.get('name_key') != key:
                return await r.fulfill(status=403 if body.get('class_id') != C1 else 400, headers=CORS, json={'code': '42501' if body.get('class_id') != C1 else '23514'})
            if st.get('form_first') and re.search(r'[2-9]\.$', body.get('display_name', '')):   # a class of first names: no digit form (private.roster_form)
                return await r.fulfill(status=400, headers=CORS, json={'code': '22023', 'message': 'the name is not in the form of this class'})
            if any(x['name_key'] == body['name_key'] for x in roster):
                return await r.fulfill(status=409, headers=CORS, json={'code': '23505'})
            roster.append(dict(class_id=C1, name_key=body['name_key'], display_name=body['display_name']))
            return await r.fulfill(status=201, headers=CORS, body='')
        if u.path == '/rest/v1/roster' and req.method == 'DELETE':
            k = (q.get('name_key') or [''])[0]
            gone = [x for x in roster if q.get('class_id') == ['eq.' + x['class_id']] and k == 'eq.' + x['name_key']]
            for x in gone:
                roster.remove(x)
            return await r.fulfill(status=200, headers=CORS, json=gone)
        if u.path == '/rest/v1/roster':
            return await r.fulfill(status=200, headers=CORS, json=roster)
        if u.path == '/rest/v1/classes':   # her class, with its form of names (0010): first name and letter unless a test says otherwise
            return await r.fulfill(status=200, headers=CORS, json=[dict(id=C1, name='ה׳1', name_form=st.get('cls_form', 'first_initial'))])
        # 0009: out of the class, back, delete for good (the stand-in moves the row as the database would)
        view = st.setdefault('view', [dict(x) for x in ROWS['teacher_view']]); gone = st.setdefault('gone', [])
        if u.path == '/rest/v1/teacher_view':
            return await r.fulfill(status=200, headers=CORS, json=view)
        if u.path == '/rest/v1/rpc/teacher_insights':
            if st.get('ins_slow'):
                await asyncio.sleep(st['ins_slow'])
            if st.get('ins_slow_en') and body.get('p_subject') == 'en':      # English answers after a later fractions one
                await asyncio.sleep(st['ins_slow_en'])
            if st.get('ins_fail'):
                return await r.fulfill(status=500, headers=CORS, json={'message': 'boom'})
            return await r.fulfill(status=200, headers=CORS, json=MATH_ROWS if body.get('p_subject') == 'math' else INS_ROWS)
        if u.path == '/rest/v1/rpc/teacher_removed':
            return await r.fulfill(status=200, headers=CORS, json=gone)
        if u.path in ('/rest/v1/rpc/teacher_remove_pupil', '/rest/v1/rpc/teacher_restore_pupil', '/rest/v1/rpc/teacher_delete_pupil'):
            pid_ = body.get('p_pupil'); fn = u.path.rsplit('/', 1)[1]
            row = next((x for x in view if x['pupil_id'] == pid_), None); out_ = next((x for x in gone if x['pupil_id'] == pid_), None)
            if fn == 'teacher_remove_pupil' and row:
                view.remove(row); gone.append(dict(pupil_id=pid_, class_id=C1, display_name=row['display_name'], removed_at='2026-11-26T08:00:00Z', purge_at='2026-12-10T08:00:00Z', row=row))
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=True, purge_at='2026-12-10T08:00:00Z'))
            if fn == 'teacher_restore_pupil' and st.get('restore_reply'):
                return await r.fulfill(status=200, headers=CORS, json=st.pop('restore_reply'))
            if fn == 'teacher_restore_pupil' and out_:
                gone.remove(out_); view.append(out_['row'])
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=True))
            if fn == 'teacher_delete_pupil' and (row or out_):
                if row: view.remove(row)
                if out_: gone.remove(out_)
                return await r.fulfill(status=200, headers=CORS, json=True)
            return await r.fulfill(status=403, headers=CORS, json={'code': '42501', 'message': 'not your pupil'})
        if u.path.startswith('/rest/v1/'):
            return await r.fulfill(status=200, headers=CORS, json=ROWS.get(u.path[9:], []))
        return await r.fulfill(status=404, headers=CORS, body='')
    return route


async def run(b, w, h, tag):
    log, errs, said, st = [], [], [], {}
    c = await b.new_context(viewport={'width': w, 'height': h}, bypass_csp=True)
    await c.route('**/config.js', lambda r: r.fulfill(status=200, content_type='text/javascript', body=f"window.API_URL='';window.BACKEND={{url:'{SB}',key:'{KEY}'}};"))
    await c.route(SB + '/**', standin(log, st))
    # a request made while the page goes into the back-forward cache does not pass Playwright's routing (nor its request
    # events): the page's own calls are recorded instead, and such a request never reaches a real host (the browser has
    # no proxy here, and the project's made-up name resolves to nowhere). That the browser then delivers it is checked
    # on a real device (docs/PHASE3.md, step 4).
    await c.add_init_script("addEventListener('pageshow', e => { if (e.persisted) window.__restored = true });"
                            "window.__calls = []; const f = window.fetch; window.fetch = function (u, o) { window.__calls.push([String(u), !!(o && o.keepalive), document.visibilityState]); return f.apply(this, arguments) }")
    pg = await c.new_page()
    pg.on('console', lambda m: (said.append(m.text), errs.append(m.text) if m.type == 'error' else None))
    pg.on('pageerror', lambda e: errs.append(str(e)))

    await pg.goto(PAGE + '?tsb=1'); await pg.wait_for_selector('#in:not([hidden])')
    check(f'[{tag}] signed out: the sign-in button only, no screen', await pg.is_hidden('#out') and await pg.is_hidden('#screen'))
    await pg.click('#in')
    await pg.wait_for_selector('#out:not([hidden])'); await pg.wait_for_selector('#class tbody tr')
    auth = next((x for x in log if x['path'].startswith('/auth/v1/authorize')), None)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(auth['path']).query) if auth else {}
    check(f'[{tag}] the sign-in went to the project for Google, with PKCE, back to this page only', q.get('provider') == ['google'] and q.get('code_challenge_method') == ['s256'] and q.get('redirect_to') == [PAGE], q)
    check(f'[{tag}] back on the page: signed in, and the code is gone from the address bar', await pg.text_content('#who') == 'teacher.one@example.org' and '?code' not in pg.url and pg.url == PAGE, pg.url)
    names = await pg.eval_on_selector_all('#class tbody td.name', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] the screen: her class, a missing name empty (never "null")', set(names) == {'פלונית', EVIL, ''} and 'null' not in names, names)
    check(f'[{tag}] a name that is HTML is shown as text: no element made of it, nothing ran', await pg.evaluate('window.__pwned') is None and await pg.locator('#class img').count() == 0)
    status = await pg.eval_on_selector_all('#class tbody tr', 'e=>e.map(r=>r.cells[5].textContent)')
    check(f'[{tag}] the status column: locks today, a code waiting, recovery closed, flagged', any('ננעל היום 2' in s for s in status) and any('מחכה לקוד חדש' in s and 'השחזור סגור' in s and 'לבדיקה' in s for s in status), status)
    hard = await pg.eval_on_selector_all('#hard li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] the hard words, hardest first', len(hard) == 2 and hard[0].startswith('hobby') and '6 טעויות מתוך 9' in hard[0], hard)
    check(f'[{tag}] the health warning shows', await pg.is_visible('#health'))
    rest = [x for x in log if x['path'].startswith('/rest/v1/')]
    check(f'[{tag}] every read went with her token and the publishable key, and only to her views, her class list and her removed pupils', len(rest) == 6 and all(x['auth'].startswith('Bearer acc-') and x['apikey'] == KEY and x['method'] == 'GET' for x in rest)
          and sorted(x['path'].split('?')[0] for x in rest) == ['/rest/v1/backend_health', '/rest/v1/classes', '/rest/v1/roster', '/rest/v1/rpc/teacher_removed', '/rest/v1/teacher_items', '/rest/v1/teacher_view'], rest)
    check(f'[{tag}] the class list: her names, the HTML one as text', await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)') == sorted(['פלונית', EVIL], key=lambda x: x) or
          set(await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)')) == {'פלונית', EVIL}) 
    store = await pg.evaluate('JSON.stringify([Object.keys(sessionStorage),Object.keys(localStorage)])')
    check(f'[{tag}] nothing of the session in storage (only the device switch)', json.loads(store) == [[], ['wi_tsb']], store)
    await P.shot(pg, f'teacher-{tag}')
    await actions(pg, tag, log, said, st)

    n0 = len(log)
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])'); await pg.wait_for_timeout(200)
    out = next((i for i in range(n0, len(log)) if log[i]['path'] == '/auth/v1/logout?scope=local'), None)
    # a read still on its way may land after the revoke: what matters is that the revoke went out and nothing used
    # her token after it (re-review of #83)
    check(f'[{tag}] sign-out: the screen is emptied at once and the session revoked; nothing uses her token after', await pg.is_hidden('#screen') and await pg.locator('#class tbody tr').count() == 0
          and out is not None and log[out]['auth'].startswith('Bearer acc-') and not any(x['auth'] == log[out]['auth'] for x in log[out + 1:]), log[n0:])

    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    n = len(log)
    # the page's own pagehide handler, fired as the browser fires it when the page is left. (On a real navigation the
    # revoke goes out with keepalive from the unloading page, which the browser sends by itself: Playwright neither
    # routes nor reports it, so it is checked through the event here, and on a real device with the teacher at step 4 of docs/PHASE3.md.)
    await pg.evaluate("dispatchEvent(new PageTransitionEvent('pagehide',{persisted:false}))"); await pg.wait_for_timeout(300)
    check(f'[{tag}] leaving the page (pagehide): the screen is emptied and her session revoked', await pg.is_hidden('#screen') and await pg.locator('#class tbody tr').count() == 0
          and any(x['path'] == '/auth/v1/logout?scope=local' for x in log[n:]), log[n:])
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    m = await pg.evaluate('window.__calls.length')
    await pg.goto(f'http://127.0.0.1:{P.PORT}/index.html'); await pg.wait_for_timeout(300)        # a real navigation to the game
    await pg.go_back(wait_until='commit'); await pg.wait_for_selector('#in:not([hidden])')   # from the cache: no load event
    cached = await pg.evaluate('window.__restored === true')
    check(f'[{tag}] the back button brings the page back from the back-forward cache (the browser runs with it on)', cached)
    check(f'[{tag}] the back button: nobody signed in, nothing of her class on the screen', await pg.is_hidden('#out') and await pg.locator('#class tbody tr').count() == 0 and await pg.text_content('#who') == '')
    calls = json.loads(await pg.evaluate('JSON.stringify(window.__calls.slice(m))'.replace('m', str(m))))
    check(f'[{tag}] and the page revoked her session as it went into the cache (logout, keepalive), and asked nothing else', calls == [[SB + '/auth/v1/logout?scope=local', True, 'visible']], calls)

    st['slow'] = 1.5                                                    # slow wifi: the code exchange takes a while
    await pg.goto(PAGE); await pg.wait_for_selector('#in:not([hidden])'); await pg.click('#in')
    await pg.wait_for_function("document.querySelector('#msg')?.textContent==='מתחברים…'")
    check(f'[{tag}] back from Google on slow wifi: "signing in…" and no button to tap again until the exchange answers', await pg.is_hidden('#in') and await pg.is_hidden('#out'))
    await pg.wait_for_selector('#out:not([hidden])'); st['slow'] = 0
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])')
    n0 = len(log)
    await pg.goto(PAGE + '?tsb=0'); await pg.wait_for_function("document.querySelector('#msg')?.textContent==='עוד לא פועל'"); await pg.wait_for_timeout(300)
    check(f'[{tag}] without the switch (?tsb=0): "עוד לא פועל", no sign-in button, no screen, and no request to the project (review of #117)',
          await pg.is_hidden('#in') and await pg.is_hidden('#out') and await pg.is_hidden('#screen') and not [l for l in log[n0:] if l['path'].startswith('/auth/')], [l['path'] for l in log[n0:]])
    errs = [e for e in errs if 'status of 409' not in e]     # the browser's own line for the stand-in's "already on the list"
    # and exactly one 400: the refusal of the digit form in a class of first names that the walk asks for (review of #267,
    # should-fix 2: any other 400 stays an error)
    k = next((i for i, e in enumerate(errs) if 'status of 400' in e), None)
    if k is not None:
        errs.pop(k)
    errs = [e for e in errs if 'ERR_NAME_NOT_RESOLVED' not in e]   # that keepalive revoke, to the stand-in's made-up host
    check(f'[{tag}] no error in the console', not errs, errs[:3])
    await c.close()
    await sleeping_laptop(b, w, h, tag)


async def sleeping_laptop(b, w, h, tag):
    """A laptop that slept 31 minutes with the page in front: no tap, no visibility event, its timers did not run while it
    slept. The page's own 30-second check must sign her out and empty the screen (re-review of #82). Playwright's clock
    moves Date by 31 minutes without firing any timer, then runs 31 seconds of timers."""
    log = []
    c = await b.new_context(viewport={'width': w, 'height': h}, bypass_csp=True)
    await c.route('**/config.js', lambda r: r.fulfill(status=200, content_type='text/javascript', body=f"window.API_URL='';window.BACKEND={{url:'{SB}',key:'{KEY}'}};"))
    await c.route(SB + '/**', standin(log, {}))
    pg = await c.new_page()
    await pg.clock.install()
    await pg.goto(PAGE + '?tsb=1'); await pg.wait_for_selector('#in:not([hidden])')
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True); await pg.wait_for_selector('#code[open]')
    await pg.clock.set_system_time((await pg.evaluate('Date.now()') + 11 * 60000) / 1000)   # seconds: 11 minutes asleep, code on the screen
    await pg.clock.run_for(31000); await pg.wait_for_timeout(300)
    check(f'[{tag}] a laptop that woke after 11 minutes with a code on the screen: the 30-second check wipes it, no tap needed (still signed in)',
          not await pg.is_visible('#code') and await pg.text_content('#code-digits') == '' and await pg.is_visible('#out'))
    await pg.clock.set_system_time((await pg.evaluate('Date.now()') + 31 * 60000) / 1000)   # seconds
    await pg.clock.run_for(31000); await pg.wait_for_timeout(300)
    check(f'[{tag}] a laptop that woke after 31 minutes: signed out by the 30-second check, nothing of her class on the screen, no tap needed',
          await pg.is_visible('#in') and await pg.locator('#class tbody tr').count() == 0 and any(x['path'] == '/auth/v1/logout?scope=local' for x in log), [x['path'] for x in log[-2:]])
    # awake the whole time, nobody touching it: 31 minutes of every timer (the idle timer and the 30-second check, 62
    # times). Nothing the page does by itself may count as her activity (re-review of #82: an interval calling touch()
    # would keep her signed in forever)
    n = len(log)
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    await pg.clock.run_for(31 * 60000); await pg.wait_for_timeout(300)
    check(f'[{tag}] 31 minutes awake with nobody at the keyboard: signed out, nothing of her class on the screen',
          await pg.is_visible('#in') and await pg.locator('#class tbody tr').count() == 0 and any(x['path'] == '/auth/v1/logout?scope=local' for x in log[n:]), [x['path'] for x in log[n:]][-3:])
    await c.close()


async def insights(b, w, h, tag):
    """"מה כדאי לחזק" behind ?ins=1 (docs/TEACHER_INSIGHTS.md, slice 1): asked only when the tab is opened, with her token,
    by POST; counts only on the class view, names inside an opened row (alphabetical, as text), the pupil's page in words,
    the window picker, no ranking words, emptied at sign-out; and with ?ins=0 no tab and no call"""
    log, errs, st = [], [], {}
    c = await b.new_context(viewport={'width': w, 'height': h}, bypass_csp=True)
    await c.route('**/config.js', lambda r: r.fulfill(status=200, content_type='text/javascript', body=f"window.API_URL='';window.BACKEND={{url:'{SB}',key:'{KEY}'}};"))
    await c.route(SB + '/**', standin(log, st))
    pg = await c.new_page()
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    calls = lambda n: [dict(x, body=json.loads(x['body'] or 'null')) for x in log[n:] if x['path'] == '/rest/v1/rpc/teacher_insights']
    await pg.goto(PAGE + '?tsb=1&ins=1'); await pg.wait_for_selector('#in:not([hidden])'); await pg.click('#in')
    await pg.wait_for_selector('#class tbody tr'); await drawn(pg)
    check(f'[{tag}] insights: the two tabs show, the class is in front, and nothing was asked about insights yet',
          await pg.is_visible('#tabs') and await pg.is_hidden('#ins') and await pg.is_visible('#class') and not calls(0))
    n = len(log)
    await pg.click('#tab-ins'); await pg.wait_for_selector('#ins details.topic')
    got = calls(n)
    check(f'[{tag}] insights: one call, POST with her token, English and 14 days', len(got) == 1 and got[0]['method'] == 'POST' and got[0]['auth'].startswith('Bearer acc-')
          and got[0]['body'] == dict(p_subject='en', p_days=14), got)
    check(f'[{tag}] insights: the class table and the hard words step aside', await pg.is_hidden('#class') and await pg.is_hidden('#hard') and await pg.is_visible('#ins'))
    summ = await pg.eval_on_selector_all('#ins details.topic > summary', 'e=>e.map(x=>[...x.children].map(c=>c.matches(".counts")?[...c.children].map(y=>y.textContent).join(" · "):c.textContent).join(" "))')
    check(f'[{tag}] insights: the topics, most to strengthen first; counts only; "worth a lesson" on part 2; an unknown status counted as not enough yet',
          len(summ) == 3 and summ[0].startswith('חלק 2') and 'כדאי לחזק: 3' in summ[0] and 'כדאי לחזור על זה בכיתה' in summ[0]
          and summ[1].startswith('חלק 1') and 'כדאי לחזק: 2 · בדרך הנכונה: 1 · עוד אין מספיק תרגול כדי לדעת: 0' in summ[1] and 'כדאי לחזור' not in summ[1]
          and summ[2].startswith('חלק 3') and 'עוד אין מספיק תרגול כדי לדעת: 2' in summ[2], summ)
    shown = await pg.inner_text('#ins')
    check(f'[{tag}] insights: no pupil name on the class view until a row is opened', 'פלונית' not in shown and 'אלמוני' not in shown, shown[:300])
    check(f'[{tag}] insights: the line under the tab', 'תמונה של התרגול במשחק, לא ציון. ילד שתרגל מעט עוד לא נמדד.' in shown)
    await pg.click('#ins details.topic:nth-of-type(2) > summary')
    li = await pg.eval_on_selector_all('#ins details.topic:nth-of-type(2) .ins-pupils > li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] an opened row: the pupils to strengthen, alphabetical, each with the words that kept going wrong; "getting stronger" where it applies',
          len(li) == 2 and sorted(li) == li and any(x.startswith('פלונית') and 'hobby, kick' in x and 'מתחזק/ת' in x for x in li) and any(x.startswith(EVIL) for x in li), li)
    check(f'[{tag}] an opened row: a fine pupil who is getting stronger is named under "מתחזקים"', 'מתחזקים: אלמוני' in await pg.inner_text('#ins details.topic:nth-of-type(2)'))
    check(f'[{tag}] an opened row: the words are left to right', await pg.eval_on_selector('#ins details.topic:nth-of-type(2) .en', 'e=>getComputedStyle(e).direction') == 'ltr')
    check(f'[{tag}] insights: an HTML name or word is text, nothing made of it, nothing ran', await pg.evaluate('window.__pwned') is None and await pg.locator('#ins img').count() == 0)
    await pg.click('#ins details.by-pupil > summary')
    pp = await pg.eval_on_selector_all('#ins details.by-pupil .ins-pupils > li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] a pupil\'s page: her topics in words, "x מתוך y" where she practised, none for 0 answers',
          len(pp) == 3 and any(x.startswith('פלונית') and 'חלק 1: כדאי לחזק (5 מתוך 10 נכונות בניסיון הראשון)' in x and 'חלק 3: עוד אין מספיק תרגול כדי לדעת (1 מתוך 2' in x for x in pp)
          and any('חלק 3: עוד אין מספיק תרגול כדי לדעת' in x and 'מתוך 0' not in x for x in pp if x.startswith(EVIL)), pp)
    text = await pg.inner_text('#ins')
    check(f'[{tag}] insights: no grade, rank, percentage or weak/failed word', not any(wd in text for wd in ('חלש', 'נכשל', 'ציון:', 'מקום', '%')), text[:300])
    await P.shot(pg, f'teacher-insights-{tag}')
    n = len(log)
    await pg.click('#ins .days button[data-days="7"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy !== '1'")
    check(f'[{tag}] the window: a week asks again with 7 days, and the button says so', [x['body'] for x in calls(n)] == [dict(p_subject='en', p_days=7)]
          and await pg.get_attribute('#ins .days button[data-days="7"]', 'aria-pressed') == 'true' and await pg.get_attribute('#ins .days button[data-days="14"]', 'aria-pressed') == 'false')
    # fractions: the subject buttons ask again with 'math'; islands by name, skills in words, the common slip as text
    n = len(log)
    await pg.click('#ins .subj button[data-subject="math"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy !== '1'")
    check(f'[{tag}] fractions: one call with math and the same window', [x['body'] for x in calls(n)] == [dict(p_subject='math', p_days=7)]
          and await pg.get_attribute('#ins .subj button[data-subject="math"]', 'aria-pressed') == 'true', [x['body'] for x in calls(n)])
    ms = await pg.eval_on_selector_all('#ins details.topic > summary > b', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] fractions: the islands by their game names, most to strengthen first; an unknown key as its own text', ms == ['אי החיבור', EVIL, 'אי השלמים'], ms)
    await pg.click('#ins details.topic:nth-of-type(2) > summary')
    odd = await pg.eval_on_selector_all('#ins details.topic:nth-of-type(2) .ins-pupils > li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] fractions: an unknown island and skill holding HTML are text, nothing made of them, nothing ran (review of #251)',
          any(x.startswith('פלונית') and EVIL in x for x in odd) and await pg.locator('#ins img').count() == 0 and await pg.evaluate('window.__pwned') is None, odd)
    await pg.click('#ins details.topic:nth-of-type(1) > summary')
    li = await pg.eval_on_selector_all('#ins details.topic:nth-of-type(1) .ins-pupils > li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] fractions: the skills in words, and the common slip in words', any(x.startswith('פלונית') and 'מספר מעורב ועוד שבר, עם מעבר לשלם · מספר מעורב ועוד מספר מעורב, עם מעבר לשלם' in x
          and 'הטעות הנפוצה: שוכחים להוסיף את השלם שיצא מהחלקים' in x for x in li), li)
    check(f'[{tag}] fractions: a slip the page does not know (here HTML) is not shown, and nothing ran', not any(EVIL in x and 'הטעות הנפוצה' in x for x in li)
          and await pg.evaluate('window.__pwned') is None and await pg.locator('#ins img').count() == 0, li)
    await pg.click('#ins details.by-pupil > summary')
    pp = await pg.eval_on_selector_all('#ins details.by-pupil .ins-pupils > li', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] fractions: the pupil\'s page, island and slip in words; an unknown tag left out',
          any(x.startswith('פלונית') and 'אי החיבור: כדאי לחזק (5 מתוך 12 נכונות בניסיון הראשון) · הטעות הנפוצה: שוכחים' in x and 'no-such-tag' not in x for x in pp), pp)
    await P.shot(pg, f'teacher-insights-math-{tag}')
    await pg.click('#ins .subj button[data-subject="en"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy !== '1'")
    # the subject changed while an English load is still on its way: only the fractions answer is drawn (review of #251, nice-to-have 2)
    st['ins_slow_en'] = 1.5
    await pg.click('#ins .days button[data-days="14"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy === '1'")
    await pg.click('#ins .subj button[data-subject="math"]'); await pg.wait_for_timeout(3000)
    st['ins_slow_en'] = 0
    late = await pg.eval_on_selector_all('#ins details.topic > summary > b', 'e=>e.map(x=>x.textContent)')
    check(f'[{tag}] a subject change while an English load is on its way: only the fractions answer is drawn, not busy', late[:1] == ['אי החיבור'] and not any(x.startswith('חלק') for x in late)
          and await pg.evaluate("document.querySelector('#ins').dataset.busy||''") == '', late)
    await pg.click('#ins .subj button[data-subject="en"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy !== '1'")
    await pg.click('#ins .days button[data-days="7"]'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy !== '1'")
    st['ins_fail'] = True
    await pg.click('#ins .days button[data-days="28"]'); await pg.wait_for_function("document.querySelector('#ins-load').textContent === 'לא הצלחנו לטעון. נסו שוב.'")
    check(f'[{tag}] a server error: a plain line, nothing old left on the screen', await pg.locator('#ins details').count() == 0)
    st['ins_fail'] = False
    await pg.click('#tab-class')
    check(f'[{tag}] back to the class: the table again, insights hidden', await pg.is_visible('#class') and await pg.is_hidden('#ins'))
    await pg.click('#tab-ins'); await pg.wait_for_selector('#ins details.topic')
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])')
    check(f'[{tag}] sign-out: nothing of the insights left in the page', await pg.locator('#ins-body *').count() == 0 and await pg.is_hidden('#screen'))
    st2 = await pg.evaluate("[document.querySelector('#ins').hidden, document.querySelector('#screen').classList.contains('show-ins'), document.querySelector('#tab-class').getAttribute('aria-pressed'), document.querySelector('#ins').dataset.busy||'']")
    check(f'[{tag}] sign-out: the class tab is in front again and nothing is left busy (review of #241, N1 N2)', st2 == [True, False, 'true', ''], st2)
    check(f'[{tag}] sign-out: the subject is English again', await pg.get_attribute('#ins .subj button[data-subject="en"]', 'aria-pressed') == 'true')
    st['ins_slow'] = 1.5                                            # a load still on its way when she signs out
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr'); await drawn(pg)
    await pg.click('#tab-ins'); await pg.wait_for_function("document.querySelector('#ins').dataset.busy === '1'")
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])'); await pg.wait_for_timeout(2000)
    st['ins_slow'] = 0
    st3 = await pg.evaluate("[document.querySelector('#ins').dataset.busy||'', document.querySelectorAll('#ins-body *').length, document.querySelector('#ins').hidden]")
    check(f'[{tag}] a load that comes back after sign-out: dropped, nothing drawn, not left busy', st3 == ['', 0, True], st3)
    n = len(log)
    await pg.goto(PAGE + '?tsb=1&ins=0'); await pg.wait_for_selector('#in:not([hidden])'); await pg.click('#in')
    await pg.wait_for_selector('#class tbody tr'); await drawn(pg); await pg.wait_for_timeout(200)
    check(f'[{tag}] ?ins=0: no tab, no insights call, and the switch is gone from storage',
          await pg.is_hidden('#tabs') and not calls(n) and json.loads(await pg.evaluate('JSON.stringify(Object.keys(localStorage))')) == ['wi_tsb'])
    errs = [e for e in errs if 'status of 500' not in e]
    check(f'[{tag}] insights: no error in the console', not errs, errs[:3])
    await c.close()


NO_TAB_SHIP = '9cadbc5'   # the last ship whose teacher.html has no insights tab (a commit on main; CI fetches all history)


async def old_html(b, w, h, tag, ref=NO_TAB_SHIP, no_tab=True):
    """a browser may hold an older teacher.html next to this teacher.js. Two cases (main): a page with no element of the
    insights tab at all (NO_TAB_SHIP, fixed, so the case does not move with PREV_SHIP: the full run on 1a75346), and the
    last ship's page (tests/cache_mix.py PREV_SHIP, whatever it holds). Then, even with ?ins=1, the page signs in, draws
    the class, refreshes and signs out with no page error (review of the full run on bc7017e: clearScreen on #ins-body)"""
    import subprocess
    old = subprocess.run(['git', 'show', ref + ':teacher.html'], capture_output=True, text=True, cwd=os.path.dirname(HERE_T))
    if old.returncode != 0:
        check(f'[{tag}] teacher.html of {ref} is in this clone (run: git fetch origin main)', False, old.stderr[:200]); return
    if no_tab:
        check(f'[{tag}] teacher.html of {ref} has no insights tab (what this case is about)', 'id="ins-body"' not in old.stdout)
    log, errs, st = [], [], {}
    c = await b.new_context(viewport={'width': w, 'height': h}, bypass_csp=True)
    await c.route('**/config.js', lambda r: r.fulfill(status=200, content_type='text/javascript', body=f"window.API_URL='';window.BACKEND={{url:'{SB}',key:'{KEY}'}};"))
    await c.route('**/teacher.html*', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=old.stdout))
    await c.route(SB + '/**', standin(log, st))
    pg = await c.new_page()
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(PAGE + '?tsb=1&ins=1'); await pg.wait_for_selector('#in:not([hidden])'); await pg.click('#in')
    await pg.wait_for_selector('#class tbody tr'); await drawn(pg)
    await pg.click('#reload'); await drawn(pg); await pg.wait_for_timeout(300)
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])'); await pg.wait_for_timeout(300)
    if no_tab:
        check(f'[{tag}] teacher.html of {ref} (no tab) with this teacher.js and ?ins=1: signed in, refreshed, signed out, no page error, no insights call',
              not errs and not any(x['path'] == '/rest/v1/rpc/teacher_insights' for x in log), errs[:3])
    else:
        check(f'[{tag}] teacher.html of the last ship ({ref}) with this teacher.js and ?ins=1: signed in, refreshed, signed out, no page error', not errs, errs[:3])
    await c.close()


async def traces(pg):
    """Where else the code could still be read after it is wiped: the page's RegExp statics (RegExp.$_, lastMatch: what a
    regexp last ran on, readable from the console) and the whole JavaScript heap after a garbage collection (what any
    variable, closure or answer object still holds). Returns the places where OTC is found."""
    found = []
    if OTC in await pg.evaluate('String(RegExp.$_) + "|" + String(RegExp.lastMatch) + "|" + String(RegExp.input)'):
        found.append('RegExp statics')
    cdp = await pg.context.new_cdp_session(pg); chunks = []
    cdp.on('HeapProfiler.addHeapSnapshotChunk', lambda e: chunks.append(e['chunk']))
    await cdp.send('HeapProfiler.enable'); await cdp.send('HeapProfiler.collectGarbage')
    await cdp.send('HeapProfiler.takeHeapSnapshot', {'reportProgress': False}); await cdp.detach()
    if OTC in json.loads(''.join(chunks))['strings']:
        found.append('the heap')
    return found


async def drawn(pg):
    """the screen's last load has been drawn (js/teacher.js sets data-busy while one is on its way)"""
    await pg.wait_for_function("document.querySelector('#screen').dataset.busy !== '1'")


def fn_calls(log, n):
    return [dict(x, body=json.loads(x['body'] or 'null')) for x in log[n:] if x['path'] == '/functions/v1/teacher-reset']


async def row_button(pg, name, label):
    return pg.locator('#class tbody tr', has=pg.locator('td.name', has_text=name)).get_by_role('button', name=label)


async def answer(pg, yes):
    await pg.wait_for_selector('#ask[open]')
    await pg.click('#ask-yes' if yes else '#ask-no')
    await pg.wait_for_selector('#ask:not([open])', state='attached')


async def actions(pg, tag, log, said, st):
    n = len(log)
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click()
    check(f'[{tag}] a new code is asked first, with her pupil\'s name in the question', 'לתת לפלונית קוד חדש' in await pg.text_content('#ask-text'))
    await answer(pg, False); await pg.wait_for_timeout(200)
    check(f'[{tag}] cancel sends nothing', fn_calls(log, n) == [] and not await pg.is_visible('#code'))

    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True)
    await pg.wait_for_selector('#code[open]')
    calls = fn_calls(log, n)
    check(f'[{tag}] reset: one call to teacher-reset, her token, this pupil only', len(calls) == 1 and calls[0]['method'] == 'POST' and calls[0]['auth'].startswith('Bearer acc-')
          and calls[0]['body'] == dict(action='reset', pupil_id=P1), calls)
    check(f'[{tag}] while it is shown, the code is not in the RegExp statics (checked without a regexp)', 'RegExp statics' not in await traces(pg))
    check(f'[{tag}] the new code is shown, once, in big digits, with the name', await pg.text_content('#code-digits') == '482 913' and 'פלונית' in await pg.text_content('#code-name'))
    store = await pg.evaluate('JSON.stringify([sessionStorage,localStorage,location.href,history.length])')
    u = urllib.parse.urlparse(pg.url)
    check(f'[{tag}] the code is in no storage and not in the address bar (path, query, fragment)', OTC not in store and not any(x in u.path + u.query + u.fragment for x in (OTC, OTC[:3], OTC[3:])), store)
    await P.shot(pg, f'teacher-code-{tag}')
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(150)
    check(f'[{tag}] Escape does not hide the code by accident', await pg.text_content('#code-digits') == '482 913')
    await pg.click('#code-done')
    check(f'[{tag}] "written down": the code is wiped from the page', not await pg.is_visible('#code') and OTC not in await pg.content() and await pg.text_content('#code-digits') == '')
    check(f'[{tag}] and from everything else: not in the RegExp statics, not anywhere in the heap', await traces(pg) == [], await traces(pg))
    # S8: the 10 minutes are counted by the clock: a laptop that slept 11 minutes hides it at the first tap
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True); await pg.wait_for_selector('#code[open]')
    await pg.evaluate("window.__now=Date.now; Date.now=()=>window.__now()+11*60000")
    await pg.mouse.click(5, 5)
    await pg.wait_for_selector('#code', state='hidden')
    check(f'[{tag}] the code is hidden at the first tap after 11 minutes asleep (the clock, not only a timer)', await pg.text_content('#code-digits') == '')
    await pg.evaluate("Date.now=window.__now")

    n = len(log)
    await (await row_button(pg, 'פלונית', 'שחרור נעילה')).click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('שוחררה')")
    check(f'[{tag}] unlock: her pupil, the screen says so', [c['body'] for c in fn_calls(log, n)] == [dict(action='unlock', pupil_id=P1)])
    check(f'[{tag}] an HTML name has no unlock button (not locked) but its own reset', await (await row_button(pg, 'img', 'שחרור נעילה')).count() == 0 and await (await row_button(pg, 'img', 'קוד חדש')).count() == 1)
    st['unlocks'] = 2
    await (await row_button(pg, 'פלונית', 'שחרור נעילה')).click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('פעמיים')")
    check(f'[{tag}] unlock a third time: the server\'s daily limit is told plainly', 'אפשר לתת קוד חדש' in await pg.text_content('#act'))

    n = len(log)
    await pg.get_by_role('button', name='שחרור נעילות לכל הכיתה').click()
    check(f'[{tag}] unlock the class is asked first, with the class name', 'ה׳1' in await pg.text_content('#ask-text'))
    await answer(pg, True); await pg.wait_for_function("document.querySelector('#act').textContent.includes('שוחררו')")
    check(f'[{tag}] unlock the class: her class only', [c['body'] for c in fn_calls(log, n)] == [dict(action='unlock_class', class_id=C1)])

    n = len(log)
    # the unlock reloads the screen, which draws the class list (and its field) again: wait for that drawing, or the
    # name goes into a field that is about to be replaced (review of #94, follow-up 4)
    await drawn(pg)
    await pg.fill(f'#add-{C1}', '  Dana   Lee ')
    await pg.get_by_role('button', name='הוספה לרשימה').click(); await answer(pg, True)
    await pg.wait_for_function("[...document.querySelectorAll('#roster li span')].some(x=>x.textContent==='Dana Lee')")
    adds = [x for x in log[n:] if x['path'] == '/rest/v1/roster' and x['method'] == 'POST']
    check(f'[{tag}] add a name: trimmed, spaces squeezed, the key the database computes, her class', len(adds) == 1 and json.loads(adds[0]['body']) == dict(class_id=C1, name_key='dana lee', display_name='Dana Lee')
          and adds[0]['auth'].startswith('Bearer acc-'), adds)
    check(f'[{tag}] the field is emptied after the add', await pg.input_value(f'#add-{C1}') == '')
    await drawn(pg)
    await pg.fill(f'#add-{C1}', 'dana lee')
    await pg.get_by_role('button', name='הוספה לרשימה').click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('כבר ברשימה')")
    check(f'[{tag}] a name already on the list: said so, nothing doubled', [x.lower() for x in await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)')].count('dana lee') == 1)

    n = len(log)
    await pg.locator('#roster li', has=pg.locator('span', has_text='Dana Lee')).get_by_role('button', name='הסרה').click()
    check(f'[{tag}] remove is asked first', 'להסיר את "Dana Lee"' in await pg.text_content('#ask-text'))
    await answer(pg, True); await pg.wait_for_function("document.querySelector('#act').textContent.includes('הוסר')")
    await pg.wait_for_function("![...document.querySelectorAll('#roster li span')].some(x=>x.textContent==='Dana Lee')")
    dels = [x for x in log[n:] if x['method'] == 'DELETE']
    check(f'[{tag}] remove: one DELETE of exactly that name in that class, the rows asked back', len(dels) == 1 and dels[0]['path'] == f'/rest/v1/roster?class_id=eq.{C1}&name_key=eq.dana%20lee'
          and dels[0]['prefer'] == 'return=representation' and 'Dana Lee' not in await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)'), dels)

    # a first name with a final letter : the key with the plain letter, as app.name_key; added
    n = len(log)
    await drawn(pg)
    await pg.fill(f'#add-{C1}', 'זמזם כ.')
    await pg.get_by_role('button', name='הוספה לרשימה').click(); await answer(pg, True)
    await pg.wait_for_function("[...document.querySelectorAll('#roster li span')].some(x=>x.textContent==='זמזם כ.')||/לא התקבל|לא בצורה/.test(document.querySelector('#act').textContent)")   # added, or refused: a named check either way
    adds = [json.loads(x['body']) for x in log[n:] if x['path'] == '/rest/v1/roster' and x['method'] == 'POST']
    check(f'[{tag}] a name with a final letter ("זמזם כ."): sent with the database\'s key ("זמזמ כ."), added', adds == [dict(class_id=C1, name_key='זמזמ כ.', display_name='זמזם כ.')]
          and 'זמזם כ.' in await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)'), (adds, await pg.text_content('#act')))
    await drawn(pg)
    await pg.fill(f'#add-{C1}', 'נועה כ2.')
    await pg.get_by_role('button', name='הוספה לרשימה').click(); await answer(pg, True)
    await pg.wait_for_function("[...document.querySelectorAll('#roster li span')].some(x=>x.textContent==='נועה כ2.')||/לא התקבל|לא בצורה/.test(document.querySelector('#act').textContent)")   # added, or refused: a named check either way
    check(f'[{tag}] the digit form for two of one name and letter ("נועה כ2."): added', 'נועה כ2.' in await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)'), await pg.text_content('#act'))
    # a first name and letter typed: first name and letter WITHOUT the dot: given its dot, as the child's sign-in sends it
    for typed, sent in (('פלוני ז', 'פלוני ז.'), ('פלוני ז3', 'פלוני ז3.')):
        n = len(log)
        await drawn(pg)
        await pg.fill(f'#add-{C1}', typed)
        await pg.get_by_role('button', name='הוספה לרשימה').click()
        q = await pg.text_content('#ask-text'); await answer(pg, True)
        await pg.wait_for_function("[...document.querySelectorAll('#roster li span')].some(x=>x.textContent===%s||x.textContent===%s)||/לא התקבל|לא בצורה/.test(document.querySelector('#act').textContent)" % (json.dumps(sent), json.dumps(typed)))
        adds = [json.loads(x['body']) for x in log[n:] if x['path'] == '/rest/v1/roster' and x['method'] == 'POST']
        check(f'[{tag}] "{typed}" without the dot: asked and sent as "{sent}" (the form, and what the child signs in with), added',
              f'"{sent}"' in q and adds == [dict(class_id=C1, name_key=sent, display_name=sent)] and sent in await pg.eval_on_selector_all('#roster li span', 'e=>e.map(x=>x.textContent)'), (q, adds))
    st['form_first'] = True
    await drawn(pg)
    await pg.fill(f'#add-{C1}', 'נועה כ3.')
    await pg.get_by_role('button', name='הוספה לרשימה').click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('בצורה של הכיתה')")
    check(f'[{tag}] a class of first names refuses the digit form: said as the class\'s form, not as "letters only"', 'ספרה אחרי האות' in await pg.text_content('#act') and 'אותיות בלבד' not in await pg.text_content('#act'))
    st['form_first'] = False
    # a class of first names ('first'): sign-in sends what was typed there ("פלוני ט" stays without a dot), so the list keeps
    # the name as typed (review of #267, should-fix 1)
    st['cls_form'] = 'first'
    await pg.click('#reload'); await drawn(pg)
    await pg.evaluate("document.querySelector('#act').textContent=''")   # the last step's refusal is still on the line
    n = len(log)
    await pg.fill(f'#add-{C1}', 'פלוני ט')
    await pg.get_by_role('button', name='הוספה לרשימה').click()
    q = await pg.text_content('#ask-text'); await answer(pg, True)
    await pg.wait_for_function("[...document.querySelectorAll('#roster li span')].some(x=>x.textContent==='פלוני ט'||x.textContent==='פלוני ט.')||/לא התקבל|לא בצורה/.test(document.querySelector('#act').textContent)")
    adds = [json.loads(x['body']) for x in log[n:] if x['path'] == '/rest/v1/roster' and x['method'] == 'POST']
    check(f'[{tag}] a class of first names: "פלוני ט" is kept as typed, no dot (what sign-in sends there)', '"פלוני ט"' in q and adds == [dict(class_id=C1, name_key='פלוני ט', display_name='פלוני ט')], (q, adds))
    st['cls_form'] = 'first_initial'
    await pg.click('#reload'); await drawn(pg)

    st['reply'] = dict(ok=False, e='limit')
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('24 שעות')")
    check(f'[{tag}] S7: her daily cap of new codes is told plainly, and the screen shows how many she made', not await pg.is_visible('#code') and '2 מתוך 15' in await pg.text_content('#quota'))
    st['reply'] = dict(ok=False, e='forbidden')
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('לא אושרה')")
    check(f'[{tag}] the server refuses: said so, no code shown', not await pg.is_visible('#code'))
    st.pop('reply')

    st['delay'] = 1.0; n = len(log)
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True)
    await pg.wait_for_timeout(200)
    check(f'[{tag}] one action at a time: every action button waits', await pg.evaluate("[...document.querySelectorAll('button.act')].every(b=>b.disabled)"))
    await pg.click('#out'); await pg.wait_for_timeout(1300)
    check(f'[{tag}] a code that comes back after she signed out is never shown', len(fn_calls(log, n)) == 1 and not await pg.is_visible('#code') and await pg.text_content('#code-digits') == '')
    st.pop('delay')
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')              # the next teacher at this computer
    check(f'[{tag}] S9: once the next teacher is signed in, that late code is nowhere: not in the RegExp statics, not in the heap', await traces(pg) == [], await traces(pg))
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])')

    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    await (await row_button(pg, 'פלונית', 'קוד חדש')).click(); await answer(pg, True); await pg.wait_for_selector('#code[open]')
    await pg.evaluate("dispatchEvent(new PageTransitionEvent('pagehide',{persisted:false}))"); await pg.wait_for_timeout(300)
    check(f'[{tag}] leaving the page with a code on the screen: wiped', not await pg.is_visible('#code') and await pg.text_content('#code-digits') == '')
    check(f'[{tag}] and nowhere else either (RegExp statics, heap)', await traces(pg) == [], await traces(pg))
    check(f'[{tag}] the code was never written to the console', not any(OTC in m for m in said), [m for m in said if OTC in m])
    await pg.click('#in'); await pg.wait_for_selector('#class tbody tr')
    await out_of_class(pg, tag, log, said, st)


async def out_of_class(pg, tag, log, said, st):
    """0009: out of the class (14 days to undo), back, and delete for good after typing the name."""
    calls = lambda n, fn: [json.loads(x['body']) for x in log[n:] if x['path'] == '/rest/v1/rpc/' + fn and x['method'] == 'POST']
    n = len(log)
    await (await row_button(pg, 'פלונית', 'הוצאה מהכיתה')).click()
    check(f'[{tag}] out of the class is asked first, and says it can be undone for 14 days', '14 יום' in await pg.text_content('#ask-text') and await pg.is_enabled('#ask-yes'))
    await answer(pg, True); await pg.wait_for_function("document.querySelector('#removed li')")
    check(f'[{tag}] out: one call for that pupil; off the table, on the removed list with the day it is deleted for good',
          calls(n, 'teacher_remove_pupil') == [dict(p_pupil=P1)] and await (await row_button(pg, 'פלונית', 'קוד חדש')).count() == 0
          and 'פלונית' in await pg.text_content('#removed li') and '10.12' in await pg.text_content('#removed li'), await pg.text_content('#removed'))
    st['restore_reply'] = dict(ok=False, e='taken', purge_at='2026-12-10T08:00:00Z')
    await pg.locator('#removed li', has_text='פלונית').get_by_role('button', name='החזרה לכיתה').click(); await answer(pg, True)
    await pg.wait_for_function("document.querySelector('#act').textContent.includes('תפוס')")
    check(f'[{tag}] undo refused as taken: says the name is in use, and the day the removed record is deleted', '10.12' in await pg.text_content('#act') and await pg.locator('#removed li').count() == 1, await pg.text_content('#act'))
    await P.shot(pg, f'teacher-removed-{tag}')
    await pg.locator('#removed li', has_text='פלונית').get_by_role('button', name='החזרה לכיתה').click(); await answer(pg, True)
    await pg.wait_for_function("!document.querySelector('#removed li')")
    check(f'[{tag}] back (the second try): on the table again, the removed list empty', calls(n, 'teacher_restore_pupil') == [dict(p_pupil=P1)] * 2 and await (await row_button(pg, 'פלונית', 'קוד חדש')).count() == 1)
    await (await row_button(pg, 'פלונית', 'הוצאה מהכיתה')).click(); await answer(pg, True); await pg.wait_for_function("document.querySelector('#removed li')")
    await pg.locator('#removed li', has_text='פלונית').get_by_role('button', name='מחיקה לצמיתות').click()
    await pg.wait_for_selector('#ask[open]')
    check(f'[{tag}] delete for good: "yes" waits until the name is typed', await pg.is_visible('#ask-type') and await pg.is_disabled('#ask-yes'))
    await pg.fill('#ask-type', 'פלוני')
    check(f'[{tag}] a wrong name keeps it waiting', await pg.is_disabled('#ask-yes'))
    await P.shot(pg, f'teacher-delete-dialog-{tag}')
    await pg.fill('#ask-type', ' פלונית ')
    check(f'[{tag}] the right name (spaces do not matter) lets her confirm', await pg.is_enabled('#ask-yes'))
    await pg.click('#ask-yes'); await pg.wait_for_function("document.querySelector('#act').textContent.includes('לצמיתות')")
    # the screen reloads after the answer: wait for that load to be drawn, not for a fixed time (review of #94, S6)
    await pg.wait_for_function("!document.querySelector('#removed li') && ![...document.querySelectorAll('#class td.name')].some(x=>x.textContent==='פלונית')")
    check(f'[{tag}] deleted for good: one call, gone from the table and from the removed list', calls(n, 'teacher_delete_pupil') == [dict(p_pupil=P1)]
          and await (await row_button(pg, 'פלונית', 'קוד חדש')).count() == 0 and await pg.locator('#removed li').count() == 0)
    check(f'[{tag}] the typed-name field is emptied after', await pg.input_value('#ask-type') == '')


def labels():
    """the fractions labels of js/teacher.js against their sources: every mistake tag of app.math_tags() (the last migration
    that defines it) has a label and no label is for a tag that does not exist; the same for the 14 skills of js/review.js
    and the islands of js/mdata.js"""
    import glob
    root = os.path.dirname(HERE_T)
    js = open(os.path.join(root, 'js/teacher.js'), encoding='utf-8').read()
    obj = lambda name: set(re.findall(r"'([a-z0-9-]+)':", re.search(r'const ' + name + r'=\{(.*?)\};', js, re.S).group(1)))
    tags_sql = next(t for f in sorted(glob.glob(os.path.join(root, 'supabase/migrations/*.sql')), reverse=True)
                    for t in [open(f, encoding='utf-8').read()] if 'function app.math_tags()' in t)
    tags = set(re.findall(r"\('([a-z0-9-]+)', '(?:conv|add|sub)'\)", tags_sql.split('function app.math_tags()', 1)[1].split('$$;', 1)[0]))
    rv = open(os.path.join(root, 'js/review.js'), encoding='utf-8').read()
    skills = set(re.findall(r"'([a-z0-9-]+)'", re.search(r'const SKILLS=\{(.*?)\};', rv).group(1)))
    isl = set(re.findall(r"mode:'(conv|add|sub)'", open(os.path.join(root, 'js/mdata.js'), encoding='utf-8').read()))
    check('fractions labels: one for every mistake tag of app.math_tags(), none extra', obj('SLIP') == tags, (sorted(obj('SLIP') ^ tags)))
    check('fractions labels: one for each of the 14 skills of js/review.js, none extra', obj('SKL') == skills and len(skills) == 14, sorted(obj('SKL') ^ skills))
    isl_js = set(re.findall(r"(conv|add|sub):'", re.search(r'const ISL=\{(.*?)\};', js).group(1)))
    check('fractions labels: the three islands of js/mdata.js', isl_js == isl == {'conv', 'add', 'sub'}, (isl_js, isl))


async def main():
    labels()
    procs = P.start_servers()
    try:
        async with async_playwright() as p:
            # the browser of the other suites, with the back-forward cache ON (Playwright turns it off by default): the
            # back button must find a page that let her go, not one frozen with her session (review of #82, B1)
            b = await p.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--no-proxy-server', '--host-resolver-rules=MAP abcdefghijklmnop.supabase.co ~NOTFOUND'], ignore_default_args=['--disable-back-forward-cache'])
            await run(b, 390, 844, 'phone')
            await run(b, 1366, 768, 'laptop')
            await insights(b, 390, 844, 'phone')
            await insights(b, 1366, 768, 'laptop')
            await old_html(b, 390, 844, 'phone')
            sys.path.insert(0, HERE_T)
            import cache_mix
            if cache_mix.PREV_SHIP != NO_TAB_SHIP:
                await old_html(b, 390, 844, 'phone', cache_mix.PREV_SHIP, no_tab=False)
            await b.close()
    finally:
        for x in procs: x.terminate()
    print('\nALL PASSED' if not fails else f'\n{len(fails)} FAILED: ' + '; '.join(fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    if '--shots' in sys.argv:
        P.SHOTS = sys.argv[sys.argv.index('--shots') + 1]
    asyncio.run(main())
