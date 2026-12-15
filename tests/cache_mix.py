#!/usr/bin/env python3
# suite: quick=--quick   # picked up by tests/all.py
"""The previous ship's files mixed with this one's: no screen breaks while a phone still has old files in its cache.

    python3 tests/cache_mix.py               # every mix, every screen, the design flag off and on
    python3 tests/cache_mix.py --quick       # one old file at a time, title, map and the collection
    python3 tests/cache_mix.py --prev REF    # another previous ship than PREV_SHIP below
    python3 tests/cache_mix.py --only "teacher page,worksheet"   # every mix, these screens only

GitHub Pages lets a browser keep each file for 10 minutes (max-age=600), so for a while after a ship a phone can run the
new page with an old module, or an old page with new ones. A new named export that an old copy does not have, a renamed
file, a changed function, a new contract between two files: any of them can break a screen for that pupil.

Without a browser (tests/mixcheck.py, on tests/jsmods.py's strict tokenizer; the rules are in mixcheck's docstring):
every import and export form is one it knows; an export added since the previous ship is never bound by name, and every
read of it through a module object is guarded at that read (typeof ..==='function' around it, or ?? right after a data
export); a module object it cannot follow fails; and every name the previous ship's modules import still exists here.
The exports added since the previous ship are listed with every use. A self-test feeds it one mutant per known blind
spot, and controls that must pass.

In the browser, for every js/, css/ and *.html file that differs between REF and this checkout and existed in REF:
  - that one file from REF, the rest from this checkout;
  - every such file from REF except that one (the other direction), and all of them from REF;
and, with the design flag off and on, the title, the map, the four level types, Fraction Bay's map and a level of it, the
collection, the mock exam, and the teacher, Beach Run and worksheet pages: each must be drawn with no page error, console
error or failed request, and with the flag on no picture may be left as a blank stand-in. Self-tests: a ui.js without a
named export must break the page; a ui.js that writes stand-ins for a main.js that cannot put them back must be seen.
The learning history (js/hist.js, docs/features/hist.md), against the mock backend (tests/mock.js), with js/state.js
from the previous ship as the device with old cached code:
  - the switch off: a save is the same bytes as the previous ship's save of the same record, js/hist.js is not loaded
    and nothing new is stored on the device;
  - the switch on: the history is saved; trainer.html (its own record format, without h) then saves the record without it (the backend
    keeps only the last save), and the device with the history, opened again, saves it back by itself;
  - a device without the switch that signs in to a record with a history keeps it in its own saves;
  - past the kept items, the device keeps what it saves, so opening it again saves nothing new; ?hist=1 and ?hist=0
    leave the address.
Needs the previous ship in the local clone (`git fetch origin main`; the test says so and fails if it is missing)."""
import asyncio, json, os, re, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play as P
import jsmods
from mixcheck import static_check
from play import check, fails, new_page
from playwright.async_api import async_playwright

