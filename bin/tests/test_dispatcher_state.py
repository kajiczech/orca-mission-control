"""The watchdog and autopilot talk only to a dispatcher that is ready for a message."""
import unittest
from unittest import mock

from lib import config
from testing.homes import load_script


class DispatcherState(unittest.TestCase):
    def setUp(self):
        self.watchdog = load_script('watchdog')
        self.term = dict(title=config.TITLES['dispatcher'], connected=True, worktreePath=config.HOME,
                         agentIdentity='example', handle='dispatcher', tabId='tab', leafId='leaf')
        self.row = dict(agent='example', state='done', kind='terminal', paneKey='tab:leaf')
        patch = self.enterContext
        patch(mock.patch.object(config, 'dispatcher_handle', return_value='dispatcher'))
        self.terminals = patch(mock.patch.object(self.watchdog.orca, 'terminals', return_value=[self.term]))
        self.call = patch(mock.patch.object(self.watchdog.orca, 'call', return_value={'agents': [self.row]}))
        self.waiting = patch(mock.patch.object(self.watchdog, 'waiter_running', return_value=False))

    def test_only_exact_done_pane_without_waiter_is_ready(self):
        check = self.watchdog.dispatcher_problems
        self.assertEqual(check()[1], 'dispatcher')
        self.waiting.return_value = True
        self.assertIsNone(check()[1])
        self.waiting.return_value = False
        for changes in (dict(state='working'), dict(state='blocked'), dict(state='waiting'), dict(paneKey='other'),
                        dict(kind='chat'), dict(agent='other')):
            with self.subTest(changes=changes), mock.patch.dict(self.row, changes):
                self.assertIsNone(check()[1])
        self.call.return_value['truncated'] = True
        self.assertIsNone(check()[1])

    def test_autopilot_buffers_updates_while_dispatcher_waits_for_input(self):
        autopilot = self.watchdog.autopilot
        t = mock.Mock(tells=['update'], lines=[], state=mock.Mock(pending_tells=[]))
        with mock.patch.object(autopilot.orca, 'send') as send:
            self.row['state'] = 'waiting'
            autopilot.send_tells(t)
            send.assert_not_called()
            self.assertEqual(t.state.pending_tells, ['update'])
            self.row['state'] = 'done'
            t.tells = []
            autopilot.send_tells(t)
            send.assert_called_once()
            self.assertFalse(t.state.pending_tells)

    def test_removal_refuses_a_working_agent(self):
        self.row['state'] = 'working'
        with self.assertRaises(self.watchdog.orca.OrcaError):
            self.watchdog.orca.worktree_rm(config.HOME)
        self.call.assert_called_once_with('agent', 'list', '--worktree', 'path:' + config.HOME)

    def test_shell_or_duplicate_never_receives_commands(self):
        self.term['agentIdentity'] = None
        self.assertIsNone(self.watchdog.dispatcher_problems()[1])
        self.assertFalse(self.watchdog.restart_dispatcher())
        self.terminals.return_value *= 2
        self.assertFalse(self.watchdog.restart_dispatcher())
        self.call.assert_not_called()

    def test_missed_alert_retries_when_agent_finishes(self):
        w = self.watchdog
        def problems():
            found, handle = w.dispatcher_problems()
            found['finished:one'] = ('finished', 'Check the finished worker')
            return found, handle

        with mock.patch.object(w, 'problems', side_effect=problems), \
                mock.patch.object(w.autopilot, 'State', return_value=mock.Mock(cap_on=False)), \
                mock.patch.object(w.orca, 'send') as send, mock.patch.object(w, 'dry', return_value=False):
            self.row['state'] = 'working'
            state = w.tick({})
            state['seen']['finished:one']['first'] -= 300
            w.tick(state)
            send.assert_not_called()
            self.row['state'] = 'done'
            w.tick(state)
            self.assertIn('Check the finished worker', send.call_args.args[1])
            self.assertFalse(state['seen']['finished:one']['pending'])

    def test_automatic_tick_respects_usage_cap_and_dry_run(self):
        w = self.watchdog
        with mock.patch.object(w, 'problems', side_effect=w.dispatcher_problems), \
                mock.patch.object(w.autopilot, 'State') as state, mock.patch.object(w.orca, 'send') as send, \
                mock.patch.object(w, 'dry', return_value=False) as dry:
            state.return_value.cap_on = True
            w.tick({})
            state.return_value.cap_on = False
            dry.return_value = True
            w.tick({})
            send.assert_not_called()
            dry.return_value = False
            w.tick({})
            send.assert_called_once()
            self.assertIn('next Mission Control tick', send.call_args.args[1])


if __name__ == '__main__':
    unittest.main()
