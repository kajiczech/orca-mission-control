"""Public repo files: CI runs the test runner and a secret scan, every action is pinned by SHA, the README points to
the demo and the tests, SECURITY.md says where keys live."""
import os
import re
import unittest

from lib import config

ROOT = config.PLUGIN


def text(name):
    return open(os.path.join(ROOT, name), encoding='utf-8').read()


class RepoFiles(unittest.TestCase):
    def test_ci_runs_the_test_runner_and_gitleaks(self):
        ci = text('.github/workflows/ci.yml')
        self.assertIn('pull_request', ci)
        self.assertIn('python3 bin/run-tests', ci)
        self.assertRegex(ci, r'uses: gitleaks/gitleaks-action@')
        self.assertIn('macos', ci)

    def test_actions_pinned_by_sha(self):
        uses = re.findall(r'uses:\s*(\S+)', text('.github/workflows/ci.yml'))
        self.assertGreaterEqual(len(uses), 3)
        for action in uses:
            self.assertRegex(action, r'^[\w.-]+/[\w.-]+@[0-9a-f]{40}$', action)

    def test_readme_names_demo_and_run_tests(self):
        readme = text('README.md')
        for needed in ('bin/mc-demo', 'python3 bin/run-tests', '/mission-control-setup', '```mermaid', 'MC_DRY=1',
                       'docs/demo/'):
            self.assertIn(needed, readme)

    def test_security_and_contributing_exist(self):
        self.assertIn('keychain', text('SECURITY.md'))
        self.assertIn('handler', text('CONTRIBUTING.md'))
        self.assertIn('python3 bin/run-tests', text('CONTRIBUTING.md'))


if __name__ == '__main__':
    unittest.main()
