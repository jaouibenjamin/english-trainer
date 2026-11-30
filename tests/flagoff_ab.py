#!/usr/bin/env python3
# suite: quick=--quick   # picked up by tests/all.py
"""Flag-off side by side: the live version (PREV_SHIP of tests/cache_mix.py) against this checkout, nothing switched on.

    python3 tests/flagoff_ab.py              # the whole walk, both sides
    python3 tests/flagoff_ab.py --quick      # the same (the walk is already short)
    python3 tests/flagoff_ab.py --shots DIR  # also a screenshot of each step of each side (DIR/old_*.png, DIR/new_*.png)
    python3 tests/flagoff_ab.py --prev REF   # another "live" commit than PREV_SHIP

Replaces the ad-hoc script every ship used to get from a reviewer. Both versions are served on their own localhost port
(the old one from a `git archive` of the commit, in a temp folder; the new one is this working tree), with NO flag, no
?param and nothing in storage but one seeded signed-in pupil (Apps Script mode: window.API_URL points at a fake /exec on
the same origin, answered here; the new backend stays off). Math.random is seeded and the clock is fixed (Date only), the
voice stand-ins are the ones of tests/play.py, and every request to a host that is not 127.0.0.1 is aborted at CONTEXT
level before the first page exists (the class's real backend is never contacted).

The same walk on each side: title, map, island/1, an English sling level (one wrong answer, then right ones, to the result
screen), a listen level, a Fraction Bay sheet level and sling level, the mock exam's first typed question, board,
settings, collection; then a forced save. Checks (each one listed in the output; every difference is a FAIL unless EXPECTED
below lists it, and what was allowed is printed):
  1. #view innerHTML identical at every step. Nothing is normalised: with the clock fixed and Math.random seeded no text
     depends on the time of day.
  2. the set of files each side requested is identical (query strings dropped; hosts other than 127.0.0.1 are listed as
     aborted and compared too), and none of the new-look files (NEWLOOK) is requested on either side.
  3. every save request body is byte-identical (same count, same order).
  4. the localStorage keys are identical after every step.
  5. no page error and no console error on either side.

An intended change of the live game is DECLARED in EXPECTED, not silently let through: one entry per difference with the
check ('view', 'files', 'newlook', 'saves', 'ls', 'errors', 'helper'), the key (the step name for 'view' and 'ls'; the file
path for 'files'; the pattern for 'newlook'; 'save N' for a save; 'all' for the whole list of errors; for 'helper', the label
of a check of the shared walk helpers (tests/play.py, math.py, mock.py) that the live version fails because the change it
checks is not live yet: allowed on the old side only) and the PR that changed it.
It is empty by default; an entry goes with the PR that changes the live game and is removed with the next ship (when
PREV_SHIP moves). The mutants that prove the suite sees things are in its PR."""
import asyncio, contextvars, datetime, functools, http.server, importlib.util, json, os, re, shutil, socketserver, subprocess, sys, tempfile, threading, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play as P
from csp_wait import csp_wait
from playwright.async_api import async_playwright

# (check, key, 'PR #n: what changed and why'): empty unless a PR changes the live game on purpose
EXPECTED = [
    ('view', 'fraction sheet result', 'PR #215: the exercise answered wrong twice is in the list to go over again'),
    ('helper', 'sheet: the exercise answered wrong twice (its solution shown) is in the list to go over again', 'PR #215: its check; the live version does not have the fix yet'),
]

SAVED = 700   # ms after a level's result (saves no longer depend on it: see HOLD)
# A save waits 2.5 s after the last change (js/state.js touch(): setTimeout(push, 2500)), so how many saves a walk makes,
# and when, depends on how fast that side runs: a slower side (a busy machine, the two sides sharing it unevenly) gets a
# 2.5 s quiet moment inside a level and saves there too. The lead's run on game dbe7b63 had 6/8 and 7/6 saves; with the
# live side's CPU slowed 5x this suite made 12 saves there against 5, and every save after the first extra one compared
# a different moment (pts 372 against 432...). The walk now holds that one timer (the function named push, 2500 ms) and
# lets it go at each step instead: the same saves, at the same points, on both sides, however fast each runs. The game
# is not changed; any other save (a forced one, a retry) goes as before.
HOLD = """(()=>{const st=window.setTimeout.bind(window);window.__held=null;
window.setTimeout=function(f,ms,...a){if(typeof f==='function'&&f.name==='push'&&ms===2500){window.__held=f;return st(()=>{},2147483647)}return st(f,ms,...a)};})();"""

