"""PATH shim: under MC_DRY=1 only the read allowlist runs; everything else exits 97 and is logged."""
import ast
import json
import os
import unittest

from lib import config, proc
from shim import _shim
from testing import shimtools
from tests.test_isolation import python_files

LINEAR_MUTATION = '{"query":"mutation { issueUpdate(id: \\"x\\", input: {}) { success } }"}'
LINEAR_QUERY = '{"query":"query { viewer { id } }"}'

LEAKS = [
    ['gh', 'run', 'rerun', '5', '--job', '6'],
    ['git', 'fetch', '--quiet', 'origin', 'main'],
    ['git', 'worktree', 'remove', '--force', '/tmp/x'],
    ['docker', 'compose', '-p', 'review1', 'down'],
    ['osascript', '-e', 'display notification "x"'],
    ['gh', 'api', '-F', 'x=1', 'repos/acme/shop/issues'],
    ['gh', 'api', '--input', 'f', 'repos/acme/shop/issues'],
    ['gh', 'api', '-X', 'POST', 'repos/acme/shop/actions/runs/1/pending_deployments'],
    ['gh', 'api', 'graphql', '-f', 'query=mutation { enqueuePullRequest(input: {}) { clientMutationId } }'],
    ['gh', 'issue', 'close', '3'],
    ['gh', 'label', 'create', 'mc:todo'],
    ['gh', 'pr', 'close', '7'],
    ['gh', 'pr', 'comment', '7', '--body-file', '-'],
    ['gh', 'pr', 'merge', '7'],
    ['gh', 'pr', 'edit', '7', '--add-label', 'self-approve'],
    ['orca', 'terminal', 'send', '--terminal', 'h1', '--text', 'x'],
    ['orca', 'agent', 'launch', '--agent', 'codex'],
    ['orca', 'worktree', 'create', '--name', 'x'],
    ['security', 'find-generic-password', '-s', 'x', '-w'],
    ['gh', 'api', '-XPOST', 'repos/acme/shop/pulls/1/merge'],
    ['gh', 'api', '-X=PUT', 'repos/acme/shop/pulls/1/merge'],
    ['gh', 'api', 'graphql', '-F', 'query=@m.graphql'],
    ['curl', '-sS', 'https://api.linear.app/graphql', '-d', '{"query":"mutation { x }"}'],
    ['curl', '-sS', 'https://sentry.io/api/0/x/', '--data', 'x'],
    ['curl', '-sS', 'https://sentry.io/api/0/x/', '-T', 'file'],
    ['gh', 'api', 'repos/acme/shop/issues', '-ftitle=x'],
    ['gh', 'api', 'graphql', '-Fquery=@m.graphql'],
    ['gh', 'api', 'graphql', '--input=m.json'],
    ['curl', '-sS', '-XDELETE', 'https://sentry.io/api/0/x/'],
    ['curl', '-sS', '-d{"a":1}', 'https://sentry.io/api/0/x/'],
    ['curl', '-sS', 'https://api.linear.app/graphql', '--data', '@mut.json'],
    ['curl', '-sS', 'https://sentry.io/api/0/x/', 'https://example.com/x'],
    ['curl', '-sS', '-o', '/tmp/x', 'https://sentry.io/api/0/x/'],
    ['git', 'branch', '-a', '-D', 'x'],
]
READS = [
    ['gh', 'pr', 'view', '7', '--json', 'state'],
    ['gh', 'pr', 'list', '--json', 'number'],
    ['gh', 'issue', 'list'],
    ['gh', 'search', 'prs', '--review-requested=@me'],
    ['gh', 'auth', 'status'],
    ['gh', 'api', 'repos/acme/shop/pulls/7/files?per_page=100', '--paginate', '--slurp'],
    ['gh', 'api', 'graphql', '-f', 'query=query($n:Int!){repository{pullRequest(number:$n){state}}}', '-F', 'n=7'],
    ['git', '-C', '/tmp', 'log', '--oneline'],
    ['git', 'status', '--porcelain'],
    ['git', '--version'],
    ['gh', '--version'],
    ['git', 'worktree', 'list', '--porcelain'],
    ['git', 'remote', '-v'],
    ['git', 'config', '--get', 'remote.origin.url'],
    ['orca', 'agent', 'installed', '--worktree', 'current', '--json'],
    ['orca', 'worktree', 'list', '--json'],
    ['orca', 'terminal', 'read', '--terminal', 'h1', '--screen', '--json'],
    ['docker', 'ps', '--format', '{{json .}}'],
    ['curl', '-sS', '-X', 'GET', 'https://sentry.io/api/0/projects/'],
]


