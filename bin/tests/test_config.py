"""Config loader: config.toml in the home folder, validated once."""
import os
import tempfile
import unittest
from unittest import mock

from lib import config

FIXTURES = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'fixtures')


def home_with(text):
    home = tempfile.mkdtemp()
    with open(os.path.join(home, 'config.toml'), 'w') as f:
        f.write(text)
    return home


def fixture(name):
    return open(os.path.join(FIXTURES, name)).read()


MINIMAL = fixture('config_minimal.toml')


def steps_toml(names, extra=''):
    return ''.join(f'\n[[steps]]\nname = "{n}"\n' for n in names) + extra


class Loading(unittest.TestCase):
    def load(self, text):
        return config.load(home_with(text))

    def test_missing_tracker_names_setup(self):
        with self.assertRaisesRegex(config.ConfigError, 'mission-control-setup'):
            self.load(MINIMAL.replace('[areas.tracker]\nskill = "tracker-files"\n', ''))

    def test_unknown_area_rejected(self):
        for area in ('review', 'data'):
            with self.assertRaisesRegex(config.ConfigError, f'unknown area: {area}'):
                self.load(MINIMAL + f'\n[areas.{area}]\nskill = "x"\n')

    def test_tilde_paths_expand(self):
        repo = self.load(MINIMAL).repo()
        self.assertEqual(repo.checkout, os.path.expanduser('~/src/shop'))
        self.assertEqual(repo.workspaces_root, os.path.expanduser('~/orca/workspaces/shop'))

    def test_repo_override_wins_for_one_area(self):
        cfg = config.load(home_with(fixture('config_full.toml')))
        self.assertEqual(cfg.area('releases', 'shop').skill, 'releases-shop')
        self.assertEqual(cfg.area('releases', 'docs').skill, 'releases-github-environments')
        self.assertEqual(cfg.area('tracker', 'shop').skill, 'tracker-github')

    def test_repo_id_required_with_two_repos(self):
        cfg = config.load(home_with(fixture('config_full.toml')))
        with self.assertRaisesRegex(config.ConfigError, 'repo id'):
            cfg.repo()
        self.assertEqual(cfg.repo('docs').github, 'acme/docs')

    def test_duplicate_repo_id_rejected(self):
        second = MINIMAL.split('[[repos]]')[1].split('[areas')[0]
        with self.assertRaisesRegex(config.ConfigError, 'duplicate repo id: shop'):
            self.load(MINIMAL.replace('[areas.tracker]', '[[repos]]' + second + '[areas.tracker]', 1))

    def test_approval_mode_defaults_to_human(self):
        self.assertEqual(self.load(MINIMAL).area('approval').settings['mode'], 'HUMAN')

    def test_area_without_skill_is_off(self):
        cfg = config.load(home_with(fixture('config_full.toml')))
        self.assertIsNone(cfg.area('bugs'))
        self.assertIsNone(cfg.area('notify'))

    def test_no_steps_gives_default_steps(self):
        cfg = self.load(MINIMAL)
        self.assertEqual([s.name for s in cfg.steps], [s.name for s in config.DEFAULT_STEPS])
        self.assertEqual(cfg.steps_on(), list(cfg.steps))

    def test_required_step_cannot_be_removed(self):
        names = [s.name for s in config.DEFAULT_STEPS if s.name != 'SHIP_CHECK']
        with self.assertRaisesRegex(config.ConfigError, 'required step SHIP_CHECK'):
            self.load(MINIMAL + steps_toml(names))

    def test_required_step_cannot_be_moved(self):
        names = [s.name for s in config.DEFAULT_STEPS]
        i, j = names.index('APPROVAL'), names.index('QUEUE')
        names[i], names[j] = names[j], names[i]
        with self.assertRaisesRegex(config.ConfigError, 'order'):
            self.load(MINIMAL + steps_toml(names))

    def test_required_step_can_be_off(self):
        text = MINIMAL + ''.join(f'\n[[steps]]\nname = "{s.name}"\n' + ('on = false\n' if s.name == 'SHIP_CHECK' else '')
                                 for s in config.DEFAULT_STEPS)
        cfg = self.load(text)
        self.assertNotIn('SHIP_CHECK', [s.name for s in cfg.steps_on()])
        self.assertIn('SHIP_CHECK', [s.name for s in cfg.steps])

    def test_new_step_driver_must_be_worker_or_owner(self):
        names = [s.name for s in config.DEFAULT_STEPS]
        names.insert(names.index('AUDIT') + 1, 'SECURITY_REVIEW')
        text = MINIMAL + ''.join(f'\n[[steps]]\nname = "{n}"\n' + ('driver = "AUTOPILOT"\n' if n == 'SECURITY_REVIEW' else '')
                                 for n in names)
        with self.assertRaisesRegex(config.ConfigError, 'SECURITY_REVIEW'):
            self.load(text)
        cfg = self.load(text.replace('driver = "AUTOPILOT"', 'driver = "WORKER"'))
        self.assertEqual(cfg.step('SECURITY_REVIEW').driver, 'WORKER')

    def test_writes_default_all_off(self):
        self.assertEqual(self.load(MINIMAL).writes, dict.fromkeys(config.WRITE_KINDS, False))
        cfg = config.load(home_with(fixture('config_full.toml')))
        self.assertTrue(cfg.writes['label'])
        self.assertFalse(cfg.writes['merge'])

    def test_a_value_of_the_wrong_type_is_named(self):
        steps = ''.join(f'[[steps]]\nname = "{name}"\n' for name in ('BUILDING', *config.REQUIRED_STEPS))
        for line, message in (('on = "false"', 'on must be true or false'), ('budget_tokens = "100"', 'budget_tokens must be'),
                              ('budget_minutes = -1', 'budget_minutes must be'), ('spec = 1', 'spec must be')):
            with self.assertRaisesRegex(config.ConfigError, message):
                self.load(MINIMAL + '\n' + steps.replace('"BUILDING"\n', f'"BUILDING"\n{line}\n'))
        for port in ('"8765"', 'true', '0', '70000'):
            with self.assertRaisesRegex(config.ConfigError, 'dashboard_port'):
                self.load(MINIMAL + f'\n[home]\ndashboard_port = {port}\n')

    def test_unknown_top_level_key_rejected(self):
        with self.assertRaisesRegex(config.ConfigError, 'unknown key: colour'):
            self.load('colour = 1\n' + MINIMAL)

    def test_missing_version_rejected(self):
        with self.assertRaisesRegex(config.ConfigError, 'version'):
            self.load(MINIMAL.replace('version = 1\n', ''))

    def test_missing_file_names_setup(self):
        with self.assertRaisesRegex(config.ConfigError, 'mission-control-setup'):
            config.load(tempfile.mkdtemp())

    def test_full_fixture_values(self):
        cfg = config.load(home_with(fixture('config_full.toml')))
        self.assertEqual(cfg.dashboard_port, 8799)
        self.assertEqual(cfg.models['dispatcher']['model'], 'sonnet')
        self.assertEqual(cfg.phases['aliases'], {'HUMAN_TEST': 'OWNER_TRY'})
        self.assertEqual(cfg.area('approval').settings['label'], 'self-approve')



