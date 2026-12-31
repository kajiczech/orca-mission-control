#!/usr/bin/env python3
"""The PATH shim. bin/shim/<tool> runs `_shim.py <tool> <args>`; this file finds the real tool after the shim folder.

Every call is classified (classify()): READ, or a WRITE of a kind (see config.WRITE_KINDS, or None for local
machine work). Under MC_DRY=1 only READ runs (and a key wrapper's
read of a keychain item that config.toml names); anything else exits 97. Each call is one line in $MC_SHIM_LOG."""
import json
import os
import re
import sys
import time

SHIM = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.dirname(SHIM))
from lib import proc  # noqa: E402

REFUSED = 97
LOG_LIMIT = 20 * 1024 * 1024  # bytes; one older file is kept beside it
GH_READ = {'pr': {'view', 'list', 'checks', 'diff', 'status'}, 'issue': {'view', 'list', 'status'},
           'run': {'view', 'list'}, 'repo': {'view'}, 'label': {'list'}, 'workflow': {'list', 'view'},
           'release': {'list', 'view'}, 'auth': {'status'}}
GIT_READ = {'log', 'show', 'rev-parse', 'cat-file', 'diff', 'status', 'merge-base', 'rev-list', 'ls-files',
            'for-each-ref', 'ls-remote', 'check-ignore', 'symbolic-ref', 'describe', 'blame', 'shortlog', 'ls-tree',
            'show-ref', 'name-rev', 'diff-tree', 'version', 'help'}
GIT_BRANCH_READ = {'--list', '--show-current', '-a', '-r', '-v', '-vv', '--all', '--remotes', '--no-color'}
GIT_LOCAL = {'add', 'commit', 'checkout', 'switch', 'restore', 'reset', 'rebase', 'merge', 'cherry-pick', 'revert',
             'stash', 'tag', 'branch', 'worktree', 'fetch', 'pull', 'init', 'clone', 'rm', 'mv', 'config', 'remote',
             'clean', 'apply', 'am', 'gc', 'notes', 'update-index', 'update-ref', 'sparse-checkout', 'submodule',
             'prune', 'reflog', 'fsck', 'maintenance', 'archive', 'grep'}
ORCA_READ_VERBS = {'list', 'show', 'read', 'worker-list', 'task-list', 'worker-read'}
READ_HOSTS = ('https://api.linear.app/', 'https://sentry.io/')
KEY_WRAPPERS = ('linear-gql', 'sentry-api')  # each passes the key to curl in a config on stdin (lib/keys.py)


def _git_args(argv):
    """git argv without global options (-C <dir>, -c k=v, --no-pager, --git-dir=...)."""
    args = list(argv)
    while args and args[0].startswith('-'):
        flag = args.pop(0)
        if flag in ('-C', '-c', '--git-dir', '--work-tree') and args:
            args.pop(0)
    return args


GH_API_VALUE_FLAGS = {'-X', '--method', '-H', '--header', '-q', '--jq', '-t', '--template', '--cache', '--hostname',
                      '-p', '--preview', '-f', '-F', '--field', '--raw-field', '--input'}
GH_API_BOOL_FLAGS = {'--paginate', '--slurp', '--silent', '-i', '--include', '--verbose'}
GH_API_DATA = {'-f', '-F', '--field', '--raw-field'}


def _gh_api_parse(args):
    """(method, fields, input, positionals, unknown flag seen) of `gh api` args, in every flag spelling."""
    method, fields, data_file, words, unknown = None, [], None, [], False
    i = 0
    while i < len(args):
        arg = args[i]
        flag, value = arg, None
        if arg.startswith('--') and '=' in arg:
            flag, value = arg.split('=', 1)
        elif arg.startswith('-') and not arg.startswith('--') and len(arg) > 2:
            flag, value = arg[:2], arg[2:].removeprefix('=')
        if not flag.startswith('-'):
            words.append(arg)
        elif flag in GH_API_BOOL_FLAGS and value is None:
            pass
        elif flag in GH_API_VALUE_FLAGS:
            if value is None:
                i += 1
                value = args[i] if i < len(args) else ''
            if flag in ('-X', '--method'):
                method = value.upper()
            elif flag in GH_API_DATA:
                fields.append((flag, value))
            elif flag == '--input':
                data_file = value
        else:
            unknown = True
        i += 1
    return method, fields, data_file, words, unknown


def _graphql_kind(text):
    if re.search(r'(?:add|submit|dismiss|delete)PullRequestReview\b', text):
        return 'approval'
    if re.search(r'(?:create|update|delete)Release\b', text):
        return 'release'
    if re.search(r'enqueuePullRequest|mergePullRequest|dequeue|enablePullRequestAutoMerge|mergeBranch', text):
        return 'merge'
    if re.search(r'addLabels|removeLabels', text):
        return 'label'
    return 'push'


