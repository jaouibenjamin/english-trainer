#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The home hub (js/hub.js, css/hub.css; docs/mock/hub.html), behind ?hub=1 with the new look (?ds=1).

    python3 tests/hub.py [--quick] [--shots DIR]

In Chrome, on this checkout's own server, with every other address refused:
  - flags: without ?hub=1, or with ?hub=1 but without the new look, the subjects screen is drawn as before and not one
    file of the hub is asked for (js/hub.js, css/hub.css, a hero picture); ?hub=0 removes the device's flag;
  - the hub: the character as the backdrop (the hero poster for the ten that have one, the still for the others,
    Pitzi with "בוחרים דמות" before a character is chosen), the level and the energy, the stars;
  - every button opens what it opens today: English (the map), חשבון (Fraction Bay), "ממשיכים" (the newest open island
    with stars to collect), the tabs (characters, collection, settings); the class board only for a signed-in pupil
    (tests/supabase_mode.py, with the "who" pill on top of the hub);
  - four subjects in one row standing on the tab bar (docs/mock/hub8.html): Science, English, Fraction Bay, Language
    from the right, the outer two smaller and locked: each a button named "{subject} ·
    בקרוב", aria-disabled, a tap says "בקרוב! עוד מעט נפתח כאן אי חדש" (the game's toast, read by a screen reader) and
    goes nowhere;
  - the side column (the mock exam, Beach Run) is off (js/hub.js SIDE): neither is on the hub, both still open by their
    address (#mock, run.html); with SIDE turned back on (the file rewritten in the test) both are there again and come
    back to the hub, by their "חזרה" and the phone's Back;
  - the minimum devices (360x740, 360x800, 390x844, 412x915, 430x932, with and without a character): every button on
    screen, none over another (the round button only over the banners), every tap target at least 44 px, and nothing of
    the banners or the round button in the screen's upper half (the character's face; the screenshots with --shots);
  - a phone that still holds the last ship's js/avatar.js (no hubInfo): the hub still draws, Pitzi and the stars;
  - js/hub.js cannot be loaded: the subjects screen instead;
  - the hero's loop: fetched only after the poster arrived and the page is idle, muted, inline, looping, over the
    poster; paused while the tab is hidden; gone when the hub is left; never with reduced motion, the game's calm mode,
    data saver or a slow connection (3g or less), nor for a character without hero art;
  - the trial question (?new=1, js/trial.js) opens on top of the hub and takes the tap;
  - what the hub adds before any tap (the first-load weight), printed."""
import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from playwright.async_api import async_playwright

PAGE = f'http://127.0.0.1:{P.PORT}/index.html'
LOCAL = f'http://127.0.0.1:{P.PORT}/'
QUICK = '--quick' in sys.argv
SHOTS = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
NOAPI = 'window.API_URL="";'
SIZES = [(390, 844), (412, 915)] if QUICK else [(360, 740), (360, 800), (390, 844), (412, 915), (430, 932)]
HUBFILES = re.compile(r'/js/hub\.js|/css/hub\.css|/assets/al/hero/|/assets/al/hub/')


async def until(pg, expr, timeout=5000):
    """wait until the expression is true in the page: a polled evaluate (the page's Content-Security-Policy refuses the
    string that wait_for_function compiles when its first try is false)"""
    for _ in range(max(1, timeout // 100)):
        if await pg.evaluate(expr):
            return True
        await pg.wait_for_timeout(100)
    raise TimeoutError(f'not true after {timeout} ms: {expr}')


def world(av, en=130):
    return json.dumps({'v': 1, 'p': {'local': {'av': av, 'en': en}}} if av else {'v': 1, 'p': {}})


async def page(b, w=390, h=844, av='girl-braids', query='?ds=1&hub=1', cfg=NOAPI, route=None, wait='.scr.hub .hub__fig img', motion='no-preference', init='', hour=21):
    c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True, reduced_motion=motion)
    if hour is not None:   # the hub's hero follows the device's hour (docs/HUB_TIME.md): every check runs at a known one, night by default
        await c.add_init_script("(()=>{const R=Date,t=new R();t.setHours(%d,30,0,0);const off=t-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}}window.Date=D})()" % hour)
    if init:
        await c.add_init_script(init)
    hits = []

    async def local(r):
        u = r.request.url
        if not u.startswith((LOCAL, f'http://127.0.0.1:{P.API_PORT}/')):   # this run's own server and mock backend only
            return await r.abort()
        hits.append(u)
        if route and await route(r):
            return
        await r.fallback()
    await c.route('**/*', local)
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=cfg))
    await c.add_init_script(f"try{{if(!sessionStorage.getItem('__set')){{sessionStorage.setItem('__set','1');localStorage.setItem('wi_world',{json.dumps(world(av))})}}}}catch(e){{}}")
    pg = await c.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(PAGE + query + '#title')
    if wait:
        try:
            await pg.wait_for_selector(wait, timeout=10000)
        except Exception:
            errs.append(f'never drawn: {wait}')   # reported by the check that follows, not a crash
    await pg.wait_for_timeout(400)
    return c, pg, hits, errs


BOXES = """(()=>{const r=e=>{const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height}};
 const q=s=>[...document.querySelectorAll(s)],one=s=>document.querySelector(s)&&r(document.querySelector(s));
 return {W:innerWidth,H:innerHeight,ban:q('.hub__ban').map(r),ol:q('.hub__ban .hub__ol').map(r),side:q('.hub__sd').map(r),card:one('.hub__card'),go:one('.hub__go'),tabs:q('.hub__tab').map(r),strip:one('.hub__strip')}})()"""


def over(a, b, pad=0):
    return a['l'] < b['r'] - pad and b['l'] < a['r'] - pad and a['t'] < b['b'] - pad and b['t'] < a['b'] - pad


def time_files():
    """js/hub.js HERO_TIME: every hero of HERO has a morning and a sunset set, and every file it names is in assets/al/hero"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(root, 'js/hub.js'), encoding='utf-8').read()
    hero = set(re.findall(r"^ '?([a-z-]+)'?:\[", js.split('export const HERO={', 1)[1].split('};', 1)[0], re.M))
    tbl = js.split('export const HERO_TIME={', 1)[1].split('};', 1)[0]
    timed = set(re.findall(r"^ '?([a-z-]+)'?:\{day:", tbl, re.M))
    names = re.findall(r"'([a-z-]+(?:-day|-sunset|-ball)(?:-loop)?\.hf_[^']+)'", js)
    missing = [n for n in names if not os.path.exists(os.path.join(root, 'assets/al/hero', n))]
    check('the hero by the time of day: all ten heroes have a morning and a sunset set', hero == timed and len(hero) == 10, sorted(hero ^ timed))
    check('the hero by the time of day: every file named is in assets/al/hero (40: 20 posters, 20 loops)', len(names) == 40 and not missing, (len(names), missing[:2]))


