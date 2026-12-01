#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""A request for a new level on the teacher's page (js/teacher_upload.js, behind ?tsb=1 plus its own switch ?tup=1),
against a stand-in Supabase on the project's address (the sign-in and the stand-in of tests/teacher.py, plus the
request calls agreed with the backend engineer: my_scopes, request-upload, the PUT of each file to its signed URL,
request-submit, my_requests, request_cancel).

    python3 tests/teacher_upload.py              # phone and laptop
    python3 tests/teacher_upload.py --shots DIR  # also save PNGs

Checks: without ?tup=1 the page is as before (the module is never fetched); with it, the rule (blank pages only, no
names, no photos of children, no handwriting) is on the screen; her scopes and their subjects; five weeks from this
Sunday; a file is judged by its first bytes (a text file named .pdf is refused), over 10 MB refused, at most 5; nothing
is sent until she ticks that the pages are blank; the request's body, each file's bytes sent as they are to its signed
URL and only to the project, then submit; a file the server refuses is named; a cap reached says so; her list, with
everything the server sends shown as text; cancel asks twice; signing out takes the section away and an answer that
comes back afterwards changes nothing. The Content-Security-Policy is bypassed here only, as in tests/teacher.py
(the stand-in answers on the project's address; tests/csp_check.py holds the page to its policy)."""
import asyncio, importlib.util, json, os, sys, urllib.parse
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play as P
from play import check, fails

_spec = importlib.util.spec_from_file_location('teacher_suite', os.path.join(HERE, 'teacher.py'))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SB, KEY, PAGE, EVIL = T.SB, T.KEY, T.PAGE, T.EVIL
CORS = dict(T.CORS, **{'access-control-allow-methods': 'GET, POST, PUT, DELETE, OPTIONS'})
C51, G5 = '51515151-5151-4515-8515-515151515151', '55555555-5555-4555-8555-555555555555'
SCOPES = [dict(kind='class', id=C51, label='ה׳1', subjects=['en', 'math']), dict(kind='grade', id=G5, label='ה׳', subjects=['sci', 'he', 'nope'])]
PDF = b'%PDF-1.4\n%fake but with the right first bytes\n'
PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 40
NOT_PDF = b'hello, I am text\n'
LEVEL = dict(v=1, id='lvl_test_words', ver=2, kind='words', grade=5, subject='en', week='2026-11-29', title='מילים לבדיקה',
             items=[dict(id='i1', en='classroom', he='כיתה', ours=False), dict(id='i2', en='teacher', he='<b>מורה</b>', ours=False),
                    dict(id='i3', en='school', he='בית ספר', sentence='I go to school.', ours=True), dict(id='i4', en='friend', he='חבר', ours=False)])


def standin(log, st):
    base = T.standin(log, st)
    reqs = st.setdefault('reqs', [dict(id='r-old', created_at='2026-11-29T08:00:00Z', scope_label=EVIL, subject='en', week='2026-11-29', pages=EVIL, files=2,
                                       status='check', message='<b>הכול</b> מוכן', can_cancel=False),
                                  dict(id='r-chk', created_at='2026-11-30T09:00:00Z', scope_label='ה׳1', subject='en', week='2026-11-29', pages='p. 7', files=1,
                                       status='check', message=None, can_cancel=False, level=dict(id='lvl_test_words', ver=2, confirmed=False))])

    async def route(r):
        req = r.request; u = urllib.parse.urlparse(req.url)
        if req.method == 'OPTIONS':
            return await r.fulfill(status=204, headers=CORS)
        if u.path.startswith('/storage/v1/object/upload/sign/'):
            if st.get('put_fail') and u.path.endswith('/' + str(st['put_fail'])):   # the network drops this file once
                st.pop('put_fail')
                return await r.fulfill(status=500, headers=CORS, body='')
            stored = st.setdefault('stored', set())
            if u.path in stored:                                                      # the URL creates its object once (docs/CONTENT_API.md)
                st.setdefault('dups', []).append(u.path)
                return await r.fulfill(status=400, headers=CORS, json={'statusCode': '409', 'error': 'Duplicate', 'message': 'The resource already exists'})
            stored.add(u.path)
            if st.get('put_lost') and u.path.endswith('/' + str(st['put_lost'])):    # it arrives, but its answer is lost
                st.pop('put_lost')
                return await r.abort()
            st.setdefault('puts', []).append(dict(path=u.path, query=u.query, type=req.headers.get('content-type', ''), apikey=req.headers.get('apikey', ''),
                                                    auth=req.headers.get('authorization', ''), body=req.post_data_buffer))
            return await r.fulfill(status=200, headers=CORS, json={'Key': u.path})
        mine = u.path in ('/rest/v1/rpc/teacher_level', '/rest/v1/rpc/teacher_level_confirm', '/rest/v1/rpc/teacher_level_fix', '/rest/v1/rpc/my_scopes', '/rest/v1/rpc/my_requests', '/rest/v1/rpc/request_cancel', '/functions/v1/request-upload', '/functions/v1/request-submit')
        if not mine:
            return await base(r)
        tok = req.headers.get('authorization', '')
        log.append(dict(path=u.path, method=req.method, auth=tok, body=req.post_data))
        if not tok.startswith('Bearer acc-'):
            return await r.fulfill(status=401, headers=CORS, json={'message': 'JWT expired'})
        if st.get('hold') and u.path == st['hold'][0]:
            await asyncio.sleep(st['hold'][1])
        body = json.loads(req.post_data or 'null')
        if u.path.startswith('/rest/v1/rpc/') and (req.method != 'POST' or body is None):   # agreed: every RPC a POST with a JSON body
            return await r.fulfill(status=405, headers=CORS, json={'message': 'POST with a body'})
        if u.path in ('/rest/v1/rpc/teacher_level', '/rest/v1/rpc/teacher_level_confirm', '/rest/v1/rpc/teacher_level_fix'):
            st.setdefault('pv', []).append((u.path.rsplit('/', 1)[1], body))
            if u.path.endswith('teacher_level'):
                return await r.fulfill(status=200, headers=CORS, json=st.get('level', LEVEL) if body == {'p_id': 'lvl_test_words', 'p_ver': 2} else None)
            if u.path.endswith('teacher_level_fix') and st.get('no_fix'):
                return await r.fulfill(status=404, headers=CORS, json={'code': 'PGRST202', 'message': 'not found'})
            if st.get('stale'):                                   # a newer version came, or the request moved on
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=False, e='state'))
            q = next((x for x in reqs if x['id'] == 'r-chk'), None)
            if q and u.path.endswith('fix'): q.update(status='new', level=None)                  # back to 'new' (docs/CONTENT_API.md)
            if q and u.path.endswith('confirm'): q['level'] = dict(q['level'], confirmed=True)  # stays at check, confirmed
            return await r.fulfill(status=200, headers=CORS, json=dict(ok=True))
        if u.path == '/rest/v1/rpc/my_scopes':
            return await r.fulfill(status=200, headers=CORS, json=st.get('scopes', SCOPES))
        if u.path == '/rest/v1/rpc/my_requests':
            return await r.fulfill(status=200, headers=CORS, json=reqs)
        if u.path == '/rest/v1/rpc/request_cancel':
            q = next((x for x in reqs if x['id'] == body.get('p_id') and x['can_cancel']), None)
            if not q:
                return await r.fulfill(status=200, headers=CORS, json=dict(ok=False, e='state'))
            q.update(status='cancelled', can_cancel=False)
            return await r.fulfill(status=200, headers=CORS, json=dict(ok=True))
        if u.path == '/functions/v1/request-upload':
            st.setdefault('uploads', []).append(body)
            if st.get('upload_reply'):
                return await r.fulfill(status=200, headers=CORS, json=st['upload_reply'])
            rid = f'r-{len(reqs)}'
            st['open'] = dict(id=rid, created_at='2026-11-30T10:00:00Z', scope_label=next(s['label'] for s in SCOPES if s['id'] == body['scope']['id']), subject=body['subject'],
                              week=body['week'], pages=body['pages'], files=len(body['files']), status='draft', message=None, can_cancel=True)
            host = st.get('upload_host', SB)
            return await r.fulfill(status=200, headers=CORS, json=dict(ok=True, request_id=rid, uploads=[dict(n=f['n'], url=f'{host}/storage/v1/object/upload/sign/requests/incoming/{rid}/{f["n"]}?token=tok{f["n"]}') for f in body['files']]))
        if u.path == '/functions/v1/request-submit':
            st.setdefault('submits', []).append(body)
            q = st.pop('open', None)
            if q:
                q['status'] = 'new'; reqs.insert(0, q)
            return await r.fulfill(status=200, headers=CORS, json=st.get('submit_reply', dict(ok=True, status='new', files=[])))
    return route


