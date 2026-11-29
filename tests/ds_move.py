#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""One header, one back, one move (docs/UI_AUDIT.md, step 1), behind the new look (?ds=1).

    python3 tests/ds_move.py [--quick]

In Chrome, on this checkout's own server, every other address refused:
  - the header of every screen behind the hub (settings, collection, an English island, Fraction Bay's island, the mock
    exam, the character picker, help): 64 px or more, the back a 48 px round button at the inline start (the right in
    Hebrew), an arrow and never the word alone, the title in a slanted plate (skewX -12deg), its words upright; the mock
    exam's plate on paper;
  - the move: forward, #view slides in (wi-mv, not "back"); by a back button, the subjects pill or the phone's Back, the
    other way (wi-mv-back); a 120 ms crossfade with reduced motion or the game's calm mode (wi-mv-calm); a tap right
    after a move still lands (no overlay takes it);
  - the hub (?hub=1): the tapped piece opens (hub--tap) for about 120 ms, then the move; at once with reduced motion;
  - without the flag: no class of the move is ever set, and the screens are drawn as before (the route runs as it did)."""
import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from playwright.async_api import async_playwright

PAGE = f'http://127.0.0.1:{P.PORT}/index.html'
LOCAL = f'http://127.0.0.1:{P.PORT}/'
NOAPI = 'window.API_URL="";'
SCREENS = [('settings', '.scr.settings'), ('collection', '.scr.coll'), ('island/1', '.scr.island'), ('misland/1', '.scr.island'),
           ('mock', '.scr.mockhub'), ('avatar', '.wpick'), ('help', '.scr.help')]

HEAD = """(sel)=>{const s=document.querySelector(sel),h=s&&s.querySelector('header.top,.wpick__top');if(!h)return null;
 const b=h.querySelector('header.top>.rb:first-child,.wpick__back'),t=h.querySelector('.ribbon,.wpick__h'),hr=h.getBoundingClientRect(),br=b.getBoundingClientRect(),cs=getComputedStyle(b),tt=getComputedStyle(t);
 const sp=t.querySelector('span');
 return {h:Math.round(hr.height),bw:Math.round(br.width),bh:Math.round(br.height),round:cs.borderRadius,right:Math.round(innerWidth-br.right),
  word:(b.textContent||'').trim(),fs:cs.fontSize,arrow:!!b.querySelector('svg')||getComputedStyle(b,'::before').content.includes('→'),label:b.getAttribute('aria-label')||b.textContent.trim(),
  skew:tt.transform,upright:sp?getComputedStyle(sp).transform:'(the title is its own text)',bg:tt.backgroundColor}}"""


async def page(b, query='?ds=1', motion='no-preference', init='', w=390, h=844):
    c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True, reduced_motion=motion)
    await c.route('**/*', lambda r: r.fallback() if r.request.url.startswith(LOCAL) else r.abort())
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body=NOAPI))
    # every time #view gets the move's class: its animation and direction at that moment (a 120 ms crossfade can be over
    # before a check would read it)
    await c.add_init_script("window.__mv=[];addEventListener('DOMContentLoaded',()=>new MutationObserver(()=>{const v=document.getElementById('view'),H=document.documentElement;if(v&&v.classList.contains('wi-mv'))__mv.push({anim:getComputedStyle(v).animationName,back:H.classList.contains('wi-mv-back'),calm:H.classList.contains('wi-mv-calm')})}).observe(document.documentElement,{attributes:true,subtree:true,attributeFilter:['class']}))")
    await c.add_init_script("try{if(!sessionStorage.getItem('__set')){sessionStorage.setItem('__set','1');localStorage.setItem('wi_world',JSON.stringify({v:1,p:{local:{av:'girl-braids',en:130}}}))}}catch(e){}" + init)
    pg = await c.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(PAGE + query + '#title'); await pg.wait_for_selector('.scr', timeout=10000); await pg.wait_for_timeout(400)
    return c, pg, errs


MV = "(()=>{const l=window.__mv||[],x=l[l.length-1]||{};window.__mv=[];return {mv:!!l.length,back:!!x.back,calm:!!x.calm,anim:x.anim||'none'}})()"


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])

            # ---- the header on every screen
            c, pg, errs = await page(b)
            for h, sel in SCREENS:
                await pg.evaluate(f"location.hash={json.dumps(h)}"); await pg.wait_for_selector(sel, timeout=8000); await pg.wait_for_timeout(500)
                m = await pg.evaluate(HEAD, sel)
                ok = m and m['h'] >= 64 and m['bw'] == 48 and m['bh'] == 48 and m['round'] == '50%' and m['right'] <= 64 and m['arrow'] and m['label'] == 'חזרה' \
                    and m['skew'].startswith('matrix(1, 0, -0.21') and (m['upright'] == '(the title is its own text)' or m['upright'].startswith('matrix(1, 0, 0.21'))
                check(f'#{h}: the shared header (64 px, a 48 px round back with an arrow at the right (the inline start), named "חזרה", the title in a slanted plate, its words upright)', ok, m)
                if h == 'mock':
                    check('#mock: the plate on paper (the exam stays light)', m['bg'] == 'rgb(255, 244, 222)', m['bg'])
            check('the headers: no page error', not errs, errs[:3])
            await c.close()

            # ---- the move: forward, back by a button, back by the phone, a tap right after a move
            c, pg, errs = await page(b)
            await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map', timeout=8000); await pg.wait_for_timeout(600)
            await pg.locator('.scr.map .isl.i1').click(); await pg.wait_for_selector('.scr.island', timeout=8000)
            m = await pg.evaluate(MV)
            check('forward (map → an island): the screen slides in (wi-mv, not back)', m['mv'] and not m['back'] and not m['calm'] and m['anim'] in ('wi-mv-in', 'none'), m)
            await pg.locator('.scr.island header.top>.rb').click(); await pg.wait_for_selector('.scr.map', timeout=8000)
            m = await pg.evaluate(MV)
            check('its back button: the other way (wi-mv-back)', m['mv'] and m['back'], m)
            await pg.locator('.scr.map .isl.i1').click(); await pg.wait_for_selector('.scr.island', timeout=8000)
            await pg.go_back(); await pg.wait_for_selector('.scr.map', timeout=8000)
            m = await pg.evaluate(MV)
            check('the phone\'s Back: the other way too', m['mv'] and m['back'], m)
            await pg.locator('.scr.map .isl.i1').click(); await pg.wait_for_selector('.scr.island header.top>.rb', timeout=8000)
            await pg.locator('.scr.island header.top>.rb').click(timeout=1500); await pg.wait_for_selector('.scr.map', timeout=3000)
            check('a tap right after a move lands (nothing over the screen takes it)', await pg.evaluate('location.hash') == '#map')
            await pg.wait_for_timeout(500)
            check('after the move the class goes (#view as before)', not await pg.evaluate("document.getElementById('view').classList.contains('wi-mv')"))
            # review of #192: going to the address that is already open draws it again at once; the phone's Back after it
            # still goes back (the flags of the move are reset)
            await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map', timeout=8000)
            await pg.locator('.scr.map .isl.i1').click(); await pg.wait_for_selector('.scr.island', timeout=8000); await pg.wait_for_timeout(400)
            await pg.evaluate("window.__game.go('island/1')"); await pg.wait_for_timeout(300); await pg.evaluate(MV)
            await pg.go_back(); await pg.wait_for_selector('.scr.map', timeout=8000)
            m = await pg.evaluate(MV)
            check('the same address drawn again, then the phone\'s Back: still the back move', m['mv'] and m['back'], m)
            check('the move: no page error', not errs, errs[:3])
            await c.close()

            # ---- reduced motion, calm mode: a crossfade only
            for label, kw in (('reduced motion', {'motion': 'reduce'}), ('the game\'s calm mode', {'init': "localStorage.setItem('word-islands-settings-v1',JSON.stringify({music:true,sfx:true,calm:true}))"})):
                c, pg, errs = await page(b, **kw)
                await pg.evaluate("location.hash='settings'"); await pg.wait_for_selector('.scr.settings', timeout=8000)
                m = await pg.evaluate(MV)
                check(f'{label}: a 120 ms crossfade only', m['mv'] and m['calm'] and m['anim'] in ('wi-mv-fade', 'none'), m)
                await c.close()

            # ---- the hub: the tapped piece opens, then the move
            c, pg, errs = await page(b, query='?ds=1&hub=1')
            await pg.wait_for_selector('.scr.hub .hub__go', timeout=10000); await pg.wait_for_timeout(500)
            await pg.locator('.hub__ban--en').tap()
            opened = await pg.evaluate("[!!document.querySelector('.hub__ban--en.hub--tap'),location.hash]")
            await pg.wait_for_selector('.scr.map', timeout=5000)
            check('the hub: the tapped banner opens first (hub--tap, still on the hub), then the map', opened[0] and opened[1] in ('', '#title'), opened)
            await c.close()
            c, pg, errs = await page(b, query='?ds=1&hub=1', motion='reduce')
            await pg.wait_for_selector('.scr.hub .hub__go', timeout=10000); await pg.wait_for_timeout(500)
            await pg.locator('.hub__ban--en').tap(); await pg.wait_for_timeout(60)
            check('the hub, reduced motion: the move at once (no opening)', await pg.evaluate('location.hash') == '#map')
            await c.close()

            # ---- without the flag: nothing of it
            c, pg, errs = await page(b, query='?ds=0')
            for h, sel in (('map', '.scr.map'), ('settings', '.scr.settings'), ('island/1', '.scr.island')):
                await pg.evaluate(f"location.hash={json.dumps(h)}"); await pg.wait_for_selector(sel, timeout=8000)
                m = await pg.evaluate("({v:document.getElementById('view').className,h:document.documentElement.className,ds:!!document.querySelector('link[href*=\"ds.css\"]')})")
                check(f'without the flag, #{h}: no class of the move, no new-look style sheet', 'wi-mv' not in m['v'] and 'wi-mv' not in m['h'] and not m['ds'], m)
            check('without the flag: no page error', not errs, errs[:3])
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