def _rest_kind(path):
    """The write kind of a GitHub REST path."""
    path = path.partition('?')[0]
    if re.search(r'/pulls/[^/]+/reviews(?:/|$)', path):
        return 'approval'
    if re.search(r'/(?:releases|actions/workflows|dispatches)(?:/|$)', path):
        return 'release'
    if 'pending_deployments' in path or '/merge' in path or '/rerun' in path:
        return 'merge'
    if '/labels' in path:
        return 'label'
    if '/issues' in path and '/pulls' not in path:
        return 'tracker'
    return 'push'


def _gh_api(args):
    """('read', None) or ('write', kind) for `gh api ...`. A read is a known shape; everything else is a write."""
    method, fields, data_file, words, unknown = _gh_api_parse(args)
    path = words[0] if words else ''
    if path.lstrip('/') == 'graphql':
        query = ' '.join(v.split('=', 1)[1] for _, v in fields if v.startswith('query='))
        from_file = data_file is not None or any('=@' in v or v.startswith('@') for flag, v in fields
                                                 if flag in ('-F', '--field'))
        if from_file:
            return 'write', 'merge'  # the shim cannot read the query: the strongest kind
        if not unknown and method in (None, 'POST') and query.strip().startswith(('query', '{')) \
                and not re.search(r'\bmutation\b', query):
            return 'read', None
        return 'write', _graphql_kind(query)
    if not unknown and method in (None, 'GET') and not fields and data_file is None and len(words) == 1:
        return 'read', None
    return 'write', _rest_kind(path)


def _gh(args):
    while args and (args[0] in ('-R', '--repo') or args[0].startswith('--repo=')):
        args = args[1:] if '=' in args[0] else args[2:]
    if not args:
        return 'read', None
    if args[0] == 'api':
        return _gh_api(args[1:])
    words, rest = [], list(args)
    while rest and len(words) < 2:
        arg = rest.pop(0)
        if arg in ('-R', '--repo'):
            rest[:1] = []
        elif not arg.startswith('-'):
            words.append(arg)
    noun, verb = (words + ['', ''])[:2]
    if noun == 'search' or verb in GH_READ.get(noun, set()):
        return 'read', None
    if noun == 'pr' and verb == 'checkout':
        return 'write', None
    if noun == 'pr' and verb == 'merge':
        return 'write', 'merge'
    if noun == 'pr' and verb == 'review':
        return 'write', 'approval'
    if noun in ('workflow', 'release'):
        return 'write', 'release'
    if noun == 'pr' and verb == 'edit' and any(a.startswith(('--add-label', '--remove-label')) for a in args):
        edits = [a.split('=', 1)[0] for a in args[2:] if a.startswith('-')]
        if all(e in ('--add-label', '--remove-label', '--repo', '-R') for e in edits):
            return 'write', 'label'
    if noun == 'label':
        return 'write', 'label'
    if noun == 'issue':
        return 'write', 'tracker'
    if noun == 'run' and verb in ('rerun', 'cancel'):
        return 'write', 'merge'
    return 'write', 'push'


CURL_READ_FLAGS = {'-s', '-S', '-sS', '-Ss', '--silent', '--show-error', '-f', '--fail', '--fail-with-body'}
CURL_CONFIG_LINE = re.compile(r'^\s*(header|data|data-binary|data-raw|json)\s*=\s*"(.*)"\s*$')


def _unquote(value):
    """The text of a quoted curl config value (the reverse of lib/keys._quote)."""
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 't': '\t'}.get(m.group(1), m.group(1)), value)


def _curl_write_kind(urls):
    if len(urls) != 1:
        return 'unknown'
    url = urls[0]
    if url.startswith('https://api.linear.app/'):
        return 'tracker'
    if url.startswith('https://api.github.com/'):
        return _rest_kind(url)
    return 'unknown'


def _linear_read(body):
    """True when the GraphQL body is a query: decoded, then starts with `query` or `{`, and has no mutation."""
    try:
        query = (json.loads(body).get('query') or '').strip()
    except (ValueError, AttributeError):
        return False
    return query.startswith(('query', '{')) and not re.search(r'\bmutation\b', query)