async def signed_in(b, w, h, query, log, st, errs):
    c = await b.new_context(viewport={'width': w, 'height': h}, bypass_csp=True)
    await c.route('**/config.js', lambda r: r.fulfill(status=200, content_type='text/javascript', body=f"window.API_URL='';window.BACKEND={{url:'{SB}',key:'{KEY}'}};"))
    await c.route(SB + '/**', standin(log, st))
    await c.route('https://evil.example/**', lambda r: (st.setdefault('evil', []).append(r.request.url), r.abort()))
    pg = await c.new_page()
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append(str(e)))
    files_seen = []
    pg.on('request', lambda r: files_seen.append(r.url))
    await pg.goto(PAGE + query); await pg.wait_for_selector('#in:not([hidden])')
    await pg.click('#in'); await pg.wait_for_selector('#out:not([hidden])')
    await pg.wait_for_selector('#screen[data-busy=""]')
    return c, pg, files_seen


async def pick(pg, items):
    await pg.set_input_files('#req-files', [dict(name=n, mimeType=m, buffer=b) for n, m, b in items])
    await pg.wait_for_timeout(150)


async def run(b, w, h, tag):
    errs = []
    # without the second switch: as before, the module is never fetched
    log, st = [], {}
    c, pg, seen = await signed_in(b, w, h, '?tsb=1&tup=0', log, st, errs)
    await pg.wait_for_timeout(500)
    check(f'[{tag}] without ?tup=1: no request section, js/teacher_upload.js never fetched, none of its calls',
          await pg.locator('#req').count() == 0 and not [u for u in seen if 'teacher_upload' in u] and not [x for x in log if 'request' in x['path'] or 'my_scopes' in x['path']])
    await c.close()

    log, st = [], {}
    c, pg, seen = await signed_in(b, w, h, '?tsb=1&tup=1', log, st, errs)
    await pg.wait_for_selector('#req .rq')
    rule = await pg.inner_text('#req .rule')
    hid = await pg.evaluate("(()=>{const i=document.querySelector('#req-files').getBoundingClientRect(),b=document.querySelector('#req .pickbtn');return [i.width<=1&&i.height<=1,b&&b.textContent,b&&b.getBoundingClientRect().height]})()")
    check(f'[{tag}] files are chosen with a Hebrew button ("בחירת קבצים", 48 px or more); the browser\'s own control is hidden', hid[0] and hid[1] == 'בחירת קבצים' and hid[2] >= 48, hid)
    check(f'[{tag}] the rule is on the screen: blank pages only, no names, no photos of children, no handwriting',
          all(x in rule for x in ('דפים ריקים', 'בלי שמות', 'בלי תמונות של ילדים', 'בלי כתב יד')), rule)
    opts = await pg.evaluate("[...document.querySelectorAll('#req-scope option')].map(o=>o.textContent)")
    subj = await pg.evaluate("[...document.querySelectorAll('#req-subj option')].map(o=>o.value)")
    await pg.select_option('#req-scope', '1')
    subj2 = await pg.evaluate("[...document.querySelectorAll('#req-subj option')].map(o=>o.value)")
    wk = await pg.evaluate("[...document.querySelectorAll('#req-week option')].map(o=>o.value)")
    check(f'[{tag}] her scopes, and each one\'s subjects (an unknown subject is not offered)', opts == ['ה׳1', 'ה׳'] and subj == ['en', 'math'] and subj2 == ['sci', 'he'], [opts, subj, subj2])
    sundays = await pg.evaluate("(w=>w.every(s=>new Date(s+'T12:00:00').getDay()===0))(%s)" % json.dumps(wk))
    check(f'[{tag}] five weeks to choose from, each a Sunday, this week first', len(wk) == 5 and sundays, wk)
    await pg.select_option('#req-scope', '0')
    # the list: what the server sends is text
    lst = await pg.inner_text('#req .reqs')
    check(f'[{tag}] her list: the status in words, and what the server sends shown as text (no markup runs)',
          'מוכנה לבדיקה שלך' in lst and EVIL in lst and '<b>הכול</b> מוכן' in lst and not await pg.evaluate('!!window.__pwned'), lst[:120])
    # files: by their first bytes, size, count
    big = b'%PDF-' + b'0' * (10 * 1024 * 1024)
    await pick(pg, [('page.pdf', 'application/pdf', PDF), ('notes.pdf', 'application/pdf', NOT_PDF), ('huge.pdf', 'application/pdf', big), ('p2.png', 'image/png', PNG)])
    rows = await pg.evaluate("[...document.querySelectorAll('#req .files li')].map(l=>[l.querySelector('.fn').textContent,l.classList.contains('bad')])")
    check(f'[{tag}] a file is judged by its first bytes (a text file named .pdf refused) and by its size (over 10 MB refused)',
          rows == [['page.pdf', False], ['notes.pdf', True], ['huge.pdf', True], ['p2.png', False]], rows)
    await pg.check('#req-ok')
    check(f'[{tag}] a refused file in the list: nothing can be sent', await pg.is_disabled('#req form button[type=submit]'))
    for name in ('notes.pdf', 'huge.pdf'):
        await pg.click(f'#req .files button[aria-label="הסרת {name}"]')
    await pick(pg, [(f'x{k}.png', 'image/png', PNG) for k in range(5)])
    n_files = await pg.locator('#req .files li').count()
    said = await pg.inner_text('#req .reqform .said')
    check(f'[{tag}] at most 5 files', n_files == 5 and 'עד 5' in said, [n_files, said])
    for k in range(3):
        await pg.click(f'#req .files button[aria-label="הסרת x{k}.png"]')
    await pg.uncheck('#req-ok')
    await pg.fill('#req-pages', 'Fantastic 5, pages 12 to 14')
    check(f'[{tag}] nothing is sent until she ticks that the pages are blank', await pg.is_disabled('#req form button[type=submit]'))
    await pg.check('#req-ok')
    await pg.fill('#req-note', 'a note')
    await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('הבקשה נשלחה')", timeout=8000)
    up = st['uploads'][0]
    check(f'[{tag}] the request: her scope, subject, week, pages, note and each file\'s n, type (by its bytes) and size',
          up['scope'] == {'kind': 'class', 'id': C51} and up['subject'] == 'en' and up['week'] == wk[0] and up['pages'] == 'Fantastic 5, pages 12 to 14' and up['note'] == 'a note'
          and up['files'] == [dict(n=1, type='application/pdf', bytes=len(PDF)), dict(n=2, type='image/png', bytes=len(PNG))], up)
    puts = st.get('puts', [])
    check(f'[{tag}] each file\'s bytes go as they are to its own signed URL on the project (apikey, no session token), then submit',
          len(puts) == 2 and puts[0]['body'] == PDF and puts[0]['type'] == 'application/pdf' and puts[1]['body'] == PNG and puts[1]['type'] == 'image/png' and all(p['apikey'] == KEY and not p['auth'] for p in puts)
          and [p['query'] for p in puts] == ['token=tok1', 'token=tok2'] and len(st.get('submits', [])) == 1 and st['submits'][0]['request_id'] == puts[0]['path'].split('/')[-2], [(p['path'], p['type'], len(p['body'] or b'')) for p in puts])
    await pg.wait_for_function("document.querySelectorAll('#req .rq').length===3", timeout=5000)
    form_clear = await pg.evaluate("[document.querySelectorAll('#req .files li').length,document.querySelector('#req-pages').value,document.querySelector('#req-ok').checked]")
    check(f'[{tag}] after sending: the form is cleared and the new request is first in her list', form_clear == [0, '', False] and 'נשלחה' in await pg.inner_text('#req .rq >> nth=0'), form_clear)
    if P.SHOTS:
        await pg.screenshot(path=os.path.join(P.SHOTS, f'teacher-upload-{tag}.png'), full_page=True)
    # a file the server refuses is named
    st['submit_reply'] = dict(ok=True, status='new', files=[dict(n=1, ok=False, e='type')])
    await pick(pg, [('scan.pdf', 'application/pdf', PDF)]); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('לא התקבלו')", timeout=8000)
    check(f'[{tag}] a file the server refuses is named in the message', 'scan.pdf' in await pg.inner_text('#req .reqform .said'))
    st.pop('submit_reply')
    # a cap reached
    st['upload_reply'] = dict(ok=False, e='day_cap'); n_puts = len(st['puts'])
    await pg.fill('#req-pages', 'p. 3'); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('5 בקשות')", timeout=8000)
    check(f'[{tag}] the day\'s cap: she is told, and no file is sent', len(st['puts']) == n_puts)
    st.pop('upload_reply')
    # a file that does not go (the network): the retry uses the same draft, sends only what did not go, and costs no
    # second request (review of #240)
    n_up, n_puts = len(st['uploads']), len(st['puts'])
    st['put_fail'] = 2
    await pick(pg, [('one.pdf', 'application/pdf', PDF), ('two.png', 'image/png', PNG)]); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('אין חיבור')", timeout=8000)
    first = [len(st['uploads']) - n_up, len(st['puts']) - n_puts, await pg.locator('#req .files li').count()]
    await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('הבקשה נשלחה')", timeout=8000)
    paths = [p_['path'].rsplit('/', 1)[1] for p_ in st['puts'][n_puts:]]
    check(f'[{tag}] a file the network dropped: her files stay; "send" again reuses the same request (one request-upload), sends only that file, then submits',
          first == [1, 1, 2] and len(st['uploads']) - n_up == 1 and paths == ['1', '2'] and st['submits'][-1] == {'request_id': st['submits'][-1]['request_id']}, [first, len(st['uploads']) - n_up, paths])
    # a file that arrived but whose answer was lost: the retry is told it already exists, and counts it as sent
    n_up, n_sub = len(st['uploads']), len(st['submits'])
    st['put_lost'] = 1
    await pick(pg, [('lost.pdf', 'application/pdf', PDF)]); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('אין חיבור')", timeout=8000)
    await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('הבקשה נשלחה')", timeout=8000)
    check(f'[{tag}] a file that arrived though its answer was lost: the retry hears "already exists", counts it as sent and submits (one request)',
          len(st['uploads']) - n_up == 1 and len(st['submits']) - n_sub == 1 and len(st.get('dups', [])) == 1, [len(st['uploads']) - n_up, len(st['submits']) - n_sub, st.get('dups')])
    # nothing usable arrived and no pages: which file, and why
    st['submit_reply'] = dict(ok=False, e='empty', files=[dict(n=1, ok=False, e='type')])
    await pick(pg, [('bad.pdf', 'application/pdf', PDF)]); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('לא קיבלנו')", timeout=8000)
    check(f'[{tag}] "empty": she is told which file and why', 'bad.pdf' in await pg.inner_text('#req .reqform .said'))
    st.pop('submit_reply')
    await pg.click('#req .files button[aria-label="הסרת bad.pdf"]')
    # an upload URL that does not point at the project: the file is never sent there
    st['upload_host'] = 'https://evil.example'
    await pick(pg, [('a.pdf', 'application/pdf', PDF)]); await pg.check('#req-ok'); await pg.click('#req form button[type=submit]')
    await pg.wait_for_function("document.querySelector('#req .reqform .said').textContent.includes('אין חיבור')", timeout=8000)
    check(f'[{tag}] an upload URL off the project is refused: no request to it', not st.get('evil'), st.get('evil'))
    st.pop('upload_host')
    # cancel: asked twice
    await pg.click('#req .bar button')       # refresh the list
    await pg.wait_for_timeout(400)
    btn = pg.locator('#req .rq button', has_text='ביטול הבקשה').first
    await btn.click(); first = [x for x in log if x['path'].endswith('request_cancel')]
    await pg.locator('#req .rq button', has_text='לבטל?').first.click()
    await pg.wait_for_function("document.querySelector('#req .said:last-of-type')&&[...document.querySelectorAll('#req .said')].some(e=>e.textContent.includes('בוטלה'))", timeout=5000)
    sent = [json.loads(x['body']) for x in log if x['path'].endswith('request_cancel')]
    check(f'[{tag}] cancel asks first (one tap sends nothing), the second sends request_cancel', not first and len(sent) == 1 and sent[0].get('p_id', '').startswith('r-'), sent)
    # the preview at 'check' (js/teacher_preview.js): only where a level is ready
    await pg.click('#req .bar button'); await pg.wait_for_timeout(400)
    btns = await pg.evaluate("[...document.querySelectorAll('#req .rq')].map(c=>[!!c.querySelector('button')&&[...c.querySelectorAll('button')].some(b=>b.textContent==='לבדוק את השלב'),c.querySelector('.rqp')&&c.querySelector('.rqp').textContent])")
    not_ready = await pg.evaluate("[...document.querySelectorAll('#req .rq')].filter(c=>c.textContent.includes('הכול')).map(c=>[c.textContent.includes('השלב עוד לא מוכן לבדיקה'),!!c.querySelector('.rqok')])")
    check(f'[{tag}] a request at check with no level: "not ready yet", never "you confirmed" (review of #249, N1)', not_ready == [[True, False]], not_ready)
    check(f'[{tag}] preview: offered only on a request whose level is ready (status check with a level)', [b for b, p_ in btns if b] == [True] and [p_ for b, p_ in btns if b] == ['p. 7'], btns)
    await pg.locator('#req .rq button', has_text='לבדוק את השלב').click()
    await pg.wait_for_selector('#req .pv table')
    rows_ = await pg.evaluate("[...document.querySelectorAll('#req .pv tbody tr')].map(t=>[t.querySelector('.en b').textContent,t.querySelector('.he b').textContent,(t.querySelector('.sent')||{}).textContent||'',(t.querySelector('.mk')||{}).textContent||'',t.classList.contains('ours')])")
    wide = await pg.evaluate("(()=>{const p=document.querySelector('#req .pv').getBoundingClientRect();return [Math.round(p.left),Math.round(p.right),innerWidth]})()")
    check(f'[{tag}] preview: fits the screen (no wider than the page)', wide[0] >= 0 and wide[1] <= wide[2], wide)
    check(f'[{tag}] preview: the level\'s title and every word in order, as text (markup shown, not run); our own line marked',
          await pg.inner_text('#req .pv h3') == 'מילים לבדיקה' and rows_ == [['classroom', 'כיתה', '', '', False], ['teacher', '<b>מורה</b>', '', '', False], ['school', 'בית ספר', 'I go to school.', 'נכתב על ידינו', True], ['friend', 'חבר', '', '', False]]
          and st['pv'][0] == ('teacher_level', {'p_id': 'lvl_test_words', 'p_ver': 2}), rows_)
    if P.SHOTS:
        await pg.locator('#req .pv').scroll_into_view_if_needed(); await pg.screenshot(path=os.path.join(P.SHOTS, f'teacher-preview-{tag}.png'))
    # a fix: her note, sent with the level's id and version
    await pg.locator('#req .pv button', has_text='יש מה לתקן').click()
    # a web address gets its own words and is not sent (review of #249, S1)
    await pg.fill('#req .pv textarea', 'ראו www.example.com'); n_pv = len(st['pv'])
    await pg.locator('#req .pv button', has_text='שליחת התיקון').click(); await pg.wait_for_timeout(300)
    check(f'[{tag}] preview: a web address in her note: she is told (no addresses), nothing is sent', len(st['pv']) == n_pv and 'כתובות אתרים' in await pg.inner_text('#req .pv .said'))
    # an iPhone emoji (U+FE0F), a zero-width joiner, a soft hyphen, a tab, spaces: cleaned as the server's app.plain_text takes it
    await pg.fill('#req .pv textarea', 'ראו example.org/x'); n_pv = len(st['pv'])
    await pg.locator('#req .pv button', has_text='שליחת התיקון').click(); await pg.wait_for_timeout(300)
    check(f'[{tag}] preview: an address without its scheme: she is told too, nothing is sent (as app.plain_text, 0022)', len(st['pv']) == n_pv and 'כתובות אתרים' in await pg.inner_text('#req .pv .said'))
    await pg.fill('#req .pv textarea', '  teacher =  מורה ❤\ufe0f,\u200d בלי\tהד\u00adג\u3164\u034fשה ')
    await pg.locator('#req .pv button', has_text='שליחת התיקון').click()
    await pg.wait_for_function("[...document.querySelectorAll('#req .said')].some(e=>e.textContent.includes('קיבלנו את התיקון'))", timeout=5000)
    check(f'[{tag}] preview: "יש מה לתקן" sends her note (trimmed, single spaces, no invisible characters) with the level\'s id and version', st['pv'][-1] == ('teacher_level_fix', {'p_id': 'lvl_test_words', 'p_ver': 2, 'p_note': 'teacher = מורה ❤, בלי הדגשה'}), st['pv'][-1])
    # back at 'check' (a new version would be; the stand-in keeps the same): confirm asks twice
    next(x for x in st['reqs'] if x['id'] == 'r-chk').update(status='check', level=dict(id='lvl_test_words', ver=2, confirmed=False))
    await pg.click('#req .bar button'); await pg.wait_for_timeout(400)
    await pg.locator('#req .rq button', has_text='לבדוק את השלב').click(); await pg.wait_for_selector('#req .pv table')
    n = len(st['pv'])
    await pg.locator('#req .pv button', has_text='המילים שלי נכונות').click(); once = len(st['pv']) - n
    await pg.locator('#req .pv button', has_text='לאשר?').click()
    await pg.wait_for_function("[...document.querySelectorAll('#req .said')].some(e=>e.textContent.includes('אישרת את המילים'))", timeout=5000)
    await pg.wait_for_timeout(300)
    ok_row = await pg.evaluate("[...document.querySelectorAll('#req .rq')].filter(c=>c.textContent.includes('p. 7')).map(c=>[!!c.querySelector('.rqok'),[...c.querySelectorAll('button')].some(b=>b.textContent==='לבדוק את השלב')])")
    check(f'[{tag}] preview: "המילים שלי נכונות" asks first (one tap sends nothing), then confirms that level and version; the request then says it waits for release, no preview button',
          once == 0 and st['pv'][-1] == ('teacher_level_confirm', {'p_id': 'lvl_test_words', 'p_ver': 2}) and ok_row == [[True, False]], [once, st['pv'][-1], ok_row])
    # a page left open on an older version: 'state' refreshes the list
    next(x for x in st['reqs'] if x['id'] == 'r-chk').update(level=dict(id='lvl_test_words', ver=2, confirmed=False)); st['stale'] = True
    await pg.click('#req .bar button'); await pg.wait_for_timeout(400)
    await pg.locator('#req .rq button', has_text='לבדוק את השלב').click(); await pg.wait_for_selector('#req .pv table')
    await pg.locator('#req .pv button', has_text='המילים שלי נכונות').click(); await pg.locator('#req .pv button', has_text='לאשר?').click()
    await pg.wait_for_function("[...document.querySelectorAll('#req .said')].some(e=>e.textContent.includes('הרשימה המעודכנת'))", timeout=5000)
    check(f'[{tag}] preview: an older version (the server says state): she is told, and the list is refreshed', await pg.locator('#req .pv').count() == 0)
    st.pop('stale')
    # a server without the fix call yet: she is told to write to the owner; a level that is not ready; a wrong level
    next(x for x in st['reqs'] if x['id'] == 'r-chk').update(status='check', level=dict(id='lvl_test_words', ver=2, confirmed=False)); st['no_fix'] = True
    await pg.click('#req .bar button'); await pg.wait_for_timeout(400)
    await pg.locator('#req .rq button', has_text='לבדוק את השלב').click(); await pg.wait_for_selector('#req .pv table')
    await pg.locator('#req .pv button', has_text='יש מה לתקן').click(); await pg.fill('#req .pv textarea', 'x')
    await pg.locator('#req .pv button', has_text='שליחת התיקון').click()
    await pg.wait_for_function("[...document.querySelectorAll('#req .pv .said')].some(e=>e.textContent.includes('כתבו למנהל המערכת'))", timeout=5000)
    check(f'[{tag}] preview: no fix call on the server yet: she is told to write to the owner, and can still confirm', not await pg.is_disabled('#req .pv button >> text=המילים שלי נכונות'))
    for lvl, want in ((None, 'עוד לא מוכן'), (dict(LEVEL, id='lvl_other'), 'לא נטען')):
        st['level'] = lvl
        await pg.locator('#req .rq button', has_text='לסגור את הבדיקה').click()
        await pg.locator('#req .rq button', has_text='לבדוק את השלב').click()
        await pg.wait_for_function(f"document.querySelector('#req .pv')&&document.querySelector('#req .pv').textContent.includes('{want}')", timeout=5000)
    check(f'[{tag}] preview: a level not ready yet, and a level that is not the one asked for, are said so and nothing of them is drawn', await pg.locator('#req .pv table').count() == 0)
    st.pop('level'); st.pop('no_fix')
    # signing out takes it away; an answer that comes back afterwards changes nothing
    st['hold'] = ('/rest/v1/rpc/my_requests', 1.5)
    await pg.click('#req .bar button'); await pg.wait_for_timeout(200)
    await pg.click('#out'); await pg.wait_for_selector('#in:not([hidden])'); await pg.wait_for_timeout(1800)
    check(f'[{tag}] signed out: the request section is gone, and the list that came back late is not drawn', await pg.locator('#req').count() == 0)
    await c.close()
    # the one 500 is the dropped file this test makes on purpose (put_fail): the browser logs it; nothing else is allowed
    # the browser logs the three failures this test makes on purpose, once each: the dropped file (500), the lost answer
    # (failed request) and the retry told it already exists (400). Nothing else is allowed.
    for mark in ('status of 500', 'net::ERR_FAILED', 'status of 400', 'status of 404'):   # 404: the server without the fix call (no_fix)
        hits = [e for e in errs if mark in e]
        if len(hits) == 1:
            errs.remove(hits[0])
    check(f'[{tag}] no page error, no console error (but the four failures this test makes)', not errs, errs[:4])


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--no-proxy-server', '--host-resolver-rules=MAP abcdefghijklmnop.supabase.co ~NOTFOUND, MAP evil.example ~NOTFOUND'])
            await run(b, 390, 844, 'phone')
            await run(b, 1366, 768, 'laptop')
            await b.close()
    finally:
        for x in procs: x.terminate()
    print('\nALL PASSED' if not fails else f'\n{len(fails)} FAILED')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    if '--shots' in sys.argv:
        P.SHOTS = sys.argv[sys.argv.index('--shots') + 1]
    asyncio.run(main())
