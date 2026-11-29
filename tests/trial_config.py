#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The trial of the new backend as config.js sets it up: default visitors stay on the Sheet; only a device opened with
?new=1 reaches the class's Supabase project.

    python3 tests/trial_config.py

config.js names the project with mode 'supabase' and no everyone key, and leaves the publishable key empty until the
lead pastes it. Checked in Chrome with the page's own Content-Security-Policy (not bypassed), every request to the
project's address answered by the stand-in (tests/sb_standin.py), so nothing ever reaches the real project:
  - config.js as committed (no key): no device uses the project, ?new=1 included; not one request goes to it;
  - config.js with a key (a made-up one, as the lead will paste the real one):
      - a default visitor: the Sheet's game, no request to the project, nothing stored for the trial;
      - ?new=1: the device is in the trial (the sign-in screens of the new backend), and remembers it; signing in
        reaches the project, and only the project's address (the policy lets it through);
      - ?new=0: the device leaves the trial and is on the Sheet again;
  - no other config value switches anyone: the line is exactly mode, url and key (no everyone);
  - reviews of #117 and #121: ?new=1 is taken out of the address at once; a device not in the trial yet (also a clean
    one, also in the Beach Run) is asked first (docs/SIGNIN.md section 6: "להמשיך לניסיון" joins, the safe "חזרה למשחק
    הרגיל" has the focus and changes nothing), never switched silently; a double tap does not reach the game; only what
    the question made inert is given back; ?new=0 leaves nothing of the trial; a page of the trial brought back by the
    back button after leaving it opens afresh; the trial sign-in screen shows the tag "מצב ניסיון" and the way back
    "חזרה למשחק הרגיל"; a project whose sign-in is not set up yet (404) gets its own calm line, not "no connection"."""
import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from sb_standin import Project
from playwright.async_api import async_playwright

PROJECT = 'https://ibmhoqgpdbyfwrsnwqoy.supabase.co'
PAGE = f'http://127.0.0.1:{P.PORT}/index.html'
CFG = open(os.path.join(P.ROOT, 'config.js'), encoding='utf-8').read()
SHOTS = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--shots=')), None)
TEST_KEY = 'made-up-key-for-the-trial-test-0123456789'   # not shaped like a vendor's key (LESSONS 15): the lead pastes the real one, once


async def device(b, cfg, prj, query=''):
    """a page of the game with this config.js; every request to the project's address goes to the stand-in"""
    c = await b.new_context(viewport={'width': 390, 'height': 844})
    hits = []

    async def project(r):
        hits.append(r.request.url.replace(PROJECT, ''))
        await prj.route(r)
    # the later route wins in Playwright: any other project is refused (and noted), then the class's goes to the stand-in
    await c.route(re.compile(r'https://[a-z0-9-]+\.supabase\.co/.*'), lambda r: (hits.append('OTHER ' + r.request.url), r.abort()))
    await c.route(PROJECT + '/**', project)
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=cfg))
    await c.route('https://script.google.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body='{"ok":false,"e":"pin"}'))
    pg = await c.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'Content Security Policy' in m.text else None)
    await pg.goto(PAGE + query + '#map'); await pg.wait_for_selector('.scr, .si'); await pg.wait_for_timeout(800)
    return c, pg, hits, errs


mode = lambda pg: pg.evaluate("import('./js/api.js').then(m=>m.MODE)")


async def join(pg):
    """?new=1 on a device not in the trial: asked first (review of #121); "להמשיך לניסיון" joins, and the page opens again"""
    await pg.wait_for_selector('#wi-trial-ask', timeout=8000)
    await pg.click('#wi-trial-ask [data-ask="go"]'); await pg.wait_for_selector('.si', timeout=8000); await pg.wait_for_timeout(300)