class DryMode(unittest.TestCase):
    def setUp(self):
        self.fakes = shimtools.fake_bin()

    def test_known_leaks_refused(self):
        for argv in LEAKS:
            result = shimtools.through(argv, self.fakes)
            self.assertEqual(result.returncode, 97, argv)
        self.assertEqual(shimtools.ran(self.fakes), [])
        refused = [row['argv'] for row in shimtools.log_rows(self.fakes) if row['verdict'] == 'refused']
        self.assertEqual(refused, [['curl', '[redacted]'] if argv[0] == 'curl' else argv for argv in LEAKS])

    def test_curl_linear_mutation_refused_and_query_runs(self):
        url = ['curl', '-sS', 'https://api.linear.app/graphql', '--data-binary', '@-']
        self.assertEqual(shimtools.through(url, self.fakes, input=LINEAR_MUTATION).returncode, 97)
        self.assertEqual(shimtools.through(url, self.fakes, input=LINEAR_QUERY).returncode, 0)
        self.assertEqual(len(shimtools.ran(self.fakes)), 1)
        other = ['curl', '-sS', 'https://example.com/x']
        self.assertEqual(shimtools.through(other, self.fakes).returncode, 97)

    def test_allowlist_reads_run(self):
        for argv in READS:
            self.assertEqual(shimtools.through(argv, self.fakes).returncode, 0, argv)
        self.assertEqual(shimtools.ran(self.fakes), [list(a) for a in READS])

    def test_linear_config_stdin_through_real_shim(self):
        from lib import keys
        argv = ['curl', '-sS', '--fail-with-body', '-K', '-', 'https://api.linear.app/graphql']
        for body, code in [(LINEAR_MUTATION, 97), (LINEAR_QUERY, 0)]:
            config = f'header = "Authorization: fixture"\ndata-binary = {keys._quote(body)}\n'
            self.assertEqual(shimtools.through(argv, self.fakes, input=config).returncode, code)
        self.assertEqual(shimtools.ran(self.fakes), [argv])

    def test_live_mode_passes_through(self):
        result = shimtools.through(['orca', 'terminal', 'send', '--terminal', 'h1'], self.fakes, dry=False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(shimtools.ran(self.fakes)), 1)

    def test_proc_kill_refused_in_dry_mode(self):
        os.environ['MC_DRY'] = '1'
        try:
            with self.assertRaises(proc.DryRefused):
                proc.kill(os.getpid())
        finally:
            del os.environ['MC_DRY']


# Functions that forward an argv their callers build: the callers' literal arguments are the heads.
PASS_THROUGH = {('gh.py', '_json'): None, ('gh.py', 'api'): ['gh', 'api'], ('gh.py', 'graphql'): ['gh', 'api', 'graphql'],
                ('orca.py', 'call'): ['orca'], ('dashboard', 'orca_ok'): ['orca'], ('machine.py', 'git'): ['git'],
                ('releases.py', 'git'): ['git'], ('release_lib.py', 'git'): ['git']}
# Functions that start our own scripts (adapters); those scripts' commands go through the shim.
OWN_RUNNERS = {('areas.py', '_run_adapter'), ('adapter', 'issues'), ('linear_lib.py', 'gql')}
LOCAL_READS = {'lsof', 'ps', 'pgrep', 'du'}
EXCUSED_PARTS = ('run-tests', 'tests', 'testing', 'shim')


