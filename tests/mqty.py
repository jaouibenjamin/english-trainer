#!/usr/bin/env python3
# suite: quick=--quick   # picked up by tests/all.py
"""The quantity island of Fraction Bay (אי הכמויות, "השבר כחלק מכמות"), behind the device switch ?part=1.

    python3 tests/mqty.py              # 390x844 and 360x740
    python3 tests/mqty.py --quick      # 390x844 only
    python3 tests/mqty.py --shots DIR  # also save a PNG of every screen

Checks: the switch off shows no island, requests none of the island's files and writes nothing to storage; ?part=1 shows it,
remembers it (storage wi_part), and ?part=0 takes it away; the map has five islands that do not overlap; the hub's math
total counts the three new levels (0 / 42 instead of 0 / 33); a wrong answer explains in Hebrew (a known slip names itself), a
second wrong answer shows the worked solution and the exercise comes back later in the level with new numbers (and does not
count for the stars); stars: one miss still gives 3, a level with misses gives fewer, they are saved in S.m.st and only ever
rise; the review chips on the result screen. The generators are checked by tests/mqty_check.mjs."""
import asyncio, os, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, shot, lv, new_page, fails

QUICK = '--quick' in sys.argv
KEY = 'aam-unit1-v1'


async def type_num(pg, n):
    for ch in str(n):
        await pg.click(f'.key[data-k="{ch}"]')
    await pg.click('.key[data-k="ok"]')
    await pg.wait_for_timeout(200)


async def item(pg):
    return await pg.evaluate("(()=>{const L=window.__lv;if(!L||L.kind!=='qty'||L.g.lock)return null;const p=L.item();return p?{ans:p.ans,kind:p.kind,retry:!!p.retry,n:L.queue().length,i:L.g.i,alts:p.alts.map(a=>a.v),shown:document.querySelector('.mfb.msol')?1:0}:null})()")


async def wrong_value(it, k=0):
    """a wrong number that is not one of the known slips (so the generic hint is shown), or the k-th known slip"""
    if k < len(it['alts']):
        return it['alts'][k]
    v = it['ans'] + 7
    while v in it['alts']:
        v += 1
    return v


async def play(pg, typ, misses, tag=None, shots=()):
    """play a level: `misses` = the indexes of items (0-based, in order of appearance) to get wrong twice, others right.
    Returns (stars on the result screen, how many items were shown, how many returned)"""
    await pg.evaluate(f"location.hash='mplay/5/{typ}'")
    await lv(pg, 'qty')
    seen, back, kinds = 0, 0, []
    for _ in range(80):
        if await pg.locator('.result').count():
            break
        it = await item(pg)
        if not it:
            await pg.wait_for_timeout(120); continue
        if it['retry']:
            back += 1
            if tag: await shot(pg, f'{tag}_back')
            await type_num(pg, it['ans'])
            await pg.wait_for_timeout(1700); continue
        kinds.append(it['kind'])
        if tag and it['i'] in shots:
            await shot(pg, f'{tag}_q{it["i"]}_{it["kind"]}')
        if seen in misses:
            await type_num(pg, await wrong_value(it, 0))
            check(f'{typ}: a wrong answer is marked and explained', await pg.locator('.mfb.mbad').count() == 1 and len((await pg.locator('#fb').inner_text()).strip()) > 12, await pg.locator('#fb').inner_text())
            if tag and seen == misses[0]: await shot(pg, f'{tag}_wrong1')
            await type_num(pg, await wrong_value(it, 1))
            check(f'{typ}: a second wrong answer shows the worked solution', await pg.locator('.mfb.msol .mst').count() >= 2)
            if tag and seen == misses[0]: await shot(pg, f'{tag}_solution')
            await pg.click('.mfb .btn')
            await pg.wait_for_timeout(250)
        else:
            await type_num(pg, it['ans'])
            await pg.wait_for_timeout(1700)
        seen += 1
    check(f'{typ}: played to the result screen', await pg.locator('.result').count() == 1)
    if tag:
        await pg.wait_for_timeout(1700); await shot(pg, f'{tag}_result')
    return await pg.locator('.bs.on').count(), seen, back, kinds