async def main():
    time_files()
    procs = P.start_servers(mock=True)   # the mock Sheet backend, for the hub in the Sheet's class
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])

            # ---- flags: the live class and the new look without ?hub=1 are untouched
            for q, label in (('', 'no flag'), ('?ds=1', 'the new look only'), ('?hub=1', '?hub=1 without the new look')):
                c, pg, hits, errs = await page(b, query=q, wait='.scr.title')
                got = [h for h in hits if HUBFILES.search(h)]
                check(f'{label}: the subjects screen as before, and not one file of the hub asked for', await pg.locator('.scr.title').count() == 1 and await pg.locator('.scr.hub').count() == 0 and not got and not errs, (got, errs[:2]))
                await c.close()
            c, pg, hits, errs = await page(b)
            await pg.goto(PAGE + '?ds=1&hub=0#title'); await pg.wait_for_selector('.scr.title', timeout=8000)
            check('?hub=0: the device forgets the hub; the subjects screen again', await pg.evaluate("localStorage.getItem('wi_hub')") is None and await pg.locator('.scr.hub').count() == 0)
            await c.close()

            # ---- the hub: backdrop, status, the places to play, and where each goes
            c, pg, hits, errs = await page(b)
            m = await pg.evaluate("""(()=>({hero:(document.querySelector('.hub__hero')||{}).src||'',lvl:document.querySelector('.hub__lvl').textContent,lvlShown:!document.querySelector('.hub__lvl').hidden,
              fill:document.querySelector('.hub__bar i').style.inlineSize,stars:document.querySelector('.hub__chip').textContent,go:document.querySelector('.hub__go').textContent,
              tabs:[...document.querySelectorAll('.hub__tab')].map(t=>t.textContent),goLabel:document.querySelector('.hub__go').getAttribute('aria-label'),home:document.querySelector('.hub__tab--home').getAttribute('aria-current')}))()""")
            check('the hub: the chosen character\'s hero poster is the backdrop', '/assets/al/hero/girl-braids.' in m['hero'], m['hero'])
            check('the status strip: the level ("רמה 3" at 130 energy), the energy bar, the stars', m['lvlShown'] and m['lvl'] == 'רמה 3' and re.match(r'^\d+%$', m['fill']) and m['stars'] == '0', m)
            check('the round "ממשיכים" (named for the newest open island); the bar from the right: דמויות · בית (current) · אוסף · הגדרות (no לוח when nobody is signed in)',
                  m['go'] == '▶ממשיכים' and m['goLabel'] == 'ממשיכים · אי התחביבים' and m['tabs'] == ['דמויות', 'בית', 'אוסף', 'הגדרות'] and m['home'] == 'page', m)
            for sel, want in (('.hub__ban--en', '#map'), ('.hub__ban--math', '#math'), ('.hub__go', '#island/1'),
                              ('.hub__tab[data-hub-to="avatar"]', '#avatar'), ('.hub__tab[data-hub-to="collection"]', '#collection'), ('.hub__tab[data-hub-to="settings"]', '#settings')):
                await pg.goto(PAGE + '#title'); await pg.wait_for_selector('.hub__go', timeout=8000)
                if sel == '.hub__go':   # it pulses (never "stable" for Playwright): checked as on top at its centre, then tapped there
                    top = await pg.evaluate("(()=>{const g=document.querySelector('.hub__go').getBoundingClientRect(),h=document.elementFromPoint(g.left+g.width/2,g.top+g.height/2);return !!(h&&h.closest('.hub__go'))})()")
                    check('the round "ממשיכים" is on top at its centre (nothing over it)', top)
                    await pg.locator(sel).tap(force=True)
                else:
                    await pg.locator(sel).tap()
                await until(pg, f"location.hash==={json.dumps(want)}", 5000)
                await pg.wait_for_timeout(300)
                check(f'tap {sel}: opens {want} (the screen the game already has)', await pg.evaluate('location.hash') == want and await pg.locator('.scr.hub').count() == 0)
            # the subjects still to come: locked, named, a friendly line, no move
            await pg.goto(PAGE + '#title'); await pg.wait_for_selector('.hub__go', timeout=8000)
            m = await pg.evaluate("[...document.querySelectorAll('.hub__ban')].map(b=>[b.className.match(/hub__ban--(en|math|sci|lang)/)[1],b.tagName,b.getAttribute('aria-disabled'),b.getAttribute('aria-label')||b.textContent])")
            check('four subjects in one row, from the right: מדעים (locked), English, Fraction Bay, שפה (locked); buttons, the locked ones aria-disabled and named "… · בקרוב"',
                  [x[0] for x in m] == ['sci', 'en', 'math', 'lang'] and all(x[1] == 'BUTTON' for x in m) and m[0][2:] == ['true', 'מדעים · בקרוב'] and m[3][2:] == ['true', 'שפה · בקרוב'] and m[1][2] is None and m[2][2] is None, m)
            for k in ('sci', 'lang'):
                await pg.locator(f'.hub__ban--{k}').tap(force=True); await pg.wait_for_timeout(100)
                shake = await pg.evaluate(f"getComputedStyle(document.querySelector('.hub__ban--{k}')).animationName"); await pg.wait_for_timeout(300)   # aria-disabled: Playwright calls it not enabled; a finger taps it
                t = await pg.evaluate("[document.querySelector('#toast').classList.contains('on'),document.querySelector('#toast').textContent,document.querySelector('#toast').getAttribute('aria-live'),location.hash,!!document.querySelector('.scr.hub')]")
                check(f'tap the locked {k}: "בקרוב! עוד מעט נפתח כאן אי חדש" (the toast, aria-live), still on the hub', t == [True, 'בקרוב! עוד מעט נפתח כאן אי חדש', 'polite', '#title', True], t)
                check(f'tap the locked {k}: a gentle shake', shake in ('hub-shake', 'hub-shake-sk'), shake)
            m = await pg.evaluate("[document.querySelectorAll('.hub__side,.hub__sd').length,[...document.querySelectorAll('.scr.hub [data-hub-to]')].map(b=>b.dataset.hubTo).filter(t=>t==='mock'||t==='run')]")
            check('the side column is off: no mock exam and no Beach Run on the hub', m == [0, []], m)
            await pg.goto(PAGE + '#mock'); await pg.wait_for_selector('.scr.mockhub', timeout=8000)
            check('the mock exam still opens by its address (#mock)', await pg.locator('.scr.mockhub').count() == 1)
            await pg.goto(LOCAL + 'run.html'); await pg.wait_for_selector('#menu', timeout=10000)
            check('Beach Run still opens by its address (run.html)', await pg.locator('#menu').count() == 1)
            check('the hub: no page error', not errs, errs[:3])
            await c.close()

            # ---- a still for a character without hero art, Pitzi and the invitation before one is chosen
            c, pg, hits, errs = await page(b, av='turtle')
            m = await pg.evaluate("[!!document.querySelector('.hub__hero'),(document.querySelector('.hub__still')||{}).src||'']")
            check('a character without hero art: its 640 px still (assets/al/avhero/), no hero picture asked for', not m[0] and '/assets/al/avhero/turtle' in m[1] and not [h for h in hits if '/assets/al/hero/' in h], m)
            await c.close()
            c, pg, hits, errs = await page(b, av=None)
            m = await pg.evaluate("[(document.querySelector('.hub__pz')||{}).src||'',(document.querySelector('.hub__card--pick')||{}).textContent||'',document.querySelector('.hub__go').dataset.hubTo]")
            check('no character yet: Pitzi, a card inviting "✦ בוחרים דמות", and "ממשיכים" still goes on learning (the designer, 29.11)', '/pitzi/wave' in m[0] and m[1] == 'חדש✦ בוחרים דמות' and m[2] == 'island/1', m)
            await pg.locator('.hub__card--pick').tap(); await until(pg, "location.hash==='#avatar'", 5000)
            check('the card opens the character picker', await pg.evaluate('location.hash') == '#avatar')
            await c.close()
            # Fraction Bay's tile shows its stars like English's ("X/Y", an LTR run), from the pupil's real progress, none: 0/Y
            for label, st in (('no math progress', {}), ('some math progress', {'1-pizza': 3, '1-sling': 2, '2-pizza': 1})):
                c, pg, hits, errs = await page(b)
                mmax = await pg.evaluate("import('./js/mdata.js').then(d=>d.M_MAX)")
                if st:
                    await pg.evaluate("st=>{const k='aam-unit1-v1',o=JSON.parse(localStorage.getItem(k)||'{}');o.m={st,plays:3};localStorage.setItem(k,JSON.stringify(o))}", st)
                    await pg.reload(); await pg.wait_for_selector('.hub__ban--math', timeout=8000)
                m = await pg.evaluate("""(()=>{const t=n=>document.querySelector('.hub__ban--'+n+' .hub__pr');const e=t('en'),a=t('math');
                  return {en:e.textContent,math:a.textContent,mdir:(a.querySelector('bdi')||{}).dir,edir:(e.querySelector('bdi')||{}).dir,lab:document.querySelector('.hub__ban--math').getAttribute('aria-label'),elab:document.querySelector('.hub__ban--en').getAttribute('aria-label')}})()""")
                want = f'{sum(st.values())}/{mmax}'
                check(f'Fraction Bay tile, {label}: "{want}" in the same chip and LTR run as English ("{m["en"]}"), not the topic word', m['math'] == want and m['mdir'] == 'ltr' and m['edir'] == 'ltr' and m['lab'] == m['elab'], m)
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, 'hub-math-' + ('some' if st else 'none') + '.png'))
                await c.close()
            # today's focus (the map's "המיקוד להיום"): a word of island 1 missed and not known yet
            c, pg, hits, errs = await page(b)
            await pg.evaluate("import('./js/data.js').then(d=>{const i=d.ISLANDS.find(x=>x.id===1),ps=new Set(i.levels.map(l=>l[1])),w=d.WORDS.find(x=>ps.has(x.p)&&x.p<6);const k='aam-unit1-v1',o=JSON.parse(localStorage.getItem(k)||'{}');o.st={[w.en]:[1,1]};localStorage.setItem(k,JSON.stringify(o))})")
            await pg.reload(); await pg.wait_for_selector('.hub__card', timeout=8000)
            m = await pg.evaluate("[document.querySelector('.hub__card').textContent,document.querySelector('.hub__card').dataset.hubTo]")
            check('today\'s focus: a card "המיקוד להיום · 1 מילים לחזק" that opens that island', m == ['היוםהמיקוד להיום1 מילים לחזק', 'island/1'], m)
            await c.close()

            # ---- the minimum devices
            FIVE = [(360, 740), (360, 800), (390, 844), (412, 915), (430, 932)]   # the five, in the quick form too (the banners' grid)
            for (w, h), av in [(z, a) for z in FIVE for a in ('girl-braids', None)]:
                c, pg, hits, errs = await page(b, w, h, av=av, wait='.scr.hub .hub__card' if av is None else '.scr.hub .hub__fig img')
                m = await pg.evaluate(BOXES)
                tg = m['ban'] + m['side'] + [m['go']] + m['tabs'] + ([m['card']] if m['card'] else [])
                inside = all(t['l'] >= -.5 and t['r'] <= m['W'] + .5 and t['t'] >= 0 and t['b'] <= m['H'] + .5 for t in tg + [m['strip']])
                big = all(t['w'] >= 44 and t['h'] >= 44 for t in tg)
                # the round button sits between the two banners by design; nothing else touches anything
                parts = [('strip', m['strip'])] + ([('card', m['card'])] if m['card'] else []) + [(f'side{i}', x) for i, x in enumerate(m['side'])] + [(f'ban{i}', x) for i, x in enumerate(m['ban'])] + [(f'tab{i}', x) for i, x in enumerate(m['tabs'])]
                # the subjects stand on the tab bar (docs/mock/hub8.html): the tabs may cover their feet, never their names
                clash = [(a, b2) for i, (a, x) in enumerate(parts) for (b2, y) in parts[i + 1:] if not (a.startswith('ban') and b2.startswith('ban')) and not (a.startswith('tab') and b2.startswith('tab')) and not ({a[:3], b2[:3]} == {'ban', 'tab'}) and over(x, y, 1)]
                clash += [(f'name{i}', f'tab{j}') for i, o in enumerate(m['ol']) for j, t in enumerate(m['tabs']) if over(o, t, 1)]
                clash += [(n, 'go') for n, x in parts if not n.startswith('ban') and over(x, m['go'], 1)]
                out = [(round(t['l']), round(t['r']), round(t['t']), round(t['b'])) for t in tg + [m['strip']] if not (t['l'] >= -.5 and t['r'] <= m['W'] + .5 and t['t'] >= 0 and t['b'] <= m['H'] + .5)]
                check(f'{w}x{h}{"" if av else ", no character yet"}: everything on screen, nothing over anything (the round button only between the banners), every target 44 px or more', inside and big and not clash, (out, big, clash))
                hi = min([x['t'] for x in m['ban']] + [m['go']['t']])
                B = m['ban']
                check(f'{w}x{h}{"" if av else ", no character yet"}: the four subjects in one row on the tab bar (one baseline, from the right Science, English, Fraction Bay, Language; the middle two taller); none of them nor the round button in the upper half (the face)',
                      len(B) == 4 and max(x['b'] for x in B) - min(x['b'] for x in B) <= 2 and B[0]['l'] > B[1]['l'] > B[2]['l'] > B[3]['l'] and min(B[1]['h'], B[2]['h']) > max(B[0]['h'], B[3]['h'])
                      and hi >= m['H'] / 2, ([(round(x['l']), round(x['b']), round(x['h'])) for x in B], round(hi), m['H'] / 2))
                if SHOTS:
                    os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, f'hub-{w}x{h}{"" if av else "-none"}.png'))
                await c.close()

            # ---- cache mix: the last ship's avatar.js (no hubInfo)
            async def old_avatar(r):
                if '/js/avatar.js' in r.request.url:
                    resp = await r.fetch(); body = (await resp.text()).replace('export async function hubInfo', 'async function hubInfo_gone')
                    await r.fulfill(response=resp, body=body); return True
                return False
            c, pg, hits, errs = await page(b, route=old_avatar, wait='.scr.hub .hub__pz')
            m = await pg.evaluate("[document.querySelector('.hub__lvl').hidden,document.querySelector('.hub__chip').textContent,document.querySelector('.hub__go').getAttribute('aria-label'),document.querySelectorAll('.hub__card').length]")
            check('an older avatar.js (no hubInfo): the hub still draws, with Pitzi and the stars, the level and the card left out; no page error', m[0] is True and m[1] == '0' and m[2].startswith('ממשיכים') and m[3] == 0 and not errs, (m, errs[:2]))
            await c.close()

            # ---- js/hub.js cannot be loaded: the subjects screen
            async def no_hub(r):
                if '/js/hub.js' in r.request.url:
                    await r.fulfill(status=404, body=''); return True
                return False
            c, pg, hits, errs = await page(b, route=no_hub, wait='.scr.title')
            check('js/hub.js cannot be loaded: the subjects screen instead, nothing missing', await pg.locator('.scr.title [data-to="map"]').count() == 1)
            await c.close()

            # ---- the trial question on top of the hub (a device not in the trial yet, ?new=1)
            cfg = open(os.path.join(P.ROOT, 'config.js'), encoding='utf-8').read()
            if 'BACKEND' in cfg:
                # no Sheet address (so a device not signed in still gets the hub), the project with a made-up key
                trial = re.sub(r"window\.API_URL\s*=\s*'[^']*'", "window.API_URL = ''", re.sub(r"key:\s*'[^']*'", "key:'made-up-key-for-the-hub-test-0123456789'", cfg))
                c, pg, hits, errs = await page(b, query='?ds=1&hub=1&new=1', cfg=trial, wait='#wi-trial-ask')
                await pg.wait_for_timeout(600)
                m = await pg.evaluate("(()=>{const d=document.getElementById('wi-trial-ask'),r=d.querySelector('[data-ask=\"stay\"]').getBoundingClientRect(),h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return {hub:!!document.querySelector('.scr.hub'),hit:!!(h&&d.contains(h)),inert:d.inert||!!d.closest('[inert]')}})()")
                check('?new=1 on the hub: the trial question on top, its button takes the tap', m['hub'] and m['hit'] and not m['inert'], m)
                await pg.locator('#wi-trial-ask [data-ask="stay"]').tap(); await pg.wait_for_timeout(900)
                check('"חזרה למשחק הרגיל": back on the hub, which takes taps again', await pg.locator('#wi-trial-ask').count() == 0 and await pg.evaluate("!document.querySelector('.scr.hub').closest('[inert]')"))
                await c.close()

            # ---- the Sheet's class (config.js with an Apps Script address): who is signed in and the points, on the hub
            api = f'http://127.0.0.1:{P.API_PORT}'
            c, pg, hits, errs = await page(b, cfg=f"window.API_URL='{api}';", wait='#lc')
            await pg.fill('#lc', 'EN-1234'); await pg.fill('#ln', 'יובל'); await pg.fill('#lp', '4321'); await pg.click('.lcard .btn')
            await pg.wait_for_selector('.scr.hub .hub__who', timeout=10000)
            m = await pg.evaluate("[document.querySelector('.hub__who').textContent,!!document.querySelector('.hub__tab[data-hub-to=\"board\"]'),document.querySelectorAll('.si-who').length]")
            check('the Sheet\'s class: the hub says who is signed in and the points ("יובל · 0 נקודות", as the subjects screen did), and has the class board', m == ['יובל · 0 נקודות', True, 0], m)
            m = await pg.evaluate(BOXES)
            check('the Sheet\'s class: the four banners, no side column, nothing over the "who" line or the strip', len(m['ban']) == 4 and not m['side'] and not any(over(x, m['strip'], 1) for x in m['ban']), m['ban'])
            await pg.locator('.hub__tab[data-hub-to="board"]').tap(); await pg.wait_for_selector('.scr.board .top [data-a="nav"]', timeout=8000)
            await pg.locator('.scr.board .top [data-a="nav"]').click(); await pg.wait_for_timeout(800)
            check('the Sheet\'s class board → its "חזרה": back on the hub', await pg.locator('.scr.hub').count() == 1)
            await c.close()

            # ---- the welcome film (a real browser: the film skips navigator.webdriver) over the hub
            c, pg, hits, errs = await page(b, init="Object.defineProperty(navigator,'webdriver',{get:()=>false})", wait='#wi-intro .wi-intro__skip')
            await pg.wait_for_timeout(1200)
            m = await pg.evaluate("(()=>{const i=document.getElementById('wi-intro'),s=i.querySelector('.wi-intro__skip').getBoundingClientRect(),h=document.elementFromPoint(s.left+s.width/2,s.top+s.height/2),hub=document.querySelector('.scr.hub');return {hub:!!hub,inert:!!(hub&&hub.closest('[inert]')),skip:!!(h&&i.contains(h))}})()")
            check('the welcome film over the hub: the hub behind it takes no tap (inert), the film\'s skip does', m['hub'] and m['inert'] and m['skip'], m)
            await pg.locator('#wi-intro .wi-intro__skip').tap(); await pg.wait_for_selector('#wi-intro', state='detached', timeout=8000); await pg.wait_for_timeout(300)
            m = await pg.evaluate("(()=>{const g=document.querySelector('.hub__go').getBoundingClientRect(),h=document.elementFromPoint(g.left+g.width/2,g.top+g.height/2);return {inert:!!document.querySelector('.scr.hub').closest('[inert]'),hit:!!(h&&h.closest('.hub__go'))}})()")
            check('after the film: the hub takes taps ("ממשיכים" is on top where it is drawn); no page error', not m['inert'] and m['hit'] and not errs, (m, errs[:2]))
            await c.close()

            # ---- the first-load weight: what the hub adds before any tap
            sizes = {}
            c, pg, hits, errs = await page(b)
            await pg.wait_for_timeout(800)
            got = await pg.evaluate("performance.getEntriesByType('resource').map(e=>[e.name,e.encodedBodySize||e.transferSize||0])")
            loop = sum(s for n, s in got if n.endswith('.mp4'))
            idle = re.compile(r'/hero/(fox|boy-blond|girl-curls|cat)\.')   # the faded figures, once idle
            ghost = sum(s for n, s in got if idle.search(n))
            for n, s in got:
                if (HUBFILES.search(n) or '/bg/sea.' in n or '/map/island-' in n) and not n.endswith('.mp4') and not idle.search(n):
                    sizes[n.split('/')[-1][:40]] = s
            print('first load, the hub\'s own files: ' + ', '.join(f'{k} {v // 1024} KB' for k, v in sizes.items()) + f'; total {sum(sizes.values()) // 1024} KB'
                  + f'; then, once idle, the faded figures {ghost // 1024} KB (not on data saver or a slow line) and the loop {loop // 1024} KB (not with reduced motion, calm, data saver or a slow line)')
            await c.close()

            # ---- the hero by the time of day (docs/HUB_TIME.md): 05-15 morning, 16-18 sunset, otherwise night; chosen when
            # the hub opens, on the device's own clock; only the chosen set is fetched; the faded figures follow it
            for hr, want in ((4, 'night'), (5, 'day'), (9, 'day'), (15, 'day'), (16, 'sunset'), (18, 'sunset'), (19, 'night'), (22, 'night')):
                c, pg, hits, errs = await page(b, hour=hr)
                m = await pg.evaluate("(()=>{const f=document.querySelector('.hub__fig');return {set:f.dataset.time||'',poster:(document.querySelector('.hub__hero')||{}).src||'',loop:f.dataset.loop||''}})()")
                tag = {'day': '-day', 'sunset': '-sunset', 'night': ''}[want]
                ok_art = f'/hero/girl-braids{tag}.hf_' in m['poster'] and (f'/hero/girl-braids{tag}-loop.hf_' in m['loop'] if want != 'night' else '/hero/girl-braids-loop.hf_' in m['loop'])
                other = [u for u in hits if '/assets/al/hero/' in u and (('-day' in u) != (want == 'day') or ('-sunset' in u) != (want == 'sunset'))]
                check(f'{hr:02d}:30 on the device: the {want} set (poster and loop), and no art of another set fetched', m['set'] == want and ok_art and not other, (m, other[:2]))
                await c.close()
            c, pg, hits, errs = await page(b, hour=17)
            for _ in range(40):
                if await pg.evaluate("document.querySelectorAll('.hub__ghost').length") == 2: break
                await pg.wait_for_timeout(150)
            g = await pg.evaluate("[...document.querySelectorAll('.hub__ghost')].map(i=>i.src)")
            check('17:30: the two faded figures in the same sunset set', len(g) == 2 and all('-sunset.hf_' in x for x in g), g)
            await c.close()

            # ---- the hero's loop: after the poster is drawn and the page idle; muted, inline, looping; paused while hidden
            c, pg, hits, errs = await page(b)
            await pg.wait_for_selector('.hub__loop.on', timeout=15000)
            m = await pg.evaluate("""(()=>{const v=document.querySelector('.hub__loop'),t=performance.getEntriesByType('resource'),
              p=t.find(e=>/\\/hero\\/girl-braids\\.[^/]*webp$/.test(e.name)),l=t.find(e=>/\\/hero\\/girl-braids-loop\\..*mp4$/.test(e.name));
              return {src:v.currentSrc,muted:v.muted,inline:v.playsInline,loop:v.loop,playing:!v.paused&&v.currentTime>0,after:!!(p&&l&&l.startTime>=p.responseEnd),poster:!!document.querySelector('.hub__hero')}})()""")
            check('the clip: fetched only after the poster arrived, muted, inline, NOT looping (the owner, 29.11); it plays over the poster (which stays under it)',
                  '/hero/girl-braids-loop.' in m['src'] and m['muted'] and m['inline'] and not m['loop'] and m['playing'] and m['after'] and m['poster'], m)
            await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))")
            p1 = await pg.evaluate("document.querySelector('.hub__loop').paused")
            await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))")
            await pg.wait_for_timeout(300)
            p2 = await pg.evaluate("document.querySelector('.hub__loop').paused")
            check('the tab hidden: the loop pauses; back in front: it plays again', p1 is True and p2 is False, (p1, p2))
            await c.close()
            # played once: it ends and fades back to the poster; a tap on the character plays it once more
            c, pg, hits, errs = await page(b)
            await pg.wait_for_selector('.hub__loop.on', timeout=15000)
            for _ in range(60):   # (a polled evaluate: the page's CSP refuses wait_for_function's string here)
                if await pg.evaluate("!!(document.querySelector('.hub__loop')&&document.querySelector('.hub__loop').ended)"): break
                await pg.wait_for_timeout(250)
            await pg.wait_for_timeout(1500)
            m = await pg.evaluate("(()=>{const v=document.querySelector('.hub__loop');return {ended:v.ended,paused:v.paused,on:v.classList.contains('on'),tr:getComputedStyle(v).transitionDuration,t:Math.round(v.currentTime*10)/10,d:Math.round(v.duration*10)/10}})()")
            await pg.wait_for_timeout(450)
            op = await pg.evaluate("[getComputedStyle(document.querySelector('.hub__loop')).opacity,!!document.querySelector('.hub__hero')]")
            check('the clip played once (no loop), then fades back to the poster in 300 ms (the owner, 30.11: its last frame is often mid-motion)',
                  m['ended'] and m['paused'] and not m['on'] and m['tr'] == '0.3s' and m['t'] == m['d'] and op == ['0', True], (m, op))
            await pg.locator('.hub__again').tap(); await pg.wait_for_timeout(600)
            m = await pg.evaluate("(()=>{const v=document.querySelector('.hub__loop');return {paused:v.paused,t:v.currentTime,n:document.querySelectorAll('.hub__loop').length,on:v.classList.contains('on')}})()")
            check('a tap on the character: the clip once more, from the start (the same player), shown again over the poster', not m['paused'] and 0 < m['t'] < 2 and m['n'] == 1 and m['on'], m)
            cs = await pg.evaluate("(()=>{document.documentElement.classList.add('calm');const t=getComputedStyle(document.querySelector('.hub__loop')).transitionDuration;document.documentElement.classList.remove('calm');return t})()")
            check('in calm mode the swap is at once (no fade; the game\'s calm rule makes it 0.01 ms)', float(cs.rstrip('s')) < 0.001, cs)
            await c.close()
            # a clip that cannot play (review of #188): it is ended for good; taps on the character start nothing again
            async def bad_clip(r):
                if r.request.url.endswith('.mp4'):
                    await r.fulfill(status=404, body=''); return True
                return False
            c, pg, hits, errs = await page(b, route=bad_clip)
            for _ in range(60):
                if [h for h in hits if h.endswith('.mp4')] and not await pg.locator('video').count(): break
                await pg.wait_for_timeout(100)
            n0 = len([h for h in hits if h.endswith('.mp4')])
            for _ in range(3):
                await pg.locator('.hub__again').tap(); await pg.wait_for_timeout(300)
            m = {'videos': await pg.locator('video').count(), 'fetched': len([h for h in hits if h.endswith('.mp4')]) - n0, 'first': n0}
            check('a clip that cannot play: the poster stays, and three taps on the character start no new player and fetch nothing', m == {'videos': 0, 'fetched': 0, 'first': 1}, m)
            await c.close()
            c, pg, hits, errs = await page(b, motion='reduce')
            await pg.wait_for_timeout(2500)
            if await pg.locator('.hub__again').count():
                await pg.locator('.hub__again').tap(); await pg.wait_for_timeout(800)
            check('reduced motion: a tap on the character plays nothing either', await pg.locator('video').count() == 0 and not [h for h in hits if h.endswith('.mp4')])
            await c.close()

            # ---- back paths (the owner's try, 29.11): what the hub opens comes back to the hub, by its own "חזרה" and by
            # the phone's Back; inside a subject, back steps up one level, and the subject's top level goes to the hub
            c, pg, hits, errs = await page(b, w=390, h=844)
            WALKS = [('.hub__ban--math', '.scr.mmap,.scr.map', ['.maphead [data-to=""]']),
                     ('.hub__ban--en', '.scr.map', ['.subjpill']),
                     ('.hub__go', '.scr.island', ['.scr.island .top [data-a="nav"]', '.subjpill']),
                     ('.hub__tab[data-hub-to="collection"]', '.scr.coll', ['.scr.coll .top [data-a="nav"]']),
                     ('.hub__tab[data-hub-to="settings"]', '.scr.settings', ['.scr.settings .top [data-a="nav"]']),
                     ('.hub__tab[data-hub-to="avatar"]', '.wpick', ['.wpick__back'])]
            async def open_(sel, dest):
                await pg.goto(PAGE + '#title'); await pg.wait_for_selector('.scr.hub .hub__go', timeout=8000)
                loc = pg.locator(sel)
                await (loc.tap(force=True) if sel == '.hub__go' else loc.tap())
                await pg.wait_for_selector(dest, timeout=8000); await pg.wait_for_timeout(300)
            for sel, dest, backs in WALKS:
                await open_(sel, dest)
                steps = []
                for bs in backs:
                    await pg.locator(bs).first.click(); await pg.wait_for_timeout(500)
                    steps.append(await pg.evaluate("location.hash||'(none)'"))
                ok = await pg.locator('.scr.hub').count() == 1
                check(f'{sel} → {dest.split(",")[0]} → its "חזרה"{" (twice: up to the map, then the subjects pill)" if len(backs) > 1 else ""}: back on the hub', ok, steps)
                await open_(sel, dest)
                await pg.go_back(); await pg.wait_for_timeout(500)
                check(f'{sel} → {dest.split(",")[0]} → the phone\'s Back: back on the hub', await pg.locator('.scr.hub').count() == 1, await pg.evaluate('location.hash'))
            check('back paths: no page error', not errs, errs[:3])
            await c.close()
            # the side column turned back on (js/hub.js SIDE = true, rewritten here): the mock exam and Beach Run are there
            # again, and each comes back to the hub
            async def side_on(r):
                if '/js/hub.js' in r.request.url:
                    resp = await r.fetch(); body = await resp.text()
                    await r.fulfill(response=resp, body=body.replace('const SIDE=false;', 'const SIDE=true;')); return True
                return False
            c, pg, hits, errs = await page(b, w=390, h=844, route=side_on)
            check('SIDE back on: the column with the mock exam and Beach Run', await pg.locator('.hub__sd--mock').count() == 1 and await pg.locator('.hub__sd--run').count() == 1)
            await pg.locator('.hub__sd--mock').tap(); await pg.wait_for_selector('.scr.mockhub', timeout=8000); await pg.wait_for_timeout(300)
            await pg.locator('.scr.mockhub .top [data-a="nav"]').first.click(); await pg.wait_for_timeout(500)
            check('SIDE back on: the mock exam → its "חזרה": back on the hub', await pg.locator('.scr.hub').count() == 1)
            await pg.locator('.hub__sd--mock').tap(); await pg.wait_for_selector('.scr.mockhub', timeout=8000); await pg.wait_for_timeout(300)
            await pg.go_back(); await pg.wait_for_timeout(500)
            check('SIDE back on: the mock exam → the phone\'s Back: back on the hub', await pg.locator('.scr.hub').count() == 1)
            await pg.locator('.hub__sd--run').tap(); await pg.wait_for_url(re.compile(r'/run\.html'), timeout=8000)
            await pg.locator('a[href="index.html"]:visible').first.click(); await pg.wait_for_selector('.scr.hub', timeout=10000)
            check('SIDE back on: Beach Run → "חזרה למשחק": back on the hub', await pg.locator('.scr.hub').count() == 1, pg.url)
            await pg.locator('.hub__sd--run').tap(); await pg.wait_for_url(re.compile(r'/run\.html'), timeout=8000)
            await pg.go_back(); await pg.wait_for_selector('.scr.hub', timeout=10000)
            check('SIDE back on: Beach Run → the phone\'s Back: back on the hub', await pg.locator('.scr.hub').count() == 1, pg.url)
            check('SIDE back on: no page error', not errs, errs[:3])
            await c.close()
            # without the hub nothing changes: settings' "חזרה" still goes to the English map
            c, pg, hits, errs = await page(b, query='?ds=1', wait='.scr.title')
            await pg.goto(PAGE + '#settings'); await pg.wait_for_selector('.scr.settings', timeout=8000)
            await pg.locator('.scr.settings .top [data-a="nav"]').click(); await pg.wait_for_selector('.scr.map', timeout=8000)
            check('without the hub: settings\' "חזרה" goes to the English map, as before', await pg.evaluate('location.hash') == '#map')
            await c.close()

            # review of #178: leaving by a tile and coming back with Back, three times: every loop left behind is ended
            # (paused, no source, so no download goes on), one visibility listener at most; after the last leave, none
            # (the loop's own listener, told by its code: the game has visibility listeners of its own)
            COUNT = """(()=>{window.__vids=[];window.__vis=0;const ce=Document.prototype.createElement;
             Document.prototype.createElement=function(t,...a){const e=ce.call(this,t,...a);if(String(t).toLowerCase()==='video')__vids.push(e);return e};
             const ad=EventTarget.prototype.addEventListener,rm=EventTarget.prototype.removeEventListener,L=new Set();
             EventTarget.prototype.addEventListener=function(t,f,o){if(this===document&&t==='visibilitychange'&&!L.has(f)&&/v\\.pause\\(\\)/.test(String(f))){L.add(f);__vis++}return ad.call(this,t,f,o)};
             EventTarget.prototype.removeEventListener=function(t,f,o){if(this===document&&t==='visibilitychange'&&L.delete(f))__vis--;return rm.call(this,t,f,o)}})()"""
            STATE = "({n:__vids.length,live:__vids.filter(v=>v.isConnected).length,left:__vids.filter(v=>!v.isConnected&&(v.hasAttribute('src')||!v.paused)).length,vis:__vis})"
            c, pg, hits, errs = await page(b, init=COUNT)
            await pg.wait_for_selector('.hub__loop.on', timeout=15000)
            for k in range(3):
                await pg.locator('.hub__ban--en').tap(); await pg.wait_for_selector('.scr.map', timeout=8000); await pg.wait_for_timeout(300)
                await pg.go_back(); await pg.wait_for_selector('.hub__loop.on', timeout=15000)
            m = await pg.evaluate(STATE)
            check('hub, map by a tile, Back, three times: four loops made, one in the page, every other one ended (no source, paused), one visibility listener', m == {'n': 4, 'live': 1, 'left': 0, 'vis': 1}, m)
            await pg.locator('.hub__tab[data-hub-to="settings"]').tap(); await pg.wait_for_selector('.scr.settings', timeout=8000); await pg.wait_for_timeout(300)
            m = await pg.evaluate(STATE)
            check('then away from the hub: no loop left in the page or playing or holding a source, no visibility listener; no page error', m['live'] == 0 and m['left'] == 0 and m['vis'] == 0 and not errs, (m, errs[:2]))
            await c.close()
            # the screen replaced with no change of address and no new hub: the next visibility change ends the loop
            c, pg, hits, errs = await page(b, init=COUNT)
            await pg.wait_for_selector('.hub__loop.on', timeout=15000)
            await pg.evaluate("document.getElementById('view').replaceChildren();Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))")
            m = await pg.evaluate(STATE)
            check('the hub replaced with no change of address: its loop is ended at the next visibility change (no source, no listener)', m['live'] == 0 and m['left'] == 0 and m['vis'] == 0, m)
            await c.close()
            for label, kw in (('reduced motion', {'motion': 'reduce'}),
                              ('the game\'s calm mode', {'init': "localStorage.setItem('word-islands-settings-v1',JSON.stringify({music:true,sfx:true,calm:true}))"}),
                              ('data saver', {'init': "Object.defineProperty(navigator,'connection',{configurable:true,get:()=>({saveData:true,effectiveType:'4g'})})"}),
                              ('a slow connection (3g)', {'init': "Object.defineProperty(navigator,'connection',{configurable:true,get:()=>({saveData:false,effectiveType:'3g'})})"})):
                c, pg, hits, errs = await page(b, **kw)
                await pg.wait_for_timeout(3500)
                check(f'{label}: the poster only, the loop never asked for', await pg.locator('.hub__hero').count() == 1 and await pg.locator('video').count() == 0 and not [h for h in hits if h.endswith('.mp4')] and not errs, errs[:2])
                await c.close()
            c, pg, hits, errs = await page(b, av='turtle'); await pg.wait_for_timeout(3000)
            check('a character without hero art: no loop', await pg.locator('video').count() == 0 and not [h for h in hits if h.endswith('.mp4')])
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