STEPS = 13   # views taken by walk(): title, map, island/1, four levels, the mock question, board, settings, collection, map, after the save
NEWLOOK = [r'^css/ds[\w.-]*\.css$', r'^js/(hub|avatar|islandpath|review|hist)\.js$', r'^assets/al/']
ROOT = P.ROOT
SHOTS = P.SHOTS
OUTSIDE_OK = re.compile(r'^(http://127\.0\.0\.1:\d+/|data:|blob:)')
PUPIL = {'c': 'TST-0000', 'n': 'בודק ב.', 'p': '1357'}   # a made-up pupil; nothing real
REC = {'w': {'goal': 2, 'far': 1, 'name': 3}, 'read': {}, 'st': {'goal': [3, 0], 'far': [2, 1], 'name': [4, 1]}, 'pts': 120,
       'day': '2026-11-27', 'streak': 2, 'me': [], 'g': {'st': {'1-sling': 2, '1-listen': 1}, 'ball': 0, 'ob': {'sling': 1}, 'plays': 3},
       'm': {'st': {}, 'plays': 0},
       'x': {'tries': [{'at': 1764000000000, 'sc': {'words': [3, 5], 'grammar': [4, 5], 'reading': [5, 5], 'writing': [2, 5]},
                        'total': [14, 20], 'miss': ['pic:guitar', 'sent:5'], 'wrong': [['pic:guitar', 'piano'], ['sent:5', 'her favorit subject is art']]}],
             'prac': {}, 'seen': ['pic:guitar', 'sent:5']}, 'u': PUPIL}
BOARD = [{'n': 'בודק ב.', 'pts': 120, 'words': 3, 'streak': 2}, {'n': 'אחר א.', 'pts': 90, 'words': 2, 'streak': 1}]
# The slingshots (js/sling.js, js/msling.js) step their physics by the time between frames (k = gap / 16.67 ms, up to
# 2.4), so on a loaded machine a shot flies another path and can pass through a balloon: one side then scores a miss the
# other does not (the lead saw it on both sides). While a slingshot level is on the screen (window.__lv.kind 'sling'),
# frames get a fixed clock: performance.now() and the frame time advance 16.67 ms per frame, so every shot is the same
# on both sides whatever the load. Anywhere else the clock is the real one. The game itself is not changed.
FRAMES = """(()=>{const pn=performance.now.bind(performance),raf=window.requestAnimationFrame.bind(window);let vt=null,seen=-1;
const on=()=>{try{return !!(window.__lv&&window.__lv.kind==='sling')}catch(e){return false}};
performance.now=()=>on()&&vt!==null?vt:pn();
window.requestAnimationFrame=cb=>raf(ts=>{if(!on()){vt=null;return cb(ts)}if(ts!==seen){seen=ts;vt=vt===null?pn():vt+1000/60}cb(vt)});})();"""
INIT = """(()=>{let a=987654;Math.random=()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
try{if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.setItem('aam-unit1-v1',%s)}}catch(e){}})()"""
CONFIG = "window.API_URL=location.origin+'/fakeapi';window.BACKEND={mode:'supabase',url:'',key:''};"   # Apps Script mode, new backend off


def prev_ship():
    """PREV_SHIP of tests/cache_mix.py, read from the file (never copied here)"""
    if '--prev' in sys.argv:
        return sys.argv[sys.argv.index('--prev') + 1]
    m = re.search(r"^PREV_SHIP\s*=\s*'([0-9a-f]{7,40})'", open(os.path.join(HERE, 'cache_mix.py'), encoding='utf-8').read(), re.M)
    if not m:
        sys.exit('PREV_SHIP not found in tests/cache_mix.py')
    return m.group(1)


def helper(name, file):   # tests/math.py and tests/mock.py by path (a bare `import math` would be the standard library)
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def serve(directory):
    s = socketserver.ThreadingTCPServer(('127.0.0.1', P.free_port()), functools.partial(Quiet, directory=directory))
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, s.server_address[1]