async def run(b, w, h):
    t = f'q{w}x{h}'
    errs = []
    # 1. the switch off: nothing of the island, nothing written, no file of it requested
    c, pg = await new_page(b, w, h, errs=errs)
    reqs = []
    pg.on('request', lambda r: reqs.append(r.url))
    await pg.goto(P.BASE); await pg.wait_for_selector('.title .sb'); await pg.wait_for_timeout(500)
    await pg.click('.title .sb.blue', force=True); await pg.wait_for_selector('.mmap .isl'); await pg.wait_for_timeout(400)
    check(f'[{t}] switch off: four islands, total 0 / 33', await pg.locator('.isl').count() == 4 and '0 / 33' in await pg.locator('.sign.total').inner_text())
    check(f'[{t}] switch off: nothing stored for the switch', await pg.evaluate("localStorage.getItem('wi_part')") is None)
    check(f'[{t}] switch off: no file of the island requested', not any(('mqty' in u or 'mqdata' in u) for u in reqs), [u for u in reqs if 'mq' in u])
    await pg.evaluate("location.hash='misland/5'"); await pg.wait_for_timeout(400)
    check(f'[{t}] switch off: island 5 is not reachable (back to the map)', await pg.locator('.mmap .isl').count() == 4)
    await c.close()

    # 2. the switch on
    c, pg = await new_page(b, w, h, errs=errs)
    reqs = []
    pg.on('request', lambda r: reqs.append(r.url))
    await pg.goto(P.BASE + '?part=1'); await pg.wait_for_selector('.title .sb'); await pg.wait_for_timeout(500)
    check(f'[{t}] ?part=1 is remembered on the device', await pg.evaluate("localStorage.getItem('wi_part')") == '1')
    await pg.click('.title .sb.blue', force=True); await pg.wait_for_selector('.mmap .isl'); await pg.wait_for_timeout(500)
    await shot(pg, f'{t}_01_map')
    check(f'[{t}] ?part=1: five islands, the new one open, total 0 / 42', await pg.locator('.isl').count() == 5 and await pg.locator('.isl.i5.locked').count() == 0 and '0 / 42' in await pg.locator('.sign.total').inner_text())
    geo = await pg.evaluate("(()=>{const r=[...document.querySelectorAll('.isl')].map(e=>e.getBoundingClientRect()),H=innerHeight,W=innerWidth,t=document.querySelector('.mtitle').getBoundingClientRect();"
                            "let over=0;for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],b=r[j];if(a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)over++}"
                            "return {over,inside:r.every(x=>x.left>=-2&&x.right<=W+2&&x.bottom<=H+2),titleClear:r.every(x=>x.top>=t.bottom-4||x.right<t.left||x.left>t.right)}})()")
    check(f'[{t}] ?part=1: five islands do not overlap, stay on screen and below the title', geo['over'] == 0 and geo['inside'] and geo['titleClear'], geo)
    check(f'[{t}] ?part=1: nothing of the island fetched until a level is played', not any(('mqty' in u or 'mqdata' in u) for u in reqs))
    await pg.click('.isl.i5'); await pg.wait_for_selector('.lvrow'); await pg.wait_for_timeout(500)
    await shot(pg, f'{t}_02_island')
    check(f'[{t}] island 5 lists 3 levels, 0 / 9', await pg.locator('.lvrow').count() == 3 and '0 / 9' in await pg.locator('.chip').inner_text())
    await pg.reload(); await pg.wait_for_selector('.lvrow'); await pg.wait_for_timeout(300)
    check(f'[{t}] the switch survives a reload with no ?part in the address', await pg.locator('.lvrow').count() == 3)

    # 3. the levels: part of a quantity (one wrong twice), whole, word problems
    s, seen, back, kinds = await play(pg, 'qpart', [1], f'{t}_03_qpart', shots=(0, 3))
    check(f'[{t}] qpart: one missed exercise still gives 3 stars', s == 3, s)
    check(f'[{t}] qpart: six exercises, one returned with new numbers', seen == 6 and back == 1, (seen, back))
    check(f'[{t}] qpart: one part, then several parts', kinds[:3] == ['one'] * 3 and kinds[3:] == ['many'] * 3, kinds)
    s, seen, back, kinds = await play(pg, 'qwhole', [0, 2, 4], f'{t}_04_qwhole', shots=(0, 5))
    check(f'[{t}] qwhole: three missed exercises give fewer stars', s < 3 and s >= 1, s)
    check(f'[{t}] qwhole: the missed exercises came back (at most three)', back == 3, (seen, back))
    check(f'[{t}] the result lists what to review (two chips)', await pg.locator('.mrev .rv').count() == 2, await pg.locator('.xtra').inner_text())
    s, seen, back, kinds = await play(pg, 'qword', [], f'{t}_05_qword', shots=(0, 2, 4))
    check(f'[{t}] qword: a clean run gives 3 stars', s == 3, s)
    saved = await pg.evaluate(f"JSON.parse(localStorage.getItem('{KEY}')).m.st")
    check(f'[{t}] stars saved per level in S.m.st', saved.get('5-qpart') == 3 and 1 <= saved.get('5-qwhole', 0) <= 2 and saved.get('5-qword') == 3, saved)
    await pg.evaluate("location.hash='math'"); await pg.wait_for_selector('.mmap .isl'); await pg.wait_for_timeout(400)
    check(f'[{t}] the map total counts the new stars', await pg.locator('.sign.total').inner_text() == '7 / 42', await pg.locator('.sign.total').inner_text())
    # a worse run never lowers a saved star
    s, *_ = await play(pg, 'qpart', [0, 1, 2], None)
    saved = await pg.evaluate(f"JSON.parse(localStorage.getItem('{KEY}')).m.st")
    check(f'[{t}] a worse run does not lower the saved stars', saved.get('5-qpart') == 3 and s < 3, (s, saved))
    # the hint: shows the first step, and costs a star
    await pg.evaluate("location.hash='mplay/5/qword'"); await lv(pg, 'qty')
    await pg.click('[data-a=hint]'); await pg.wait_for_timeout(200)
    check(f'[{t}] the hint button shows a step', await pg.locator('.mfb.mhint .mst').count() == 1)
    await shot(pg, f'{t}_06_hint')

    # 4. ?part=0 takes it away again
    await pg.goto(P.BASE + '?part=0'); await pg.wait_for_selector('.title .sb'); await pg.wait_for_timeout(400)
    await pg.click('.title .sb.blue', force=True); await pg.wait_for_selector('.mmap .isl'); await pg.wait_for_timeout(400)
    check(f'[{t}] ?part=0: the island is gone, the saved stars are not counted but kept', await pg.locator('.isl').count() == 4 and await pg.evaluate("localStorage.getItem('wi_part')") is None
          and (await pg.evaluate(f"JSON.parse(localStorage.getItem('{KEY}')).m.st['5-qpart']")) == 3)
    check(f'[{t}] no page errors', not errs, errs[:5])
    await c.close()


async def main():
    procs = P.start_servers()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            await run(b, 390, 844)
            if not QUICK:
                await run(b, 360, 740)
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)

if __name__ == '__main__':
    asyncio.run(main())
