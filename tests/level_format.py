#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The level format v1 (docs/CONTENT_FORMAT.md, content/schema/, tools/level_check.py): python3 tests/level_format.py

  - every good fixture (content/fixtures/good/) passes the checker, and every bad one (content/fixtures/bad/) fails with
    the rule its name starts with (`dup_en__case.json` fails on dup_en), the file rules included: a key twice in one
    object, NaN or Infinity, a byte-order mark, a file over the size cap; a level at every length cap fits the cap;
  - the schema files say the same as the checker: with the jsonschema package (when installed) every good fixture
    passes, every `schema__` fixture fails, and every other bad fixture passes the schema (its rule is beyond a schema);
  - in JavaScript too (the game's side): every pattern of the schema compiles in node, the good fixtures match, and the
    character fixtures (markup, bidi, zero width, the wrong script, a final newline) do not;
  - the release index: one built in a temporary folder from the sample passes; an entry that differs from its file,
    names a missing file or is listed twice fails; and the game's own content/released.json (engineer 1's, once it
    is on game) passes with every level it names;
  - the sample fixture (good/sample_unit1.json) is unit 1 of js/data.js word for word (the teacher's words exactly),
    and every word's history key `w:<en>` is one js/hist.js accepts."""
import glob, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import level_check as L

fails = []


def check(what, ok, info=None):
    print(('PASS ' if ok else 'FAIL ') + what + ('' if ok or info is None else '   <- ' + str(info)[:300]))
    if not ok:
        fails.append(what)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


good = sorted(glob.glob(os.path.join(ROOT, 'content/fixtures/good/*.json')))
bad = sorted(glob.glob(os.path.join(ROOT, 'content/fixtures/bad/*.json')))
check(f'fixtures present ({len(good)} good, {len(bad)} bad)', len(good) >= 3 and len(bad) >= 25)
for p in good:
    e = L.check_file(p)
    check(f'good {os.path.basename(p)}: no error', not e, e)
for p in bad:
    want = os.path.basename(p).split('__')[0]
    codes = {c for c, _, _ in L.check_file(p)}
    check(f'bad {os.path.basename(p)}: fails on {want}', want in codes, sorted(codes))
# the size cap is not too tight: a level of 40 items at every length cap, pretty-printed, passes and fits
he40, tmp_lv = 'ש' * 40, None
full = {'v': 1, 'id': 'lvl_' + 'f' * 30, 'ver': 9999, 'kind': 'words', 'grade': 12, 'subject': 'en', 'week': '2026-12-27',
        'title': 'ת' * 40, 'items': [{'id': f'{i:02d}' + 'z' * 18, 'en': f'{i:02d}' + 'e' * 38, 'he': he40,
                                       'sentence': 's' * 120, 'src': 'ע' * 20, 'ours': True} for i in range(40)]}
raw = json.dumps(full, ensure_ascii=False, indent=2).encode()
v, e = L.parse(raw)
check(f'a level at every length cap ({len(raw)} bytes, indented) is under the {L.MAX_BYTES}-byte cap and passes',
      not e and not L.check_level(v) and len(raw) < L.MAX_BYTES, (len(raw), e or L.check_level(v)))

# ---- the schema files, read by a real JSON Schema implementation ----
try:
    import jsonschema
except ImportError:
    jsonschema = None
    print('SKIP the jsonschema cross-check (package not installed); the checker reads the same schema files')
if jsonschema:
    V = jsonschema.Draft202012Validator(L.schema('level.v1.json'))
    jsonschema.Draft202012Validator.check_schema(L.schema('level.v1.json'))
    jsonschema.Draft202012Validator.check_schema(L.schema('released.v1.json'))
    for p in good:
        check(f'jsonschema: good {os.path.basename(p)} passes', V.is_valid(load(p)))
    for p in bad:
        n = os.path.basename(p)
        if n.startswith('json__'):
            continue   # not JSON at all (a key twice, NaN, a byte-order mark): no schema reads it
        if n.startswith('schema__'):
            check(f'jsonschema: {n} fails', not V.is_valid(load(p)))
        else:
            check(f'jsonschema: {n} passes the schema (its rule is the checker\'s)', V.is_valid(load(p)))

# ---- the same patterns in JavaScript (the game re-checks with them) ----
JS = r"""
const fs=require('fs'),[schemaPath,...files]=process.argv.slice(1),S=JSON.parse(fs.readFileSync(schemaPath,'utf8'));
const pats=[];(function walk(s,path){if(s&&typeof s==='object'){if(typeof s.pattern==='string')pats.push([path,new RegExp(s.pattern)]);
 for(const [k,v] of Object.entries(s))walk(v,path+'/'+k)}})(S,'');
const props=S.properties,ip=props.items.items.properties,out={};
for(const f of files){const o=JSON.parse(fs.readFileSync(f,'utf8'));let ok=true;
 for(const k of['id','week','title'])if(typeof o[k]==='string'&&!new RegExp(props[k].pattern).test(o[k]))ok=false;
 for(const it of o.items||[])for(const k of Object.keys(ip))if(ip[k].pattern&&typeof it[k]==='string'&&!new RegExp(ip[k].pattern).test(it[k]))ok=false;
 out[f.split('/').pop()]=ok}
console.log(JSON.stringify({n:pats.length,out}))"""
CHARS = ['schema__markup_en', 'schema__amp_he', 'schema__bidi_he', 'schema__zero_width_en', 'schema__hebrew_in_en',
         'schema__latin_in_he', 'spaces__newline_end', 'schema__bad_item_id', 'schema__week', 'schema__id_too_long']
r = subprocess.run(['node', '-e', JS, os.path.join(ROOT, 'content/schema/level.v1.json'), *good,
                    *[os.path.join(ROOT, f'content/fixtures/bad/{n}.json') for n in CHARS]], capture_output=True, text=True)
try:
    js = json.loads(r.stdout)
except ValueError:
    js = None
check('node: the schema\'s 8 patterns compile', js is not None and js['n'] == 8, r.stderr[-300:])
if js:
    check('node: every good fixture matches every pattern', all(js['out'][os.path.basename(p)] for p in good), js['out'])
    check('node: markup, "&", bidi, zero width, the wrong script, a final newline, a bad id or week do not match',
          all(js['out'][n + '.json'] is False for n in CHARS), {n: js['out'].get(n + '.json') for n in CHARS})

# ---- the release index and the sample level ----
sample = load(os.path.join(ROOT, 'content/fixtures/good/sample_unit1.json'))
tmp = tempfile.mkdtemp()
try:
    os.makedirs(os.path.join(tmp, 'content', 'levels'))
    shutil.copy(os.path.join(ROOT, 'content/fixtures/good/sample_unit1.json'), L.level_path(tmp, sample['id'], sample['ver']))
    ix = {'v': 1, 'levels': [{k: sample[k] for k in ('id', 'ver', 'grade', 'subject', 'week', 'title')}]}
    check('an index of the sample (in a temporary folder) passes', not L.check_index(ix, tmp), L.check_index(ix, tmp))
    for what, f in (('an entry whose title differs from its file', lambda x: x['levels'][0].update(title='אחר')),
                    ('an entry naming a missing file', lambda x: x['levels'][0].update(ver=99)),
                    ('an entry listed twice', lambda x: x['levels'].append(dict(x['levels'][0]))),
                    ('an unknown key', lambda x: x.update(extra=1))):
        y = json.loads(json.dumps(ix)); f(y)
        check(f'the index fails with {what}', bool(L.check_index(y, tmp)))
finally:
    shutil.rmtree(tmp)
real = os.path.join(ROOT, 'content/released.json')
if os.path.exists(real):
    e = L.check_index(load(real))
    check('the game\'s content/released.json and every level it names pass', not e, e)
else:
    print('SKIP content/released.json (the game\'s index is not on this branch yet)')
data = open(os.path.join(ROOT, 'js/data.js'), encoding='utf-8').read()
unit1 = [w.split('|') for w in re.search(r"\n1:'([^']*)'", data).group(1).split(';')]
check('the sample level is unit 1 of js/data.js word for word, in order, none marked ours',
      [[i['en'], i['he']] for i in sample['items']] == unit1 and not any(i['ours'] for i in sample['items']))
KEYRE = re.compile(r'[a-z]{1,3}:[^\x00-\x1f\x7f]{1,40}')   # js/hist.js KEYRE
check('every word\'s history key w:<en> is one js/hist.js accepts (good fixtures and the sample)',
      all(KEYRE.fullmatch('w:' + i['en']) for p in good for i in load(p)['items']) and all(KEYRE.fullmatch('w:' + i['en']) for i in sample['items']))
lv = load(os.path.join(ROOT, 'content/fixtures/good/longest.json'))
check('the longest level id and item id still fit public.items.item_key (64)',
      max(len(lv['id']) + 1 + len(i['id']) for i in lv['items']) <= L.ITEM_KEY_MAX and len(lv['id']) == 34)

print(f"\n{'ALL PASSED' if not fails else str(len(fails)) + ' FAILED: ' + '; '.join(fails)}")
sys.exit(1 if fails else 0)