async def main():
    line = [ln for ln in CFG.split('\n') if ln.startswith('window.BACKEND')]
    check('config.js names the project for a trial: mode supabase, its address, a key, and no everyone key',
          len(line) == 1 and re.fullmatch(r"window\.BACKEND = \{mode: 'supabase', url: '" + re.escape(PROJECT) + r"', key: '[A-Za-z0-9_-]*'\};(\s*// gitleaks:allow \([^\n]*\))?", line[0]) is not None, line)
    keyed = re.sub(r"key: '[A-Za-z0-9_-]*'", "key: '" + TEST_KEY + "'", CFG)
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])

            # config.js as committed: no key yet (or the lead's key, once pasted: then this is the keyed case below)
            if "key: ''" in CFG:
                for q in ('', '?new=1'):
                    c, pg, hits, errs = await device(b, CFG, Project(), q)
                    check(f"config.js as committed (no key), {q or 'a default visitor'}: the Sheet, not one request to the project", await mode(pg) == 'sheet' and not hits, hits)
                    await c.close()

            # with a key: a default visitor
            prj = Project()
            c, pg, hits, errs = await device(b, keyed, prj)
            st = await pg.evaluate("JSON.stringify(Object.keys(localStorage))")
            check('with the key, a default visitor: the Sheet\'s game, no request to the project, nothing stored for the trial',
                  await mode(pg) == 'sheet' and not hits and 'wi_new' not in st and 'wi-sb' not in st and await pg.locator('.si').count() == 0, [hits, st])
            await c.close()

            # with a key: ?new=1, then the same device without it, then ?new=0
            prj = Project()
            c, pg, hits, errs = await device(b, keyed, prj, '?new=1')
            check('review of #121: ?new=1 on a clean device (nothing of the Sheet\'s game): asked too, not switched, nothing reaches the project',
                  await pg.locator('#wi-trial-ask').count() == 1 and await mode(pg) == 'sheet' and await pg.evaluate("localStorage.getItem('wi_new')") is None and not hits, hits)
            await join(pg)
            check('?new=1 and "כן": the device is in the trial (the new sign-in screens), and remembers it', await mode(pg) == 'supabase' and await pg.locator('.si').count() == 1 and await pg.evaluate("localStorage.getItem('wi_new')") == '1')
            r = await pg.evaluate("import('./js/state.js').then(m=>m.enter('login',{c:'EN-0000',n:'Testa',code:'4827'}))")
            check('signing in reaches the project (through its own address, allowed by the page\'s policy)', r == {'ok': True} and '/functions/v1/pupil-login' in hits and not [h for h in hits if h.startswith('OTHER')], [r, hits])
            check('no request was refused by the Content-Security-Policy', not errs, errs[:3])
            await pg.close()
            pg = await c.new_page(); await pg.goto(PAGE + '#map'); await pg.wait_for_selector('.scr, .si'); await pg.wait_for_timeout(500)
            check('the same device without ?new=1: still in the trial', await mode(pg) == 'supabase')
            had = await pg.evaluate("!!localStorage.getItem('wi-new-v1')")   # the trial's record, written by the sign-in
            await pg.evaluate('localStorage.setItem("wi-si-form",JSON.stringify({c:"EN-0000",f:"first_initial"}))')   # a class's form, as js/signin.js keeps it
            await pg.close()
            n0 = len(hits)
            pg = await c.new_page(); await pg.goto(PAGE + '?new=0#map'); await pg.wait_for_selector('.scr, .si'); await pg.wait_for_timeout(800)
            check('?new=0: the device leaves the trial, is on the Sheet again, and its session is ended', await mode(pg) == 'sheet' and await pg.evaluate("localStorage.getItem('wi_new')") is None and any(h.startswith('/auth/v1/logout') for h in hits[n0:]), hits[n0:])
            left = await pg.evaluate("Object.keys(localStorage).filter(k=>k==='wi-new-v1'||k==='wi-si-form'||k.startsWith('wi-sb-'))")
            check('review of #121: ?new=0 leaves nothing of the trial on the device (its record wi-new-v1, with a first name and ids, and the class form wi-si-form go too)', had and left == [], [had, left])
            await c.close()

            # review of #117: ?new=1 leaves no trace in the address; a device with the Sheet's game is asked, never switched silently
            prj = Project()
            c, pg, hits, errs = await device(b, keyed, prj, '?new=1')
            check('?new=1 is taken out of the address at once (a copied link does not carry it)', 'new=' not in pg.url and await pg.evaluate('location.search') == '', pg.url)
            await c.close()
            seed = json.dumps(json.dumps({'u': {'c': 'EN-0000', 'n': 'Testa', 'p': '4827'}, 'pts': 40}))
            c = await b.new_context(viewport={'width': 390, 'height': 844})
            await c.add_init_script("if(!localStorage.getItem('seeded')){localStorage.setItem('seeded','1');localStorage.setItem('aam-unit1-v1',%s)}" % seed)
            hits = []
            async def project(r):
                hits.append(r.request.url.replace(PROJECT, '')); await prj.route(r)
            await c.route(PROJECT + '/**', project)
            await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=keyed))
            await c.route('https://script.google.com/**', lambda r: r.fulfill(status=200, content_type='application/json', body='{"ok":true,"s":{"pts":40}}'))
            pg = await c.new_page(); await pg.goto(PAGE + '?new=1#map')
            await pg.wait_for_selector('#wi-trial-ask', timeout=8000)
            txt = await pg.inner_text('#wi-trial-ask')
            check('a device with the Sheet\'s game and ?new=1: not switched, asked once ("רגע, זה מכשיר ניסיון", the safe "חזרה למשחק הרגיל" first, then "להמשיך לניסיון")',
                  await mode(pg) == 'sheet' and txt.split('\n')[0] == 'רגע, זה מכשיר ניסיון' and 'וכל מה שעשיתם בו נשמר' in txt and txt.index('חזרה למשחק הרגיל') < txt.index('להמשיך לניסיון') and await pg.evaluate("localStorage.getItem('wi_new')") is None and not hits and 'new=' not in pg.url, [txt, hits, pg.url])
            await pg.click('#wi-trial-ask [data-ask="stay"]'); await pg.wait_for_timeout(300)
            check('"חזרה למשחק הרגיל": the question goes, the device stays on the Sheet with its progress, nothing reaches the project',
                  await pg.locator('#wi-trial-ask').count() == 0 and await mode(pg) == 'sheet' and await pg.evaluate("[localStorage.getItem('wi_new'),sessionStorage.getItem('wi_new_ask'),JSON.parse(localStorage.getItem('aam-unit1-v1')).pts]") == [None, None, 40] and not hits)
            await pg.goto(PAGE + '?new=1#map'); await pg.wait_for_selector('#wi-trial-ask', timeout=8000)
            await pg.click('#wi-trial-ask [data-ask="go"]'); await pg.wait_for_selector('.si', timeout=8000)
            check('"להמשיך לניסיון": the device joins the trial (the new sign-in), and the Sheet\'s progress stays on the device untouched',
                  await mode(pg) == 'supabase' and await pg.evaluate("[localStorage.getItem('wi_new'),JSON.parse(localStorage.getItem('aam-unit1-v1')).pts]") == ['1', 40])
            # the way back, on the trial sign-in screen
            link = pg.locator('.si-trial')
            tag = pg.locator('.si-tag')
            check('the trial sign-in screen shows the tag "מצב ניסיון" and the way back "חזרה למשחק הרגיל" (a 48 px button)', await link.count() == 1 and (await link.inner_text()).strip() == 'חזרה למשחק הרגיל' and await tag.count() == 1 and (await tag.inner_text()).strip() == 'מצב ניסיון' and (await link.bounding_box())['height'] >= 48)
            await link.click(); await pg.wait_for_selector('.scr'); await pg.wait_for_timeout(500)
            check('tapping it: back on the Sheet\'s game, out of the trial, and the address is clean', await mode(pg) == 'sheet' and await pg.evaluate("localStorage.getItem('wi_new')") is None and 'new=' not in pg.url and await pg.locator('.si').count() == 0, pg.url)
            await c.close()

            # review of #121: the dialog itself: focus on "לא", a double tap does not reach the game, only what it made inert is given back
            c = await b.new_context(viewport={'width': 390, 'height': 844})
            await c.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const x=document.createElement('div');x.id='pre';x.inert=true;document.body.appendChild(x)})")
            await c.route(PROJECT + '/**', lambda r: r.abort())
            await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=keyed))
            pg = await c.new_page(); await pg.goto(PAGE + '?new=1#map'); await pg.wait_for_selector('#wi-trial-ask', timeout=8000); await pg.wait_for_timeout(600)
            foc = await pg.evaluate("[document.activeElement&&document.activeElement.textContent,!!document.activeElement.closest('#wi-trial-ask')]")
            check('the focus is on the safe button "חזרה למשחק הרגיל", inside the screen', foc == ['חזרה למשחק הרגיל', True], foc)
            behind = await pg.evaluate("[...document.body.children].filter(c=>c.id!=='wi-trial-ask').every(c=>c.inert)")
            check('everything behind the dialog is inert while it is open', behind)
            await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab')
            foc = await pg.evaluate("!!document.activeElement.closest('#wi-trial-ask')")
            check('Tab does not take the focus out of the dialog', foc)
            hash0 = await pg.evaluate('location.hash')
            await pg.evaluate("window.__taps=0;document.addEventListener('click',e=>{if(!(e.target.dataset&&e.target.dataset.ask))window.__taps++})")
            box = await pg.locator('#wi-trial-ask [data-ask="stay"]').bounding_box()
            x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
            # taps on the same spot after the first: 90 ms (a quick double tap), 450 and 650 ms (a child's slow one, LESSONS 2); none reaches the game
            await pg.mouse.click(x, y); t0 = await pg.evaluate('performance.now()')
            late = []
            for ms in (90, 450, 650):
                await pg.evaluate(f"new Promise(r=>setTimeout(r,Math.max(0,{ms}-(performance.now()-{t0}))))"); await pg.mouse.click(x, y)
                late.append(round(await pg.evaluate(f'performance.now()-{t0}')))
            check('test setup: the later taps came at about 90, 450 and 650 ms', all(a <= b + 120 for a, b in zip(late, (90, 450, 650))) and late[-1] < 700, late)
            await pg.wait_for_timeout(300)
            r = await pg.evaluate("[window.__taps,location.hash,!!document.getElementById('wi-trial-ask'),document.getElementById('pre').inert,[...document.body.children].filter(c=>c.id!=='pre').some(c=>c.inert),sessionStorage.getItem('wi_new_ask')]")
            check('a double tap on "חזרה למשחק הרגיל", quick or slow (90, 450, 650 ms): the screen closes, no later tap reaches the game (the screen stays), the question is gone',
                  r[0] == 0 and r[1] == hash0 and r[2] is False and r[5] is None, [r, hash0])
            check('it gives back only what the dialog made inert (a part the page had made inert stays so)', r[3] is True and r[4] is False, r)
            await pg.evaluate(f"new Promise(r=>setTimeout(r,Math.max(0,900-(performance.now()-{t0}))))"); await pg.mouse.click(5, 5); await pg.wait_for_timeout(100)
            check('a deliberate tap at 900 ms reaches the game again', await pg.evaluate('window.__taps') == 1)
            # the Beach Run: asked too (review of #121)
            pg2 = await c.new_page(); await pg2.goto(PAGE.replace('index.html', 'run.html') + '?new=1'); await pg2.wait_for_selector('#wi-trial-ask', timeout=8000)
            check('run.html?new=1 on a device not in the trial: asked, not switched, and the address is clean',
                  await mode(pg2) == 'sheet' and await pg2.evaluate("localStorage.getItem('wi_new')") is None and 'new=' not in pg2.url, pg2.url)
            await pg2.screenshot(path=os.path.join(SHOTS, 'run_ask.png')) if SHOTS else None
            await pg2.click('#wi-trial-ask [data-ask="go"]'); await pg2.wait_for_load_state('load'); await pg2.wait_for_timeout(800)
            check('the Beach Run, "להמשיך לניסיון": the page opens again in the trial', await mode(pg2) == 'supabase' and await pg2.evaluate("localStorage.getItem('wi_new')") == '1' and await pg2.locator('#wi-trial-ask').count() == 0)
            await pg2.close()
            # a page the back button brings back (bfcache) runs no module again: on a switch made since, it opens afresh
            await pg.reload(); await pg.wait_for_selector('.si', timeout=8000); await pg.wait_for_timeout(500)   # a page of the trial (the device joined above)
            await pg.evaluate("localStorage.setItem('wi-new-v1','{}');localStorage.removeItem('wi_new');window.__stale=1;dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))"); await pg.wait_for_timeout(1500)
            check('a page of the trial brought back after the device left the trial elsewhere: loaded afresh, on the Sheet', await pg.evaluate('window.__stale') is None and await mode(pg) == 'sheet')
            await pg.evaluate("sessionStorage.setItem('wi_new_ask','1');window.__stale=1;dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))"); await pg.wait_for_timeout(800)
            check('a page brought back with the question waiting: asked there (no reload needed)', await pg.evaluate('window.__stale') == 1 and await pg.locator('#wi-trial-ask').count() == 1)
            await c.close()

            # review of #117: the project's sign-in not set up yet (404): its own calm line, not "no connection"
            prj = Project(); prj.unset = True
            c, pg, hits, errs = await device(b, keyed, prj, '?new=1')
            await join(pg)
            r = await pg.evaluate("import('./js/state.js').then(m=>m.enter('login',{c:'EN-0000',n:'Testa',code:'4827'}))")
            check('the project answers 404: the sign-in says "not set up yet" (unset), not "no connection"', r == {'ok': False, 'e': 'unset'}, r)
            await pg.locator('[data-si="start"][data-f="in"]').click()
            await pg.fill('#si-c', 'EN-0000'); await pg.fill('#si-n', 'Testa')
            for k in '4827': await pg.locator(f'.si-key[data-k="{k}"]').click()
            await pg.locator('.si-bar .wi-btn--block').first.click(); await pg.wait_for_selector('.si-err', timeout=8000)
            e = await pg.inner_text('.si-err')
            check('and the screen shows its own calm line', e == 'המערכת החדשה עוד לא מוכנה. אפשר לחזור למשחק הרגיל ולנסות שוב בהמשך.', e)
            await c.close()

            # 29.11, the owner's first try: the new look on (?ds=1) and the welcome film not seen yet in this browser. The film
            # skips an automated browser (navigator.webdriver), so it is masked here as a real one; nothing but this page's own
            # address is reached. Before the fix the film made the question inert and the question the film: nothing could be tapped
            c = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True)
            local = f'http://127.0.0.1:{P.PORT}/'
            await c.route('**/*', lambda r: r.fallback() if r.request.url.startswith(local) else r.abort())
            await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=keyed))
            await c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
            pg = await c.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(PAGE + '?new=1&ds=1#map'); await pg.wait_for_selector('#wi-intro .wi-intro__skip', timeout=8000); await pg.wait_for_timeout(1500)
            m = await pg.evaluate("(()=>{const i=document.getElementById('wi-intro'),s=i.querySelector('.wi-intro__skip').getBoundingClientRect(),h=document.elementFromPoint(s.left+s.width/2,s.top+s.height/2);return {ask:!!document.getElementById('wi-trial-ask'),introInert:i.inert||i.hasAttribute('inert'),skipHit:!!h&&!!h.closest('.wi-intro__skip')}})()")
            check('a real browser, the new look, the film not seen: the film first, the question waits; the film can be tapped', not m['ask'] and not m['introInert'] and m['skipHit'], m)
            await pg.locator('#wi-intro .wi-intro__skip').tap(); await pg.wait_for_selector('#wi-trial-ask', timeout=8000); await pg.wait_for_timeout(600)
            m = await pg.evaluate("(()=>{const d=document.getElementById('wi-trial-ask'),r=d.querySelector('[data-ask=\"go\"]').getBoundingClientRect(),h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return {inert:d.inert||d.hasAttribute('inert'),hit:!!h&&!!h.closest('[data-ask=\"go\"]'),film:!!document.getElementById('wi-intro')}})()")
            check('the film skipped: the question comes, not inert, its button takes the tap', not m['inert'] and m['hit'] and not m['film'], m)
            await pg.locator('#wi-trial-ask [data-ask="go"]').tap(); await pg.wait_for_selector('.si', timeout=8000)
            check('"להמשיך לניסיון" works: the device joins the trial and the sign-in opens; no page error', await pg.evaluate("localStorage.getItem('wi_new')") == '1' and not errs, errs[:2])
            await c.close()
            # the film's file never arrives (js/intro.js fails): dsflag lets the cover go after 4 s, and the question comes then
            c = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True)
            await c.route('**/*', lambda r: r.fallback() if r.request.url.startswith(local) and '/js/intro.js' not in r.request.url else r.abort())
            await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=keyed))
            await c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
            pg = await c.new_page(); await pg.goto(PAGE + '?new=1&ds=1#map')
            await pg.wait_for_selector('#wi-trial-ask', timeout=10000)
            m = await pg.evaluate("(()=>{const d=document.getElementById('wi-trial-ask');return {inert:d.inert||d.hasAttribute('inert'),open:document.documentElement.classList.contains('wi-intro-open')}})()")
            check('the film never arrives: the question still comes (after the 4 s fallback), not inert', not m['inert'] and not m['open'], m)
            await c.close()
            # review of #154: the film's file comes 6 s late (a slow line), after dsflag's 4 s fallback opened the question
            c = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True)
            async def late(r):
                if not r.request.url.startswith(local): return await r.abort()
                if '/js/intro.js' in r.request.url: await asyncio.sleep(6)
                await r.fallback()
            await c.route('**/*', late)
            await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=keyed))
            await c.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
            pg = await c.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.add_init_script("window.__seen=[];new MutationObserver(()=>{for(const id of ['wi-trial-ask','wi-intro'])if(document.getElementById(id)&&!__seen.includes(id))__seen.push(id)}).observe(document,{childList:true,subtree:true})")
            await pg.goto(PAGE + '?new=1&ds=1#map')
            await pg.wait_for_selector('#wi-intro .wi-intro__skip', timeout=15000)
            seen = await pg.evaluate('__seen')
            check('the film 6 s late: the question was open first, then the film came (the case of the review)', seen == ['wi-trial-ask', 'wi-intro'], seen); await pg.wait_for_timeout(1500)
            m = await pg.evaluate("(()=>{const i=document.getElementById('wi-intro'),s=i.querySelector('.wi-intro__skip').getBoundingClientRect(),h=document.elementFromPoint(s.left+s.width/2,s.top+s.height/2);return {ask:!!document.getElementById('wi-trial-ask'),introInert:i.inert||!!i.closest('[inert]'),skipHit:!!(h&&i.contains(h)),ask0:sessionStorage.getItem('wi_new_ask'),behind:[...document.body.children].filter(c=>c!==i&&!c.inert).map(c=>c.tagName+'#'+c.id)}})()")
            check('the film 6 s late: the question steps aside (still asked), the film takes the tap, the page behind stays inert', not m['ask'] and not m['introInert'] and m['skipHit'] and m['ask0'] == '1' and not m['behind'], m)
            await pg.locator('#wi-intro .wi-intro__skip').tap(); await pg.wait_for_selector('#wi-trial-ask', timeout=8000); await pg.wait_for_timeout(700)
            m = await pg.evaluate("(()=>{const d=document.getElementById('wi-trial-ask'),r=d.querySelector('[data-ask=\"stay\"]').getBoundingClientRect(),h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return {inert:d.inert||!!d.closest('[inert]'),hit:!!(h&&d.contains(h)),open:document.documentElement.classList.contains('wi-intro-open'),n:document.querySelectorAll('#wi-trial-ask').length}})()")
            check('the film 6 s late, then closed: the question comes back once, not inert, its button takes the tap', not m['inert'] and m['hit'] and not m['open'] and m['n'] == 1, m)
            await pg.locator('#wi-trial-ask [data-ask="stay"]').tap(); await pg.wait_for_timeout(900)
            m = await pg.evaluate("(()=>({ask:!!document.getElementById('wi-trial-ask'),inert:[...document.body.children].filter(c=>c.inert||c.hasAttribute('inert')).map(c=>c.tagName+'#'+c.id),q:sessionStorage.getItem('wi_new_ask')}))()")
            check('the film 6 s late: "חזרה למשחק הרגיל" closes it and gives the whole page back; no page error', not m['ask'] and not m['inert'] and m['q'] is None and not errs, (m, errs[:2]))
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
