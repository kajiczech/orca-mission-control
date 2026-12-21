"""The sidebar runs without a listening socket. Only the live home may accept actions."""
import io
import json
import threading
import runpy
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from lib import config, panel

BIN = Path(__file__).resolve().parents[1]


class Panel(unittest.TestCase):
    def test_api_completes_while_freeports_is_blocked(self):
        started, read = threading.Event(), threading.Event()
        out = io.StringIO()

        def request(data):
            if data['path'] == '/freeports':
                started.set()
                read.wait(3)
            return mock.Mock(result=lambda: {'status': 200, 'path': data['path']})

        def inputs():
            yield json.dumps(dict(id=1, path='/freeports', method='POST'))
            self.assertTrue(started.wait(2))
            yield json.dumps(dict(id=2, path='/api'))
            for _ in range(100):
                if out.getvalue().endswith('\n'):
                    break
                time.sleep(.01)
            read.set()

        serve = self.module['serve_requests']
        with mock.patch.dict(serve.__globals__, PanelRequest=request):
            serve(inputs(), out)
        self.assertEqual([(r['id'], r['path']) for r in map(json.loads, out.getvalue().splitlines())],
                         [(2, '/api'), (1, '/freeports')])

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.enterContext(mock.patch.object(config, 'HOME', self.home.name))
        self.module = runpy.run_path(str(BIN / 'dashboard'))
        self.request = self.module['PanelRequest']

    def test_cold_then_ready(self):
        self.assertEqual(self.request({'path': '/api'}).status, 503)
        self.module['_cache'].update(data={'projects': []}, at=time.time())
        self.module['_loaded'].set()
        reply = self.request({'path': '/api'})
        self.assertEqual(reply.status, 200)
        self.assertEqual(json.loads(reply.wfile.getvalue())['projects'], [])

    def test_no_live_watchdog_blocks_writes(self):
        self.module['_loaded'].set()
        self.module['_cache'].update(at=time.time())
        with mock.patch.object(self.request, 'do_POST') as perform:
            request = {'method': 'POST', 'path': '/release', 'action': 'release'}
            for active, age in [(True, 601), (False, 1), (False, -5)]:
                Path(self.home.name, 'watchdog.json').write_text(json.dumps(
                    {'checked_at': time.time() - age, 'panel': active}))
                self.assertEqual(self.request(request).status, 409)
            perform.assert_not_called()

    def test_restart_shows_saved_board_but_waits_for_collection_before_actions(self):
        at = time.time() - 10
        panel.publish({'projects': [], 'needs': []}, at)
        self.module['prime_panel']()

        def board():
            return json.loads(self.request({'path': '/api'}).wfile.getvalue())

        self.assertEqual(board()['at'], at)
        self.assertTrue(board()['syncing'])
        self.assertTrue(board()['read_only'])
        self.assertNotIn('syncing', panel.recent())
        plan = Path(self.home.name, 'projects/P-1/plans/design.md')
        plan.parent.mkdir(parents=True)
        plan.write_text('Design text')
        reply = self.request({'path': '/plan?f=P-1/plans/design.md'})
        self.assertEqual(reply.mime, 'text/markdown; charset=utf-8')
        self.assertEqual(reply.wfile.getvalue(), b'Design text')
        write = {'method': 'POST', 'path': '/respond'}
        with mock.patch.object(panel, 'live', return_value=True), mock.patch.object(self.request, 'do_POST') as send:
            self.assertEqual(self.request(write).status, 409)
            self.assertEqual(self.request({'path': '/agent?terminal=old'}).status, 409)
            send.assert_not_called()
            self.module['_cache'].update(data={'projects': [], 'needs': []}, at=time.time())
            self.assertNotIn('syncing', board())
            self.request(write)
            send.assert_called_once()

    def test_restart_excludes_wrong_home_and_expired_boards(self):
        for age, home, status in [(901, config.dashboard_id(), 503), (10, 'another-home', 503),
                                  (240, config.dashboard_id(), 200)]:
            panel.publish({'projects': [], 'needs': []}, time.time() - age)
            with mock.patch.object(config, 'dashboard_id', return_value=home):
                self.module['prime_panel']()
                self.assertEqual(self.request({'path': '/api'}).status, status)

    def test_only_recent_snapshots_from_this_home(self):
        panel.publish({'projects': []}, time.time())
        self.assertEqual(panel.recent()['projects'], [])
        panel.publish({}, time.time() - 181)
        self.assertIsNone(panel.recent())

    def test_panel_watchdog_skips_web_restart(self):
        state = {}
        module = runpy.run_path(str(BIN / 'watchdog'))
        with mock.patch.dict(module['main'].__globals__, {
                'run_autopilot': mock.Mock(), 'tick': lambda _: dict(seen={}),
                'keep_playbook': mock.Mock(), 'keep_dashboard_up': self.fail, 'dry': lambda: False,
                'save': state.update}), mock.patch('sys.argv', ['watchdog', '--once', '--panel']):
            module['main']()
        self.assertTrue(state['panel'])
