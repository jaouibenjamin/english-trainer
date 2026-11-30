#!/usr/bin/env python3
"""The checker of the level format v1 (docs/CONTENT_FORMAT.md). Standard library only.

    python3 tools/level_check.py content/levels/lvl_x.v1.json ...   # check level files
    python3 tools/level_check.py --index content/released.json      # check the release index and every level it names

The structure comes from content/schema/level.v1.json and released.v1.json themselves (one source: the patterns and
limits are read from the schema, not copied here). On top of it, the rules a schema cannot hold:
  nfc      every string is in Unicode NFC
  spaces   no space at either end, no two spaces in a row
  dup_id   item ids are unique in a level
  dup_en   English words are unique in a level, ignoring case
  url      no URL-like text ("://", "www.")
  week     a real date, and a Sunday (the school week starts on Sunday; an ISO week starts on Monday)
  key_len  "<level id>/<item id>" fits public.items.item_key (64)
  index    an index entry matches its level file (id, ver, grade, subject, week, title), and no entry is listed twice
and, on the file itself (check_file):
  size     at most MAX_BYTES (a full level of 40 items at every length cap is about 17 KB)
  json     strict JSON: UTF-8 without a byte-order mark, no key twice in one object (Python's json would keep the last),
           no NaN or Infinity (not JSON; Python's json accepts them)
Every error is (code, where, message). Exit code 0 only when every file passes."""
import datetime, json, os, re, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_DIR = os.path.join(ROOT, 'content', 'schema')
ITEM_KEY_MAX = 64          # public.items.item_key (supabase/migrations/0001_schema.sql)
MAX_BYTES = 32768          # a level or index file
_schemas = {}


def schema(name):
    if name not in _schemas:
        with open(os.path.join(SCHEMA_DIR, name), encoding='utf-8') as f:
            _schemas[name] = json.load(f)
    return _schemas[name]


def _validate(s, x, where, out):
    """the subset of JSON Schema 2020-12 our two schemas use; every keyword they use is handled, nothing else"""
    t = s.get('type')
    if 'const' in s and (x != s['const'] or isinstance(x, bool) != isinstance(s['const'], bool)):   # true is not 1 (review of #238, 11)
        return out.append(('schema', where, f'must be {s["const"]!r}'))
    if 'enum' in s and (x not in s['enum'] or isinstance(x, bool)):
        return out.append(('schema', where, f'must be one of {s["enum"]}'))
    if t == 'object':
        if not isinstance(x, dict):
            return out.append(('schema', where, 'must be an object'))
        for k in s.get('required', []):
            if k not in x:
                out.append(('schema', f'{where}.{k}', 'is missing'))
        props = s.get('properties', {})
        for k, v in x.items():
            if k in props:
                _validate(props[k], v, f'{where}.{k}', out)
            elif s.get('additionalProperties') is False:
                out.append(('schema', f'{where}.{k}', 'is not a known key'))
    elif t == 'array':
        if not isinstance(x, list):
            return out.append(('schema', where, 'must be a list'))
        if len(x) < s.get('minItems', 0) or len(x) > s.get('maxItems', 10 ** 9):
            out.append(('schema', where, f'must have {s.get("minItems", 0)} to {s.get("maxItems")} entries, has {len(x)}'))
        for i, v in enumerate(x):
            _validate(s['items'], v, f'{where}[{i}]', out)
    elif t == 'integer':
        if not isinstance(x, int) or isinstance(x, bool):
            return out.append(('schema', where, 'must be a whole number'))
        if x < s.get('minimum', x) or x > s.get('maximum', x):
            out.append(('schema', where, f'must be {s.get("minimum")} to {s.get("maximum")}'))
    elif t == 'string':
        if not isinstance(x, str):
            return out.append(('schema', where, 'must be text'))
        if len(x) < s.get('minLength', 0) or len(x) > s.get('maxLength', 10 ** 9):
            out.append(('schema', where, f'must be {s.get("minLength", 0)} to {s.get("maxLength")} characters'))
        pat = s.get('pattern')
        if pat is not None and not re.search(pat[:-1] + r'\Z' if pat.endswith('$') else pat, x):   # Python's $ also matches before a final newline; JSON Schema's (ECMA) does not
            out.append(('schema', where, 'has a character that is not allowed'))
    elif t == 'boolean':
        if not isinstance(x, bool):
            out.append(('schema', where, 'must be true or false'))


