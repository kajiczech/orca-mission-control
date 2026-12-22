"""Messages to agents, with the answer that Orca really gives to `terminal send --json`."""
import json
from types import SimpleNamespace
import unittest
from unittest import mock

from lib import orca, proc


def answer(result, code=0):
    return SimpleNamespace(returncode=code, stdout=json.dumps({'ok': True, 'result': result}), stderr='')


class Send(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(mock.patch.object(proc, 'run'))

    def test_accepted_text_returns(self):
        self.run.return_value = answer({'send': {'handle': 'term_1', 'accepted': True}, 'warnings': []})
        orca.send('term_1', 'hello')
        self.assertEqual(self.run.call_args.args[0],
                         ['orca', 'terminal', 'send', '--terminal', 'term_1', '--text', '[Mission Control] hello', '--enter', '--json'])

    def test_refused_text_and_an_unknown_outcome_differ(self):
        for result in ({'send': {'accepted': False}}, {}):
            self.run.return_value = answer(result)
            with self.assertRaises(orca.Refused):
                orca.send('term_1', 'hello')
        self.run.return_value = answer({}, code=1)
        with self.assertRaises(orca.OrcaError) as raised:
            orca.send('term_1', 'hello')
        self.assertNotIsInstance(raised.exception, orca.Refused)


class AgentTarget(unittest.TestCase):
    def test_a_terminal_needs_a_live_agent_and_a_chat_cannot_run_text(self):
        self.enterContext(mock.patch.object(orca, 'terminals', return_value=[{'handle': 'term_1'}]))
        state = self.enterContext(mock.patch.object(orca, 'terminal_agent_state', return_value='done'))
        self.assertEqual(orca.agent_target('term_1'), 'term_1')
        self.assertEqual(orca.agent_target('structworker_1'), 'structworker_1')
        for other in (None, 'waiting', 'blocked'):
            state.return_value = other
            with self.assertRaises(orca.OrcaError):
                orca.agent_target('term_1')
        with self.assertRaises(orca.OrcaError):
            orca.agent_target('term_closed')


if __name__ == '__main__':
    unittest.main()