async def to_typed(pg, MK):
    """the mock exam's first typed question: answer right until one shows"""
    for _ in range(30):
        it = await MK.to_question(pg)
        if not it:
            return None
        if it['type'] in ('type', 'sentence'):
            await pg.wait_for_selector('#xi'); return it
        await MK.answer(pg, it, right=True)
        await pg.wait_for_timeout(1400)
    return None


# the two sides walk at once (asyncio.gather), and the helpers' checks all go to one list (tests/play.py `fails`): each
# failure is also noted under the side whose task made it (a context variable is per task), so one side's failure is not
# blamed on the other
SIDE = contextvars.ContextVar('side', default=None)
class SideFails(list):
    def __init__(self, it=()):
        super().__init__(it); self.by = {'old': [], 'new': []}
    def append(self, x):
        side = SIDE.get()
        if side in self.by:
            self.by[side].append(x)
            # say at once which version failed it (tests/play.py check() has just printed the FAIL line)
            print("     ^ on the " + ("live version" if side == "old" else "candidate (this checkout)"), flush=True)
        super().append(x)


class SideOut:
    """stdout, but a FAIL line printed by the live version's walk reads 'LIVE FAIL': tests/all.py counts every line that
    starts with FAIL, and a check the live version fails on purpose (declared in EXPECTED) must not count. One it fails
    that is not declared still fails the suite: 'old: the walk reached every step' below, and the exit code."""
    def __init__(self, out): self.out = out
    def write(self, t):
        if SIDE.get() == 'old' and t.startswith('FAIL '): t = 'LIVE ' + t
        return self.out.write(t)
    def __getattr__(self, k): return getattr(self.out, k)


