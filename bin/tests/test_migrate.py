"""Config file format migrations: mc-doctor reports an old version; --migrate shows the diff, asks, keeps a backup."""
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from lib import config, doctor, migrate, proc

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
OLD = BASE.replace('version = 1', 'version = 0')


def zero_to_one(text):
    """Test-only migration: version 0 had no other difference."""
    return text.replace('version = 0', 'version = 1', 1)


def home_with(text):
    home = tempfile.mkdtemp()
    open(os.path.join(home, 'config.toml'), 'w').write(text)
    return home


def read(home, name='config.toml'):
    return open(os.path.join(home, name)).read()


@mock.patch.object(migrate, 'MIGRATIONS', {0: zero_to_one})
class Migrate(unittest.TestCase):
    def run_migrate(self, home, answer=None, yes=False):
        out = io.StringIO()
        code = migrate.run(home, yes=yes, ask=lambda prompt: answer, out=out.write)
        return code, out.getvalue()

    def test_old_version_reported_by_doctor(self):
        found = {c.name: c for c in doctor.config_checks(home_with(OLD))}
        self.assertFalse(found['config:version'].ok)
        self.assertIn('config version 0', found['config:version'].message)
        self.assertIn('mc-doctor --migrate', found['config:version'].fix)
        current = {c.name for c in doctor.config_checks(home_with(BASE))}
        self.assertNotIn('config:version', current)

    def test_migrate_shows_diff_and_writes_after_yes(self):
        home = home_with(OLD)
        code, text = self.run_migrate(home, answer='n')
        self.assertEqual(code, 1)
        self.assertIn('-version = 0', text)
        self.assertIn('+version = 1', text)
        self.assertEqual(read(home), OLD)
        code, _ = self.run_migrate(home, answer='y')
        self.assertEqual(code, 0)
        self.assertEqual(config.load(home).version, 1)
        home = home_with(OLD)
        self.assertEqual(self.run_migrate(home, yes=True)[0], 0)
        self.assertEqual(read(home), BASE)

    def test_migrate_keeps_backup(self):
        home = home_with(OLD)
        self.run_migrate(home, yes=True)
        self.assertEqual(read(home, 'config.toml.bak'), OLD)

    def test_newer_version_than_core_refused(self):
        home = home_with(BASE.replace('version = 1', 'version = 2'))
        code, text = self.run_migrate(home, yes=True)
        self.assertEqual(code, 2)
        self.assertIn('newer', text)
        self.assertFalse(os.path.exists(os.path.join(home, 'config.toml.bak')))
        found = {c.name: c for c in doctor.config_checks(home)}
        self.assertIn('update', found['config:version'].fix)

    def test_current_version_needs_no_migration(self):
        home = home_with(BASE)
        code, text = self.run_migrate(home, yes=True)
        self.assertEqual((code, 'version 1' in text), (0, True))
        self.assertFalse(os.path.exists(os.path.join(home, 'config.toml.bak')))


class Command(unittest.TestCase):
    def test_mc_doctor_migrate_on_a_current_config(self):
        home = home_with(BASE)
        env = {**os.environ, 'MISSION_CONTROL_HOME': home}
        result = proc.run([sys.executable, os.path.join(config.PLUGIN, 'bin', 'mc-doctor'), '--migrate', '--yes'],
                          env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('version 1', result.stdout)


if __name__ == '__main__':
    unittest.main()
