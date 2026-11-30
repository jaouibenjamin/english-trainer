#!/usr/bin/env python3
# suite: quick=--quick   # picked up by tests/all.py
"""The daily review, "החזרה של היום" (js/review.js, docs/features/review.md): python3 tests/review.py [--quick] [--shots DIR]

In the browser, without a backend, a record with a history (items due) and a chosen character:
  - the switch off (?ds=1 only): the hub's card is today's focus as before, #review is the title screen, js/review.js and
    css/review.css are never fetched;
  - ?learn=1: the hub's card is the review's, with the number of questions in its text and no badge; the session plays
    at 360x740, 360x800, 390x844, 412x915 and 430x932 (--quick: 360x740 and 390x844), with screenshots;
  - the pick: at most 10, never 3 of a kind in a row; one history update per question; points through the levels' path
    (10 right the first time, 4 right on its return); a wrong question comes back once; the end screen says "N / 10";
  - once a day: after it, the card says there is nothing today and #review goes back;
  - a session with every answer wrong still ends on the end screen;
  - the address keeps nothing of ?learn, and ?learn=1 switches the history on;
  - recall (PR-D): a word already at box 2 is asked with letter tiles (at 360x740, 390x844 and 430x932, screenshots): spelled
    with no wrong letter it climbs to box 3 (past the choice ceiling) with 10 points and the line "כתבתם בעצמכם!"; two
    wrong letters in a row make the right tile glow; a third shows "תראו לי", which writes the word and drops it 2 boxes;
    spelled with a wrong letter on the way it keeps its box, counts one wrong in the history only (the record's
    knowledge and counts of the word unchanged), and comes back; after "תראו לי" no hint line and no tile is left, in
    the help box; the clip plays only from 🔊, never when the question opens; a keyboard spells too."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
from play import check, new_page, shot, fails
from playwright.async_api import async_playwright

QUICK = '--quick' in sys.argv
SIZES = [(360, 740), (390, 844)] if QUICK else [(360, 740), (360, 800), (390, 844), (412, 915), (430, 932)]
WORDS = ['goal', 'a lot of', 'also', 'far', 'kick', 'piano', 'song', 'play']
REC = {'w': {w: 2 for w in WORDS}, 'st': {w: [3, 1] for w in WORDS}, 'pts': 50, 'm': {'st': {'1-pizza': 3}, 'plays': 1}}
# the record's history, made in the page so its days are today's (and played today already: no first-of-the-day bonus): every word, two skills and two exam items due
SEED = """try{if(!sessionStorage.getItem('s')){sessionStorage.setItem('s','1');const r=JSON.parse(%s),bx=r.hb||1,t=new Date(),d=Math.round((Date.UTC(t.getFullYear(),t.getMonth(),t.getDate())-Date.UTC(2026,0,1))/864e5);
 delete r.hb;r.day=t.getFullYear()+'-'+(t.getMonth()+1)+'-'+t.getDate();if(r.h===null)delete r.h;else{r.h={v:1,i:{},mx:{}};for(const w of Object.keys(r.w))r.h.i['w:'+w]=[bx,d-1,0,1,1,2,1];r.h.i['m:m2i']=[0,d-1,0,0,-1,1,1];r.h.i['m:i2m']=[1,d-1,0,1,1,2,0];
 r.h.i['x:pic:guitar']=[0,d-2,0,0,-1,1,1];r.h.i['x:be:0']=[1,d-1,0,1,1,1,0];}localStorage.setItem('aam-unit1-v1',JSON.stringify(r))}}catch(e){}"""
# every clip played or text spoken, counted (recall: the clip is a hint, never played when the question opens)
PLAYS = ("window.__plays=0;const P=HTMLMediaElement.prototype.play;HTMLMediaElement.prototype.play=function(){window.__plays++;return P.apply(this,arguments)};"
         "if(window.AudioBufferSourceNode){const T=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(){window.__plays++;return T.apply(this,arguments)}}"
         "if(window.speechSynthesis){const Q=speechSynthesis.speak.bind(speechSynthesis);speechSynthesis.speak=u=>{window.__plays++;return Q(u)}}")
NS = "(()=>{const h=__game.S().h,o={};for(const [k,e] of Object.entries(h&&h.i||{}))o[k]=e[5];return o})()"
CARD = "[...document.querySelectorAll('.hub__card')].map(e=>({t:e.textContent,rv:e.classList.contains('hub__card--rv'),none:e.classList.contains('hub__card--none'),kids:e.children.length}))"


async def device(b, w, h, errs, learn=True, rec=REC, card=True):
    """a fresh device: the record, a chosen character (the picker as tests/world.py drives it), then the hub"""
    c, pg = await new_page(b, w, h, errs=errs)
    got = []
    pg.on('request', lambda r: got.append(r.url.split('?')[0].rsplit('/', 1)[-1]))
    await pg.add_init_script(SEED % json.dumps(json.dumps(rec)))
    await pg.add_init_script(PLAYS)
    await pg.goto(P.BASE + '?ds=1&hub=1' + ('&learn=1' if learn else '') + '#avatar'); await pg.wait_for_selector('.wpick__grid')
    await pg.click('.wpick__av[data-id=girl-braids]'); await pg.click('.wpick__ok'); await pg.wait_for_function("location.hash!=='#avatar'", timeout=10000)
    await pg.wait_for_timeout(500)
    await pg.evaluate("location.hash=''"); await pg.wait_for_selector('.hub__tab', timeout=15000)
    if learn and card: await pg.wait_for_selector('.hub__card--rv', timeout=10000)
    await pg.wait_for_timeout(1200)
    return c, pg, got


async def play(pg, tag, wrong):
    """answer the whole session; wrong(j, back) says whether to pick a wrong option; returns the session's log"""
    log = []
    for j in range(40):
        cur = await pg.evaluate('window.__rv&&__rv.cur()')
        if not cur:
            break
        bad = wrong(j, cur['back'])
        idx = next(i for i, o in enumerate(cur['opts']) if bool(o['ok']) != bad)
        pts = await pg.evaluate('__game.S().pts')
        if tag and j < 4: await shot(pg, f'{tag}_q{j}')
        await pg.click(f'.rv .opt[data-i="{idx}"]'); await pg.wait_for_timeout(300)
        if tag and bad and not cur['back']: await shot(pg, f'{tag}_wrong{j}')
        log.append({'k': cur['k'], 'back': cur['back'], 'bad': bad, 'pts': await pg.evaluate('__game.S().pts') - pts, 'steps': await pg.locator('.rv .fb .steps').count()})
        if j == 2:   # review of #217, B2: an answered mark is as wide as one still to come (no badge style on it)
            w = await pg.evaluate("[...document.querySelectorAll('.rv .dots i')].map(i=>Math.round(i.getBoundingClientRect().width))")
            check(f'{tag or "session"}: answered progress marks are as wide as the others, all 10 on the screen', len(set(w)) == 1 and await pg.evaluate("[...document.querySelectorAll('.rv .dots i')].every(i=>{const r=i.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})"), w)
        if await pg.locator('.rv [data-rv=next]').count():
            await pg.click('.rv [data-rv=next]')
        await pg.wait_for_timeout(1000)
    return log


