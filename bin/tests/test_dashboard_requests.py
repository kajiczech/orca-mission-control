"""Both dashboard surfaces share the same activity and request semantics."""
import io
import json
import runpy
import unittest
from pathlib import Path
from unittest import mock

from lib import collect, needs


class Activity(unittest.TestCase):
    def board(self, states, *, side=None, needs=None, workers=None):
        numbers = list(range(1234, 1234 + len(states)))
        item = {'Item': 'small-fix', 'PR': ' '.join(f'#{n}' for n in numbers), 'Issues': 'TEST-123',
                '_phase': {'phase': 'SHIP_CHECK', 'side': side}}
        project = {'id': 'SHOP', 'name': 'Shop', 'workers': workers or [], 'items': [item],
                   'prs': [{'number': n, 'release': {'state': state}} for n, state in zip(numbers, states)]}
        data = {'projects': [project], 'history': [], 'needs': needs or []}
        collect.dashboard_activity(data)
        return project, data['history']

    def test_empty_tab_moves_to_history_without_claiming_verification(self):
        p, history = self.board(['released'])
        self.assertFalse(p['show_tab'])
        self.assertEqual(p['active_count'], 0)
        self.assertTrue(history[0]['items'][0]['pending'])
        self.assertEqual(p['items'][0]['_phase']['phase'], 'SHIP_CHECK')

    def test_open_work_and_pending_requests_stay_visible(self):
        for states in [[], ['unknown'], ['released', 'approval'], ['released', 'failed']]:
            self.assertTrue(self.board(states)[0]['show_tab'])
        self.assertTrue(self.board(['released'], side='FAILED')[0]['show_tab'])
        self.assertTrue(self.board(['released'], workers=[{'idle': False}])[0]['show_tab'])
        p, history = self.board(['released'], needs=[{'project':'SHOP', 'item':'small-fix'}])
        self.assertEqual(p['active_count'], 1)
        self.assertFalse(history)


class Answer(unittest.TestCase):
    def setUp(self):
        cls = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'dashboard'))['Handler']
        self.handler = cls.__new__(cls)
        self.handler.send_response = mock.Mock()
        self.handler.send_error = mock.Mock()
        self.handler.send_header = self.handler.end_headers = mock.Mock()
        self.handler.wfile = io.BytesIO()
        self.handler.record_resolved = mock.Mock(return_value=True)
        self.payload = {'projects': [{'workers':[{'tab':'worker'}]}],
                        'needs':[{'project':'SHOP','ids':['id'],'revision':'current','agent':'worker','text':'Decision'}]}
        self.lib = cls.answer_need.__globals__
        self.lib['_cache']['data'] = self.payload
        self.send = mock.Mock(return_value=True)
        config = mock.Mock()
        config.dispatcher_handle.return_value = 'dispatcher'
        self.enterContext(mock.patch.dict(cls.answer_need.__globals__, config=config, orca_ok=self.send,
                                          data=lambda: (self.payload, 1)))

    def answer(self, mode, note, key='id'):
        data = json.dumps(dict(ids=key if isinstance(key, list) else [key], project='SHOP', note=note, revision='current', agent='foreign', line='spoof')).encode()
        self.handler.rfile = io.BytesIO(data)
        self.handler.headers = {'X-Mission-Control':mode, 'Host':'127.0.0.1:8765', 'Content-Length':str(len(data))}
        self.handler.answer_need(mode)

    def test_reply_clears_the_request_without_claiming_the_work_is_done(self):
        self.answer('respond', 'Can you check this first?')
        self.handler.record_resolved.assert_called_once_with('SHOP', ['id'], 'Can you check this first?', 'respond')
        self.handler.send_response.assert_called_once_with(200)
        self.assertFalse(self.payload['needs'])
        self.assertEqual(self.send.call_count, 2)
        for args, _ in self.send.call_args_list:
            self.assertIn('new request', args[-2])
            self.assertNotIn('RESOLVED', args[-2])
        self.answer('respond', 'duplicate')
        self.assertEqual(self.send.call_count, 2)

    def test_changed_request_rejects_stale_reply_with_same_id(self):
        self.payload['needs'][0]['revision'] = 'updated'
        self.answer('respond', 'Stale')
        self.send.assert_not_called()
        self.handler.send_error.assert_called_once()

    def test_dispatcher_delivery_alone_is_enough(self):
        self.send.side_effect = [False, True]
        self.answer('respond', 'Please try again')
        self.handler.record_resolved.assert_called_once()
        self.assertFalse(self.payload['needs'])

    def test_grouped_reply_closes_only_the_current_round(self):
        lib = self.lib
        rows = []
        lib['config'].PROJECTS = '/example'
        del self.handler.record_resolved
        self.payload['needs'][0].update(ids=['id', 'phase:1'])
        with mock.patch.object(lib['projects'], 'all_projects', return_value=[]), \
             mock.patch.object(lib['projects'], 'append_jsonl', side_effect=lambda _, row: rows.append(row)):
            self.answer('respond', 'Please adjust', ['id', 'phase:1'])
        self.assertEqual(needs.resolved_ids(rows), {'id', 'phase:1'})
        self.assertTrue(all(r['action'] == 'respond' and r['note'] == 'Please adjust' for r in rows))
        entries = [needs.entry('phase', i, 'Check again') for i in ('phase:1', 'phase:2')]
        self.assertEqual([e['id'] for e in needs.merge(entries, needs.resolved_ids(rows))], ['phase:2'])

    def test_blank_or_stale_response_is_not_sent(self):
        self.answer('respond', '   ')
        self.answer('respond', 'Hello', 'closed')
        self.send.assert_not_called()
        self.handler.record_resolved.assert_not_called()

    def test_failed_delivery_does_not_close(self):
        self.send.return_value = False
        self.answer('respond','Hello')
        self.handler.send_response.assert_called_once_with(503)
        self.handler.record_resolved.assert_not_called()
        self.assertTrue(self.payload['needs'])

    def test_refresh_in_flight_cannot_restore_an_answered_request(self):
        stale = {'needs': [{'ids': ['id'], 'project': 'SHOP'}, {'ids': ['next'], 'project': 'SHOP'}]}
        self.answer('respond', 'Try again')
        self.lib['remove_closed'](stale)
        self.assertEqual(stale['needs'], [{'ids': ['next'], 'project': 'SHOP'}])

    def test_offline_resolution_only_succeeds_without_a_note(self):
        self.send.return_value = False
        self.answer('resolve', 'Tell the dispatcher')
        self.handler.record_resolved.assert_not_called()
        self.assertTrue(self.payload['needs'])
        self.answer('resolve', '')
        self.assertFalse(self.payload['needs'])

    def test_explicit_resolve_records_note_and_removes_request(self):
        self.answer('resolve','Done')
        self.handler.record_resolved.assert_called_once_with('SHOP', ['id'], 'Done', 'resolve')
        self.assertFalse(self.payload['needs'])