class Reload(unittest.TestCase):
    def test_changed_config_is_read_again(self):
        import tempfile
        home = tempfile.mkdtemp()
        base = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
        path = os.path.join(home, 'config.toml')
        open(path, 'w').write(base)
        self.assertEqual(config.load(home).dashboard_port, 8765)
        open(path, 'w').write(base + '\n[home]\ndashboard_port = 8712\n')
        os.utime(path, ns=(1, 2_000_000_000_000_000_000))
        self.assertEqual(config.load(home).dashboard_port, 8712)


class LinkedProjects(unittest.TestCase):
    """A test copy can link to the real projects. It shows them and never writes."""

    def test_only_a_link_into_another_home_shows_its_boards(self):
        real, copy, moved = (os.path.realpath(home_with(MINIMAL)) for _ in range(3))
        os.mkdir(f'{real}/projects')
        os.symlink(f'{real}/projects', f'{copy}/projects')
        os.symlink(tempfile.mkdtemp(), f'{moved}/projects')  # the owner keeps the boards in another folder
        self.assertEqual([config.boards_home(home) for home in (real, copy, moved)], [real, real, moved])

    def test_it_is_a_dry_run(self):
        with mock.patch.dict(os.environ, MC_DRY='0'):
            self.assertFalse(config.dry())
            with mock.patch.object(config, 'BOARDS_HOME', '/another/home'):
                self.assertTrue(config.dry())


if __name__ == '__main__':
    unittest.main()
