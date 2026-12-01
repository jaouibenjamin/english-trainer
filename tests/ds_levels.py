#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The levels at night (docs/UI_AUDIT.md part 2), behind the new look (?ds=1): js/ui.js BG/SP and css/ds-levels.css.

    python3 tests/ds_levels.py [--quick] [--shots DIR]

In Chrome, on this checkout's own server, every other address refused, 390x844 (and 360x740 in the full form):
  - every English level type (sling, listen, read, bridge) and Fraction Bay's slingshot, played to its result: the
    stage is the night picture of that level (assets/al/bg/level-*), and not one old level picture is asked for (the
    daytime beaches assets/bg/sling*, listen, read, bridge; the old crab, balloons, fork, planks, scroll);
  - the HUD: the back a 48 px round button at the right (the inline start), the hint a 48 px round button at the
    left, the words under them gone (each keeps its name for a screen reader);
  - the pieces: listen's bubbles are round glass orbs with an aqua rim; the bridge's tiles are slanted white tiles
    (the words upright); read's story is on a dark panel with a gold edge;
  - the result card: the pupil's character in the middle (assets/al/avhero/), the new Pitzi small at its corner, the
    level's picture behind it blurred;
  - css/ds-levels.css is fetched only from the island on, never on the map (the map's own first load: tests/weight.py);
  - the prizes: a level's stars that reach the next ball bring "כדור חדש!" with that ball's new picture (a status for a
    screen reader; a tap ends it); the collection shows the six new prizes, a locked one as the same picture in dark
    silhouette, the chosen one in a gold socket;
  - without the flag: css/ds-levels.css is never fetched, the levels ask for their old pictures as before, and no ball
    moment is shown."""
import asyncio, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, fails
from playwright.async_api import async_playwright

LOCAL = f'http://127.0.0.1:{P.PORT}/'
QUICK = '--quick' in sys.argv
SHOTS = sys.argv[sys.argv.index('--shots') + 1] if '--shots' in sys.argv else None
SIZES = [(390, 844)] if QUICK else [(390, 844), (360, 740)]
OLD = re.compile(r'/assets/(bg/(sling\d|listen|read|bridge)\.jpg|sp/(crab_\w+|balloon_\d|fork|plank_\d|scroll)\.webp)$')   # (the bubble pictures are also the game's round buttons elsewhere: listen's orbs are checked by their look)

LOOK = """(kind)=>{const r=e=>e&&e.getBoundingClientRect(),cs=(e,p)=>getComputedStyle(e,p);
 const bg=document.querySelector('#bg .bgl.on'),q=document.querySelector('.hud [data-a=quit] .rb'),h=document.querySelector('.hud [data-a=hint] .rb');
 const o={bg:bg?cs(bg).backgroundImage:'',quit:q&&{w:Math.round(r(q).width),round:cs(q).borderRadius,right:Math.round(innerWidth-r(q).right)},
  hint:h&&{w:Math.round(r(h).width),round:cs(h).borderRadius,left:Math.round(r(h).left)},
  words:[...document.querySelectorAll('.hud small')].filter(s=>cs(s).display!=='none').length,
  names:[...document.querySelectorAll('.hud [data-a]')].map(b=>b.getAttribute('aria-label'))};
 if(kind==='listen'){const b=document.querySelector('.bub');o.piece={round:cs(b).borderRadius,rim:cs(b).borderTopColor,img:cs(b).backgroundImage.includes('bubble_')}}
 if(kind==='bridge'){const p=document.querySelector('.bank .pl'),ci=document.querySelector('.capi'),bg=document.querySelector('#bg .bgl.on');o.piece={capi:ci?cs(ci).stroke:'(no I in this sentence)',seam:cs(bg).backgroundColor,tile:cs(p,'::after').transform,content:cs(p,'::after').content,bg:cs(p).backgroundImage,up:cs(p).transform}}
 if(kind==='read'){const s=document.querySelector('.scrollp');o.piece={bg:cs(s).backgroundImage,edge:cs(s).borderTopColor}}
 return o}"""


async def page(b, w, h, query, hits, errs, seed=''):
    c = await b.new_context(viewport={'width': w, 'height': h}, has_touch=True)
    async def local(r):
        if not r.request.url.startswith(LOCAL):
            return await r.abort()
        hits.append(r.request.url); await r.fallback()
    await c.route('**/*', local)
    await c.route('**/config.js', lambda r: r.fulfill(content_type='text/javascript', body='window.API_URL="";'))
    await c.add_init_script("try{if(!sessionStorage.getItem('__s')){sessionStorage.setItem('__s','1');localStorage.setItem('wi_world',JSON.stringify({v:1,p:{local:{av:'girl-braids',en:130}}}))}}catch(e){}")
    await c.add_init_script(P.SPEECH_OK); await c.add_init_script(P.clip_stub('ok'))
    if seed:
        await c.add_init_script("try{if(!sessionStorage.getItem('__p')){sessionStorage.setItem('__p','1');" + seed + "}}catch(e){}")
    pg = P.csp_wait(await c.new_page())
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(LOCAL + 'index.html' + query + '#map'); await pg.wait_for_selector('.scr.map', timeout=15000); await pg.wait_for_timeout(600)
    hits.clear()   # from the map on (the page's own "turn the phone" picture, index.html, is not a level's)
    return c, pg


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox'])
            for w, h in SIZES:
                tag = f'{w}x{h}'
                hits, errs = [], []
                c, pg = await page(b, w, h, '?ds=1', hits, errs)
                check(f'[{tag}] the map: css/ds-levels.css not fetched yet', not [x for x in hits if 'ds-levels.css' in x])
                for kind in ('sling', 'listen', 'read', 'bridge'):
                    await pg.evaluate(f"location.hash='play/1/{kind}'"); await P.lv(pg, kind); await pg.wait_for_timeout(900)
                    m = await pg.evaluate(LOOK, kind)
                    night = f'/assets/al/bg/level-{"sling1" if kind == "sling" else kind}.'
                    check(f'[{tag}] {kind}: the stage is the night picture of the level', night in m['bg'], m['bg'])
                    check(f'[{tag}] {kind}: the back a 48 px round button at the right, the hint a 48 px round one at the left; no words under them, each named',
                          m['quit'] and m['quit']['w'] == 48 and m['quit']['round'] == '50%' and m['quit']['right'] <= 16 and m['hint']['w'] == 48 and m['hint']['round'] == '50%' and m['hint']['left'] <= 16
                          and m['words'] == 0 and m['names'] == ['יציאה מהשלב', 'רמז'], m)
                    p = m.get('piece')
                    if kind == 'listen':
                        check(f'[{tag}] listen: the bubbles are round glass orbs with an aqua rim (no bubble picture)', p['round'] == '50%' and p['rim'] == 'rgb(46, 230, 197)' and not p['img'], p)
                    if kind == 'bridge':
                        check(f'[{tag}] bridge: the tiles are slanted white tiles, the words upright (no plank picture)', p['tile'].startswith('matrix(1, 0, -0.21') and p['bg'] == 'none' and p['up'] == 'none', p)
                        check(f'[{tag}] bridge: the drawn "I" in the tiles\' navy (not brown), and the picture\'s own top colour behind it (no seam)', p['capi'] in ('rgb(11, 30, 63)', '(no I in this sentence)') and p['seam'] == 'rgb(0, 13, 36)', p)
                    if kind == 'read':
                        check(f'[{tag}] read: the story on a dark panel with a gold edge (no parchment)', p['bg'] == 'none' and p['edge'] == 'rgb(255, 210, 63)', p)
                    if SHOTS:
                        os.makedirs(SHOTS, exist_ok=True); await pg.screenshot(path=os.path.join(SHOTS, f'lv-{kind}-{tag}.png'))
                    ok = await P.PLAYERS[kind](pg)
                    await pg.wait_for_timeout(600)
                    for _ in range(30):   # the character comes from js/avatar.js (a polled wait: the page's CSP refuses wait_for_function's string)
                        if await pg.evaluate("!!document.querySelector('.result .rhero')"): break
                        await pg.wait_for_timeout(100)
                    rs = await pg.evaluate("(()=>{const c=document.querySelector('.result .rcrab'),h=document.querySelector('.result .rhero');return {crab:c?c.src:'',corner:!!c&&c.classList.contains('rcrab--corner'),hero:h?h.src:'',blur:getComputedStyle(document.querySelector('#bg .bgl.on')).filter}})()")
                    check(f'[{tag}] {kind}: played to its result; the pupil\'s character on the card, the new Pitzi at its corner, the level behind it blurred',
                          ok and '/assets/al/pitzi/' in rs['crab'] and rs['corner'] and '/assets/al/avhero/girl-braids' in rs['hero'] and 'blur(10px)' in rs['blur'], rs)
                await pg.evaluate("location.hash='mplay/1/sling'"); await pg.wait_for_function("window.__lv&&window.__lv.math===1", timeout=15000); await pg.wait_for_timeout(900)
                m = await pg.evaluate(LOOK, 'msling')
                check(f'[{tag}] Fraction Bay\'s slingshot: a night picture and the same HUD', '/assets/al/bg/level-sling' in m['bg'] and m['quit']['w'] == 48 and m['words'] == 0, m)
                old = [x for x in hits if OLD.search(x)]
                check(f'[{tag}] not one old level picture asked for (daytime beaches, old crab, balloons, fork, planks, scroll)', not old, old[:6])
                check(f'[{tag}] css/ds-levels.css fetched once, from the island on', len([x for x in hits if 'ds-levels.css' in x]) == 1)
                check(f'[{tag}] no page error', not errs, errs[:3])
                await c.close()

            # the slingshot on the larger phones (review of #220): the balloons sit higher with the new look's shorter sign;
            # the top balloon is reached with a pull well short of the longest (the ball counts as a hit within R + its
            # radius + the hit pad), and the level is played to its result
            for w, h in ((412, 915), (430, 932)):
                hits, errs = [], []
                c, pg = await page(b, w, h, '?ds=1', hits, errs)
                await pg.evaluate("location.hash='play/1/sling'"); await P.lv(pg, 'sling'); await pg.wait_for_timeout(800)
                m = await pg.evaluate("(()=>{const L=window.__lv,g=L.geom();return {AY:g.AY,R:g.R,top:Math.min(...L.g.bub.map(b=>b.y)),K:L.K,G:L.G}})()")
                reach = m['top'] + m['R'] + 16 + 12
                need = next((p for p in range(16, 113) if (p * m['K']) ** 2 / (2 * m['G']) >= m['AY'] + p - reach), None)
                check(f'[{w}x{h}] the slingshot: the top balloon is reached with a pull of {need} px, at most 80% of the longest (112 px)', need is not None and need <= 90, m)
                check(f'[{w}x{h}] the slingshot played to its result', await P.play_sling(pg))
                check(f'[{w}x{h}] the slingshot: no page error', not errs, errs[:3])
                await c.close()

            # the prizes: a ball won by a level's stars, and the collection (docs/UI_AUDIT.md part 2)
            for q in ('?ds=1', '?ds=0'):
                hits, errs = [], []
                c, pg = await page(b, 390, 844, q, hits, errs, seed="localStorage.setItem('aam-unit1-v1',JSON.stringify({g:{st:{'1-listen':3,'1-read':1}}}))")
                await pg.evaluate("location.hash='play/1/sling'"); await P.lv(pg, 'sling'); await P.play_sling(pg)
                for _ in range(40):   # a polled wait (the page's CSP refuses wait_for_function's string)
                    if await pg.evaluate("!!document.querySelector('.bwin')"): break
                    await pg.wait_for_timeout(100)
                m = await pg.evaluate("(()=>{const o=document.querySelector('.bwin');return o&&{src:o.querySelector('.bwin__ball').src,text:o.querySelector('.bwin__plate').textContent,role:o.getAttribute('role')}})()")
                if q == '?ds=1':
                    check('a ball won (4 stars + 3 = 7, the beach ball at 5): "כדור חדש!" with its name and its new picture, as a status for a screen reader',
                          m and '/assets/al/prize/ball-1-' in m['src'] and m['text'] == 'כדור חדש!כדור ים' and m['role'] == 'status', m)
                    if SHOTS:
                        os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(700); await pg.screenshot(path=os.path.join(SHOTS, 'prize-win.png'))
                    await pg.locator('.bwin').click(); await pg.wait_for_timeout(700)
                    check('a tap ends it (and the result card is there under it)', await pg.locator('.bwin').count() == 0 and await pg.locator('.result').count() == 1)
                    await pg.evaluate("location.hash='collection'"); await pg.wait_for_selector('.coll .ball'); await pg.wait_for_timeout(600)
                    m = await pg.evaluate("[...document.querySelectorAll('.coll .ball')].map(b=>{const i=b.querySelector('.bi'),cs=getComputedStyle(i);return {src:i.src.split('/').slice(-2).join('/').slice(0,14),locked:b.classList.contains('locked'),f:cs.filter,o:cs.opacity,sel:b.classList.contains('sel'),ring:getComputedStyle(b).borderTopColor}})")
                    check('the collection: the six new prizes; a locked one is the same picture as a dark silhouette; the chosen one in a gold socket',
                          all(x['src'].startswith('prize/ball-') for x in m) and all((x['f'] == 'brightness(0)' and x['o'] == '0.4') == x['locked'] for x in m)
                          and [x['sel'] for x in m].count(True) == 1 and m[0]['ring'] == 'rgb(255, 229, 138)', m)
                    if SHOTS: await pg.screenshot(path=os.path.join(SHOTS, 'prize-collection.png'))
                else:
                    check('without the flag: no new-ball moment, and nothing of the prize art', m is None and not [x for x in hits if '/assets/al/' in x], (m, [x for x in hits if '/assets/al/' in x][:3]))
                    rs = await pg.evaluate("(()=>{const c=document.querySelector('.result .rcrab');return {hero:document.querySelectorAll('.result .rhero').length,corner:!!c&&c.classList.contains('rcrab--corner'),crab:c?c.src:'',blur:getComputedStyle(document.querySelector('#bg .bgl.on')).filter}})()")
                    check('without the flag: the result card as before (the old crab in the middle, no character, no blur)', rs['hero'] == 0 and not rs['corner'] and '/assets/sp/crab_' in rs['crab'] and rs['blur'] == 'none', rs)
                check(f'the prizes {q}: no page error', not errs, errs[:3])
                await c.close()

            # without the flag: as before
            hits, errs = [], []
            c, pg = await page(b, 390, 844, '?ds=0', hits, errs)
            for kind in ('sling', 'listen', 'bridge'):
                await pg.evaluate(f"location.hash='play/1/{kind}'"); await P.lv(pg, kind); await pg.wait_for_timeout(700)
            m = await pg.evaluate("[document.querySelector('#bg .bgl.on').style.backgroundImage,getComputedStyle(document.querySelector('.hud small')).display,getComputedStyle(document.querySelector('.bank .pl')).backgroundImage]")
            check('without the flag: the old pictures as before (the daytime bridge, the planks), the words under the buttons, no css/ds-levels.css and nothing of the new art',
                  'assets/bg/bridge.jpg' in m[0] and m[1] != 'none' and '/assets/sp/plank_' in m[2] and not [x for x in hits if 'ds-levels.css' in x or '/assets/al/' in x], (m, [x for x in hits if '/assets/al/' in x][:3]))
            check('without the flag: no page error', not errs, errs[:3])
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
