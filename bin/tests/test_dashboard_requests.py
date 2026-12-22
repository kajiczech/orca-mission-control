"""Both dashboard surfaces share the same activity and request semantics."""
import io
import json
import unittest
from unittest import mock

from lib import collect, needs, orca
from tests.test_phases import load_script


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
        module = load_script('dashboard')
        self.module = module
        self.handler = module.Handler.__new__(module.Handler)
        self.handler.text = mock.Mock()
        self.handler.record_resolved = mock.Mock()
        self.payload = {'projects': [], 'needs': [{'project': 'SHOP', 'ids': ['id'], 'revision': 'current',
                                                   'agent': 'worker', 'text': 'Decision'}]}
        module._cache['data'] = self.payload
        self.enterContext(mock.patch.object(module, 'data', return_value=(self.payload, 1)))
        self.enterContext(mock.patch.object(module.config, 'dispatcher_handle', return_value='dispatcher'))
        self.enterContext(mock.patch.object(orca, 'dispatcher_target', return_value='dispatcher'))
        self.target = self.enterContext(mock.patch.object(orca, 'agent_target', side_effect=lambda handle: handle))
        self.send = self.enterContext(mock.patch.object(orca, 'send'))

    def code(self):
        return self.handler.text.call_args.args[0]

    def answer(self, mode, note, key='id'):
        data = json.dumps(dict(ids=key if isinstance(key, list) else [key], project='SHOP', note=note,
                               revision='current', agent='foreign', line='spoof')).encode()
        self.handler.rfile = io.BytesIO(data)
        self.handler.headers = {'Content-Length': str(len(data))}
        self.handler.path = '/' + mode
        self.handler.answer_need()

    def test_reply_clears_the_request_without_claiming_the_work_is_done(self):
        self.answer('respond', 'Can you check this first?')
        self.handler.record_resolved.assert_called_once_with('SHOP', ['id'], 'Can you check this first?', 'respond')
        self.assertEqual(self.code(), 200)
        self.assertFalse(self.payload['needs'])
        self.assertEqual(self.send.call_count, 2)
        for args, _ in self.send.call_args_list:
            self.assertIn('new request', args[1])
            self.assertNotIn('RESOLVED', args[1])
        self.answer('respond', 'duplicate')
        self.assertEqual(self.send.call_count, 2)

    def test_changed_request_rejects_stale_reply_with_same_id(self):
        self.payload['needs'][0]['revision'] = 'updated'
        self.answer('respond', 'Stale')
        self.send.assert_not_called()
        self.assertEqual(self.code(), 409)

    def test_text_never_goes_to_a_terminal_without_an_agent(self):
        self.target.side_effect = orca.OrcaError
        self.answer('respond', 'Please continue')
        [call] = self.send.call_args_list
        self.assertEqual(call.args[0], 'dispatcher')
        self.assertIn('Route it to the right agent.', call.args[1])

    def test_dispatcher_hears_when_the_agent_may_have_the_reply(self):
        self.send.side_effect = [orca.OrcaError, None]
        self.answer('respond', 'Please continue')
        self.assertIn('may have this already', self.send.call_args.args[1])

    def test_dispatcher_delivery_alone_is_enough(self):
        self.send.side_effect = [orca.Refused, None]
        self.answer('respond', 'Please try again')
        self.handler.record_resolved.assert_called_once()
        self.assertFalse(self.payload['needs'])

    def test_grouped_reply_closes_only_the_current_round(self):
        rows = []
        del self.handler.record_resolved
        self.payload['needs'][0].update(ids=['id', 'phase:1'])
        with mock.patch.object(self.module.projects, 'all_projects', return_value=[]), \
             mock.patch.object(self.module.projects, 'append_jsonl', side_effect=lambda _, row: rows.append(row)):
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
        for failure, code in [(orca.Refused, 409), (orca.OrcaError, 503)]:
            self.send.side_effect = failure
            self.answer('respond', 'Hello')
            self.assertEqual(self.code(), code)
        self.handler.record_resolved.assert_not_called()
        self.assertTrue(self.payload['needs'])

    def test_refresh_in_flight_cannot_restore_an_answered_request(self):
        stale = {'needs': [{'ids': ['id'], 'project': 'SHOP'}, {'ids': ['next'], 'project': 'SHOP'}]}
        self.answer('respond', 'Try again')
        self.module.remove_closed(stale)
        self.assertEqual(stale['needs'], [{'ids': ['next'], 'project': 'SHOP'}])

    def test_offline_resolution_only_succeeds_without_a_note(self):
        self.send.side_effect = orca.Refused
        self.answer('resolve', 'Tell the dispatcher')
        self.handler.record_resolved.assert_not_called()
        self.assertTrue(self.payload['needs'])
        self.answer('resolve', '')
        self.assertFalse(self.payload['needs'])

    def test_explicit_resolve_records_note_and_removes_request(self):
        self.answer('resolve','Done')
        self.handler.record_resolved.assert_called_once_with('SHOP', ['id'], 'Done', 'resolve')
        self.assertFalse(self.payload['needs'])