BOX = "(k=>{const e=__game.S().h.i[k];return e&&[e[0],e[6]]})"


async def spell(pg, cur, wrong=0, keys=False):
    """spell the word on the tiles; `wrong` wrong letters first (each an unused tile that is not the next letter)"""
    word = cur['word']
    for j in range(wrong):
        t = await pg.evaluate('__rv.cur().tiles')
        i = next(i for i, x in enumerate(t) if not x['used'] and x['ch'] != word[0].lower())
        await pg.click(f'.rv .rv-tile[data-i="{i}"]'); await pg.wait_for_timeout(150)
    for pos, ch in enumerate(word):
        if keys:
            await pg.keyboard.press(ch.lower())
        else:
            t = await pg.evaluate('__rv.cur().tiles')
            i = next(i for i, x in enumerate(t) if not x['used'] and x['ch'] == ch.lower())
            await pg.click(f'.rv .rv-tile[data-i="{i}"]')
        await pg.wait_for_timeout(60)


async def recall(b, errs, w, h, tag):
    """a session where every word is at box 2: the words are asked as recall"""
    c, pg, got = await device(b, w, h, errs, rec=dict(REC, hb=2))
    await pg.click('.hub__card--rv'); await pg.wait_for_selector('.rv .q', timeout=10000)
    seen, done = [], {}
    pre = await pg.evaluate('__plays')
    for j in range(40):
        cur = await pg.evaluate('window.__rv&&__rv.cur()')
        if not cur:
            break
        if not cur['recall']:
            idx = next(i for i, o in enumerate(cur['opts']) if o['ok'])
            pre = await pg.evaluate('__plays')
            await pg.click(f'.rv .opt[data-i="{idx}"]'); await pg.wait_for_timeout(1300)
            if await pg.locator('.rv [data-rv=next]').count(): await pg.click('.rv [data-rv=next]')
            continue
        k, n = cur['k'], len([x for x in seen if not x['back']])
        seen.append(cur); pts = await pg.evaluate('__game.S().pts'); b0 = await pg.evaluate(f'{BOX}({json.dumps(k)})')
        if cur['back']:
            await spell(pg, cur)
        elif n == 0:   # clean
            await pg.wait_for_timeout(800)
            auto = await pg.evaluate('__plays') - pre
            await pg.click('.rv .say'); await pg.wait_for_timeout(400)
            done['voice'] = [auto, await pg.evaluate('__plays') - pre - auto]
            if tag: await shot(pg, f'{tag}_recall')
            fit = await pg.evaluate("[...document.querySelectorAll('.rv .rv-tile,.rv .rv-slots,.rv .say,.rv .wi-hd')].every(e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth})")
            sc = await pg.evaluate("(()=>{const r=document.querySelector('.rv');return [r.scrollTop,r.scrollLeft,r.scrollWidth-r.clientWidth,r.scrollHeight-r.clientHeight]})()")
            check(f'[{tag}] recall: the header, the slots, the tiles and the voice button fit the screen; the screen has nothing to scroll', fit and sc == [0, 0, 0, 0], sc)
            await spell(pg, cur)
            line = await pg.evaluate("(document.querySelector('.rv .rv-ok')||{}).textContent")
            done['clean'] = [b0, await pg.evaluate(f'{BOX}({json.dumps(k)})'), await pg.evaluate('__game.S().pts') - pts, line]
        elif n == 1:   # two wrong in a row: the glow; a third: "show me"
            word = cur['word']; t = cur['tiles']
            bad = [i for i, x in enumerate(t) if x['ch'] != word[0].lower()]
            for i in bad[:2]: await pg.click(f'.rv .rv-tile[data-i="{i}"]'); await pg.wait_for_timeout(150)
            glow = await pg.evaluate("[...document.querySelectorAll('.rv .rv-tile.glow')].map(e=>e.textContent)")
            sm1 = await pg.locator('.rv [data-rv=showme]').count()
            await pg.click(f'.rv .rv-tile[data-i="{bad[2] if len(bad) > 2 else bad[0]}"]'); await pg.wait_for_timeout(150)
            if tag: await shot(pg, f'{tag}_recall_glow')
            sm = await pg.locator('.rv [data-rv=showme]').count()
            await pg.click('.rv [data-rv=showme]'); await pg.wait_for_timeout(200)
            if tag: await shot(pg, f'{tag}_recall_shown')
            slots = await pg.evaluate("[...document.querySelectorAll('.rv .rv-slots i')].map(e=>e.textContent).join('')")
            after = await pg.evaluate("[document.querySelector('#rvm').textContent,document.querySelectorAll('.rv .rv-tile').length,!!document.querySelector('.rv .fb.soft')]")
            done['show'] = [glow, word[0].lower(), sm1, sm, slots == word, b0, await pg.evaluate(f'{BOX}({json.dumps(k)})'), after]
        elif n == 2:   # one wrong letter, then spelled
            KN = f"(w=>{{const s=__game.S();return [s.w[w]??null,s.st[w]??null]}})({json.dumps(cur['word'])})"
            kn0 = await pg.evaluate(KN)
            await spell(pg, cur, 1)
            done['slip'] = [b0, await pg.evaluate(f'{BOX}({json.dumps(k)})'), await pg.evaluate('__game.S().pts') - pts, kn0, await pg.evaluate(KN)]
        else:
            await spell(pg, cur, keys=True); done.setdefault('keys', await pg.evaluate("!!document.querySelector('.rv .rv-ok')"))
        await pg.wait_for_timeout(1500)
        if await pg.locator('.rv [data-rv=next]').count(): await pg.click('.rv [data-rv=next]'); await pg.wait_for_timeout(300)
    end = await pg.locator('.rv .end').count()
    mast = await pg.evaluate("(document.querySelector('.rv .mast')||{}).textContent||''")
    if tag: await shot(pg, f'{tag}_recall_end')
    first = [x for x in seen if not x['back']]
    check(f'[{tag}] recall: every word at box 2 that has 3 to 9 letters is asked with tiles ({len(first)})', len(first) >= 4 and all(x['k'][2:] != 'a lot of' for x in seen), [x['k'] for x in first])
    cl = done.get('clean')
    check(f'[{tag}] recall, no wrong letter: box 2 -> 3 (past the choice ceiling), 10 points, "כתבתם בעצמכם!"', cl and cl[0][0] == 2 and cl[1][0] == 3 and cl[2] == 10 and 'כתבתם בעצמכם' in (cl[3] or ''), cl)
    vo = done.get('voice')
    check(f'[{tag}] recall: the clip is not played when the question opens; the 🔊 button plays it', vo and vo[0] == 0 and vo[1] >= 1, vo)
    sh = done.get('show')
    check(f'[{tag}] recall: two wrong letters in a row, the right tile glows; a third, "תראו לי"; it writes the word and drops 2 boxes',
          sh and sh[0] == [sh[1]] and sh[2] == 0 and sh[3] == 1 and sh[4] and sh[5][0] == 2 and sh[6][0] == 0, sh)
    check(f'[{tag}] recall, after "תראו לי": no hint line, no tile left (none glowing), the help box (not the red one)', sh and sh[7] == ['', 0, True], sh and sh[7])
    sl = done.get('slip')
    check(f'[{tag}] recall with a wrong letter on the way: keeps box 2, one more wrong in the history, no points then; the word\'s knowledge and counts in the record unchanged',
          sl and sl[1][0] == 2 and sl[1][1] == sl[0][1] + 1 and sl[2] == 0 and sl[3] == sl[4], sl)
    back = [x['k'] for x in seen if x['back']]
    check(f'[{tag}] recall: the shown word and the slipped one come back once each', len(back) == 2 and len(set(back)) == 2, back)
    check(f'[{tag}] recall: a keyboard spells the word', done.get('keys') is True, done.get('keys'))
    check(f'[{tag}] recall: the session ends; a word mastered by recall gets the mastery line', end == 1 and 'כבר שלכם' in mast, [end, mast])
    await c.close()