QUICK = '--quick' in sys.argv
WANT = tuple(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else ()
# THE PREVIOUS SHIP: main's commit as the class has it now. Bump it with every ship (CLAUDE.md, "Branches and deploy").
PREV_SHIP = 'a673a0f'  # ship 25 (game 6d7d0e9)
PREV = sys.argv[sys.argv.index('--prev') + 1] if '--prev' in sys.argv else PREV_SHIP
ROOT = P.ROOT
SCREENS = [('title', 'index.html#', '.scr.title .btn'), ('map', 'index.html#map', '.map .isl'), ('collection', 'index.html#collection', '.scr.coll'),
           ('sling', 'index.html#play/1/sling', '.lv'), ('listen', 'index.html#play/1/listen', '.lv'), ('read', 'index.html#play/1/read', '.lv'),
           ('bridge', 'index.html#play/1/bridge', '.lv'), ('Fraction Bay', 'index.html#math', '.scr.map .isl'), ('Fraction Bay level', 'index.html#mplay/1/pizza', '.lv'),
           ('mock exam', 'index.html#mock', '.scr.mockhub'), ('teacher page', 'teacher.html', '#msg:not(:empty)'), ('Beach Run', 'run.html', '#menu [data-go=run]'),
           ('worksheet', 'worksheet.html?i=1', '#sheet .page'),
           ('island path', 'index.html#island/1', '.w-path .w-st,.scr.island .lvrow'),
           ('math path', 'index.html#misland/1', '.w-path .w-st,.scr.island .lvrow')]
# the worksheet is behind a device switch (js/worksheet.js): on for this test, so the sheet itself is drawn
INIT = {'worksheet': "localStorage.setItem('word-islands-settings-v1', JSON.stringify({sheet: true}))",
        # the island path (flag on): the fox, one stone on since the last visit, so its leg's clip runs (js/islandpath.js);
        # flag off it is the list of levels
        'island path': "localStorage.setItem('aam-unit1-v1',JSON.stringify({g:{st:{'1-sling':3}}}));"
                       "localStorage.setItem('wi_world',JSON.stringify({v:1,p:{local:{av:'fox',nm:[0,0],en:0,at:1}}}));"
                       "localStorage.setItem('wi_walk',JSON.stringify({'local:1':0}))",
        # a Fraction Bay island as the same path (flag on): one stone on, so the fox's Fraction Bay clip runs; flag off its list
        'math path': "localStorage.setItem('aam-unit1-v1',JSON.stringify({m:{st:{'1-pizza':3},plays:1}}));"
                     "localStorage.setItem('wi_world',JSON.stringify({v:1,p:{local:{av:'fox',nm:[0,0],en:0,at:1}}}));"
                     "localStorage.setItem('wi_walk',JSON.stringify({'local:m1':0}))"}
if QUICK or WANT:
    SCREENS = [s for s in SCREENS if s[0] in (WANT or ('title', 'map', 'collection', 'island path', 'math path'))]
# with the design flag on, a stand-in still on a picture the new look does not draw over is a blank picture
BLANK = """()=>[...document.querySelectorAll('img[srcset^="data:image/svg"]')].filter(im=>{const cs=getComputedStyle(im);
 return !(cs.backgroundImage.includes('url(')&&(cs.objectPosition.startsWith('-9999')||cs.height==='0px'))}).map(im=>im.getAttribute('src'))"""


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True)


def changed():
    """the files a page loads that differ between PREV and this checkout, and exist in PREV"""
    out = git('diff', '--name-only', PREV, '--', 'js', 'css', '*.html').stdout.decode().split()
    return [f for f in out if re.fullmatch(r'(js/[\w.-]+\.js|css/[\w.-]+\.css|[\w-]+\.html)', f) and git('cat-file', '-e', f'{PREV}:{f}').returncode == 0]


# ---------- without a browser: tests/mixcheck.py ----------


