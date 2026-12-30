#!/usr/bin/env python3
"""PreToolUse hook (matcher Bash, see .claude/settings.json): before `git commit` or `git push`, run the checks of the
`personal-data` job of .github/workflows/security.yml on what would be committed or pushed. No network.

The rules are not copied here: the key scan is tests/secret_guard.py, the storage-address pattern is read from the
workflow file. Exit 0: nothing found, or not a commit or push. Exit 2: blocked; stderr names the file and the rule,
never the matched text. A check that cannot run blocks too (docs/LESSONS.md, entry 23).

It sees what exists when the command starts: a file written and committed by the same command line is left to CI."""
import importlib.util, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORD = r'''(?:"[^"\n]*"|'[^'\n]*'|[^\s;&|()]+)'''
GIT = re.compile(r'\bgit((?:[ \t]+(?:-[Cc][ \t]+' + WORD + r'|--?[\w-]+(?:=' + WORD + r')?))*)[ \t]+(commit|push)(?![\w-])')
CD = re.compile(r'(?:^|[;&|(\n])[ \t]*cd[ \t]+(' + WORD + r')')


class Refuse(Exception):
    pass


def git(repo, *args, stdin=None):
    return subprocess.run(['git', '-C', repo, *args], input=stdin, capture_output=True, check=True).stdout


def names(repo, *args):
    return [n for n in git(repo, *args).decode('utf-8', 'surrogateescape').split('\0') if n]


def path_of(base, word):
    word = word.strip('"\'')
    if '$' in word or '`' in word:
        raise Refuse('the repository folder is a shell variable here; write its path out')
    return os.path.normpath(os.path.join(base, os.path.expanduser(word)))


def targets(command, cwd):
    """[(folder, 'commit' or 'push', the rest of that git command)]"""
    out = []
    for m in GIT.finditer(command):
        folder = cwd
        for c in CD.finditer(command[:m.start()]):
            folder = path_of(folder, c.group(1))
        for c in re.finditer(r'-C[ \t]+(' + WORD + ')', m.group(1)):
            folder = path_of(folder, c.group(1))
        out.append((folder, m.group(2), re.split(r'[;&|\n]', command[m.end():])[0]))
    return out


def blobs(repo, specs):
    """the contents of `rev:path` specs (':path' is the staged one), in one git process"""
    specs = [s for s in specs if '\n' not in s[0]]
    if not specs:
        return
    out = git(repo, 'cat-file', '--batch', stdin=''.join(s + '\n' for s, _ in specs).encode('utf-8', 'surrogateescape'))
    at = 0
    for _, path in specs:
        end = out.index(b'\n', at)
        head, at = out[at:end].split(), end + 1
        if head[-1] == b'missing':
            continue
        size = int(head[-1])
        if head[-2] == b'blob':
            yield path, out[at:at + size]
        at += size + 1


def to_commit(repo, command):
    yield from blobs(repo, [(':' + n, n) for n in names(repo, 'diff', '--cached', '--name-only', '-z', '--diff-filter=ACMRT')])
    # `git add … && git commit` and `git commit -a` take from the working tree, which is not staged yet at this point
    later = names(repo, 'diff', '--name-only', '-z', '--diff-filter=ACMRT')
    if re.search(r'\bgit\b[^;&|\n]*[ \t]add\b', command):
        later += names(repo, 'ls-files', '-z', '--others', '--exclude-standard')
    for n in later:
        p = os.path.join(repo, n)
        if os.path.isfile(p) and not os.path.islink(p):
            with open(p, 'rb') as f:
                yield n, f.read()


def to_push(repo, rest):
    """every file of every commit that no remote has: what is removed in a later commit is still pushed"""
    revs = ['HEAD']
    for w in rest.split():
        src = w.strip('"\'').lstrip('+').split(':')[0]
        if src and not src.startswith('-') and subprocess.run(
                ['git', '-C', repo, 'rev-parse', '-q', '--verify', src + '^{commit}'], capture_output=True).returncode == 0:
            revs.append(src)
    specs = []
    for c in git(repo, 'rev-list', *revs, '--not', '--remotes').decode().split():
        for n in names(repo, 'diff-tree', '-r', '-z', '--root', '--cc', '--no-commit-id', '--name-only', '--diff-filter=ACMRT', c):
            specs.append((f'{c}:{n}', n))
    yield from blobs(repo, specs)


def rules():
    spec = importlib.util.spec_from_file_location('secret_guard', os.path.join(ROOT, 'tests', 'secret_guard.py'))
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    with open(os.path.join(ROOT, '.github', 'workflows', 'security.yml'), encoding='utf-8') as f:
        m = re.search(r'grep -rlaiE "([^"]+)"', f.read())
    if not m:
        raise Refuse('the storage-address pattern is no longer found in security.yml')
    storage = re.compile(m.group(1).encode(), re.I)

    def check(path, raw):
        found = guard.scan_file(path, raw)
        if storage.search(raw):
            found.append('the storage address is written in it')
        return found
    return check


def run(command, cwd):
    found, check = set(), None
    for folder, what, rest in targets(command, cwd):
        if not os.path.isdir(folder) or subprocess.run(['git', '-C', folder, 'rev-parse', '--show-toplevel'], capture_output=True).returncode:
            continue
        repo = git(folder, 'rev-parse', '--show-toplevel').decode().rstrip('\n')
        check = check or rules()
        for path, raw in (to_commit(repo, command) if what == 'commit' else to_push(repo, rest)):
            found.update((path, rule) for rule in check(path, raw))
    return sorted(found)


def main():
    sys.dont_write_bytecode = True
    try:
        data = json.load(sys.stdin)
        command = data.get('tool_input', {}).get('command') or ''
        if not GIT.search(command):
            return 0
        found = run(command, data.get('cwd') or os.getcwd())
    except Refuse as e:
        print(f'BLOCKED, the personal-data scan could not run: {e}', file=sys.stderr)
        return 2
    except Exception as e:                  # the type only: a message could quote a file
        print(f'BLOCKED, the personal-data scan could not run ({type(e).__name__}).', file=sys.stderr)
        return 2
    if not found:
        return 0
    print('BLOCKED by the personal-data scan:', *[f'  {p}: {r}' for p, r in found[:10]], sep='\n', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
