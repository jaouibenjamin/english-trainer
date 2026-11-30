#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""Content as data, the game's side (docs/CONTENT_ENGINE.md phase 0): js/content.js, the hub's "המילים של השבוע" card
and the slingshot fed from a released level, behind the device switch ?content=1.

    python3 tests/content_client.py [--quick] [--shots DIR]

In Chrome, on this checkout's own server, every other address refused:
  - the client's checker (js/content.js levelOk) on the sample level (content/levels/) and on broken copies of it: a bad
    id, version, kind, grade or week; too few or too many items; a repeated item id; an English word repeated in another
    case; a "<", "&" or URL in a word; a bidi or zero-width character; text not in NFC, untrimmed or with a double
    space; a missing "ours"; a sentence too long; a title with a banned character. The backend's shared fixtures
    (content/fixtures/{good,bad}/), when they are in this checkout, must all agree;
  - without the switch: js/content.js and content/ are never fetched (hub, map), #cplay/... is the home screen;
  - with the switch (and ?ds=1&hub=1): the hub shows "המילים של השבוע" with the level's title (set as text: the card holds
    no element made from it); a tap plays the slingshot with the level's words only (each sign is one of its meanings,
    every balloon one of its words), nothing is spoken for them (no voice clip asked for) and the level is played to
    its result, whose title is the level's (as text); the answers are in the progress record under the level's English
    words (w:<en>, as a unit's words); the level is kept on the device by id@version and not fetched again;
  - a level that fails the checker is never shown: its tap leads home, with no page error."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from playwright.async_api import async_playwright

LOCAL = f'http://127.0.0.1:{P.PORT}/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
SAMPLE = json.load(open(os.path.join(ROOT, 'content/levels/lvl_unit1_school.v1.json'), encoding='utf-8'))


def broken():
    """(label, level) pairs that must each be rejected"""
    def v(f):
        L = json.loads(json.dumps(SAMPLE)); f(L); return L
    it = lambda k, key, val: (lambda L: L['items'][k].__setitem__(key, val))
    return [('an id without lvl_', v(lambda L: L.__setitem__('id', 'unit1'))), ('version 0', v(lambda L: L.__setitem__('ver', 0))),
            ('kind "sentences" (not in v:1 phase 0)', v(lambda L: L.__setitem__('kind', 'sentences'))), ('grade 13', v(lambda L: L.__setitem__('grade', 13))),
            ('a week in the old ISO form', v(lambda L: L.__setitem__('week', '2026-W49'))), ('a week that is not a Sunday', v(lambda L: L.__setitem__('week', '2026-11-30'))), ('a week that is no date', v(lambda L: L.__setitem__('week', '2026-02-30'))), ('3 items', v(lambda L: L.__setitem__('items', L['items'][:3]))),
            ('41 items', v(lambda L: L.__setitem__('items', [dict(L['items'][0], id=f'i{k}', en=f'word{k}', he='מילה') for k in range(41)]))),
            ('a repeated item id', v(it(1, 'id', 'i1'))), ('an English word repeated in another case', v(it(1, 'en', SAMPLE['items'][0]['en'].upper()))),
            ('"<" in a word', v(it(0, 'en', 'a<b'))), ('"&" in a meaning', v(it(0, 'he', 'א&ב'))), ('a URL', v(it(0, 'en', 'http://x.y'))),
            ('a bidi override', v(it(0, 'he', 'אב‮'))), ('a zero-width space', v(it(0, 'en', 'ab​c'))),
            ('text not NFC', v(it(0, 'en', 'café'))), ('a leading space', v(it(0, 'en', ' about'))), ('a double space', v(it(0, 'en', 'dining  room'))),
            ('"ours" missing', v(lambda L: L['items'][0].pop('ours'))), ('a sentence of 121', v(it(0, 'sentence', 'a' * 121))),
            ('a title with "<"', v(lambda L: L.__setitem__('title', 'שבוע <b>')))]


async def page(b, query, hits, w=390, h=844, route=None):
    c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True)
    async def local(r):
        if not r.request.url.startswith(LOCAL):
            return await r.abort()
        hits.append(r.request.url)
        if route and await route(r):
            return
        await r.fallback()
    await c.route('**/*', local)
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body='window.API_URL="";'))
    await c.add_init_script("try{if(!sessionStorage.getItem('__s')){sessionStorage.setItem('__s','1');localStorage.setItem('wi_world',JSON.stringify({v:1,p:{local:{av:'girl-braids',en:130}}}))}}catch(e){}")
    await c.add_init_script(P.SPEECH_OK); await c.add_init_script(P.clip_stub('ok'))
    pg = P.csp_wait(await c.new_page()); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(LOCAL + 'index.html' + query + '#title'); await pg.wait_for_selector('.scr', timeout=15000); await pg.wait_for_timeout(800)
    return c, pg, errs