MUTANTS = [   # (what, now {file: src}, prev {file: src}): each must be reported (bad or unknown)
    ('a second name in export const a=..,NEW=..', {'ui.js': 'export const a=1,NEW=2;', 'main.js': "import {NEW} from './ui.js';"}, {'ui.js': 'export const a=1;', 'main.js': ''}),
    ('a re-export of a new name', {'ui.js': 'export const NEW=2;export const a=1;', 'state.js': "export {NEW} from './ui.js';", 'main.js': ''}, {'ui.js': 'export const a=1;', 'state.js': '', 'main.js': ''}),
    ('import(..).then(m=>m.newFn())', {'avatar.js': 'export function newFn(){}export function old(){}', 'main.js': "import('./avatar.js').then(m=>m.newFn());"}, {'avatar.js': 'export function old(){}', 'main.js': ''}),
    ('an alias of a dynamically imported module', {'avatar.js': 'export function newFn(){}', 'main.js': "let AV;import('./avatar.js').then(m=>{AV=m});function f(){AV.newFn()}"}, {'avatar.js': '', 'main.js': ''}),
    ('an import as the second statement on a line', {'ui.js': 'export const NEW=1;', 'main.js': "const x=1;import {NEW} from './ui.js';"}, {'ui.js': '', 'main.js': ''}),
    ('an indented import', {'ui.js': 'export const NEW=1;', 'main.js': "   import {NEW} from './ui.js';"}, {'ui.js': '', 'main.js': ''}),
    ('export {q as zz} not at the start of a line', {'ui.js': 'const q=1;const r=2;export {q as zz};', 'main.js': "import {zz} from './ui.js';"}, {'ui.js': '', 'main.js': ''}),
    ('a typeof guard elsewhere, the call unguarded', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';const ok=typeof UI.NEW==='function';UI.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a destructured import()', {'avatar.js': 'export function newFn(){}', 'main.js': "import('./avatar.js').then(({newFn})=>newFn());"}, {'avatar.js': '', 'main.js': ''}),
    ('a bare read of a new data export', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const e=WD.ENERGY;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a new data export in a call argument, no fallback', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';show(WD.ENERGY,1);"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a fallback that applies to a member, not the export', {'world_data.js': 'export const SOON={};', 'avatar.js': "import * as WD from './world_data.js';const s=WD.SOON.x||0;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a destructured namespace const {ENERGY}=WD', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const {ENERGY}=WD;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a renamed destructuring const {a,ENERGY:e}=WD', {'world_data.js': 'export const ENERGY=5;export const a=1;', 'avatar.js': "import * as WD from './world_data.js';const {a,ENERGY:e}=WD;"}, {'world_data.js': 'export const a=1;', 'avatar.js': ''}),
    ('an optional-chain read WD?.ENERGY', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const e=WD?.ENERGY;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a computed read WD[k]', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const e=WD['ENERGY'];"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a data export with || (it would turn a false flag true)', {'helpdata.js': 'export const GLOSSARY=false;', 'help.js': "import * as HD from './helpdata.js';const g=HD.GLOSSARY||true;"}, {'helpdata.js': '', 'help.js': ''}),
    ('a read in the else branch of the guard', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';typeof UI.NEW==='function'?0:UI.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a read after an if guard with an empty body', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';if(typeof UI.NEW==='function'){}UI.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a guard joined by || before ?', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';const x=a||typeof UI.NEW==='function'?UI.NEW():0;"}, {'ui.js': '', 'main.js': ''}),
    ('an if guard joined by ||', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';if(a||typeof UI.NEW==='function'){UI.NEW()}"}, {'ui.js': '', 'main.js': ''}),
    ('a read after the && chain of the guard ends', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';typeof UI.NEW==='function'&&a||UI.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a guard on another name', {'ui.js': 'export const NEW=()=>1;export const NEW2=()=>1;', 'main.js': "import * as UI from './ui.js';typeof UI.NEW2==='function'&&UI.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a static namespace alias const U=UI', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';const U=UI;U.NEW();"}, {'ui.js': '', 'main.js': ''}),
    ('a static alias of a data namespace W2.ENERGY', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const W2=WD;const e=W2.ENERGY;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a chained .then(m=>m).then(x=>x.newFn())', {'avatar.js': 'export function newFn(){}', 'main.js': "import('./avatar.js').then(m=>m).then(x=>x.newFn());"}, {'avatar.js': '', 'main.js': ''}),
    ('a module object passed on f(UI)', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';f(UI);"}, {'ui.js': '', 'main.js': ''}),
    ("precedence: 'x'+WD.ENERGY??''", {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const s='x'+WD.ENERGY??'';"}, {'world_data.js': '', 'avatar.js': ''}),
    ('precedence: 2*WD.ENERGY??1', {'world_data.js': 'export const ENERGY=5;', 'avatar.js': "import * as WD from './world_data.js';const s=2*WD.ENERGY??1;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('precedence: !WD.FLAG??1', {'world_data.js': 'export const FLAG=true;', 'avatar.js': "import * as WD from './world_data.js';const s=!WD.FLAG??1;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('a function export read as data WD.fn??0', {'world_data.js': 'export function fn(){}', 'avatar.js': "import * as WD from './world_data.js';(WD.fn??0)();"}, {'world_data.js': '', 'avatar.js': ''}),
    ('an arrow export read as data', {'world_data.js': 'export const fn=(a)=>a;', 'avatar.js': "import * as WD from './world_data.js';const f=WD.fn??null;"}, {'world_data.js': '', 'avatar.js': ''}),
    ('export {NEW as default} with import d from', {'ui.js': 'const NEW=1;export {NEW as default};', 'main.js': "import d from './ui.js';"}, {'ui.js': '', 'main.js': ''}),
    ("the previous ship's code imports a name that is gone", {'ui.js': 'export const b=1;', 'main.js': ''}, {'ui.js': 'export const a=1;', 'main.js': "import {a} from './ui.js';"}),
    ("the previous ship's code imports a module that is gone", {'main.js': ''}, {'old.js': 'export const a=1;', 'main.js': "import {a} from './old.js';"}),
    ('export default (a form it does not know)', {'ui.js': 'export default 1;', 'main.js': ''}, {'ui.js': '', 'main.js': ''}),
    ('export * (a form it does not know)', {'ui.js': "export * from './state.js';", 'main.js': ''}, {'ui.js': '', 'main.js': ''}),
    ('a destructuring export (a form it does not know)', {'ui.js': 'export const {a,b}=o;', 'main.js': ''}, {'ui.js': '', 'main.js': ''}),
]
CONTROLS = [   # the same shapes written safely: none may be reported
    ('a new export read through the namespace with a guard at the use', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';const f=n=>typeof UI.NEW==='function'?UI.NEW(n):'';"}, {'ui.js': '', 'main.js': ''}),
    ('a new data export read with ?? fallbacks', {'world_data.js': 'export const ENERGY=5;export const SOON=[];', 'avatar.js': "import * as WD from './world_data.js';const e=WD.ENERGY??3,s=f(WD.SOON??[]),o={a:WD.ENERGY??0};"}, {'world_data.js': '', 'avatar.js': ''}),
    ('guards that cover the read: the if body, the && rest, a ?: true branch', {'ui.js': 'export const NEW=()=>1;', 'main.js': "import * as UI from './ui.js';if(typeof UI.NEW==='function'&&ok){UI.NEW()}typeof UI.NEW==='function'&&UI.NEW(1);const x=ok&&typeof UI.NEW==='function'?UI.NEW():0;"}, {'ui.js': '', 'main.js': ''}),
    ('an alias that is only tested and read guarded', {'avatar.js': 'export function newFn(){}', 'main.js': "let AV=null;import('./avatar.js').then(m=>{AV=m});function f(){if(AV&&typeof AV.newFn==='function')AV.newFn()}"}, {'avatar.js': '', 'main.js': ''}),
    ('a module with nothing new, passed on in an object', {'sling.js': 'export const a=1;', 'main.js': "import * as sling from './sling.js';const LV={sling};LV.sling.a;"}, {'sling.js': 'export const a=1;', 'main.js': ''}),
    ('a guarded dynamic read', {'avatar.js': 'export function newFn(){}', 'main.js': "import('./avatar.js').then(m=>{if(typeof m.newFn==='function')m.newFn()});"}, {'avatar.js': '', 'main.js': ''}),
]


async def screen(b, path, sel, served, ds, init=None):
    """open one page with the files in `served` (path -> bytes) instead of this checkout's; (errors, blank pictures)"""
    errs = []
    c, pg = await new_page(b, 390, 844, errs=errs)
    if init:
        await pg.add_init_script(init)
    for f, body in served.items():
        typ = 'text/html; charset=utf-8' if f.endswith('.html') else 'text/css' if f.endswith('.css') else 'text/javascript'
        await pg.route('**/' + f, serve(body, typ))
    url = path
    if ds:
        url = path.replace('#', '?ds=1#', 1) if '#' in path else path + ('&' if '?' in path else '?') + 'ds=1'
    blank = []
    try:
        await pg.goto(P.BASE.rsplit('/', 1)[0] + '/' + url)
        await pg.wait_for_selector(sel, timeout=12000)
        await pg.wait_for_timeout(700)
        if ds:
            blank = await pg.evaluate(BLANK)
    except Exception as e:
        errs.append(f'not drawn: {sel} ({str(e).splitlines()[0][:80]})')
    await c.close()
    # a path clip torn down mid-download (the tests' media stand-in ends it at once): the browser reports that one aborted
    # request; it is the teardown doing its job (tests/world.py does the same), nothing else is let through
    return [e for e in errs if not ('/assets/al/path/' in e and e.endswith('(media, net::ERR_ABORTED)'))], blank


def serve(body, typ):
    async def h(route, request=None):
        await route.fulfill(status=200, content_type=typ, body=body)
    return h


# ---------- the learning history across a cache mix (mock backend) ----------
CLASS, PIN = 'EN-1234', '2468'   # the mock backend's test class; the pupils below are made-up names
HIST_PUPILS = {'off_new': 'בודק כבוי', 'off_old': 'בודק ישן', 'on': 'בודק זוכר', 'trim': 'בודק גוזם'}
RECORD = {'w': {'goal': 2, 'far': 1}, 'st': {'goal': [3, 0], 'far': [2, 1]}, 'pts': 50, 'day': '2026-11-20', 'streak': 2,
          'g': {'st': {'1-sling': 2}, 'ball': 0, 'ob': {'sling': 1}, 'plays': 3}, 'x': {'tries': [], 'prac': {}, 'seen': ['pic:guitar']}}


def post(api, d):
    with urllib.request.urlopen(urllib.request.Request(api, data=json.dumps(d).encode(), method='POST'), timeout=10) as r:
        return json.loads(r.read())


def on_server(api, name):
    return post(api, {'a': 'login', 'c': CLASS, 'n': name, 'p': PIN}).get('s') or {}


async def until(f, secs=15):
    for _ in range(secs * 4):
        v = f()
        if v: return v
        await asyncio.sleep(.25)
    return None


async def hist_device(b, api, name, record, old_state=None, switch=False, errs=None):
    """a device of the pupil, signed in, with `record` on it; old_state: js/state.js served from the previous ship.
    Returns (context, page, the save bodies' s parts as sent, the paths it loaded)"""
    c, pg = await new_page(b, 390, 844, api=api, errs=errs)
    rec = dict(record, u={'c': CLASS, 'n': name, 'p': PIN})
    await pg.add_init_script("try{if(!sessionStorage.getItem('seeded')){sessionStorage.setItem('seeded','1');localStorage.setItem('aam-unit1-v1'," + json.dumps(json.dumps(rec)) + ")" + (";localStorage.setItem('wi_hist','1')" if switch else '') + "}}catch(e){}")
    if old_state is not None:
        await pg.route('**/js/state.js', serve(old_state, 'text/javascript'))
    saves, paths = [], []
    def req(r):
        paths.append(r.url.split('?')[0].rsplit('/', 1)[-1])
        if r.method == 'POST' and r.url.startswith(api) and r.post_data and r.post_data.startswith('{"a":"save"'):
            body = r.post_data; saves.append(body[body.index(',"s":') + 5:-1])
    pg.on('request', req)
    await pg.goto(P.BASE); await pg.wait_for_selector('.title .sb', timeout=20000)
    return c, pg, saves, paths


async def history_mix(b, api):
    errs = []
    for n in HIST_PUPILS.values():
        r = post(api, {'a': 'register', 'c': CLASS, 'n': n, 'p': PIN})
        check(f'history, test setup: a made-up pupil is on the mock backend', r.get('ok') or r.get('e') == 'taken', r)
    old_state = git('show', f'{PREV}:js/state.js').stdout
    # the switch off: the same record saved by this checkout and by the previous ship's js/state.js, byte for byte
    ca, a, sa, pa = await hist_device(b, api, HIST_PUPILS['off_new'], RECORD, errs=errs)
    cb, bb, sb, _ = await hist_device(b, api, HIST_PUPILS['off_old'], RECORD, old_state=old_state, errs=errs)
    await until(lambda: sa and sb)
    check('history, switch off: the save is the same bytes as the previous ship\'s save of the same record', bool(sa) and sa[:1] == sb[:1], [x[:1] and x[0][:120] for x in (sa, sb)])
    stored = await a.evaluate("({keys:Object.keys(localStorage).sort(),rec:JSON.parse(localStorage.getItem('aam-unit1-v1')||'{}')})")
    check('history, switch off: js/hist.js is not loaded, the switch is not stored, the record holds no history', 'hist.js' not in pa and 'wi_hist' not in stored['keys'] and 'h' not in stored['rec'], [stored['keys'], 'hist.js' in pa])
    await ca.close(); await cb.close()
    # the switch on: the history is made from the record and saved
    name = HIST_PUPILS['on']
    cn, n, sn, _ = await hist_device(b, api, name, RECORD, switch=True, errs=errs)
    h = await until(lambda: (on_server(api, name).get('h') or {}).get('i'))
    check('history, switch on: the device makes the history from the record and saves it', bool(h) and 'w:goal' in h and 'w:far' in h, h)
    # the same pupil on trainer.html, the classic trainer: it keeps its own record format (its pack() has no h, for good,
    # whatever ship the class has), so it is the device that saves over the history. One right answer there saves.
    co, o = await new_page(b, 390, 844, api=api, errs=errs)
    rec = dict(RECORD, st={'goal': [3, 0], 'far': [2, 1], 'sea': [1, 0]}, w={'goal': 2, 'far': 1, 'sea': 1}, u={'c': CLASS, 'n': name, 'p': PIN})
    await o.add_init_script("try{localStorage.setItem('aam-unit1-v1'," + json.dumps(json.dumps(rec)) + ")}catch(e){}")
    await o.goto(P.BASE.rsplit('/', 1)[0] + '/trainer.html'); await o.wait_for_selector('#app .hero', timeout=20000)
    tp = await o.evaluate('award(10),S.pts')
    gone = await until(lambda: (lambda s: s.get('pts') == tp and 'h' not in s)(on_server(api, name)))
    check('history, test setup: a save from trainer.html replaced the record on the server without the history', bool(gone), on_server(api, name))
    await co.close()
    # the device with the history comes back: it joins the server's record and saves the history back by itself
    await n.reload(); await n.wait_for_selector('#view .scr', timeout=20000)
    back = await until(lambda: (lambda s: s.get('pts') == tp and (s.get('h') or {}).get('i', {}).get('w:goal'))(on_server(api, name)))
    check('history, switch on: the device with the history saves it back after an old device erased it', bool(back), on_server(api, name).get('h'))
    await cn.close()
    # a device without the switch, the same pupil: it keeps the history in its own saves
    cf, f, sf, pf = await hist_device(b, api, name, dict(RECORD, pts=tp + 10), errs=errs)
    kept = await until(lambda: (lambda s: s.get('pts') == tp + 10 and (s.get('h') or {}).get('i', {}).get('w:goal'))(on_server(api, name)))
    check('history, switch off, a record with a history: the device keeps it in its saves', bool(kept), on_server(api, name))
    await cf.close()
    # review of #194, S4: a history past the kept items is kept pruned on the device, as saved: a pull then finds nothing
    # new and the device does not save again at every pull
    name = HIST_PUPILS['trim']
    big = {'v': 1, 'i': {f'x:item-{j:03d}': [1, 300 + j, 1, 1, 0, 2, 0] for j in range(150)}, 'mx': {}}
    ct, t, st_, _ = await hist_device(b, api, name, dict(RECORD, h=big), switch=True, errs=errs)
    saved = await until(lambda: len((on_server(api, name).get('h') or {}).get('i', {})))
    local = await t.evaluate("Object.keys((JSON.parse(localStorage.getItem('aam-unit1-v1')||'{}').h||{}).i||{}).length")
    check('history, 150 exam items: the device keeps the 100 it saves', saved == 100 and local == 100, [saved, local])
    await asyncio.sleep(3); n0 = len(st_)
    await t.reload(); await t.wait_for_selector('#view .scr', timeout=20000); await asyncio.sleep(5)
    check('history: opened again, the pull finds nothing new, so no save', len(st_) == n0, [n0, len(st_)])
    await ct.close()
    # review of #194, S2: the switch does not stay in the address (a copied link must not switch another device on)
    cs, sw = await new_page(b, 390, 844, errs=errs)
    addr = {}
    for v in ('1', '0'):
        await sw.goto(P.BASE + f'?hist={v}&x=y#map'); await sw.wait_for_selector('#view .scr', timeout=20000)
        addr[v] = await sw.evaluate("[location.search+location.hash, localStorage.getItem('wi_hist')]")
    check('history: ?hist=1 switches the device on and leaves the address; ?hist=0 switches it off and leaves too',
          addr == {'1': ['?x=y#map', '1'], '0': ['?x=y#map', None]}, addr)
    await cs.close()
    check('history: no page errors, console errors or failed requests', not errs, errs[:6])


async def main():
    if git('cat-file', '-e', PREV + '^{commit}').returncode:
        check(f'the previous ship ({PREV}) is in this clone (run: git fetch origin main)', False)
        print(f"\n{len(fails)} FAILED: " + '; '.join(fails)); sys.exit(1)
    files = changed()
    print(f'previous ship {PREV} = {git("rev-parse", "--short", PREV).stdout.decode().strip()}; {len(files)} files differ and existed then: {", ".join(files)}')
    # ---------- without a browser ----------
    for what, now, prev in MUTANTS:
        bad, added, unknown = static_check(now, prev)
        check(f'static self-test, a mutant: {what} is reported', bool(bad or unknown), (bad, unknown))
    for what, now, prev in CONTROLS:
        bad, added, unknown = static_check(now, prev)
        check(f'static self-test, a control: {what} is not reported', not bad and not unknown, (bad, unknown))
    js = sorted(f for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js'))
    now = {f: open(os.path.join(ROOT, 'js', f), encoding='utf-8').read() for f in js}
    prev = {f: git('show', f'{PREV}:js/{f}').stdout.decode() for f in js if git('cat-file', '-e', f'{PREV}:js/{f}').returncode == 0}
    bad, added, unknown = static_check(now, prev)
    check(f'every import and export in js/ (now and in the previous ship) is a form the reader knows ({len(now)} + {len(prev)} modules)', not unknown, unknown[:5])
    for m, names in added.items():
        for n, uses in names.items():
            print(f'  new since the previous ship: js/{m} exports {n}; used: ' + ('; '.join(uses) or 'by no other module'))
    check(f'no export added since the previous ship is bound by name or read unguarded ({sum(len(v) for v in added.values())} added)', not bad, bad)
    # ---------- in the browser ----------
    procs = P.start_servers(mock=True)
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=P.CHROME, args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            ui = open(os.path.join(ROOT, 'js', 'ui.js'), encoding='utf-8').read()
            broken = re.sub(r'^export const spr=', 'const spr=', ui, count=1, flags=re.M)
            e, _ = await screen(b, 'index.html#', '.scr.title .btn', {'js/ui.js': broken.encode()}, False)
            check('browser self-test: an old copy without a named export the new code imports is seen as a broken page', broken != ui and any('spr' in x for x in e), e[:3])
            ungated = ui.replace('globalThis.__wiSettles===true&&', '', 1)
            # a main.js that cannot put the pictures back: this checkout's, with its settling switched off (not the previous
            # ship's, which may settle them itself once a ship has the gate; review after the bump to 72d80d3)
            main_ = open(os.path.join(ROOT, 'js', 'main.js'), encoding='utf-8').read()
            nosettle = main_.replace('function dsSettle(root){', 'function dsSettle(root){return;', 1)
            e, blank = await screen(b, 'index.html#collection', '.scr.coll', {'js/ui.js': ungated.encode(), 'js/main.js': nosettle.encode()}, True)
            check('browser self-test: stand-ins written for a main.js that cannot put them back are seen as blank pictures', ungated != ui and nosettle != main_ and bool(blank), (blank, e[:2]))
            mixes = [('this checkout alone', {})]
            olds = {f: git('show', f'{PREV}:{f}').stdout for f in files}
            for f in files:
                mixes.append((f'{f} from the previous ship', {f: olds[f]}))
            if not QUICK:
                for f in files:
                    mixes.append((f'every changed file from the previous ship except {f}', {g: olds[g] for g in files if g != f}))
                mixes.append(('every changed file from the previous ship', dict(olds)))
            for what, served in mixes:
                bad_here = []
                for ds in (False, True):
                    for name, path, sel in SCREENS:
                        e, blank = await screen(b, path, sel, served, ds, INIT.get(name))
                        if e or blank:
                            bad_here.append((name, 'flag on' if ds else 'flag off', e[:2], blank[:3]))
                check(f'{what}: {len(SCREENS)} screens, flag off and on, drawn with no error and no blank picture', not bad_here, bad_here[:4])
            # the welcome film (flag on): the previous ship's js/intro.js, which knows nothing of the sound hold, next to this
            # js/dsflag.js, js/audio.js and js/state.js. Closed after the 4 s fallback, the game must not stay silent: dsflag
            # lets the hold go when the overlay leaves the page (review of #116). The old file is served for the new address
            # too, as if the browser still had it.
            if git('cat-file', '-e', f'{PREV}:js/intro.js').returncode == 0:
                old_intro = git('show', f'{PREV}:js/intro.js').stdout
                c, pg = await new_page(b, 390, 844, errs=[])
                await pg.add_init_script("window.__osc=[];for(const C of [AudioScheduledSourceNode,AudioBufferSourceNode,OscillatorNode])if(Object.prototype.hasOwnProperty.call(C.prototype,'start')){const S0=C.prototype.start;C.prototype.start=function(...a){__osc.push(document.documentElement.classList.contains('wi-intro-open'));return S0.apply(this,a)}}")
                await pg.route(re.compile(r'.*/js/intro\.js(\?.*)?$'), serve(old_intro, 'text/javascript'))
                held = None
                try:
                    await pg.goto(P.BASE.rsplit('/', 1)[0] + '/index.html?ds=1&intro=1#')
                    await pg.wait_for_selector('#wi-intro .wi-intro__skip', timeout=12000)
                    await pg.wait_for_timeout(6000)
                    await pg.locator('#wi-intro .wi-intro__skip').click(); await pg.wait_for_timeout(800)
                    await pg.evaluate('__osc.length=0'); await pg.mouse.click(30, 760); await pg.wait_for_timeout(300)
                    await pg.evaluate("void import('./js/audio.js').then(a=>a.SND.tap())"); await pg.wait_for_timeout(1200)
                    held = await pg.evaluate("({open:document.documentElement.classList.contains('wi-intro-open'),sounds:__osc.length})")
                except Exception as e:
                    held = {'error': str(e).splitlines()[0][:80]}
                await c.close()
                check('js/intro.js from the previous ship, flag on, the film closed at 6 s: the hold is let go and the game makes sound', bool(held) and held.get('open') is False and held.get('sounds', 0) > 0, held)
            await history_mix(b, f'http://127.0.0.1:{P.API_PORT}/')
            await b.close()
    finally:
        for p in procs: p.terminate()
    print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    asyncio.run(main())