def _strings(x, where):
    if isinstance(x, str):
        yield where, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(v, f'{where}.{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _strings(v, f'{where}[{i}]')


def check_level(lv):
    """every error of one level, [] when it is good"""
    out = []
    _validate(schema('level.v1.json'), lv, '$', out)
    for where, s in _strings(lv, '$'):
        if unicodedata.normalize('NFC', s) != s:
            out.append(('nfc', where, 'is not in Unicode NFC'))
        if s != s.strip() or '  ' in s:
            out.append(('spaces', where, 'has a space at an end or two in a row'))
        if '://' in s or 'www.' in s.lower():
            out.append(('url', where, 'looks like a web address'))
    wk = lv.get('week') if isinstance(lv, dict) else None
    if isinstance(wk, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', wk):
        try:
            if datetime.date.fromisoformat(wk).weekday() != 6:
                out.append(('week', '$.week', f'{wk} is not a Sunday'))
        except ValueError:
            out.append(('week', '$.week', f'{wk} is not a date'))
    items = lv.get('items') if isinstance(lv, dict) else None
    if isinstance(items, list):
        ids, ens = set(), set()
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            iid, en = it.get('id'), it.get('en')
            if isinstance(iid, str):
                if iid in ids:
                    out.append(('dup_id', f'$.items[{i}].id', f'{iid!r} is used twice'))
                ids.add(iid)
                if isinstance(lv.get('id'), str) and len(lv['id']) + 1 + len(iid) > ITEM_KEY_MAX:
                    out.append(('key_len', f'$.items[{i}].id', f'the database key would be longer than {ITEM_KEY_MAX}'))
            if isinstance(en, str):
                k = en.casefold()
                if k in ens:
                    out.append(('dup_en', f'$.items[{i}].en', f'{en!r} is in the level twice'))
                ens.add(k)
    return out


def level_path(root, lid, ver):
    """a level file: <root>/content/levels/<id>.v<ver>.json"""
    return os.path.join(root, 'content', 'levels', f'{lid}.v{ver}.json')


def check_index(ix, root=ROOT):
    """every error of the release index and of each level it names (looked up under root, as level_path)"""
    out = []
    _validate(schema('released.v1.json'), ix, '$', out)
    if out:
        return out
    seen = set()
    for i, e in enumerate(ix['levels']):
        w = f'$.levels[{i}]'
        if (e['id'], e['ver']) in seen:
            out.append(('index', w, 'is listed twice'))
        seen.add((e['id'], e['ver']))
        p = level_path(root, e['id'], e['ver'])
        try:
            with open(p, 'rb') as f:
                lv, errs = parse(f.read())
        except OSError as ex:
            out.append(('index', w, f'its level file cannot be read: {os.path.relpath(p, root)} ({type(ex).__name__})'))
            continue
        out += [(c, f'{os.path.relpath(p, root)} {wh}', m) for c, wh, m in (errs or check_level(lv))]
        if errs:
            continue
        for k in ('id', 'ver', 'grade', 'subject', 'week', 'title'):
            if lv.get(k) != e[k]:
                out.append(('index', f'{w}.{k}', f'is {e[k]!r} but the level file says {lv.get(k)!r}'))
    return out


class _Bad(ValueError):
    pass


def _pairs(kv):
    o = {}
    for k, v in kv:
        if k in o:
            raise _Bad(f'the key {k!r} is in one object twice')
        o[k] = v
    return o


def _const(name):
    raise _Bad(f'{name} is not JSON')


def parse(raw):
    """bytes -> (value, errors): the size cap, then strict JSON"""
    if len(raw) > MAX_BYTES:
        return None, [('size', '$', f'the file is {len(raw)} bytes, more than {MAX_BYTES}')]
    if raw.startswith(b'\xef\xbb\xbf'):
        return None, [('json', '$', 'starts with a byte-order mark')]
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_const), []
    except _Bad as e:
        return None, [('json', '$', str(e))]
    except (UnicodeDecodeError, ValueError) as e:
        return None, [('json', '$', f'not valid JSON in UTF-8 ({type(e).__name__})')]


def check_file(path):
    """every error of one level file: the file itself, then the level"""
    with open(path, 'rb') as f:
        lv, errs = parse(f.read())
    return errs or check_level(lv)


def load(path):
    """a file parsed strictly; ValueError with the reason when it is not acceptable JSON"""
    with open(path, 'rb') as f:
        v, errs = parse(f.read())
    if errs:
        raise ValueError('; '.join(f'{c}: {m}' for c, _, m in errs))
    return v


def main(argv):
    if not argv:
        print(__doc__); return 2
    bad = 0
    if argv[0] == '--index':
        for p in argv[1:]:
            with open(p, 'rb') as f:
                ix, errs = parse(f.read())
            errs = errs or check_index(ix)
            bad += bool(errs)
            print(('FAIL ' if errs else 'ok   ') + p)
            for c, w, m in errs: print(f'  {c}: {w} {m}')
    else:
        for p in argv:
            errs = check_file(p)
            bad += bool(errs)
            print(('FAIL ' if errs else 'ok   ') + p)
            for c, w, m in errs: print(f'  {c}: {w} {m}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
