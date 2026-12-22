"""A plugin update: the home moves to the new runtime, its watchdog follows, and two shims on PATH never call each other."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from lib import build, config, proc
from shim import _shim
from tests.test_phases import load_script

ROOT = Path(config.PLUGIN)


def runtime(folder, version):
    """An installed runtime of one version, as the Orca worker unpacks it."""
    for name in ('bin', 'skills'):
        shutil.copytree(ROOT / name, folder / name, ignore=shutil.ignore_patterns('tests', '__pycache__', 'vendor'))
    manifest = json.loads((ROOT / 'orca-plugin.json').read_text())
    (folder / 'orca-plugin.json').write_text(json.dumps({**manifest, 'version': version}))
    return folder


class Update(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.root / 'home'
        self.home.mkdir()
        (self.home / 'config.toml').write_text((ROOT / 'bin/testing/home_config.toml').read_text())
        self.old, self.new = runtime(self.root / 'old', '0.1.0'), runtime(self.root / 'new', '0.2.0')

    def setup_cli(self, plugin, *args):
        env = {**os.environ, 'MISSION_CONTROL_HOME': str(self.home), 'PYTHONDONTWRITEBYTECODE': '1'}
        return json.loads(proc.check([sys.executable, str(plugin / 'bin/mc-setup'), *args], env=env))['state']

    def test_the_panel_moves_a_ready_home_to_the_new_runtime(self):
        self.setup_cli(self.old, '--scaffold')
        self.assertEqual(self.setup_cli(self.old, '--status', '--adopt'), 'ready')
        self.assertEqual((self.home / 'bin').readlink(), self.old / 'bin')
        self.assertEqual(self.setup_cli(self.new, '--status'), 'playbook')
        self.assertEqual((self.home / 'bin').readlink(), self.old / 'bin')
        self.assertEqual(self.setup_cli(self.new, '--status', '--adopt'), 'ready')
        self.assertEqual((self.home / 'bin').readlink(), self.new / 'bin')
        self.assertFalse(build.stale(str(self.home), str(self.new)))

    def test_a_home_that_is_not_set_up_or_has_its_own_bin_folder_is_left_alone(self):
        self.assertEqual(self.setup_cli(self.new, '--status', '--adopt'), 'projects')
        self.assertFalse((self.home / 'bin').is_symlink())
        (self.home / 'bin').mkdir()
        self.setup_cli(self.new, '--scaffold')
        self.assertEqual(self.setup_cli(self.new, '--status', '--adopt'), 'ready')
        self.assertFalse((self.home / 'bin').is_symlink())

    def test_only_a_panel_watchdog_follows_the_home_link(self):
        watchdog = load_script('watchdog')
        with mock.patch.object(config, 'HOME', str(self.home)), mock.patch('sys.argv', ['watchdog', '--panel']):
            self.assertIsNone(watchdog.successor())
            (self.home / 'bin').symlink_to(ROOT / 'bin')
            self.assertIsNone(watchdog.successor())
            (self.home / 'bin').unlink()
            (self.home / 'bin').symlink_to(self.new / 'bin')
            self.assertEqual(watchdog.successor(), str(self.new / 'bin/watchdog'))
            with mock.patch('sys.argv', ['watchdog']):
                self.assertIsNone(watchdog.successor())

    def test_the_running_watchdog_continues_as_the_new_one(self):
        watchdog = load_script('watchdog')
        (self.home / 'bin').symlink_to(self.new / 'bin')
        with mock.patch.object(config, 'HOME', str(self.home)), mock.patch('sys.argv', ['watchdog', '--panel']), \
                mock.patch.dict(os.environ, MC_DRY='1'), mock.patch.object(watchdog, 'run_autopilot'), \
                mock.patch.object(watchdog, 'tick', return_value={}), mock.patch.object(watchdog.time, 'sleep'), \
                mock.patch.object(proc, 'exec_self', side_effect=StopIteration) as follow:
            with self.assertRaises(StopIteration):
                watchdog.main()
        follow.assert_called_once_with(str(self.new / 'bin/watchdog'), ['--panel'])

    def test_no_shim_of_any_version_is_taken_for_the_real_tool(self):
        tools = self.root / 'tools'
        tools.mkdir()
        (tools / 'gh').write_text('#!/bin/sh\n')
        (tools / 'gh').chmod(0o755)
        path = os.pathsep.join(map(str, [_shim.SHIM, self.old / 'bin/shim', self.new / 'bin/shim', tools]))
        with mock.patch.dict(os.environ, PATH=path):
            self.assertEqual(_shim.real_binary('gh'), str(tools / 'gh'))
            self.assertEqual(proc.with_shim()['PATH'], os.pathsep.join([proc.SHIM, str(tools)]))


class ShimLog(unittest.TestCase):
    def test_the_log_is_rotated_once_it_is_large(self):
        path = os.path.join(self.enterContext(tempfile.TemporaryDirectory()), 'shim.log')
        with mock.patch.dict(os.environ, MC_SHIM_LOG=path), mock.patch.object(_shim, 'LOG_LIMIT', 10):
            for n in range(3):
                _shim.log('read', 'gh', [str(n)])
        last = [json.loads(Path(p).read_text())['argv'][1] for p in (path, path + '.1')]
        self.assertEqual(last, ['2', '1'])


if __name__ == '__main__':
    unittest.main()
