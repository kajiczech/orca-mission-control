"""Key wrappers: the keychain item comes from handler settings, and the key never reaches a command line."""
import json
import os
import sys
import tempfile
import unittest

from lib import config, proc
from testing import shimtools

BIN = os.path.join(config.PLUGIN, 'bin')
SECRET = 'sk-test-0000'


def run(tool, args, settings=None, home=None, outputs=None, stdin=None, dry=False):
    fakes = shimtools.fake_bin(outputs={'security': SECRET, 'curl': '{"data": {}}', **(outputs or {})})
    env = shimtools.shim_env(fakes, dry=dry, home=home)
    env['USER'] = 'alice'
    if settings is not None:
        env['MC_SETTINGS'] = json.dumps(settings)
    result = proc.run([sys.executable, os.path.join(BIN, tool), *args], env=env, input=stdin, timeout=60)
    return result, shimtools.ran(fakes)


def item_of(calls):
    security = next(c for c in calls if c[0] == 'security')
    return security[security.index('-s') + 1]


class Wrappers(unittest.TestCase):
    def test_wrapper_uses_item_from_handler_settings(self):
        result, calls = run('linear-gql', ['{ viewer { id } }'], settings={'key_item': 'acme-linear'})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(item_of(calls), 'acme-linear')
        home = tempfile.mkdtemp()
        base = open(os.path.join(BIN, 'testing', 'home_config.toml')).read()
        open(os.path.join(home, 'config.toml'), 'w').write(
            base + '\n[areas.bugs]\nskill = "bugs-sentry"\n[areas.bugs.settings]\nkey_item = "acme-sentry"\n')
        result, calls = run('sentry-api', ['/api/0/organizations/acme/issues/'], home=home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(item_of(calls), 'acme-sentry')
        _, calls = run('sentry-api', ['/api/0/x/'])
        self.assertEqual(item_of(calls), 'mission-control-sentry')

    def test_wrapper_never_puts_key_in_argv_of_curl(self):
        for tool, args in (('linear-gql', ['{ viewer { id } }']), ('sentry-api', ['/api/0/x/'])):
            result, calls = run(tool, args, settings={'key_item': 'k'})
            self.assertEqual(result.returncode, 0, result.stderr)
            curl = [c for c in calls if c[0] == 'curl']
            self.assertEqual(len(curl), 1)
            self.assertNotIn(SECRET, json.dumps(curl))
            self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_mc_key_passes_no_value_on_command_line(self):
        result, calls = run('mc-key', ['acme-linear'])
        self.assertEqual(result.returncode, 0, result.stderr)
        security = [c for c in calls if c[0] == 'security']
        self.assertEqual(len(security), 1)
        argv = security[0]
        self.assertEqual(argv[1], 'add-generic-password')
        self.assertEqual(argv[-1], '-w')
        self.assertIn('acme-linear', argv)

    def test_sentry_api_rejects_path_outside_api_0(self):
        for path in ('/api/0/../x', 'https://evil.example/api/0/x', '/api/1/x', '/api/0/x?a=..%2F'):
            result, calls = run('sentry-api', [path])
            self.assertEqual(result.returncode, 2, path)
            self.assertEqual(calls, [], path)


def home_with_key_items(**items):
    """A home whose config names one keychain item per given area (areas the base config does not set)."""
    home = tempfile.mkdtemp()
    text = open(os.path.join(BIN, 'testing', 'home_config.toml')).read()
    for area, item in items.items():
        text += f'\n[areas.{area}]\nskill = "x-{area}"\n[areas.{area}.settings]\nkey_item = "{item}"\n'
    open(os.path.join(home, 'config.toml'), 'w').write(text)
    return home


class DryKeyReads(unittest.TestCase):
    """Under MC_DRY only a key wrapper may read a key, and only an item in config.toml."""

    def setUp(self):
        self.home = home_with_key_items(bugs='acme-sentry')

    def test_wrapper_reads_configured_item_under_dry(self):
        result, calls = run('sentry-api', ['/api/0/x/'], home=self.home, dry=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(item_of(calls), 'acme-sentry')
        self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_wrapper_refused_for_item_not_in_config(self):
        result, calls = run('linear-gql', ['{ viewer { id } }'], settings={'key_item': 'other-item'}, home=self.home,
                            dry=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([c for c in calls if c[0] == 'security'], [])

    def test_direct_key_read_refused_under_dry(self):
        fakes = shimtools.fake_bin()
        argv = ['security', 'find-generic-password', '-s', 'acme-sentry', '-a', 'alice', '-w']
        result = shimtools.through(argv, fakes, home=self.home)
        self.assertEqual(result.returncode, 97)
        self.assertEqual(shimtools.ran(fakes), [])

    def test_other_security_commands_refused_under_dry(self):
        result, calls = run('mc-key', ['acme-sentry'], home=self.home, dry=True)
        self.assertEqual(result.returncode, 97)
        fakes = shimtools.fake_bin()
        for argv in (['security', 'dump-keychain'], ['security', 'find-generic-password', '-s', 'acme-sentry', '-w'],
                     ['security', 'find-generic-password', '-g', '-s', 'acme-sentry', '-a', 'alice']):
            self.assertEqual(shimtools.through(argv, fakes, home=self.home).returncode, 97, argv)
        self.assertEqual(calls + shimtools.ran(fakes), [])


if __name__ == '__main__':
    unittest.main()
