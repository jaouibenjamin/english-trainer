#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The learning history written by the real levels (js/hist.js, docs/features/hist.md): python3 tests/hist_play.py

With the device switch ?hist=1, in the browser and without a backend, every answer of every level writes exactly one
history update, under a content key (never a name):
  - words (the island's sling and listen levels): one per word, the same answers state.js counts in S.st;
  - Fraction Bay (pizza, sling, exam sheet of island 1): one per exercise under m:<skill>; a wrong first answer that is a
    known slip adds its tag (mx), the balloon's own tag; a wrong answer that is no known slip adds none;
  - the mock exam: one per question of the paper under x:<item>, the wrong ones counted.
  (Beach Run: tests/run.py, its new-look run has the switch on.)
Without the switch a level writes no history and the address keeps nothing of it. A js/hist.js that throws at every
call never stops a level (the answer, the points, the save go on), and one that failed to load is asked for again. Each check compares the history
before and after the level, so the levels' own rules (stars, points) are not what is measured here."""
import asyncio, importlib.util, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, new_page, play_level, lv, fails
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))


def suite(name, file):   # another suite's helpers, under a name that hides no module of Python's own (tests/math.py)
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


MS = suite('math_suite', 'math.py')
MK = suite('mock_suite', 'mock.py')

# what the history holds, by subject: items, answers (n) and wrong answers, and the mistake tags' counts
THROWS = ("window.__histThrew=0;const t=()=>{window.__histThrew++;throw new Error('hist test: throws')};"
          "export const recordHist=t,migrateHist=t,pruneHist=t,fitHist=t,mergeHist=t,dayNo=t;")
SUMS = """(()=>{const h=__game.S().h,o={};if(!h)return null;for(const [k,e] of Object.entries(h.i||{})){const s=k.split(':')[0];o[s]=o[s]||{items:0,n:0,wrong:0};
 o[s].items++;o[s].n+=e[5];o[s].wrong+=e[6]}o.mx=Object.values(h.mx||{}).reduce((a,t)=>a+t[0],0);
 const st=__game.S().st;o.st=Object.values(st).reduce((a,t)=>[a[0]+(+t[0]||0),a[1]+(+t[1]||0)],[0,0]);return o})()"""


async def history_on(pg):
    try:
        await pg.wait_for_function('!!__game.S().h', timeout=8000); return True
    except Exception:
        return False


def diff(a, b, s, f):
    return (b.get(s) or {}).get(f, 0) - (a.get(s) or {}).get(f, 0)


