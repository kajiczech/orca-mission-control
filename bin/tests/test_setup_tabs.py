"""Finished setup tabs close once per workspace. A shell that runs or shows anything of the owner's stays."""
import time
from types import SimpleNamespace
import unittest
from unittest import mock

from lib import autopilot, machine, orca, proc


class SetupTabs(unittest.TestCase):
    def setUp(self):
        project = mock.Mock(id='shop')
        project.board.items = [{'Item': 'cart', '_path': '/work/shop', '_phase': {'phase': 'BUILDING'}}]
        self.state = mock.Mock(done={}, skips={})
        self.tick = autopilot.Tick(True, self.state, mock.Mock(projects=[project]))
        self.tick.apply = True
        self.tick.event = mock.Mock()
        old = time.time() * 1000 - 600_000
        self.tabs = [{'handle': 'first', 'title': '..shop', 'lastOutputAt': old},
                     {'handle': 'setup', 'title': 'Setup', 'lastOutputAt': old},
                     {'handle': 'mine', 'title': 'notes', 'lastOutputAt': old},
                     {'handle': 'agent', 'title': 'x', 'agentIdentity': 'claude'}]
        self.use(orca, 'terminals', self.tabs)
        self.enterContext(mock.patch.object(orca, 'read_screen',
                                            side_effect=lambda h: ['% '] if h == 'first' else ['% ls', 'a', '% ']))
        self.sessions = self.use(orca, 'workspace_agents', [{'kind': 'chat'}])
        self.idle = self.use(machine, 'idle_shells', 3)
        self.closed = self.use(orca, 'close_tab')

    def use(self, module, name, result=None):
        return self.enterContext(mock.patch.object(module, name, return_value=result))

    def handles(self):
        autopilot.setup_tabs(self.tick)
        return [c.args[0] for c in self.closed.call_args_list]

    def test_closes_setup_and_the_unused_shell_once(self):
        self.assertEqual(self.handles(), ['first', 'setup'])
        self.assertEqual(self.handles(), ['first', 'setup'])

    def test_waits_while_anything_runs_or_a_shell_is_unaccounted_for(self):
        for idle in (None, 2):
            self.idle.return_value = idle
            self.assertEqual(self.handles(), [])
        self.idle.return_value = 3
        self.tabs[1]['lastOutputAt'] = time.time() * 1000
        self.assertEqual(self.handles(), [])
        self.tabs[1]['lastOutputAt'] = 0
        self.assertEqual(self.handles(), ['first', 'setup'])

    def test_keeps_tabs_without_an_agent_and_in_a_dry_run(self):
        self.sessions.return_value = []
        self.assertEqual(self.handles(), [])
        self.sessions.return_value = [{'kind': 'chat'}]
        self.tick.apply = False
        self.assertEqual(self.handles(), [])
        self.assertIn('close 2 finished setup tab(s)', self.tick.lines[-1])


class IdleShells(unittest.TestCase):
    def count(self, *rows):
        ps = ''.join(f'{n} {tty} {command}\n' for n, (tty, command, _) in enumerate(rows, 1))
        cwd = ''.join(f'p{n}\nfcwd\nn{folder}\n' for n, (_, _, folder) in enumerate(rows, 1))
        with mock.patch.object(proc, 'check', return_value=ps), \
                mock.patch.object(proc, 'run', return_value=SimpleNamespace(stdout=cwd)):
            return machine.idle_shells('/work/shop')

    def test_counts_prompts_and_refuses_running_commands(self):
        shell = ('ttys1', '-/bin/zsh', '/work/shop')
        self.assertEqual(self.count(('ttys1', '/usr/bin/login', '/'), shell, ('ttys2', 'bash', '/work/shop/app')), 2)
        self.assertIsNone(self.count(shell, ('ttys1', 'node', '/work/shop')))
        self.assertIsNone(self.count(('ttys1', 'vim', '/work/shop')))
        self.assertEqual(self.count(shell, ('ttys2', '-/bin/zsh', '/work/shop'), ('ttys2', 'claude', '/work/shop')), 1)
        self.assertEqual(self.count(('ttys1', '-/bin/zsh', '/work/shop-2'), ('ttys2', 'node', '/elsewhere'), ('??', 'node', '/work/shop')), 0)


if __name__ == '__main__':
    unittest.main()
