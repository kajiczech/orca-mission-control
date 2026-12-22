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

from lib import collect, config, gh, panel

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
        self.enterContext(mock.patch.object(config, 'PROJECTS', str(Path(self.home.name, 'projects'))))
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

    def test_overnight_restart_uses_preview_without_refreshing_its_timestamp(self):
        at = time.time() - 12 * 3600
        panel.publish({'projects': [], 'needs': []}, at)
        self.module['prime_panel']()
        self.assertIsNone(panel.recent())
        self.assertEqual(panel.saved()['at'], at)
        reply = json.loads(self.request({'path': '/api'}).wfile.getvalue())
        self.assertTrue(reply['syncing'] and reply['read_only'])
        self.assertEqual(reply['at'], at)
        self.assertEqual(self.request({'path': '/freeports', 'method': 'POST'}).status, 409)

    def test_missing_foreign_future_or_invalid_cache_shows_local_board(self):
        folder = Path(config.PROJECTS, 'shop')
        folder.mkdir(parents=True)
        (folder / 'WORKFLOW.md').write_text('---\nstatus: ACTIVE\n---\n')
        (folder / 'board.md').write_text('| Item | Phase |\n|---|---|\n| cart | DESIGN |\n| old | DONE |\n')
        expected = [{'id': 'shop', 'name': 'shop', 'items': [{'Item': 'cart', 'Phase': 'DESIGN'}]}]
        for mode in ('missing', 'foreign', 'future', 'invalid'):
            if mode != 'missing':
                panel.publish({'projects': [], 'needs': []}, time.time() + (120 if mode == 'future' else -5))
            if mode == 'invalid':
                Path(panel.path()).write_text('broken')
            home = 'another-home' if mode == 'foreign' else config.dashboard_id()
            with mock.patch.object(config, 'dashboard_id', return_value=home), mock.patch.object(gh, 'pr_state') as read:
                self.module['prime_panel']()
                preview = json.loads(self.request({'path': '/api'}).wfile.getvalue())
                self.assertEqual(preview['projects'], expected, mode)
                self.assertTrue(preview['local_only'] and preview['syncing'] and preview['read_only'])
                read.assert_not_called()
                self.assertEqual(self.request({'path': '/respond', 'method': 'POST'}).status, 409)

    def test_restart_only_reuses_verified_merged_releases_in_the_same_repo(self):
        self.enterContext(mock.patch.dict(collect._FINAL_PRS, clear=True))
        Path(config.HOME, 'config.toml').touch()
        done = dict(number=1, repo='org/shop', state='MERGED', merge_sha='abc', release={'state': 'released'})
        prs = [done, dict(done, number=2, state='OPEN'), dict(done, number=3, state='CLOSED'),
               dict(done, number=4, release={'state': 'approval'}), dict(done, number=5, repo='other/shop'),
               dict(done, number=6, merge_sha=None)]
        data = dict(repos={'shop': {'github': 'org/shop'}}, projects=[dict(repo='shop', prs=prs)], needs=[])
        collect.restore_released(dict(data, at=time.time() - 300))
        self.assertFalse(collect._FINAL_PRS)
        panel.publish(data, time.time())
        self.module['prime_panel']()
        project = mock.Mock(id='P')
        project.repo.github = 'org/shop'
        project.board.items = [{'PR': '#1 #2 #3 #4 #5 #6'}]
        with mock.patch.object(gh, 'pr_state', return_value={'state': 'OPEN'}) as read:
            self.assertEqual(collect.read_prs([project], {})['P'][0], done)
            self.assertCountEqual(read.call_args_list, [mock.call(n, 'org/shop') for n in range(2, 7)])
            project.repo.github = 'other/shop'
            collect.read_prs([project], {})
            read.assert_any_call(1, 'other/shop')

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
