"""Orca dispatch history must not inflate the dashboard agent list."""
import unittest
from unittest import mock

from lib import orca, workspaces


def worker(dispatch, tab, status='dispatched', live='live', retained=True):
    return {'dispatchId': dispatch, 'taskId': 't', 'agentTerminalHandle': tab,
            'dispatchStatus': status, 'terminalState': 'retained' if retained else 'active',
            'projection': {'liveness': {'verdict': live}}}


class DashboardAgents(unittest.TestCase):
    def test_reads_full_worker_pages_and_concise_task_titles(self):
        pages = [{'workers': [worker('old', 'a', 'completed', 'exited')],
                  'page': {'hasMore': True, 'nextCursor': 'opaque'}},
                 {'workers': [worker('new', 'b')], 'page': {'hasMore': False}}]
        with mock.patch.object(orca, 'call', side_effect=pages) as call:
            rows = orca.workers('run')
        self.assertEqual(call.call_args_list, [
            mock.call('orchestration', 'worker-list', '--run', 'run', '--full'),
            mock.call('orchestration', 'worker-list', '--run', 'run', '--full', '--cursor', 'opaque')])
        self.assertEqual([row['dispatchId'] for row in rows], ['old', 'new'])
        record = workspaces.worker_record(rows[-1], {'t': {'title': 'cart: QA'}}, 'run')
        self.assertEqual(record['title'], 'cart: QA')

    def test_unexpected_schema_is_a_failed_read(self):
        short = {'dispatchId': 'past', 'state': 'succeeded', 'liveness': 'exited'}
        with mock.patch.object(orca, 'call', return_value={'workers': [short]}):
            with self.assertRaises(orca.OrcaError):
                orca.workers('run')

    def test_incomplete_worker_pages_never_become_an_empty_snapshot(self):
        for page in ({'hasMore': True}, {'hasMore': True, 'nextCursor': 'repeated'}):
            with self.subTest(page=page), mock.patch.object(
                    orca, 'call', return_value={'workers': [], 'page': page}):
                with self.assertRaisesRegex(orca.OrcaError, 'cursor'):
                    orca.workers('run')

    def test_counts_each_live_handle_once_and_keeps_only_connected_idle_agents(self):
        def record(*args):
            return workspaces.worker_record(worker(*args), {}, 'run')
        records = {
            'A': [record('old', 'shared', 'completed', 'unverifiable'),
                  record('missing', 'gone', 'completed', 'unverifiable'),
                  record('closed', 'closed', 'completed', 'exited'),
                  record('unknown', 'unknown', 'dispatched', None),
                  record('failed', 'failed', 'failed', 'unverifiable'),
                  record('kept', 'idle', 'completed', 'unverifiable')],
            'B': [record('current', 'shared'), record('duplicate', 'shared'),
                  record('structured', 'chat', 'completed', 'live')]}
        visible = workspaces.dashboard_workers(records, {'shared', 'idle', 'closed'})
        self.assertEqual([(w['id'], w['idle']) for w in visible['A']], [('kept', True)])
        self.assertEqual([(w['id'], w['idle']) for w in visible['B']],
                         [('current', False), ('structured', False)])
        self.assertEqual(len(records['A']), 6)
