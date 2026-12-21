"""The dashboard requests intake. Only the dispatcher can confirm it."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from lib import config, orca, review_intake
from tests.test_dashboard_dry import FakeHandler
from tests.test_phases import load_script


class ReviewCheck(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.object(config, 'HOME', home))
        self.enterContext(mock.patch.object(config, 'PROJECTS', home + '/projects'))
        folder = Path(config.PROJECTS, 'REVIEWS')
        folder.mkdir(parents=True)
        (folder / 'WORKFLOW.md').write_text('---\nstatus: ACTIVE\n---\n')
        self.board = folder / 'board.md'
        self.board.write_text('## Log\n- 2025-01-01 09:00 REVIEWS intake: no new request\n')
        self.area = self.enterContext(mock.patch.object(config, 'load')).return_value.area
        self.area.return_value = config.Area('team_reviews', 'reviews-slack-dm', {})
        self.enterContext(mock.patch.object(config, 'dispatcher_handle', return_value='home'))
        self.terminals = self.enterContext(mock.patch.object(orca, 'dispatcher_terminals', return_value=[{'handle': 'home'}]))
        self.state = self.enterContext(mock.patch.object(orca, 'terminal_agent_state', return_value='working'))
        self.send = self.enterContext(mock.patch.object(orca, 'send', return_value={'accepted': True}))

    def test_only_matching_log_confirms_and_other_ticks_do_not_resend(self):
        self.assertEqual(review_intake.current_status(), {'at': '2025-01-01 09:00'})
        self.assertEqual(review_intake.request_check()[0], 202)
        token = json.loads(review_intake.receipt().read_text())['id']
        handle, prompt = self.send.call_args.args
        self.assertEqual(handle, 'home')
        self.assertIn(f'[{token}]', prompt)
        self.assertIn('paginate', prompt)
        self.assertIn('/pull/N/changes', prompt)
        self.board.write_text('## Log\n- 2025-01-01 09:01 REVIEWS intake [abc] complete: done\n')
        self.assertEqual(review_intake.current_status()['state'], 'pending')
        self.assertEqual(review_intake.request_check()[0], 202)
        self.send.assert_called_once()
        for result in ('partial', 'complete'):
            self.board.write_text(f'## Log\n- 2025-01-01 09:02 REVIEWS intake [{token}] {result}: text\n')
            self.assertEqual(review_intake.current_status(), {'state': result, 'at': '2025-01-01 09:02'})
        self.board.write_text(f'## Log\n- 2025-01-01 09:03 REVIEWS intake [{token}] complete: no new requests.\n')
        self.assertTrue(review_intake.current_status()['empty'])

    def test_disabled_or_unverified_dispatcher_never_receives_input(self):
        self.state.return_value = 'waiting'
        self.assertEqual(review_intake.request_check()[0], 409)
        self.state.return_value = 'done'
        self.terminals.return_value.append({'handle': 'other'})
        self.assertEqual(review_intake.request_check()[0], 409)
        self.terminals.return_value.pop()
        self.area.return_value = None
        self.assertEqual(review_intake.request_check()[0], 409)
        self.send.assert_not_called()

    def test_rejection_retry_and_timeout(self):
        self.area.return_value = config.Area('team_reviews', 'reviews-github-requests', {})
        self.send.return_value = {'accepted': False}
        self.assertEqual(review_intake.request_check()[0], 503)
        self.assertNotIn('DM', self.send.call_args.args[1])
        self.assertFalse(review_intake.receipt().exists())
        self.send.side_effect = orca.OrcaError('lost connection')
        self.assertEqual(review_intake.request_check()[0], 503)
        self.assertEqual(review_intake.current_status()['state'], 'pending')
        with mock.patch.object(review_intake, 'RETRY_AFTER', 0):
            self.assertEqual(review_intake.current_status()['state'], 'unconfirmed')
            self.send.side_effect = None
            self.send.return_value = {'accepted': True}
            self.assertEqual(review_intake.request_check()[0], 202)

    def test_dashboard_only_accepts_direct_clicks_and_ignores_request_text(self):
        dashboard = load_script('dashboard')
        headers = {'Host': 'localhost', 'X-Mission-Control': 'check-reviews'}
        with mock.patch.object(dashboard.build, 'ensure'), mock.patch.object(config, 'dry', return_value=False):
            for method, extra in [('GET', {}), ('POST', {'Origin': 'http://example.test'})]:
                fake = FakeHandler(dashboard, '/check-reviews', {**headers, **extra})
                getattr(fake.handler, 'do_' + method)()
                self.assertEqual(fake.codes, [404])
            self.send.assert_not_called()
            fake = FakeHandler(dashboard, '/check-reviews', headers)
            fake.handler.rfile.write(b'{"prompt":"arbitrary message"}')
            fake.handler.rfile.seek(0)
            fake.handler.do_POST()
            self.assertEqual(fake.codes, [202])
            self.send.assert_called_once()
            self.assertNotIn('arbitrary message', self.send.call_args.args[1])
            with mock.patch.object(dashboard, 'data', return_value=({'areas': {'team_reviews': 'on'}}, 1)):
                poll = FakeHandler(dashboard, '/api')
                poll.handler.do_GET()
                self.assertEqual(json.loads(poll.handler.wfile.getvalue())['review_check']['state'], 'pending')
