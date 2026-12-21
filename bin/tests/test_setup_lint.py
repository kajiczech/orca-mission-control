"""The setup skill text keeps its order: tools, repos first, ignore before any write, read-only connectors, doctor last."""
import os
import re
import unittest

from lib import config

SETUP = os.path.join(config.PLUGIN, 'skills', 'mission-control-setup')


def read(*parts):
    return open(os.path.join(SETUP, *parts), encoding='utf-8').read()


def steps():
    text = read('SKILL.md').split('## Steps, in this order', 1)[1].split('\n## ', 1)[0]
    return re.findall(r'^(\d+)\. (.*?)(?=^\d+\. |\Z)', text, re.M | re.S)


class SetupText(unittest.TestCase):
    def test_setup_lint_first_question_is_repos(self):
        body = read('SKILL.md').split('## Steps, in this order', 1)[1]
        first_ask = re.search(r'Ask: "([^"]+)"', body)
        self.assertIsNotNone(first_ask)
        self.assertIn('repo', first_ask.group(1).lower())
        self.assertEqual(body.count('Ask: "'), 1)
        self.assertIn('Ask nothing else before this answer', body)

    def test_setup_lint_ignore_check_before_any_write(self):
        body = read('SKILL.md')
        first_write = min(body.index(word) for word in ('setup_draft.save', 'setup_draft.finish', 'bin/mc-build', 'git init',
                                                       'local/skills/'))
        self.assertLess(body.index('bin/mc-ignore-check'), first_write)
        self.assertIn('This is the first write of setup', body)

    def test_setup_lint_connectors_are_read_only(self):
        text = read('reference', 'connectors.md')
        self.assertTrue(text.startswith('# Connected tools during setup\n\nRead only.'))
        self.assertIn('Never: post, comment, react, create, edit, delete', text)
        self.assertNotRegex(text.split('Never:')[0], r'\b(post|send|create|update|write) (a|an|the) ')

    def test_setup_lint_doctor_runs_last(self):
        found = steps()
        self.assertEqual(len(found), 10)
        self.assertIn('bin/mc-doctor', found[0][1])
        self.assertTrue(found[-1][1].startswith('**Doctor last.**'))
        self.assertIn('bin/mc-doctor', found[-1][1])

    def test_setup_lint_home_comes_from_the_environment(self):
        intro = read('SKILL.md').split('## Steps, in this order', 1)[0]
        self.assertIn('even when the folder does not exist yet', intro)
        self.assertIn('never another folder', intro)
        self.assertIn('already has `config.toml`', intro)

    def test_never_list_from_the_design(self):
        self.assertIn('It never: reads, prints or passes a key; pushes, opens a PR or writes to the user\'s repo; edits agent '
                      'settings or permissions that gate its own actions; creates GitHub labels or Linear states without '
                      'a yes; installs software without a yes; uses a browser other than Orca.', read('SKILL.md'))


if __name__ == '__main__':
    unittest.main()
