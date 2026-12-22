"""Public repo files: CI runs the test runner and a secret scan, every action is pinned by SHA, and the links in the
docs work."""
import os
from pathlib import Path
import re
import unittest

from lib import config

ROOT = config.PLUGIN


def text(name):
    return open(os.path.join(ROOT, name), encoding='utf-8').read()


def headings(path):
    """The anchors GitHub makes for the headings of a Markdown file."""
    found = re.findall(r'^#+ (.+)$', path.read_text(encoding='utf-8'), re.M)
    return {re.sub(r'[^\w -]', '', heading.lower()).replace(' ', '-') for heading in found}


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

    def test_every_local_link_in_the_docs_leads_somewhere(self):
        for path in (Path(ROOT, name) for name in ('README.md', 'CONTRIBUTING.md', 'SECURITY.md', 'docs/setup.md')):
            for link in re.findall(r'\]\((?!https?:)([^)]+)\)', path.read_text(encoding='utf-8')):
                name, _, anchor = link.partition('#')
                target = path.parent / name if name else path
                self.assertTrue(target.exists(), f'{path.name}: {link}')
                if anchor:
                    self.assertIn(anchor, headings(target), f'{path.name}: {link}')


if __name__ == '__main__':
    unittest.main()