def _curl(args, body):
    """A read is the key wrappers' shape only: read flags, `-K -` or `--data-binary @-` from stdin, one URL to a read
    host. In the stdin config only header lines, and for Linear one GraphQL query. All else writes; the kind comes
    from the host."""
    urls, rest, method, stdin_kind, shape = [], list(args), None, None, True
    while rest:
        arg = rest.pop(0)
        if arg.startswith('http://') or arg.startswith('https://'):
            urls.append(arg)
        elif arg in CURL_READ_FLAGS:
            pass
        elif arg in ('-X', '--request') and rest:
            method = rest.pop(0).upper()
        elif arg in ('-K', '--config') and rest[:1] == ['-']:
            rest.pop(0)
            stdin_kind = 'config'
        elif arg == '--data-binary' and rest[:1] == ['@-']:
            rest.pop(0)
            stdin_kind = 'body'
        else:
            shape = False
    write = ('write', _curl_write_kind(urls))
    if not shape or len(urls) != 1 or not urls[0].startswith(READ_HOSTS) or method not in (None, 'GET'):
        return write
    data = []
    if stdin_kind == 'body':
        data = [body or '']
    elif stdin_kind == 'config':
        for line in (body or '').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            match = CURL_CONFIG_LINE.match(line)
            if not match:
                return write
            if match.group(1) != 'header':
                data.append(_unquote(match.group(2)))
    if not data:
        return 'read', None
    if not urls[0].startswith('https://api.linear.app/') or method is not None or len(data) != 1:
        return write
    return ('read', None) if _linear_read(data[0]) else write


def _git(args):
    rest = _git_args(args)
    verdict, kind = _git_verb(rest)
    # A -c setting can name a program, so the call is no pure read. What it does to the remote is still up to the verb:
    # git ignores an alias with the name of a git command, and a program it starts meets this shim again.
    configured = any(a.startswith('-c') for a in args[:len(args) - len(rest)])
    return ('write', None) if configured and verdict == 'read' else (verdict, kind)


def _git_verb(rest):
    if not rest:
        return 'read', None  # git --version, --help, --exec-path
    verb = rest[0]
    flags = [a for a in rest[1:] if a.startswith('-')]
    # grep -O (--open-files-in-pager) starts a program.
    opens = any(a.startswith('--op') or ('O' in a and not a.startswith('--')) for a in flags)
    if verb in GIT_READ or (verb == 'grep' and not opens) or (verb == 'worktree' and rest[1:2] == ['list']) \
            or (verb == 'remote' and (rest[1:2] in (['-v'], ['get-url']) or len(rest) == 1)) \
            or (verb == 'config' and any(a.startswith('--get') or a == '--list' for a in rest)) \
            or (verb == 'branch' and all(a in GIT_BRANCH_READ for a in flags)
                and ('--list' in flags or len(flags) == len(rest) - 1)):
        return 'read', None
    runs_commands = (verb == 'rebase' and any(a in ('-x', '--exec') or a.startswith(('--exec=', '-x')) for a in rest)) \
        or rest[:2] == ['submodule', 'foreach']
    # Only known local verbs are local work; push and any other verb (subtree push, send-pack, lfs, an alias,
    # filter-branch) or a local verb that runs commands can change the remote.
    return ('write', None) if verb in GIT_LOCAL and not runs_commands else ('write', 'push')


DOCKER_COMPOSE_VALUE_FLAGS = {'-p', '--project-name', '-f', '--file', '--profile', '--env-file', '--project-directory'}


def _docker(args):
    if args[:1] == ['ps']:
        return 'read', None
    if args[:1] == ['compose']:
        rest = args[1:]
        while rest and rest[0] in DOCKER_COMPOSE_VALUE_FLAGS:
            rest = rest[2:]
        if rest[:1] in (['ps'], ['ls']):
            return 'read', None
    return 'write', None


def classify(tool, args, body=None):
    """('read', None) or ('write', kind). kind is a write switch, unknown, or None (local machine work)."""
    if args == ['--version']:
        return 'read', None
    if tool == 'gh':
        return _gh(args)
    if tool == 'git':
        return _git(args)
    if tool == 'orca':
        if args[:2] == ['agent', 'installed']:
            return 'read', None
        # `orca <noun> <verb> --flags`: a flag before the verb is not a read shape.
        return ('read', None) if len(args) >= 2 and not args[1].startswith('-') and args[1] in ORCA_READ_VERBS \
            else ('write', None)
    if tool == 'curl':
        return _curl(args, body)
    if tool == 'docker':
        return _docker(args)
    return 'write', None  # security, osascript and anything else


def _configured_key_items():
    from lib import config
    try:
        loaded = config.load()
    except config.ConfigError:
        return set()
    handlers = list(loaded.areas.values()) + [a for repo in loaded.repos for a in repo.areas.values()]
    return {h.settings['key_item'] for h in handlers if h.settings.get('key_item')}


def _parent_is_key_wrapper():
    words = proc.run(['ps', '-o', 'args=', '-p', str(os.getppid())], timeout=5).stdout.split()
    wrappers = {os.path.realpath(os.path.join(os.path.dirname(SHIM), name)) for name in KEY_WRAPPERS}
    script = words[1:2] if words and os.path.basename(words[0]).lower().startswith('python') else words[:1]
    return any(os.path.realpath(word) in wrappers for word in script)