async def main():
    procs = P.start_servers()
    errs = []
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            # ---- the switch off ----
            c, pg, got = await device(b, 390, 844, errs, learn=False)
            cards = await pg.evaluate(CARD)
            await pg.evaluate("location.hash='review'"); await pg.wait_for_timeout(1200)
            scr = await pg.evaluate("document.getElementById('stage').dataset.scr")
            check('switch off: no review card on the hub, #review is the title screen, js/review.js and css/review.css never fetched',
                  not any(x['rv'] for x in cards) and scr == 'title' and 'review.js' not in got and 'review.css' not in got, [cards, scr, [g for g in got if 'review' in g]])
            check('switch off: nothing of the switch is stored', await pg.evaluate("localStorage.getItem('wi_learn')") is None)
            await c.close()
            # ---- the switch on, at each size ----
            for w, h in SIZES:
                tag = f'rv{w}x{h}'
                c, pg, got = await device(b, w, h, errs)
                cards = await pg.evaluate(CARD)
                rv = [x for x in cards if x['rv']]
                check(f'[{tag}] the hub\'s card is the review\'s: "החזרה של היום", 10 questions and 5 minutes in its text, no badge',
                      len(rv) == 1 and 'החזרה של היום' in rv[0]['t'] and '10 שאלות' in rv[0]['t'] and '5 דקות' in rv[0]['t'] and rv[0]['kids'] == 3, cards)
                check(f'[{tag}] the address keeps nothing of ?learn; the history is on', await pg.evaluate("!location.search.includes('learn')&&!!__game.S().h&&localStorage.getItem('wi_learn')==='1'"))
                await shot(pg, f'{tag}_0hub')
                n0 = await pg.evaluate(NS)
                await pg.click('.hub__card--rv'); await pg.wait_for_selector('.rv .opt', timeout=10000)
                await pg.wait_for_function("document.getElementById('view').getAnimations().length===0", timeout=5000)   # the move between screens is over
                hd = await pg.evaluate("[!!document.querySelector('.rv .wi-hd .wi-back'),document.querySelector('.rv .plate').textContent,document.querySelector('.rv .chipx').textContent,document.querySelectorAll('.rv .dots i').length]")
                check(f'[{tag}] the shared header: back, the title plate, the "1 / 10" chip; 10 progress marks', hd[0] and hd[1] == 'החזרה של היום' and hd[2] == '1 / 10' and hd[3] == 10, hd)
                fit = await pg.evaluate("(()=>{const r=[...document.querySelectorAll('.rv .opt,.rv .q,.rv .wi-hd')].map(e=>e.getBoundingClientRect());return r.every(x=>x.left>=-1&&x.right<=innerWidth+1&&x.bottom<=innerHeight+1)})()")
                check(f'[{tag}] the question, its options and the header fit the screen', fit, await pg.evaluate("[innerWidth,innerHeight,...[...document.querySelectorAll('.rv .opt,.rv .q,.rv .wi-hd')].map(e=>{const r=e.getBoundingClientRect();return [e.className,Math.round(r.left),Math.round(r.right),Math.round(r.bottom)]})]"))
                order = [x['k'] for x in await pg.evaluate('__rv.items()')]
                kinds = [k[:2] for k in order]
                check(f'[{tag}] the pick: 10 questions, never 3 of a kind in a row, one new one', len(order) == 10 and not any(kinds[j] == kinds[j - 1] == kinds[j - 2] for j in range(2, 10))
                      and sum(1 for k in order if k not in n0) == 1, order)
                log = await play(pg, tag, lambda j, back: j in (1, 4) and not back)
                await pg.wait_for_selector('.rv .end', timeout=8000); await shot(pg, f'{tag}_9end')
                n1 = await pg.evaluate(NS)
                one = all(n1.get(k, 0) - n0.get(k, 0) == 1 for k in order)
                check(f'[{tag}] one history update per question, at its first answer', one, {k: n1.get(k, 0) - n0.get(k, 0) for k in order})
                first = [x for x in log if not x['back']]
                ret = [x for x in log if x['back']]
                check(f'[{tag}] a wrong question comes back once; points: 10 right the first time, 0 wrong, 4 right on its return',
                      len(ret) == 2 and all(x['pts'] == (0 if x['bad'] else 10) for x in first) and all(x['pts'] == 4 for x in ret), log)
                end = await pg.evaluate("[document.querySelector('.rv .end .big').textContent,document.querySelector('.rv .end').textContent]")
                check(f'[{tag}] the end: "8 / 10" right the first time, "סיימתם את החזרה של היום!"', end[0] == '8 / 10' and 'סיימתם את החזרה של היום!' in end[1] and 'זכרתם בפעם הראשונה' in end[1], end)
                await pg.click('.rv [data-rv=home]'); await pg.wait_for_selector('.hub__card--rv', timeout=10000); await pg.wait_for_timeout(300)
                cards = await pg.evaluate(CARD)
                check(f'[{tag}] once a day: back on the hub the card says there is nothing today', any(x['none'] and 'אין חזרה היום' in x['t'] for x in cards), cards)
                await shot(pg, f'{tag}_9hub')
                await pg.evaluate("location.hash='review'"); await pg.wait_for_timeout(1500)
                check(f'[{tag}] once a day: #review goes back to the hub', await pg.locator('.rv').count() == 0)
                await c.close()
            # ---- too little to review: the focus card stays (review of #217, S1) ----
            little = {'w': {'goal': 0}, 'st': {'goal': [2, 2]}, 'pts': 10}
            c, pg, got = await device(b, 390, 844, errs, rec=dict(little, h=None), card=False)
            await pg.wait_for_timeout(2500)
            cards = await pg.evaluate(CARD)
            check('too little to review (one word): no review card; today\'s focus stays on the hub', cards and not any(x['rv'] for x in cards) and any('המיקוד להיום' in x['t'] for x in cards), cards)
            await c.close()
            # ---- every answer wrong ----
            c, pg, got = await device(b, 390, 844, errs)
            await pg.click('.hub__card--rv'); await pg.wait_for_selector('.rv .opt', timeout=10000)
            log = await play(pg, None, lambda j, back: True)
            ok = await pg.locator('.rv .end').count() == 1
            big = await pg.evaluate("(document.querySelector('.rv .end .big')||{}).textContent")
            ms = [x for x in log if x['k'].startswith('m:')]
            check('every answer wrong: a fraction wrong again on its return shows the worked steps, not on its first answer',
                  ms and all(x['steps'] == (1 if x['back'] else 0) for x in ms), ms)
            check('every answer wrong: each question comes back once, the session still ends on the end screen ("0 / 10"), no points',
                  ok and big == '0 / 10' and len(log) == 20 and all(x['pts'] == 0 for x in log), [ok, big, len(log)])
            await c.close()
            for w, h in [(360, 740), (390, 844), (430, 932)]:
                await recall(b, errs, w, h, f'rc{w}x{h}')
            await b.close()
    finally:
        for p in procs: p.terminate()
    real = [e for e in errs if not ('.mp4' in e and 'ERR_ABORTED' in e)]   # the hub's figure loop, cut off when the hub is left
    check('no page errors, console errors or failed requests', not real, real[:6])
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
