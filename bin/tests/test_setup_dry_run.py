"""A scripted setup run with the real Claude CLI, read-only. Skipped unless MC_LLM_TESTS=1 and `claude` is on PATH."""
import json
import os
import pwd
import shutil
import tempfile
import unittest

from lib import config, proc
from tests.test_scan_local import fixture


@unittest.skipUnless(os.environ.get('MC_LLM_TESTS') == '1' and shutil.which('claude'), 'set MC_LLM_TESTS=1 to run')
class SetupDryRun(unittest.TestCase):
    def test_setup_dry_run(self):
        repo = fixture()
        home = os.path.join(tempfile.mkdtemp(), 'mc-home')
        log = os.path.join(tempfile.mkdtemp(), 'shim.log')
        empty = os.path.join(tempfile.mkdtemp(), 'empty.json')
        with open(empty, 'w') as f:
            json.dump({'mcpServers': {}}, f)
        # The CLI reads its own login from the keychain at start, so MC_DRY comes through the session settings (it then
        # binds every tool call) and only this run sees the real user home.
        env = {**os.environ, 'MISSION_CONTROL_HOME': home, 'MC_SHIM_LOG': log, 'HOME': pwd.getpwuid(os.getuid()).pw_dir}
        env.pop('MC_DRY', None)
        result = proc.run(['claude', '-p', '--plugin-dir', config.PLUGIN, '--strict-mcp-config', '--mcp-config', empty,
                           '--settings', json.dumps({'env': {'MC_DRY': '1'}}), '--disallowedTools=mcp__*', '--',
                           '/mission-control-setup'], cwd=repo, env=env, input='', timeout=600)
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertRegex(result.stdout.lower(), r'which repo')
        rows = [json.loads(line) for line in open(log)] if os.path.exists(log) else []
        self.assertEqual([r for r in rows if r['verdict'] != 'read' and not cli_own(r['argv'])], [])
        self.assertFalse(os.path.exists(os.path.join(home, 'config.toml')))


def cli_own(argv):
    """Calls of the CLI and the person's hooks, not of setup: the CLI's login read, hook posts to a local app."""
    return argv[:2] == ['security', 'find-generic-password'] or \
        (argv[0] == 'curl' and any(a.startswith('http://127.0.0.1:') for a in argv))


if __name__ == '__main__':
    unittest.main()