async def main():
    procs = P.start_servers()
    errs = []
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            c, pg = await new_page(b, 390, 844, errs=errs)
            await pg.goto(P.BASE + '?hist=1'); await pg.wait_for_selector('.title .btn')
            await pg.wait_for_function('!!__game.S().h', timeout=10000)
            check('the switch: the device has a history, the address no longer has ?hist', await pg.evaluate("!!__game.S().h&&!location.search.includes('hist')"))
            await pg.click('.title .btn', force=True); await pg.wait_for_selector('.map .isl')
            # ---- words ----
            for typ in ('sling', 'listen'):
                a = await pg.evaluate(SUMS)
                await play_level(pg, 1, typ, wrong_first=True)
                z = await pg.evaluate(SUMS)
                answers, wrong = z['st'][0] - a['st'][0], z['st'][1] - a['st'][1]
                check(f'island 1 {typ}: one history update per word answered, under w: ({answers} words, {wrong} wrong first)',
                      answers > 0 and diff(a, z, 'w', 'n') == answers and diff(a, z, 'w', 'wrong') == wrong and wrong >= 1, [a.get('w'), z.get('w'), answers, wrong])
            # ---- Fraction Bay, island 1 ----
            for typ, count in (('pizza', 4), ('sheet', 6)):
                a = await pg.evaluate(SUMS)
                await MS.level(pg, 1, typ, None, wrong_first=True)
                z = await pg.evaluate(SUMS)
                check(f'Fraction Bay 1 {typ}: one history update per exercise, under m:<skill> ({count})', diff(a, z, 'm', 'n') == count and diff(a, z, 'm', 'wrong') >= 1, [a.get('m'), z.get('m')])
            # the sling: the first wrong balloon is one with a known slip when the round has one, so its tag must be counted
            a = await pg.evaluate(SUMS)
            await pg.evaluate("location.hash='mplay/1/sling'"); await lv(pg, 'sling')
            await pg.wait_for_function('__lv.g.bub.length>0')
            tag = await pg.evaluate("(()=>{const g=__lv.g;g.bub.sort((x,y)=>(y.w.tag&&!y.ok?1:0)-(x.w.tag&&!x.ok?1:0));const b=g.bub.find(b=>!b.ok&&!b.bad);return b&&b.w.tag||''})()")
            ok = await P.play_sling(pg, wrong_first=True)
            z = await pg.evaluate(SUMS)
            check('Fraction Bay 1 sling: played to the result screen', ok)
            check(f'Fraction Bay 1 sling: one update per exercise (6); the first wrong balloon\'s tag ({tag or "none"}) counted once', diff(a, z, 'm', 'n') == 6 and z['mx'] - a['mx'] == (1 if tag else 0), [a, z, tag])
            keys = await pg.evaluate("Object.keys(__game.S().h.i)")
            check('every history key is a content key: w:<word>, m:<skill> (the 14 skills), x:<item>', all(k.split(':')[0] in ('w', 'm', 'x') for k in keys)
                  and all(k[2:] in ('m2i', 'i2m') or k[2:].startswith(('add-', 'sub-')) for k in keys if k.startswith('m:')), keys)
            # ---- the mock exam ----
            a = await pg.evaluate(SUMS)
            await pg.evaluate("location.hash='mockrun'"); await pg.wait_for_selector('.xstation')
            n = await MK.exam(pg, wrong_skill='grammar')
            z = await pg.evaluate(SUMS)
            miss = len(await pg.evaluate("__game.S().x.tries.at(-1).miss"))
            check(f'the mock exam: one history update per question, under x: ({n} questions, {miss} wrong)', n == 20 and diff(a, z, 'x', 'n') == 20 and diff(a, z, 'x', 'wrong') == miss and miss >= 1, [a.get('x'), z.get('x'), miss])
            await c.close()
            # ---- a js/hist.js that throws at every call: the levels play on (review of #199, S2) ----
            c, pg = await new_page(b, 390, 844, errs=errs)
            await pg.route('**/js/hist.js', lambda r: r.fulfill(content_type='text/javascript', body=THROWS))
            await pg.goto(P.BASE + '?hist=1'); await pg.wait_for_selector('.title .btn')
            await pg.wait_for_function('__histThrew>0', timeout=10000)
            await pg.click('.title .btn', force=True); await pg.wait_for_selector('.map .isl')
            await play_level(pg, 1, 'sling')
            await MS.level(pg, 1, 'sheet', None)
            await pg.evaluate("location.hash='mockrun'"); await pg.wait_for_selector('.xstation')
            n = await MK.exam(pg)
            got = await pg.evaluate("({threw:__histThrew,h:'h' in __game.S(),saved:!!localStorage.getItem('aam-unit1-v1')})")
            check('a history module that throws at every call: a word level, an exam sheet and a mock paper play to the end, the record is saved',
                  n == 20 and got['threw'] > 20 and got['saved'], [n, got])
            await c.close()
            # ---- js/hist.js failed to load at the start: the next answer asks for it again ----
            c, pg = await new_page(b, 390, 844, errs=(own := []))
            tries = []
            async def once(r):
                tries.append(1)
                await (r.abort() if len(tries) == 1 else r.continue_())
            await pg.route('**/js/hist.js', once)
            await pg.goto(P.BASE + '?hist=1'); await pg.wait_for_selector('.title .btn'); await pg.wait_for_timeout(500)
            await pg.click('.title .btn', force=True); await pg.wait_for_selector('.map .isl')
            await play_level(pg, 1, 'sling')
            late = await pg.evaluate("!!__game.S().h")
            check(f'js/hist.js failed at the start: the answers ask for it again ({len(tries)} requests), the level plays on', len(tries) >= 2, [len(tries), late])
            errs.extend(e for e in own if 'hist.js' not in e)
            await c.close()
            # ---- the switch reader when the browser refuses storage or the address (review of #204) ----
            c, pg = await new_page(b, 390, 844, errs=(own2 := []))
            await pg.add_init_script("for(const m of['getItem','setItem','removeItem'])Storage.prototype[m]=function(){throw new Error('storage off')}")
            await pg.goto(P.BASE + '?hist=1&x=y'); await pg.wait_for_selector('.title .btn')
            got = await pg.evaluate("location.search")
            on = await history_on(pg)
            check('storage refused: ?hist=1 still leaves the address and still switches the history on for this visit', got == '?x=y' and on, [got, on])
            await c.close()
            c, pg = await new_page(b, 390, 844, errs=(own3 := []))
            await pg.add_init_script("localStorage.setItem('wi_hist','1');history.replaceState=function(){throw new Error('address off')}")
            await pg.goto(P.BASE + '?hist=x'); await pg.wait_for_selector('.title .btn')
            on = await history_on(pg)
            check('the address refused: a stored switch still switches the history on', on)
            await c.close()
            errs.extend(e for e in own2 + own3 if 'pageerror' in e)
            # ---- without the switch ----
            c, pg = await new_page(b, 390, 844, errs=errs)
            await pg.goto(P.BASE); await pg.wait_for_selector('.title .btn')
            await pg.click('.title .btn', force=True); await pg.wait_for_selector('.map .isl')
            await play_level(pg, 1, 'sling', wrong_first=True)
            await MS.level(pg, 1, 'pizza', None)
            got = await pg.evaluate("({h:'h' in __game.S(),sw:localStorage.getItem('wi_hist'),rec:'h' in JSON.parse(localStorage.getItem('aam-unit1-v1')||'{}')})")
            check('without the switch: a word level and a Fraction Bay level write no history, on the device or in memory', got == {'h': False, 'sw': None, 'rec': False}, got)
            await c.close()
            await b.close()
    finally:
        for p in procs: p.terminate()
    check('no page errors, console errors or failed requests', not errs, errs[:6])
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
