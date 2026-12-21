"""Workspace paths, service folders, terminal titles and the dashboard port come from config.toml."""
import os
import tempfile
import unittest
from unittest import mock

from lib import collect, config
from tests.test_phases import load_script

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
DOCS = '''
[[repos]]
id = "docs"
github = "acme/docs"
checkout = "/src/docs"
base = "main"
orca_repo = "docs"
workspaces_root = "/orca/ws/docs"
'''


def two_repos(extra=''):
    home = tempfile.mkdtemp()
    text = BASE.replace('checkout = "~/src/shop"', 'checkout = "/src/shop"').replace(
        'workspaces_root = "~/orca/workspaces/shop"', 'workspaces_root = "/orca/ws/shop"')
    open(os.path.join(home, 'config.toml'), 'w').write(text + DOCS + extra)
    return config.load(home)


class Paths(unittest.TestCase):
    def test_cleanup_paths_use_workspaces_root(self):
        cleanup = load_script('cleanup')
        cfg = two_repos()
        boards = ['| a | /orca/ws/shop/alice-shop-1-x | BUILDING |', '| b | ws::docs-2 | (alice/docs-3-y) | DONE |']
        rows = [{'path': '/orca/ws/docs/z', 'comment': 'mission-control: item z'}, {'path': '/elsewhere/q', 'comment': ''}]
        owned = cleanup.owned_paths(boards, rows, cfg.repos)
        self.assertIn('/orca/ws/shop/alice-shop-1-x', owned)
        self.assertIn('/orca/ws/docs/docs-2', owned)
        self.assertIn('/orca/ws/docs/alice-docs-3-y', owned)
        self.assertIn('/orca/ws/docs/z', owned)
        self.assertNotIn('/elsewhere/q', owned)

    def test_service_folder_strips_workspaces_root(self):
        cfg = two_repos()
        self.assertEqual(collect.service_folder('/orca/ws/docs/alice-docs-3/web', cfg.repos), 'alice-docs-3/web')
        self.assertEqual(collect.service_folder('/src/shop/api', cfg.repos), 'shop/api')
        self.assertEqual(collect.service_folder('/tmp/x', cfg.repos), '/tmp/x')

    def test_terminal_titles_are_mission_control(self):
        self.assertEqual(config.TITLES, {'dispatcher': 'mission-control-dispatcher',
                                         'dashboard': 'mission-control-dashboard', 'watchdog': 'mission-control-watchdog'})
        watchdog = load_script('watchdog')
        with mock.patch.object(watchdog.orca, 'terminals', return_value=[]), \
                mock.patch.object(watchdog.orca, 'call', return_value={'handle': 'h9'}) as call, \
                mock.patch.object(watchdog.config, 'DISPATCHER_FILE', os.path.join(tempfile.mkdtemp(), 'd')):
            watchdog.restart_dispatcher()
        self.assertIn('mission-control-dispatcher', call.call_args[0])

    def test_dashboard_port_from_config(self):
        cfg = two_repos('\n[home]\ndashboard_port = 8711\n')
        watchdog = load_script('watchdog')
        with mock.patch.object(config, 'load', return_value=cfg), \
                mock.patch.object(watchdog.urllib.request, 'urlopen', side_effect=OSError('down')) as urlopen, \
                mock.patch.object(watchdog.orca, 'call', side_effect=watchdog.orca.OrcaError('no orca')):
            watchdog.keep_dashboard_up()
        self.assertIn('127.0.0.1:8711', urlopen.call_args[0][0])


if __name__ == '__main__':
    unittest.main()
