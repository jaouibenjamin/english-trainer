#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The screens behind the hub in the new look (docs/UI_AUDIT.md, steps 2 and on), behind ?ds=1.

    python3 tests/ds_screens.py [--quick]

In Chrome, on this checkout's own server, every other address refused:
  - the collection (אוסף) at night (row 6): the night sea behind it, the "next ball" note in a gold-edged plate, the balls
    as dark-glass circles, a gold ring when earned, the locked grey when not, a light-gold socket for the one in the slingshot;
    at 360x740, 360x800, 390x844, 412x915 and 430x932 every ball is on the screen, none over another, each 44 px or more;
    choosing an earned ball still works;
  - without the flag the collection is the old light paper, as before;
  - the slingshot at night (row 5; Fraction Bay's and the English one): the night beach (docs/UI_AUDIT.md part 2), the
    question sign a glossy gold-edged plate, the tip a gold-edged plate; while aiming, the dots are cream with a dark ring
    (they stay readable on the darker sky); without the flag the daytime beach and the dark dots, as before;
  - the English map (row 2): the islands' labels as slanted plates, the current one in gold; with the hub too (?hub=1)
    the shared header (the round back to the hub at the right, "אנגלית" in the plate, the stars chip at the left, none of
    them over another, at 360 and 430 wide), no collection or settings buttons and no dock (the hub has them); with the
    new look but no hub the map keeps its buttons and dock; the "here now" badge centred on the current island's plate
    and whole on the screen at 360x740, 360x800, 390x844, 412x915 and 430x932; without the flag no title is drawn;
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
            check('the balls are round; an earned one has a gold ring, the chosen one a light-gold socket (the prizes, docs/UI_AUDIT.md part 2), a locked one the locked grey; their names in white',
                  all(x['round'] == '50%' for x in m['balls']) and len(earned) >= 2 and all(x['ring'] == ('rgb(255, 229, 138)' if x['sel'] else 'rgb(255, 210, 63)') for x in earned)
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
            # ---- the slingshot at night (it was a dusk tint until the night pictures of docs/UI_AUDIT.md part 2)
            ARCS = "window.__arcs=[];const A=CanvasRenderingContext2D.prototype.arc;CanvasRenderingContext2D.prototype.arc=function(x,y,r,...z){if(r<=4.5)__arcs.push(String(this.fillStyle).toLowerCase());return A.call(this,x,y,r,...z)}"
            for q, ds in (('?ds=1', True), ('?ds=0', False)):
                for lv in ('mplay/1/sling', 'play/1/sling'):
                    c2 = await b.new_context(viewport={'width': 390, 'height': 844})
                    await c2.route('**/*', lambda r: r.fallback() if r.request.url.startswith(LOCAL) else r.abort())
                    await c2.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body='window.API_URL="";'))
                    await c2.add_init_script(ARCS)
                    pg2 = await c2.new_page(); e2 = []; pg2.on('pageerror', lambda e: e2.append(str(e)))
                    await pg2.goto(PAGE + q + '#' + lv); await pg2.wait_for_selector('.lv.sling .sign.prompt', timeout=10000); await pg2.wait_for_timeout(1500)
                    m = await pg2.evaluate("(()=>{const a=getComputedStyle(document.querySelector('#bg .bgl.on')),s=getComputedStyle(document.querySelector('.lv.sling .sign.prompt'));return {tint:a.backgroundImage,sign:s.borderTopColor}})()")
                    await pg2.mouse.move(195, 700); await pg2.mouse.down(); await pg2.mouse.move(220, 795, steps=8); await pg2.wait_for_timeout(250)
                    dots = await pg2.evaluate("[...new Set(__arcs)]"); await pg2.mouse.up()
                    if ds:
                        check(f'{lv} at night: the night beach (assets/al/bg/level-sling*, docs/UI_AUDIT.md part 2), the sign a gold-edged plate, the aim dots cream', '/assets/al/bg/level-sling' in m['tint'] and m['sign'] == 'rgb(255, 210, 63)' and '#fff4de' in dots and not e2, (m, dots, e2[:2]))
                    else:
                        check(f'{lv} without the flag: the daytime beach and the dark aim dots, as before', '/assets/bg/sling' in m['tint'] and '#fff4de' not in dots and dots and not e2, (m, dots, e2[:2]))
                    await c2.close()
            # ---- the English map
            MAP = """(()=>{const v=e=>e&&getComputedStyle(e).display!=='none'&&e.getBoundingClientRect().width>0,r=e=>{const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width,h:b.height}};
             const t=document.querySelector('.map .mapttl'),p=document.querySelector('.map .subjpill'),c=document.querySelector('.map .sign.total b'),cur=document.querySelector('.map .isl.cur .tag');
             return {title:v(t)?t.textContent:null,tb:v(t)?r(t):null,pb:r(p),pr:getComputedStyle(p).borderRadius,cb:r(c),mb:[...document.querySelectorAll('.map .maphead .mb')].some(v),dock:v(document.querySelector('.wd')),
              skew:getComputedStyle(document.querySelector('.map .isl .tag')).transform,cur:cur&&getComputedStyle(cur).backgroundImage,W:innerWidth,el:!!t}})()"""
            def apart(a, b2): return a['r'] <= b2['l'] + 1 or b2['r'] <= a['l'] + 1
            for w, h in ((360, 740), (430, 932)):
                c, pg, errs = await page(b, query='?ds=1&hub=1', w=w, h=h)
                await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map .isl', timeout=8000); await pg.wait_for_timeout(1500)
                m = await pg.evaluate(MAP)
                ok = m['title'] == 'אנגלית' and m['pr'] == '50%' and m['pb']['w'] == 48 and m['W'] - m['pb']['r'] <= 24 and m['cb']['l'] < m['W'] / 3 \
                    and apart(m['tb'], m['cb']) and apart(m['tb'], m['pb']) and not m['mb'] and not m['dock']
                check(f'{w}x{h} the map with the hub: the round back at the right, "אנגלית" in the plate, the stars chip at the left, none over another; no buttons, no dock', ok, m)
                check(f'{w}x{h} the map: the islands\' labels slanted, the current one gold', m['skew'].startswith('matrix(1, 0, -0.21') and 'linear-gradient' in (m['cur'] or ''), (m['skew'], m['cur']))
                if w == 360:
                    await pg.locator('.map .subjpill').click(); await pg.wait_for_selector('.scr.hub', timeout=8000)
                    check('the map\'s round back: to the hub', await pg.locator('.scr.hub').count() == 1)
                check(f'{w}x{h} the map: no page error', not errs, errs[:2])
                await c.close()
            # Fraction Bay's map keeps its own header and back (the English map's header rules are for the English map only)
            c, pg, errs = await page(b, query='?ds=1&hub=1')
            await pg.evaluate("location.hash='math'"); await pg.wait_for_selector('.scr.mmap', timeout=8000); await pg.wait_for_timeout(800)
            check('with the hub, Fraction Bay\'s map keeps its back to the hub (its header untouched by the English map\'s)', await pg.locator('.mmap .maphead [data-to=""]').first.is_visible())
            await c.close()
            # Fraction Bay's map with the hub: the shared header too (docs/UI_AUDIT.md part 2 item 5); help on the night sea, on glass
            FB = """(()=>{const r=e=>{const b=e.getBoundingClientRect();return {l:b.left,t:b.top,r:b.right,b:b.bottom,w:b.width}},q=s=>document.querySelector(s);
              const bk=q('.mmap .maphead [data-to=""] .rb'),t=q('.mmap .mtitle'),c=q('.mmap .maphead .sign.total b');
              return {bk:r(bk),round:getComputedStyle(bk).borderRadius,t:r(t),skew:getComputedStyle(t).transform,c:r(c),W:innerWidth,board:!!(q('.mmap .maphead .tr')&&q('.mmap .maphead .tr').offsetWidth)}})()"""
            for w, h in ((360, 740), (430, 932)):
                c, pg, errs = await page(b, query='?ds=1&hub=1', w=w, h=h)
                await pg.evaluate("location.hash='math'"); await pg.wait_for_selector('.scr.mmap', timeout=8000); await pg.wait_for_timeout(800)
                m = await pg.evaluate(FB)
                apart = lambda x, y: x['r'] <= y['l'] or y['r'] <= x['l']
                check(f'{w}x{h} Fraction Bay\'s map with the hub: a 48 px round back at the right, "מפרץ השברים" in the slanted plate, the stars chip at the left, none over another, no board button',
                      round(m['bk']['w']) == 48 and m['round'] == '50%' and m['W'] - m['bk']['r'] <= 24 and m['skew'].startswith('matrix(1, 0, -0.21') and m['c']['l'] <= 24
                      and apart(m['bk'], m['t']) and apart(m['t'], m['c']) and not m['board'], m)
                if w == 360:
                    await pg.evaluate("location.hash='help'"); await pg.wait_for_selector('.scr.help .hrow', timeout=8000); await pg.wait_for_timeout(600)
                    m = await pg.evaluate("[getComputedStyle(document.querySelector('#bg .bgl.on')).backgroundImage,getComputedStyle(document.querySelector('.help .hrow')).backgroundColor]")
                    check('help at night: the night sea behind it, each row on dark glass', '/assets/al/bg/sea.' in m[0] and m[1] == 'rgba(17, 41, 90, 0.9)', m)
                    await pg.evaluate("import('./js/ui.js').then(u=>u.toast('בדיקה',4000))"); await pg.wait_for_timeout(300)
                    m = await pg.evaluate("getComputedStyle(document.querySelector('#toast .toastin')).borderTopColor")
                    check('the toast on any screen in the new look: the gold-edged dark plate', m == 'rgb(255, 210, 63)', m)
                check(f'{w}x{h} Fraction Bay\'s map and help: no page error', not errs, errs[:2])
                await c.close()
            # without the flag: Fraction Bay's map, help and the toast as before
            c, pg, errs = await page(b, query='?ds=0')
            await pg.evaluate("location.hash='math'"); await pg.wait_for_selector('.scr.mmap', timeout=8000); await pg.wait_for_timeout(600)
            m = await pg.evaluate("[getComputedStyle(document.querySelector('.mmap .mtitle')).transform,getComputedStyle(document.querySelector('.mmap .maphead [data-to=\"\"] small')).position,document.documentElement.classList.contains('wi-hub')]")
            check('without the flag: Fraction Bay\'s map header as before (the title box not slanted, "מקצועות" written under its button)', '-0.21' not in m[0] and m[1] != 'absolute' and not m[2], m)
            await pg.evaluate("location.hash='help'"); await pg.wait_for_selector('.scr.help .hrow', timeout=8000); await pg.wait_for_timeout(600)
            m = await pg.evaluate("[getComputedStyle(document.querySelector('#bg .bgl.on')).backgroundImage,getComputedStyle(document.querySelector('.help .hrow')).backgroundColor]")
            check('without the flag: help on the light paper as before (no night sea, no dark glass)', '/assets/al/' not in m[0] and m[1] != 'rgba(17, 41, 90, 0.9)', m)
            await pg.evaluate("import('./js/ui.js').then(u=>u.toast('בדיקה',4000))"); await pg.wait_for_timeout(300)
            m = await pg.evaluate("getComputedStyle(document.querySelector('#toast .toastin')).borderTopColor")
            check('without the flag: the toast as before (no gold edge)', m != 'rgb(255, 210, 63)', m)
            check('without the flag: no page error', not errs, errs[:2])
            await c.close()
            c, pg, errs = await page(b, query='?ds=1&hub=0')
            await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map .isl', timeout=8000); await pg.wait_for_timeout(1500)
            m = await pg.evaluate(MAP)
            check('the map with the new look but no hub: its buttons and its dock stay, no title plate', m['mb'] and m['dock'] and m['title'] is None, m)
            await c.close()
            # the "here now" badge over the current island's plate: centred on the plate's slanted middle line (the plate is
            # skewed -12deg about its centre, so its middle above the centre lies tan(12deg) x the height further right), and
            # whole on the screen, at every size
            HB = "(()=>{const h=document.querySelector('.map .isl.cur .tag .hb'),t=h&&h.parentElement;if(!h)return null;const a=h.getBoundingClientRect(),b=t.getBoundingClientRect();const k=Math.tan(12*Math.PI/180)*((b.top+b.bottom)/2-(a.top+a.bottom)/2);return {d:Math.round((a.left+a.right)/2-(b.left+b.right)/2-k),l:Math.round(a.left),r:Math.round(a.right),W:innerWidth,txt:h.textContent}})()"
            for w, h in ((360, 740), (360, 800), (390, 844), (412, 915), (430, 932)):
                c, pg, errs = await page(b, w=w, h=h)
                await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map .isl.cur .hb', timeout=8000); await pg.wait_for_timeout(800)
                m = await pg.evaluate(HB)
                check(f'{w}x{h} the map: the "here now" badge centred on its slanted plate (within 2 px), whole on the screen', m and abs(m['d']) <= 2 and m['l'] >= 0 and m['r'] <= m['W'], m)
                await c.close()
            c, pg, errs = await page(b, query='?ds=0')
            await pg.evaluate("location.hash='map'"); await pg.wait_for_selector('.scr.map .isl', timeout=8000)
            check('the map without the flag: no title element at all (the markup as before)', not (await pg.evaluate(MAP))['el'])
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
