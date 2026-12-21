"""mc-build: the playbook is the concatenation of its sources, rebuilt only when a source changes."""
import os
import shutil
import tempfile
import time
import unittest

from lib import build, config

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
DOCS = '''
[[repos]]
id = "docs"
github = "acme/docs"
checkout = "~/src/docs"
base = "main"
orca_repo = "docs"
workspaces_root = "~/orca/workspaces/docs"
'''


def make_home(extra='', text=None):
    home = os.path.realpath(tempfile.mkdtemp())
    open(os.path.join(home, 'config.toml'), 'w').write(text if text is not None else BASE + extra)
    os.makedirs(os.path.join(home, 'local'))
    return home


def playbook(home):
    return open(os.path.join(home, 'PLAYBOOK.md'), encoding='utf-8').read()


class Build(unittest.TestCase):
    def test_playbook_rebuilt_when_a_spec_changes(self):
        home = make_home()
        os.makedirs(os.path.join(home, 'local', 'steps'))
        text = BASE + ''.join(
            f'\n[[steps]]\nname = "{s.name}"\ndriver = "{s.driver}"' + ('\nspec = "building.md"' if s.name == 'BUILDING' else '')
            for s in config.DEFAULT_STEPS) + '\n'
        open(os.path.join(home, 'config.toml'), 'w').write(text)
        spec = os.path.join(home, 'local', 'steps', 'building.md')
        open(spec, 'w').write('### BUILDING\n\nBuild with pairs.\n\nGate: green.\n')
        self.assertTrue(build.ensure(home))
        self.assertIn('Build with pairs.', playbook(home))
        open(spec, 'w').write('### BUILDING\n\nBuild alone.\n\nGate: green.\n')
        self.assertTrue(build.ensure(home))
        self.assertIn('Build alone.', playbook(home))
        self.assertNotIn('Build with pairs.', playbook(home))

    def test_playbook_rebuilt_when_local_rules_change(self):
        home = make_home()
        build.ensure(home)
        open(os.path.join(home, 'local', 'rules.md'), 'w').write('## My rules\n\n- Always run the linter twice.\n')
        self.assertTrue(build.ensure(home))
        self.assertIn('Always run the linter twice.', playbook(home))

    def test_off_step_absent_from_playbook(self):
        text = BASE + ''.join(f'\n[[steps]]\nname = "{s.name}"\ndriver = "{s.driver}"' + ('\non = false' if s.name == 'OWNER_TRY' else '')
                              for s in config.DEFAULT_STEPS) + '\n'
        home = make_home(text=text)
        build.ensure(home)
        self.assertNotIn('### OWNER_TRY', playbook(home))
        self.assertIn('### AUDIT', playbook(home))

    def test_build_refuses_without_fixed_limits(self):
        home = make_home()
        plugin = tempfile.mkdtemp()
        shutil.copytree(os.path.join(config.PLUGIN, 'skills'), os.path.join(plugin, 'skills'))
        limits = os.path.join(plugin, 'skills', 'mission-control', 'core', 'hard-limits.md')
        open(limits, 'w').write(open(limits).read().replace('Never merge over red checks.', 'Merge when you like.'))
        with self.assertRaises(build.BuildError) as found:
            build.build(home, plugin=plugin)
        self.assertIn('red checks', str(found.exception))
        self.assertFalse(os.path.exists(os.path.join(home, 'PLAYBOOK.md')))

    def test_build_refuses_config_without_required_step(self):
        text = BASE + ''.join(f'\n[[steps]]\nname = "{s.name}"\ndriver = "{s.driver}"' for s in config.DEFAULT_STEPS
                              if s.name != 'QUEUE') + '\n'
        home = make_home(text=text)
        with self.assertRaises(build.BuildError) as found:
            build.build(home)
        self.assertIn('QUEUE', str(found.exception))

    def test_unchanged_sources_do_not_rebuild(self):
        home = make_home()
        self.assertTrue(build.ensure(home))
        path = os.path.join(home, 'PLAYBOOK.md')
        old = os.stat(path).st_mtime_ns
        time.sleep(0.01)
        self.assertFalse(build.ensure(home))
        self.assertEqual(os.stat(path).st_mtime_ns, old)

    def test_handler_text_included_once_per_handler(self):
        home = make_home(DOCS)
        build.ensure(home)
        text = playbook(home)
        self.assertEqual(text.count('## Tracker: issue files'), 1)
        self.assertEqual(text.count('## Audit: default'), 1)

    def test_order_core_limits_steps_handlers_local(self):
        home = make_home()
        open(os.path.join(home, 'local', 'hard-limits.md'), 'w').write('- Never deploy on Fridays.\n')
        open(os.path.join(home, 'local', 'rules.md'), 'w').write('- Local rule line.\n')
        build.ensure(home)
        text = playbook(home)
        marks = ['## Roles', '## Hard limits', 'Never deploy on Fridays.', '## Workflow steps', '## Tracker: issue files',
                 'Local rule line.']
        positions = [text.index(m) for m in marks]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(text.count('Never deploy on Fridays.'), 1)


class Watchdog(unittest.TestCase):
    def test_watchdog_rebuilds_a_stale_playbook(self):
        from unittest import mock
        from tests.test_phases import load_script
        watchdog = load_script('watchdog')
        home = make_home()
        real = build.ensure
        with mock.patch.object(watchdog.build, 'ensure', side_effect=lambda: real(home)):
            watchdog.keep_playbook()
        self.assertTrue(os.path.isfile(os.path.join(home, 'PLAYBOOK.md')))


if __name__ == '__main__':
    unittest.main()
