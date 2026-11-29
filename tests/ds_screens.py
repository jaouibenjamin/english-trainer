#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The screens behind the hub in the new look (docs/UI_AUDIT.md, steps 2 and on), behind ?ds=1.

    python3 tests/ds_screens.py [--quick]

In Chrome, on this checkout's own server, every other address refused:
  - the collection (אוסף) at night (row 6): the night sea behind it, the "next ball" note in a gold-edged plate, the balls
    as dark-glass circles, a gold ring when earned, the locked grey when not, an aqua ring on the one in the slingshot;
    at 360x740, 360x800, 390x844, 412x915 and 430x932 every ball is on the screen, none over another, each 44 px or more;
    choosing an earned ball still works;
  - without the flag the collection is the old light paper, as before;
  - Beach Run's menu (row 7): the speed choices as the hub's slanted tiles with upright words, the chosen one gold, a tap
    changes the choice; "חזרה למשחק" as the round back at the top right (its words its name), leading to the game;
    without the flag, the old buttons and the pale pill."""
import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from playwright.async_api import async_playwright

PAGE = f'http://127.0.0.1:{P.PORT}/index.html'
LOCAL = f'http://127.0.0.1:{P.PORT}/'
QUICK = '--quick' in sys.argv
SIZES = [(390, 844), (360, 740)] if QUICK else [(360, 740), (360, 800), (390, 844), (412, 915), (430, 932)]
# a pupil with 6 stars on this device (the first two balls earned), the second one in the slingshot
STATE = "localStorage.setItem('aam-unit1-v1',JSON.stringify({g:{ball:1,st:{'1-sling':3,'1-listen':3}}}))"


async def page(b, query='?ds=1', w=390, h=844):
    c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True)
    await c.route('**/*', lambda r: r.fallback() if r.request.url.startswith(LOCAL) else r.abort())
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body='window.API_URL="";'))
    await c.add_init_script("try{if(!sessionStorage.getItem('__set')){sessionStorage.setItem('__set','1');" + STATE + "}}catch(e){}")
    pg = await c.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(PAGE + query + '#collection'); await pg.wait_for_selector('.scr.coll .ball', timeout=10000); await pg.wait_for_timeout(700)
    return c, pg, errs


LOOK = """(()=>{const cs=e=>getComputedStyle(e),b=[...document.querySelectorAll('.coll .ball')],bg=document.querySelector('#bg .bgl.on');
 return {bg:bg?cs(bg).backgroundImage:'',plate:cs(document.querySelector('.coll .chero p.label')).borderTopColor,
  balls:b.map(x=>({ok:!x.classList.contains('locked'),sel:x.classList.contains('sel'),ring:cs(x).borderTopColor,round:cs(x).borderTopLeftRadius,text:cs(x.querySelector('b')).color}))}})()"""
BOX = """(()=>{const b=[...document.querySelectorAll('.coll .ball')].map(e=>{const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height}});return {W:innerWidth,H:innerHeight,b}})()"""


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])
            c, pg, errs = await page(b)
            m = await pg.evaluate(LOOK)
            earned = [x for x in m['balls'] if x['ok']]
            check('the collection at night: the night sea behind it', '/assets/al/bg/sea.' in m['bg'], m['bg'])
            check('the "next ball" note in a gold-edged plate', m['plate'] == 'rgb(255, 210, 63)', m['plate'])
            check('the balls are round; an earned one has a gold ring, the chosen one an aqua ring, a locked one the locked grey; their names in white',
                  all(x['round'] == '50%' for x in m['balls']) and len(earned) >= 2 and all(x['ring'] == ('rgb(46, 230, 197)' if x['sel'] else 'rgb(255, 210, 63)') for x in earned)
                  and all(x['ring'] == 'rgb(127, 147, 181)' for x in m['balls'] if not x['ok']) and earned[0]['text'] == 'rgb(255, 255, 255)', m['balls'][:3])
            await pg.locator('.coll .ball').first.tap(); await pg.wait_for_timeout(400)
            check('choosing an earned ball still works', await pg.evaluate("document.querySelector('.coll .ball').classList.contains('sel')"))
            check('the collection: no page error', not errs, errs[:3])
            await c.close()
            for w, h in SIZES:
                c, pg, errs = await page(b, w=w, h=h)
                await pg.evaluate("document.querySelector('.scr.coll').scrollTop=0")
                m = await pg.evaluate(BOX)
                inside = all(x['l'] >= 0 and x['r'] <= m['W'] + .5 and x['b'] <= m['H'] + .5 for x in m['b'])
                big = all(x['w'] >= 44 and x['h'] >= 44 for x in m['b'])
                clash = [(i, j) for i in range(len(m['b'])) for j in range(i + 1, len(m['b'])) if m['b'][i]['l'] < m['b'][j]['r'] - 1 and m['b'][j]['l'] < m['b'][i]['r'] - 1 and m['b'][i]['t'] < m['b'][j]['b'] - 1 and m['b'][j]['t'] < m['b'][i]['b'] - 1]
                check(f'{w}x{h}: every ball on the screen, none over another, each 44 px or more', inside and big and not clash, (inside, big, clash))
                await c.close()
            # ---- Beach Run's menu (its own page; WebGL by SwiftShader, as tests/run.py)
            bg = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
            RUN = """(()=>{const t=[...document.querySelectorAll('.pace button')],a=document.querySelector('a.sm-btn[href="index.html"]'),cs=e=>getComputedStyle(e),ar=a.getBoundingClientRect();
             return {tiles:t.map(x=>({on:x.classList.contains('on'),skew:getComputedStyle(x,'::before').transform,bg:getComputedStyle(x,'::before').backgroundImage,up:cs(x).transform})),
              back:{w:Math.round(ar.width),h:Math.round(ar.height),round:cs(a).borderRadius,right:Math.round(innerWidth-ar.right),top:Math.round(ar.top),name:a.textContent.trim()}}})()"""
            for q in ('?ds=1', '?ds=0'):
                c2 = await bg.new_context(viewport={'width': 390, 'height': 844})
                await c2.route('**/*', lambda r: r.fallback() if r.request.url.startswith(LOCAL) else r.abort())
                await c2.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body='window.API_URL="";'))
                pg2 = await c2.new_page(); e2 = []; pg2.on('pageerror', lambda e: e2.append(str(e)))
                await pg2.goto(LOCAL + 'run.html' + q); await pg2.wait_for_selector('.pace button', timeout=15000); await pg2.wait_for_timeout(800)
                m = await pg2.evaluate(RUN)
                if q == '?ds=1':
                    on = [x for x in m['tiles'] if x['on']]
                    check('Beach Run\'s menu: the speed choices as slanted tiles (words upright), the chosen one gold, the others white',
                          len(on) == 1 and all(x['skew'].startswith('matrix(1, 0, -0.21') and x['up'] == 'none' for x in m['tiles'])
                          and '255, 229, 138' in on[0]['bg'] and all('255, 255, 255' in x['bg'] for x in m['tiles'] if not x['on']), m['tiles'])
                    await pg2.locator('.pace button:not(.on)').first.click(); await pg2.wait_for_timeout(300)
                    check('a tap on another speed chooses it', len([x for x in (await pg2.evaluate(RUN))['tiles'] if x['on']]) == 1 and await pg2.evaluate("document.querySelector('.pace button.on').getAttribute('aria-checked')") == 'true')
                    check('"חזרה למשחק" as the round back at the top right (named by its words)', m['back']['w'] == 48 and m['back']['h'] == 48 and m['back']['round'] == '50%' and m['back']['right'] <= 16 and m['back']['top'] <= 24 and m['back']['name'] == 'חזרה למשחק', m['back'])
                    await pg2.locator('a.sm-btn[href="index.html"]').click(); await pg2.wait_for_url(re.compile(r'/index\.html'), timeout=8000)
                    check('it leads back to the game', '/index.html' in pg2.url)
                else:
                    check('Beach Run\'s menu without the flag: the old buttons and pill, as before', all(x['skew'] == 'none' for x in m['tiles']) and m['back']['round'] != '50%' and not e2, (m, e2[:2]))
                await c2.close()
            await bg.close()

            c, pg, errs = await page(b, query='?ds=0')
            m = await pg.evaluate("[getComputedStyle(document.querySelector('.coll .ball')).borderTopLeftRadius,getComputedStyle(document.querySelector('#bg .bgl.on')).backgroundImage]")
            check('without the flag: the old light collection (its bubbles, the paper background)', m[0] != '50%' and '/assets/bg/paper' in m[1], m)
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
