#!/usr/bin/env python3
# suite:   # picked up by tests/all.py
"""The PreToolUse hook (.claude/hooks/scan_git.py) lets a clean commit through, blocks a finding, ignores other commands.
Everything is invented and built at run time, in a throwaway repository."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, '.claude', 'hooks', 'scan_git.py')
KEY = 'sb_' + 'secret_' + 'InventedForTheHook123'
ADDRESS = 'https://' + 'invented123' + '.cloudfront' + '.net/x.glb'
fails = 0


def ok(name, cond):
    global fails
    fails += not cond
    print(('PASS ' if cond else 'FAIL ') + name)


def hook(cwd, command):
    r = subprocess.run([sys.executable, HOOK], input=json.dumps({'tool_name': 'Bash', 'cwd': cwd, 'tool_input': {'command': command}}),
                       capture_output=True, text=True, timeout=20)
    return r.returncode, r.stderr


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, 'repo')
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                   GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t')
        g = lambda *a: subprocess.run(['git', '-C', repo, *a], env=env, check=True, capture_output=True)

        def put(name, text):
            with open(os.path.join(repo, name), 'w') as f:
                f.write(text)

        subprocess.run(['git', 'init', '-q', repo], env=env, check=True)
        put('a.txt', 'hello\n')
        g('add', 'a.txt')
        ok('a clean commit passes', hook(repo, 'git commit -m "tests: PREV_SHIP = abc1234 (ship 1)"') == (0, ''))
        g('commit', '-qm', 'one')

        put('b.txt', 'k = ' + KEY + '\n')
        g('add', 'b.txt')
        rc, err = hook(repo, 'git commit -m x')
        ok('a staged key-like string is blocked', rc == 2 and 'b.txt' in err and 'secret key' in err)
        ok('the message does not hold the matched text', KEY not in err and 'InventedForTheHook' not in err)
        ok('git -C is seen', hook(tmp, f'git -C {repo} commit -m x')[0] == 2)
        ok('cd first is seen', hook(tmp, f'cd {repo} && git commit -m x')[0] == 2)
        ok('a folder in a variable is refused', hook(tmp, 'cd "$W" && git commit -m x')[0] == 2)
        ok('a non-git command is ignored', hook(repo, 'ls -la && echo commit push') == (0, ''))
        ok('another git command is ignored', hook(repo, 'git log --grep push') == (0, ''))
        g('commit', '-qm', 'two')

        g('rm', '-q', 'b.txt')
        g('commit', '-qm', 'three')
        rc, err = hook(repo, 'git push origin HEAD')
        ok('a push with the string in an earlier commit is blocked', rc == 2 and 'b.txt' in err)
        g('update-ref', 'refs/remotes/origin/game', 'HEAD')
        ok('what a remote already has is not scanned again', hook(repo, 'git push origin game') == (0, ''))

        put('c.txt', ADDRESS + '\n')
        rc, err = hook(repo, 'git add c.txt && git commit -m x')
        ok('add and commit in one line: the new file is scanned (storage address)', rc == 2 and 'c.txt' in err and 'invented123' not in err)

    spec = os.path.join(ROOT, 'tests', 'cache_mix.py')
    sys.path.insert(0, os.path.dirname(HOOK))
    sys.dont_write_bytecode = True
    import scan_git
    with open(spec, 'rb') as f:
        ok('the PREV_SHIP file of this checkout scans clean', scan_git.rules()('tests/cache_mix.py', f.read()) == [])
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
