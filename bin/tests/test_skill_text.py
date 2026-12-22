"""The skill text: references exist, the area contract matches the code, no personal paths, the fixed limits."""
import os
from pathlib import Path
import re
import unittest

from lib import areas, config

SKILL = os.path.join(config.PLUGIN, 'skills', 'mission-control')
OPTIONAL_AREAS = {'releases', 'bugs', 'team_reviews', 'notify'}
DEFAULTS = {'tracker': 'tracker-files', 'approval': 'approval-human', 'audit': 'audit-default'}


def text_files():
    for folder, _, files in os.walk(SKILL):
        for name in files:
            if name.endswith('.md'):
                yield os.path.join(folder, name)


def read(*parts):
    return open(os.path.join(SKILL, *parts), encoding='utf-8').read()


class References(unittest.TestCase):
    def test_every_reference_in_table_exists(self):
        table = read('core', '09-references.md')
        names = re.findall(r'^\| (reference/[\w-]+\.md) \|', table, re.M)
        self.assertGreater(len(names), 8)
        for name in names:
            self.assertTrue(os.path.isfile(os.path.join(SKILL, name)), name)
        listed = set(names)
        for name in os.listdir(os.path.join(SKILL, 'reference')):
            self.assertIn(f'reference/{name}', listed, f'{name} is not in the reference table')

    def test_every_area_in_contract_has_a_default_or_is_optional(self):
        text = read('reference', 'areas.md')
        for area in config.AREAS:
            self.assertIn(f'`{area}`', text)
            if area in OPTIONAL_AREAS:
                self.assertRegex(text, rf'\| `{area}` \|[^\n]*\| optional')
            else:
                self.assertRegex(text, rf'\| `{area}` \|[^\n]*\| required, default `{DEFAULTS[area]}`')

    def test_contract_table_matches_areas_commands(self):
        rows = re.findall(r'^\| `(\w+)` \| `([\w-]+)` \| (READ|WRITE `\w+`) \|', read('reference', 'areas.md'), re.M)
        found = {}
        for area, command, kind in rows:
            found.setdefault(area, {})[command] = areas.READ if kind == 'READ' else kind.split('`')[1]
        expected = {a: c for a, c in areas.COMMANDS.items() if c}
        self.assertEqual(found, expected)

    def test_no_absolute_home_paths(self):
        for path in text_files():
            text = open(path, encoding='utf-8').read()
            self.assertNotRegex(text, r'/(Users|home)/\w|~/mission-control/', path)

    def test_config_reference_names_every_top_level_key(self):
        text = read('reference', 'config.md')
        for key in config.TOP_LEVEL:
            self.assertIn(f'`{key}', text)


FIXED_LIMITS = ('never push to the base branch', 'never `--admin`', 'never merge over red checks',
                'never put the self-approve label on')


class CoreParts(unittest.TestCase):
    def test_every_default_step_has_a_spec(self):
        for step in config.DEFAULT_STEPS:
            path = os.path.join(SKILL, 'steps', f'{step.name}.md')
            self.assertTrue(os.path.isfile(path), step.name)
            self.assertIn('Gate', open(path, encoding='utf-8').read(), step.name)

    def test_fixed_limits_present_in_core(self):
        text = read('core', 'hard-limits.md').lower()
        for limit in FIXED_LIMITS:
            self.assertIn(limit.lower(), text)
        self.assertIn('local/hard-limits.md', text)

    def test_skill_md_is_a_stub(self):
        text = read('SKILL.md')
        self.assertLess(len(text.splitlines()), 15)
        self.assertIn('PLAYBOOK.md', text)
        self.assertIn('mc-build', text)


class Settings(unittest.TestCase):
    """A setting that the code reads is in the text the agents read."""

    def test_every_project_key_the_code_reads_is_in_the_table(self):
        sources = [*Path(config.PLUGIN, 'bin', 'lib').glob('*.py'), Path(config.PLUGIN, 'bin', 'mc-setup')]
        code = '\n'.join(path.read_text(encoding='utf-8') for path in sources)
        keys = set(re.findall(r"workflow\.get\('(\w+)'|allows\('(\w+)'", code))
        names = {top or nested for top, nested in keys}
        self.assertLessEqual({'status', 'human_test_default', 'merge_queue'}, names)
        rows = [line.split('|')[1] for line in read('core', '03-flow.md').splitlines() if line.startswith('| `')]
        documented = set(re.findall(r'`(\w+):?`', ' '.join(rows)))
        self.assertLessEqual(names, documented)

    def test_every_write_kind_is_explained(self):
        interview = Path(config.PLUGIN, 'skills', 'mission-control-setup', 'reference', 'interview.md').read_text()
        for text in (read('core', '04-one-tick.md'), interview):
            for kind in config.WRITE_KINDS:
                self.assertIn(f'`{kind}`', text)


if __name__ == '__main__':
    unittest.main()
