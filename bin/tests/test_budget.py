"""Cost per item, step budgets and the dispatcher model."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from lib import autopilot, config, cost, projects
from tests.test_phases import load_script


def session(user_home, workspace, turns):
    folder = cost.session_dir(workspace, user_home)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 's1.jsonl'), 'w') as f:
        f.write(json.dumps({'type': 'user', 'message': {'content': 'hi'}}) + '\n')
        for stamp, usage in turns:
            f.write(json.dumps({'type': 'assistant', 'timestamp': stamp, 'message': {'usage': usage}}) + '\n')
        f.write('{broken\n')


def seen(path, key, since):
    json.dump({key: {'phase': 'BUILDING', 'since': since}}, open(path, 'w'))


USAGE = {'input_tokens': 100, 'cache_creation_input_tokens': 50, 'cache_read_input_tokens': 9000, 'output_tokens': 25}


class Cost(unittest.TestCase):
    def test_cost_sums_session_tokens(self):
        user = tempfile.mkdtemp()
        session(user, '/ws/shop-1', [('2026-12-17T09:00:00Z', USAGE), ('2026-12-17T10:00:00Z', USAGE)])
        self.assertEqual(cost.tokens('/ws/shop-1', user_home=user), 350)
        self.assertEqual(cost.tokens('/ws/other', user_home=user), 0)
        since = cost._epoch('2026-12-17T09:30:00Z')
        self.assertEqual(cost.tokens('/ws/shop-1', since, user_home=user), 175)


    def test_one_reply_over_several_lines_counts_once_and_sub_agents_count(self):
        user = tempfile.mkdtemp()
        nested = os.path.join(cost.session_dir('/ws/shop-1', user), 's1', 'subagents')
        os.makedirs(nested)
        for folder, name in ((os.path.dirname(os.path.dirname(nested)), 's1'), (nested, 'agent-1')):
            with open(os.path.join(folder, f'{name}.jsonl'), 'w') as f:
                for output in (1, 25):
                    f.write(json.dumps({'timestamp': '2026-12-17T09:00:00Z', 'message': {
                        'id': f'msg_{name}', 'usage': {**USAGE, 'output_tokens': output}}}) + '\n')
        self.assertEqual(cost.tokens('/ws/shop-1', user_home=user), 2 * 175)


class Budget(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.user = tempfile.mkdtemp()
        folder = os.path.join(self.home, 'projects', 'DEMO')
        os.makedirs(folder)
        self.board = os.path.join(folder, 'board.md')
        open(self.board, 'w').write('# Demo\n\n## Items\n\n| Item | Phase | Worktree |\n|---|---|---|\n| cart | BUILDING | /ws/shop-1 |\n')
        self.seen = os.path.join(self.home, 'phases-seen.json')
        started = time.strftime('%Y-%m-%d %H:%M', time.localtime(time.time() - 3 * 3600))
        seen(self.seen, 'DEMO|cart', started)
        session(self.user, '/ws/shop-1', [(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), USAGE)])

    def run_duty(self, steps):
        board = projects.Board.load(self.board)
        item = board.items[0]
        item['_path'] = '/ws/shop-1'
        item['_phase'] = {'phase': 'BUILDING', 'side': None}
        project = mock.Mock(id='DEMO', board=board)
        project.path = lambda name: os.path.join(os.path.dirname(self.board), name)
        t = autopilot.Tick(True, autopilot.State(os.path.join(self.home, 'autopilot.json')), mock.Mock(projects=[project], errors={}))
        cfg = mock.Mock(steps=steps, step=lambda name: next((s for s in steps if s.name == name), None))
        with mock.patch.object(config, 'load', return_value=cfg), \
                mock.patch.object(config, 'PROJECTS', os.path.join(self.home, 'projects')), \
                mock.patch.object(config, 'PHASES_STATE', self.seen), \
                mock.patch.object(cost.os.path, 'expanduser', return_value=self.user):
            autopilot.budget(t)
            autopilot.budget(t)
        asks = projects.read_jsonl(os.path.join(os.path.dirname(self.board), 'needs.jsonl'))
        return projects.Board.load(self.board).items[0]['Phase'], asks

    def test_over_token_budget_blocks_and_asks(self):
        phase, asks = self.run_duty([config.Step('BUILDING', 'WORKER', budget_tokens=100)])
        self.assertIn('BLOCKED_OWNER', phase)
        self.assertEqual(len(asks), 1)
        self.assertIn('175 tokens', asks[0]['ask'])

    def test_over_time_budget_blocks_and_asks(self):
        phase, asks = self.run_duty([config.Step('BUILDING', 'WORKER', budget_minutes=60)])
        self.assertTrue(phase.startswith('BUILDING BLOCKED_OWNER'))
        self.assertEqual(len(asks), 1)
        self.assertIn('budget 60', asks[0]['ask'])

    def test_a_row_that_changed_meanwhile_gets_no_ask(self):
        with mock.patch.object(projects, 'set_phase', return_value=False):
            self.assertEqual(self.run_duty([config.Step('BUILDING', 'WORKER', budget_tokens=100)]), ('BUILDING', []))

    def test_zero_budget_never_blocks(self):
        phase, asks = self.run_duty([config.Step('BUILDING', 'WORKER')])
        self.assertEqual((phase, asks), ('BUILDING', []))


class DispatcherLauncher(unittest.TestCase):
    def test_new_dispatcher_uses_the_shared_launcher(self):
        watchdog = load_script('watchdog')
        with mock.patch.object(watchdog.orca, 'terminals', return_value=[]), \
                mock.patch.object(watchdog.orca, 'call', return_value={'terminal': {'handle': 'h1'}}) as call, \
                mock.patch.object(watchdog.config, 'DISPATCHER_FILE', os.path.join(tempfile.mkdtemp(), 'd')):
            watchdog.restart_dispatcher()
            self.assertEqual(config.dispatcher_handle(), 'h1')
        args = call.call_args[0]
        command = args[args.index('--command') + 1]
        self.assertIn('MISSION_CONTROL_HOME=', command)
        self.assertIn('MC_DRY=', command)
        self.assertIn('bin/agents', command)
        self.assertTrue(command.endswith(' --role dispatcher'))


if __name__ == '__main__':
    unittest.main()