async def walk(b, side, port, MS, MK):
    SIDE.set(side)
    base = f'http://127.0.0.1:{port}/'
    c = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, has_touch=True, locale='he-IL', service_workers='block')
    out = dict(views={}, ls={}, files=set(), outside=set(), saves=[], errs=[])

    async def guard(route):
        u = route.request.url
        if OUTSIDE_OK.match(u):
            await route.continue_()
        else:
            out['outside'].add(u.split('?')[0][:80]); await route.abort()
    await c.route('**/*', guard)   # context level, before any page exists

    async def config(route): await route.fulfill(status=200, content_type='text/javascript', body=CONFIG)

    async def fake(route):   # the class backend's /exec, answered here
        d = json.loads(route.request.post_data or '{}')
        a = d.get('a')
        if a == 'save':
            out['saves'].append(route.request.post_data); r = {'ok': True}
        elif a == 'login': r = {'ok': True, 's': REC}
        elif a == 'board': r = {'ok': True, 'rows': BOARD}
        else: r = {'ok': False, 'e': 'action'}
        await route.fulfill(status=200, content_type='application/json', body=json.dumps(r))
    await c.route('**/config.js', config)
    await c.route('**/fakeapi*', fake)
    await c.clock.set_fixed_time(datetime.datetime(2026, 11, 29, 10, 0, 0))
    pg = csp_wait(await c.new_page())
    await pg.add_init_script(P.SPEECH_OK)
    await pg.add_init_script(P.clip_stub('ok'))
    await pg.add_init_script(INIT.replace('%s', json.dumps(json.dumps(REC))))
    await pg.add_init_script(FRAMES)
    await pg.add_init_script(HOLD)
    pg.on('pageerror', lambda e: out['errs'].append('pageerror: ' + str(e)))
    pg.on('console', lambda m: out['errs'].append('console: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.on('requestfailed', lambda r: out['errs'].append('requestfailed: ' + r.url.split('?')[0]) if OUTSIDE_OK.match(r.url) and r.failure != 'net::ERR_ABORTED' else None)
    pg.on('response', lambda r: out['errs'].append(f'http {r.status}: {r.url.split("?")[0]}') if r.status >= 400 and OUTSIDE_OK.match(r.url) else None)

    def req(r):
        if r.url.startswith(base):
            out['files'].add(urllib.parse.urlsplit(r.url).path.lstrip('/'))
    pg.on('request', req)

    async def step(name, settle=1500):
        await pg.wait_for_timeout(settle)
        # the held save, if the step changed anything: sent now, and its answer awaited (HOLD)
        n = len(out['saves'])
        if await pg.evaluate("(()=>{const f=window.__held;window.__held=null;if(f){f();return true}return false})()"):
            for _ in range(50):
                if len(out['saves']) > n: break
                await pg.wait_for_timeout(100)
            await pg.wait_for_timeout(200)
        out['views'][name] = await pg.evaluate("document.getElementById('view')?document.getElementById('view').innerHTML:document.body.innerHTML")
        out['ls'][name] = await pg.evaluate("Object.keys(localStorage).sort()")
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            await pg.screenshot(path=os.path.join(SHOTS, f'{side}_{re.sub(r"[^a-z0-9]+", "_", name)}.png'))

    async def hash_to(h, name=None, settle=1500):
        await pg.evaluate(f"location.hash='{h}'"); await step(name or h, settle)

    await pg.goto(base + 'index.html#'); await pg.wait_for_selector('#view .scr', timeout=20000)
    await step('title')
    await hash_to('map'); await hash_to('island/1')
    await P.play_level(pg, 1, 'sling', wrong_first=True); await step('sling level result', SAVED)
    await P.play_level(pg, 1, 'listen', wrong_first=True); await step('listen level result', SAVED)
    await MS.level(pg, 1, 'sheet', None, wrong_first=True); await step('fraction sheet result', SAVED)
    await MS.level(pg, 1, 'sling', None, wrong_first=True); await step('fraction sling result', SAVED)
    await pg.evaluate("location.hash='mockrun'"); await pg.wait_for_selector('.xstation', timeout=20000)
    it = await to_typed(pg, MK)
    out['typed'] = it and it['k']
    await step('mock first typed question', 300)
    await hash_to('board', settle=2500); await hash_to('settings'); await hash_to('collection')
    await hash_to('map', 'map (again)', 500)
    await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); await pg.wait_for_timeout(3500)
    await step('after a forced save', 100)
    out['helper_fails'] = list(P.fails.by[side]) if isinstance(P.fails, SideFails) else []
    await c.close()
    return out


def differences(old, new):
    """[(check, key, detail)] between the two sides, then the absolute checks"""
    d = []
    for k in old['views']:
        a, b = old['views'][k], new['views'].get(k)
        if a != b:
            i = next((j for j in range(min(len(a), len(b or ''))) if a[j] != (b or '')[j]), min(len(a), len(b or '')))
            d.append(('view', k, f'first difference at char {i}: old {a[max(0, i - 40):i + 80]!r} / new {(b or "")[max(0, i - 40):i + 80]!r}'))
    for k in sorted(old['files'] ^ new['files']):
        d.append(('files', k, 'requested only by the ' + ('old' if k in old['files'] else 'new') + ' version'))
    for k in sorted(old['outside'] ^ new['outside']):
        d.append(('files', k, 'aborted request (other host) only by the ' + ('old' if k in old['outside'] else 'new') + ' version'))
    if old['saves'] != new['saves']:
        for i in range(max(len(old['saves']), len(new['saves']))):
            a = old['saves'][i] if i < len(old['saves']) else None
            b = new['saves'][i] if i < len(new['saves']) else None
            if a != b:
                j = next((j for j in range(min(len(a or ''), len(b or ''))) if a[j] != b[j]), min(len(a or ''), len(b or '')))
                d.append(('saves', f'save {i + 1}', f'old {len(a or "")} bytes, new {len(b or "")} bytes; first difference at char {j}: old {(a or "")[max(0, j - 30):j + 60]!r} / new {(b or "")[max(0, j - 30):j + 60]!r}'))
    for k in old['ls']:
        if old['ls'][k] != new['ls'].get(k):
            d.append(('ls', k, f'localStorage keys old {old["ls"][k]} / new {new["ls"].get(k)}'))
    if old['errs'] != new['errs']:
        d.append(('errors', 'all', f'old {old["errs"][:3]} / new {new["errs"][:3]}'))
    return d


async def main():
    prev = prev_ship()
    if subprocess.run(['git', 'cat-file', '-e', prev + '^{commit}'], cwd=ROOT, capture_output=True).returncode:
        P.check(f'the live version ({prev}) is in this clone (run: git fetch origin main)', False); sys.exit(1)
    MS, MK = helper('math_suite', 'math.py'), helper('mock_suite', 'mock.py')
    tmp = tempfile.mkdtemp(prefix='wi-flagoff-')
    try:
        old_dir = os.path.join(tmp, 'old'); os.makedirs(old_dir)
        arc = subprocess.Popen(['git', 'archive', prev], cwd=ROOT, stdout=subprocess.PIPE)
        subprocess.run(['tar', '-x', '-C', old_dir], stdin=arc.stdout, check=True); arc.wait()
        so, po = serve(old_dir); sn, pn = serve(ROOT)
        print(f'live = {prev} (port {po}), new = this checkout (port {pn})', flush=True)
        res = {}
        P.fails = SideFails(P.fails)   # play.check() reads the module's `fails` when it is called
        sys.stdout = SideOut(sys.stdout)
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            # both sides at once (own context each): half the time; the walk does not depend on how fast a side runs
            for side, r in zip(('old', 'new'), await asyncio.gather(walk(b, 'old', po, MS, MK), walk(b, 'new', pn, MS, MK))):
                res[side] = r
            await b.close()
        so.shutdown(); sn.shutdown()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    old, new = res['old'], res['new']
    allowed_keys = {(e[0], e[1]) for e in EXPECTED}
    used = set()
    # a declared helper check that the live version fails (the change it checks is not live yet): allowed on the old side
    for f in list(old['helper_fails']):
        if ('helper', f) in allowed_keys:
            old['helper_fails'].remove(f); P.fails.remove(f); used.add(('helper', f))
            print(f'PASS allowed: the live version fails "{f}", declared in EXPECTED (the change it checks is not live yet); the candidate passes it', flush=True)
    print(f'failures not declared in EXPECTED, by side: live version {old["helper_fails"]}, candidate {new["helper_fails"]}', flush=True)
    for s in ('old', 'new'):
        P.check(f'{s}: the walk reached every step ({len(res[s]["views"])} views, {len(res[s]["saves"])} saves)', not res[s]['helper_fails'] and len(res[s]['views']) == STEPS, res[s]['helper_fails'])
    P.check('both sides drew the same mock question', old['typed'] == new['typed'] and old['typed'], f'{old["typed"]} / {new["typed"]}')
    diffs = differences(old, new)
    # the new-look files are never requested, whatever the other side did
    looks = [(s, f) for s in ('old', 'new') for f in sorted(res[s]['files']) if any(re.search(p, f) for p in NEWLOOK)]
    diffs += [('newlook', f, f'requested by the {s} version with no flag') for s, f in looks]
    errs_left = [(s, e) for s in ('old', 'new') for e in res[s]['errs']]
    if errs_left and ('errors', 'all') not in allowed_keys:
        diffs.append(('errors', 'all', f'page or console errors: {errs_left[:4]}'))
    for chk, label in (('view', '#view innerHTML identical at every step'), ('files', 'the same files requested, none of the new-look ones'),
                       ('newlook', 'no new-look file requested with no flag'), ('saves', 'every save body byte-identical'),
                       ('ls', 'localStorage keys identical at every step'), ('errors', 'no page or console error')):
        bad = [x for x in diffs if x[0] == chk]
        left = [x for x in bad if (x[0], x[1]) not in allowed_keys]
        for x in bad:
            if (x[0], x[1]) in allowed_keys:
                used.add((x[0], x[1]))
        P.check(f'{chk}: {label}', not left, '' if not left else f'({len(left)} difference(s))')
        for x in left:
            print(f'    {x[0]} / {x[1]}: {x[2][:400]}')
    for e in EXPECTED:
        tag = 'allowed' if (e[0], e[1]) in used else 'UNUSED (remove it, or the difference is gone)'
        print(f'  EXPECTED {tag}: {e[0]} / {e[1]} ({e[2]})')
        if (e[0], e[1]) not in used:
            P.fails.append('unused EXPECTED entry ' + e[1])
    print(f'{len(old["files"])} files requested by the old version, {len(new["files"])} by the new; {len(old["saves"])} / {len(new["saves"])} saves', flush=True)
    print('\nFAILED: ' + '; '.join(P.fails) if P.fails else '\nALL PASSED')
    sys.exit(1 if P.fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