async def until(pg, expr, ms=8000):
    for _ in range(ms // 100):   # a polled wait (the page's CSP refuses wait_for_function's string)
        if await pg.evaluate(expr): return True
        await pg.wait_for_timeout(100)
    return False


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])

            # ---- the checker
            hits = []
            c, pg, errs = await page(b, '?ds=1', hits)
            ok = await pg.evaluate("L=>import('./js/content.js').then(C=>C.levelOk(L))", SAMPLE)
            check('the checker: the sample level passes', ok is True)
            for label, L in broken():
                check(f'the checker: rejected, {label}', await pg.evaluate("L=>import('./js/content.js').then(C=>C.levelOk(L))", L) is False)
            fx = os.path.join(ROOT, 'content/fixtures')
            one = dict(SAMPLE, items=[dict(i, he='מילה') for i in SAMPLE['items']])
            m = await pg.evaluate("L=>import('./js/content.js').then(C=>[C.levelOk(L),C.playable(L)])", one)
            check('a good level with fewer than four different meanings: good for the format, not playable on the slingshot', m == [True, False], m)
            for kind, want in (('good', True), ('bad', False)):
                d = os.path.join(fx, kind)
                for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                    if f.startswith('json__dup_'):
                        continue   # a key twice in one object: JSON.parse keeps the last, so only the builder and the database can see it
                    raw = open(os.path.join(d, f), encoding='utf-8', newline='').read()   # the file's own text: its size, a BOM, NaN
                    got = await pg.evaluate("t=>import('./js/content.js').then(C=>C.levelOk(C.parse(t)))", raw)
                    check(f'the backend\'s fixture {kind}/{f}: the client agrees (its text parsed as the game parses it)', got is want)
            await c.close()

            # ---- without the switch
            hits = []
            c, pg, errs = await page(b, '?ds=1&hub=1', hits)
            await pg.wait_for_selector('.scr.hub', timeout=10000); await pg.wait_for_timeout(800)
            await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map', timeout=8000)
            await pg.evaluate("location.hash='cplay/lvl_unit1_school'"); await pg.wait_for_timeout(1200)
            got = [x for x in hits if '/js/content.js' in x or '/content/' in x]
            check('without the switch: js/content.js and content/ never fetched; #cplay/... is the home screen; no week card',
                  not got and await pg.locator('.scr.hub').count() == 1 and await pg.locator('.hub__card--week').count() == 0 and not errs, (got, errs[:2]))
            await c.close()

            # ---- the card keeps the screen's side gutter, at the narrowest phone too (review of #239: it reached 355 of 360)
            for w, h in ((360, 740), (390, 844)):
                c, pg, errs = await page(b, '?ds=1&hub=1&content=1', [], w, h)
                await until(pg, "!!document.querySelector('.hub__card--week')"); await pg.wait_for_timeout(300)
                r = await pg.evaluate("(()=>{const r=document.querySelector('.hub__card--week').getBoundingClientRect();return [Math.round(r.left),Math.round(r.right)]})()")
                check(f'at {w}: the week card stays 16 px or more from both edges', r[0] >= 16 and r[1] <= w - 16, r)
                await c.close()

            # ---- with the switch: the card, the level, the result, the history, the cache
            hits = []
            c, pg, errs = await page(b, '?ds=1&hub=1&content=1', hits)
            await until(pg, "!!document.querySelector('.hub__card--week')")
            m = await pg.evaluate("(()=>{const k=document.querySelector('.hub__card--week'),s=k&&k.querySelector('small');return k&&{b:k.querySelector('b').textContent,s:s.textContent,kids:s.children.length,to:k.dataset.hubTo}})()")
            check('the hub: "המילים של השבוע" with the level\'s title, set as text (no element made from it), leading to the level',
                  m and m['b'] == 'המילים של השבוע' and m['s'] == SAMPLE['title'] and m['kids'] == 0 and m['to'] == 'cplay/lvl_unit1_school', m)
            attrs = await pg.evaluate("t=>[...document.querySelectorAll('*')].flatMap(e=>[...e.attributes].filter(a=>a.value.includes(t)).map(a=>e.tagName+'@'+a.name))", SAMPLE['title'])
            check('the level\'s title is in no attribute (title, aria-label, alt, data-*)', attrs == [], attrs)
            if SHOTS:
                os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, 'content-hub.png'))
            await pg.locator('.hub__card--week').tap(); await P.lv(pg, 'sling'); await pg.wait_for_timeout(900)
            ens, hes = {i['en'] for i in SAMPLE['items']}, {i['he'] for i in SAMPLE['items']}
            m = await pg.evaluate("(()=>{const g=window.__lv.g;return {sign:document.getElementById('tg')&&document.getElementById('tg').textContent,b:g.bub.map(x=>x.w.en)}})()")
            check('the slingshot: the sign is one of the level\'s meanings, every balloon one of its words', m['sign'] in hes and all(e in ens for e in m['b']), m)
            lk = await pg.evaluate("[!!document.querySelector('link[href=\"css/ds-levels.css\"]'),document.getElementById('stage').dataset.scr,getComputedStyle(document.querySelector('.hud [data-a=quit] .rb')).borderRadius]")
            check('the slingshot in the levels\' new look (css/ds-levels.css, the round back)', lk == [True, 'play', '50%'], lk)
            if SHOTS: await pg.screenshot(path=os.path.join(SHOTS, 'content-sling.png'))
            before = len([x for x in hits if '/assets/voice/' in x or x.endswith('.mp3')])
            done = await P.play_sling(pg)
            await pg.wait_for_timeout(800)
            m = await pg.evaluate("(()=>{const r=document.querySelector('.result .ribbon span');return {t:r&&r.textContent,kids:r&&r.children.length}})()")
            check('played to its result; its title is the level\'s, as text', done and m['t'] == SAMPLE['title'] and m['kids'] == 0, m)
            voice = [x for x in hits if '/assets/voice/' in x or x.endswith('.mp3')]
            check('nothing spoken for the level\'s words: no voice clip asked for during the level', len(voice) == before, voice[before:][:3])
            rec = await pg.evaluate("JSON.parse(localStorage.getItem('aam-unit1-v1')||'{}')")
            played = [e for e in ens if e in (rec.get('w') or {}) or e in (rec.get('st') or {})]
            check('the answers are in the progress record under the level\'s English words (w:<en>, as a unit\'s words)', len(played) >= 4, played)
            keys = await pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('wi_lv:'))")
            check('the level is kept on the device by id@version', keys == ['wi_lv:lvl_unit1_school@1'], keys)
            n1 = len([x for x in hits if '/content/levels/' in x])
            await pg.evaluate("location.hash=''"); await pg.wait_for_selector('.scr.hub', timeout=8000)
            await until(pg, "!!document.querySelector('.hub__card--week')"); await pg.locator('.hub__card--week').tap(); await P.lv(pg, 'sling')
            check('a second play takes the kept level (the level file not fetched again)', len([x for x in hits if '/content/levels/' in x]) == n1 == 1, n1)
            check('with the switch: no page error', not errs, errs[:3])
            await c.close()

            # ---- a level that fails the checker is never shown
            bad = json.loads(json.dumps(SAMPLE)); bad['items'][0]['he'] = 'א<ב'
            async def serve_bad(r):
                if '/content/levels/' in r.request.url:
                    await r.fulfill(content_type='application/json', body=json.dumps(bad, ensure_ascii=False)); return True
                return False
            hits = []
            c, pg, errs = await page(b, '?ds=1&hub=1&content=1', hits, route=serve_bad)
            await until(pg, "!!document.querySelector('.hub__card--week')"); await pg.locator('.hub__card--week').tap(); await pg.wait_for_timeout(1500)
            check('a level that fails the checker: never shown, the tap leads home, no page error',
                  await pg.locator('.scr.hub').count() == 1 and await pg.evaluate("!window.__lv||!document.querySelector('.lv')") and not errs, errs[:2])
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