def literal_head(node):
    if isinstance(node, ast.BinOp):
        return literal_head(node.left)
    if not isinstance(node, ast.List):
        return None
    head = []
    for element in node.elts:
        if isinstance(element, ast.Constant) and isinstance(element.value, str):
            head.append(element.value)
        else:
            break
    return head


def own_script(node):
    """Direct invocation of a bundled script, optionally using the current interpreter."""
    args = node.elts if isinstance(node, ast.List) else []
    if args and ast.unparse(args[0]) == 'sys.executable':
        args = args[1:]
    return bool(args) and isinstance(args[0], ast.JoinedStr) and 'PLUGIN' in ast.dump(args[0])


def call_name(call):
    f = call.func
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
        return f'{f.value.id}.{f.attr}'
    return f.id if isinstance(f, ast.Name) else None


def enclosing(tree):
    """Call node -> name of the innermost function around it (None at module level)."""
    out = {}

    def visit(node, fn):
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            if isinstance(child, ast.Call):
                out[id(child)] = fn
            visit(child, inner)
    visit(tree, None)
    return out


def pass_through_head(base, name, call):
    for (file, fn), prefix in PASS_THROUGH.items():
        module = file.removesuffix('.py')
        if (base == file and name == fn) or (fn != '_json' and name == f'{module}.{fn}'):
            if prefix is None:
                return literal_head(call.args[0]) if call.args else None
            return prefix + [a.value for a in call.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
    return False


def collect_heads():
    heads, problems = {}, []
    for path in python_files():
        rel = os.path.relpath(path, config.PLUGIN)
        if any(part in rel.split(os.sep) for part in EXCUSED_PARTS):
            continue
        base = os.path.basename(path)
        tree = ast.parse(open(path, encoding='utf-8').read())
        owner = enclosing(tree)
        for call in [n for n in ast.walk(tree) if isinstance(n, ast.Call)]:
            name, fn = call_name(call), owner.get(id(call))
            where = f'{rel}:{call.lineno}'
            if name in ('proc.run', 'proc.check') and call.args:
                if (base, fn) in PASS_THROUGH or (base, fn) in OWN_RUNNERS or own_script(call.args[0]):
                    continue
                head = literal_head(call.args[0])
            else:
                head = pass_through_head(base, name, call)
                if head is False or (base, fn) in PASS_THROUGH:
                    continue
            if not head:
                problems.append(f'{where}: no literal head')
            else:
                heads[where] = head
    return sorted(heads.items()), problems


class Kinds(unittest.TestCase):
    def test_write_kinds(self):
        cases = [
            (['git', 'subtree', 'push', '--prefix', 'x', 'origin', 'b'], 'push'),
            (['git', 'send-pack', 'origin', 'b'], 'push'),
            (['git', 'lfs', 'push', 'origin'], 'push'),
            (['git', 'my-alias'], 'push'),
            (['git', 'commit', '-m', 'x'], None),
            (['git', 'fetch', 'origin'], None),
            (['gh', 'api', '-H', 'Accept: application/vnd.github+json', '-X', 'PUT', 'repos/o/r/pulls/1/merge'], 'merge'),
            (['gh', 'pr', 'edit', '7', '--add-label', 'x'], 'label'),
            (['gh', 'pr', 'edit', '7', '--add-label', 'x', '--title', 'y'], 'push'),
        ]
        for argv, kind in cases:
            self.assertEqual(_shim.classify(argv[0], argv[1:]), ('write', kind), argv)

    def test_curl_config_with_other_lines_is_a_write(self):
        argv = ['-sS', '--fail-with-body', '-K', '-', 'https://sentry.io/api/0/x/']
        self.assertEqual(_shim.classify('curl', argv, 'header = "Authorization: Bearer k"\n'), ('read', None))
        self.assertEqual(_shim.classify('curl', argv, 'header = "A: b"\nrequest = "DELETE"\n')[0], 'write')
        self.assertEqual(_shim.classify('curl', argv, 'header = "A: b"\ndata-binary = "x"\n')[0], 'write')
        linear = ['-sS', '--fail-with-body', '-K', '-', 'https://api.linear.app/graphql']
        self.assertEqual(_shim.classify('curl', linear, 'header = "A: b"\ndata-binary = "{\\"query\\":\\"{ viewer { id } }\\"}"\n'),
                         ('read', None))
        self.assertEqual(_shim.classify('curl', linear, 'data-binary = "@mutation.json"\n')[0], 'write')


class CommandClassification(unittest.TestCase):
    LINEAR = ['-sS', '--fail-with-body', '-K', '-', 'https://api.linear.app/graphql']

    def linear(self, query):
        from lib import keys
        body = json.dumps({'query': query, 'variables': {}})
        return _shim.classify('curl', self.LINEAR, f'header = "A: b"\ndata-binary = {keys._quote(body)}\n')

    def test_linear_body_decoded_before_the_check(self):
        self.assertEqual(self.linear('query { viewer { id } }'), ('read', None))
        self.assertEqual(self.linear('{ viewer { id } }'), ('read', None))
        for query in ('\nmutation { issueUpdate { success } }', '\tmutation { x }', 'mutation { x }'):
            self.assertEqual(self.linear(query), ('write', 'tracker'), repr(query))
        escaped = '{"query": "mutat\\u0069on { x }"}'
        from lib import keys
        self.assertEqual(_shim.classify('curl', self.LINEAR, f'data-binary = {keys._quote(escaped)}\n'), ('write', 'tracker'))

    def test_kinds(self):
        cases = [
            (['gh', 'issue', 'edit', '7', '--title', 'example'], ('write', 'tracker')),
            (['gh', 'issue', 'view', '7'], ('read', None)),
            (['gh', 'label', 'create', 'example'], ('write', 'label')),
            (['gh', 'run', 'rerun', '7'], ('write', 'merge')),
            (['gh', 'run', 'cancel', '7'], ('write', 'merge')),
            (['gh', 'run', 'view', '7'], ('read', None)),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/actions/runs/7/pending_deployments'], ('write', 'merge')),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/actions/runs/7/rerun'], ('write', 'merge')),
            (['gh', 'api', '-X', 'PATCH', 'repos/o/r/issues/7'], ('write', 'tracker')),
            (['gh', 'api', 'repos/o/r/issues/7'], ('read', None)),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/issues/7/labels'], ('write', 'label')),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/pulls/7/comments'], ('write', 'push')),
            (['gh', 'api', 'graphql', '-f', 'query=mutation { addLabelsToLabelable { clientMutationId } }'],
             ('write', 'label')),
            (['gh', 'api', 'graphql', '-f', 'query=mutation { removeLabelsFromLabelable { clientMutationId } }'],
             ('write', 'label')),
            (['gh', 'api', 'graphql', '-f', 'query=mutation { updatePullRequest { clientMutationId } }'],
             ('write', 'push')),
            (['gh', 'pr', '-R', 'o/r', 'merge', '5'], ('write', 'merge')),
            (['gh', 'pr', '--repo=o/r', 'merge', '5'], ('write', 'merge')),
            (['gh', 'pr', '-R', 'o/r', 'view', '5'], ('read', None)),
            (['gh', 'api', '/graphql', '-f', 'query=mutation { mergePullRequest(input: {}) { clientMutationId } }'],
             ('write', 'merge')),
            (['gh', 'api', 'graphql', '-f', 'query=mutation { enablePullRequestAutoMerge(input: {}) { clientMutationId } }'],
             ('write', 'merge')),
            (['gh', 'api', 'graphql', '-F', 'query=@m.graphql'], ('write', 'merge')),
            (['gh', 'api', 'graphql', '-f', 'query=query { viewer { login } }', '-f', 'q=mutation testing'], ('read', None)),
            (['curl', '-X', 'POST', 'https://api.linear.app/graphql', '-d', '{"query":"mutation { x }"}'], ('write', 'tracker')),
            (['curl', '-X', 'PUT', 'https://api.github.com/repos/o/r/pulls/1/merge'], ('write', 'merge')),
            (['curl', '-X', 'POST', 'https://example.com/x'], ('write', 'unknown')),
            (['gh', 'workflow', 'run', 'ci'], ('write', 'release')),
            (['gh', 'release', 'create', 'v1'], ('write', 'release')),
            (['gh', 'pr', 'review', '--approve'], ('write', 'approval')),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/pulls/7/reviews'], ('write', 'approval')),
            (['gh', 'api', '-X', 'POST', 'repos/o/r/actions/workflows/7/dispatches'], ('write', 'release')),
            (['git', 'rebase', '-x', 'git push', 'main'], ('write', 'push')),
            (['git', 'rebase', '--exec=git push', 'main'], ('write', 'push')),
            (['git', 'submodule', 'foreach', 'git push'], ('write', 'push')),
            (['git', 'bisect', 'run', 'sh', 'x'], ('write', 'push')),
            (['git', 'filter-branch', '--all'], ('write', 'push')),
            (['git', '-c', 'alias.x=!git push', 'x'], ('write', 'push')),
            (['git', '-c', 'core.hooksPath=/dev/null', 'push'], ('write', 'push')),
            (['git', '-c', 'core.askPass=', '-c', 'gc.auto=0', 'config', '--get', 'x'], ('write', None)),
            (['git', '-c', 'core.askPass=', 'ls-remote', '--', 'origin', 'HEAD'], ('write', None)),
            (['git', '-c', 'core.askPass=', 'clone', 'url', 'folder'], ('write', None)),
            (['git', '-c', 'core.askPass=', '--version'], ('write', None)),
            (['git', 'grep', '-n', 'x', 'origin/main'], ('read', None)),
            (['git', 'grep', '-O', 'x'], ('write', None)),
            (['git', 'ls-tree', '-r', 'origin/main'], ('read', None)),
            (['git', 'show-ref', '-q', 'refs/heads/main'], ('read', None)),
            (['git', 'archive', 'origin/main', 'src'], ('write', None)),
            (['gh', 'pr', 'checkout', '7', '--detach'], ('write', None)),
            (['git', 'rebase', 'origin/main'], ('write', None)),
            (['git', 'ls-remote', 'origin'], ('read', None)),
            (['git', 'branch', '--list', 'feat/*'], ('read', None)),
            (['git', 'branch', '-vv', '--no-color'], ('read', None)),
            (['orca', 'terminal', '--terminal', 'show', 'send', '--text', 'x'], ('write', None)),
            (['orca', 'terminal', 'read', '--terminal', 'h1'], ('read', None)),
            (['docker', 'compose', '-p', 'ps', 'down', '-v'], ('write', None)),
            (['docker', 'compose', '-p', 'review1', 'ps'], ('read', None)),
        ]
        for argv, expected in cases:
            self.assertEqual(_shim.classify(argv[0], argv[1:]), expected, argv)


class Classified(unittest.TestCase):
    def test_no_absolute_binary_in_proc_calls(self):
        heads, _ = collect_heads()
        absolute = [(w, h) for w, h in heads if '/' in h[0]]
        self.assertEqual(absolute, [])

    def test_every_command_in_code_is_classified(self):
        heads, problems = collect_heads()
        self.assertEqual(problems, [])
        self.assertGreater(len(heads), 20)
        fakes = shimtools.fake_bin()
        for where, head in heads:
            if head[0] in LOCAL_READS:
                continue
            self.assertIn(head[0], shimtools.SHIMMED, f'{where}: {head[0]} does not go through the shim')
            before = len(shimtools.log_rows(fakes))
            result = shimtools.through(head, fakes)
            rows = shimtools.log_rows(fakes)
            self.assertEqual(len(rows), before + 1, f'{where}: {head} not logged')
            verdict = rows[-1]['verdict']
            self.assertIn(verdict, ('read', 'refused'), where)
            self.assertEqual(result.returncode, 0 if verdict == 'read' else 97, f'{where}: {head}')


if __name__ == '__main__':
    unittest.main()