def dry_key_read(tool, args):
    """Under MC_DRY a key wrapper may read a keychain item that config.toml names."""
    if tool != 'security' or len(args) != 6 or [args[0], args[1], args[3], args[5]] != \
            ['find-generic-password', '-s', '-a', '-w']:
        return False
    return args[2] in _configured_key_items() and _parent_is_key_wrapper()


def real_binary(tool):
    for folder in os.environ.get('PATH', '').split(os.pathsep):
        if not folder or proc.is_shim(folder):
            continue
        candidate = os.path.join(folder, tool)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def log(verdict, tool, args, kind=None):
    path = os.environ.get('MC_SHIM_LOG') or os.path.join(os.environ.get('MISSION_CONTROL_HOME') or
                                                          os.path.expanduser('~/mission-control'), 'shim.log')
    try:
        if os.path.exists(path) and os.path.getsize(path) > LOG_LIMIT:
            os.replace(path, path + '.1')
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'verdict': verdict, 'kind': kind,
                                'argv': [tool, *args], 'cwd': os.getcwd()}) + '\n')
    except OSError:
        pass


def reads_stdin_body(tool, args):
    config_stdin = any(a in ('-K', '--config') and args[i + 1:i + 2] == ['-'] for i, a in enumerate(args))
    return tool == 'curl' and (config_stdin or any(a in ('@-', '-d@-') or a.endswith('@-') for a in args))


def ask_owner(kind, tool, args):
    """One ask per write kind. The agent gets each refusal; the owner decides once, and lib/needs.py drops the ask when
    the kind is on."""
    from lib import config, needs, projects
    target = os.path.join(config.PROJECTS, 'needs.jsonl')
    ask_id = needs.WRITE_OFF + kind
    if any(row.get('id') == ask_id for row in projects.read_jsonl(target)):
        return
    os.makedirs(config.PROJECTS, exist_ok=True)
    command = ' '.join([tool, *args])[:160]
    projects.append_jsonl(target, {
        'time': time.strftime('%Y-%m-%d %H:%M'), 'item': None, 'id': ask_id,
        'ask': f'The {kind} write kind is off, so agents cannot do this: `{command}`. '
               f'Turn on [writes] {kind} in config.toml, or mark this resolved to keep it off.'})


def require_kind(kind, tool, args):
    """Refuse a write whose kind is off. A config this version cannot read allows nothing, and says so."""
    from lib import config
    try:
        allowed = config.load().writes[kind]
    except config.ConfigError as error:
        refuse(f'unreadable config ({error})', kind, tool, args)
    if not allowed:
        ask_owner(kind, tool, args)
        refuse(f'[writes] {kind} = false', kind, tool, args)


def follow_current():
    """Continue as the shim of the version the home runs now: a session keeps the PATH of the version that started it."""
    from lib import config
    current = os.path.realpath(os.path.join(config.HOME, 'bin', 'shim', '_shim.py'))
    if os.path.isfile(current) and current != os.path.realpath(__file__):
        proc.exec_self(current, sys.argv[1:])


def refuse(why, kind, tool, args):
    log('refused', tool, args, kind)
    sys.stderr.write(f'mission-control shim: {why} refuses `{tool} {" ".join(args[:3])}`\n')
    sys.exit(REFUSED)


def main():
    follow_current()
    tool, args = sys.argv[1], sys.argv[2:]
    body = sys.stdin.read() if reads_stdin_body(tool, args) else None
    verdict, kind = classify(tool, args, body)
    # Query strings, headers and request bodies may contain credentials.
    logged = ['[redacted]'] if tool == 'curl' else args
    if os.environ.get('MC_DRY') == '1' and verdict != 'read':
        if not dry_key_read(tool, args):
            refuse('MC_DRY=1', kind, tool, logged)
        verdict = 'key-read'
    if verdict == 'write' and kind == 'unknown':
        refuse('unclassified external write', kind, tool, logged)
    if verdict == 'write' and kind:
        require_kind(kind, tool, logged)
    real = real_binary(tool)
    if real is None:
        log('missing', tool, logged, kind)
        sys.stderr.write(f'mission-control shim: {tool} not found on PATH after the shim\n')
        sys.exit(127)
    log(verdict, tool, logged, kind)
    code = proc.passthrough([real, *args], input=body)
    if verdict == 'write' and kind and os.environ.get('MC_NO_ACTION_LOG') != '1':
        from lib import actions
        undo = actions.undo_hint([tool, *logged], kind) if code == 0 else ''
        actions.append(kind, [tool, *logged], os.getcwd(), os.environ.get('MC_ITEM'), undo, exit_code=code)
    sys.exit(code)


if __name__ == '__main__':
    main()
