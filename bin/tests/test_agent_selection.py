"""Orca is consulted at each fresh launch. Selecting a worker never launches one."""
import unittest
from unittest import mock

from lib import build, config, orca
from tests.test_config import MINIMAL, home_with, steps_toml
from tests.test_phases import load_script

agents = load_script('agents')


def catalog(default='claude', enabled=('codex', 'claude')):
    return {'agents': [{'id': a, 'default': a == default} for a in enabled]}


def step_config(extra):
    text = steps_toml(s.name for s in config.DEFAULT_STEPS)
    return home_with(MINIMAL + text.replace('name = "DESIGN"', 'name = "DESIGN"\n' + extra))


class Selection(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(agents.os.environ))
        self.call = self.enterContext(mock.patch.object(orca, 'call', return_value=catalog()))

    def test_live_default_follows_target_workspace_without_model_flags(self):
        self.call.side_effect = [catalog(), catalog('codex')]
        for agent in ('claude', 'codex'):
            self.assertEqual(agents.selection('branch:one')['flags'], ['--agent', agent])
        self.assertEqual(self.call.call_args_list, [mock.call('agent', 'installed', '--worktree', 'branch:one')] * 2)

    def test_explicit_step_and_playbook_agree(self):
        home = step_config('agent = "codex"\nmodel = "sample"\neffort = "high"')
        step = config.load(home).step('DESIGN')
        self.assertEqual(agents.selection(step=step)['flags'],
                         ['--agent', 'codex', '--keep-open', '--model', 'sample', '--effort', 'high'])
        self.assertIn('agent: codex, model: sample, effort: high', build._render(home))

    def test_keep_the_item_agent_open_and_let_orca_close_critics(self):
        for name, keep in [('DESIGN', True), ('BUILDING', True), ('CUSTOM', True), ('REVIEW', False), ('AUDIT', False)]:
            flags = agents.selection(step=config.Step(name, 'WORKER'))['flags']
            self.assertEqual('--keep-open' in flags, keep)

    def test_disabled_pin_and_unscoped_model_fail_closed(self):
        self.call.return_value = catalog('other', ['other'])
        self.assertEqual(agents.selection()['agent'], 'other')
        for step in (config.Step('DESIGN', 'WORKER', agent='codex'),
                     config.load(step_config('model = "sample"')).step('DESIGN')):
            with self.assertRaises(orca.OrcaError):
                agents.selection(step=step)
        with self.assertRaises(orca.OrcaError):
            agents.dispatcher_argv('other', None)

    def test_only_orca_launches_the_front_desk(self):
        with mock.patch.object(config, 'load', side_effect=AssertionError), mock.patch('builtins.print'), \
                mock.patch.object(agents.proc, 'exec_terminal', side_effect=AssertionError):
            for provider in ('codex', 'claude', 'gemini', 'new-provider'):
                for role in ('setup', 'desk'):
                    self.call.side_effect = [catalog(provider, [provider]), {}]
                    agents.select_worker(['--role', role])
                    command = self.call.call_args.args
                    self.assertEqual(command[:4], ('agent', 'launch', '--agent', provider))
                    prompt = command[command.index('--prompt') + 1]
                    self.assertIn('SKILL.md', prompt)
                    self.assertNotIn('/loop', prompt)

    def test_selection_only_never_executes(self):
        with mock.patch.object(agents.proc, 'exec_terminal') as launch, mock.patch('builtins.print'):
            agents.select_worker(['--select', '--role', 'setup'])
            launch.assert_not_called()

    def test_dispatcher_model_is_explicit_and_scoped(self):
        spec = dict(agent='codex', model='sample', effort='high')
        with mock.patch.object(config, 'load', return_value=mock.Mock(models={'dispatcher': spec})), \
                mock.patch.object(agents.proc, 'exec_terminal') as launch:
            agents.select_worker(['--role', 'dispatcher'])
            command = launch.call_args.args[0]
            self.assertEqual(command[:-1], ['codex', '--model', 'sample', '-c', 'model_reasoning_effort="high"', '--'])
            self.assertIn('dispatcher.md', command[-1])
            spec['model'] = '--bad'
            with self.assertRaises(SystemExit):
                agents.select_worker(['--role', 'dispatcher'])
            launch.assert_called_once()

    def test_unavailable_missing_or_ambiguous_defaults_fail_closed(self):
        for result in (catalog(None), catalog('-bad', ['-bad']), {}, {'agents': [None]},
                       {'agents': [{'id': agent, 'default': True} for agent in ('claude', 'codex')]}):
            self.call.return_value = result
            with self.subTest(result=result), self.assertRaises(orca.OrcaError):
                agents.selection()

    def test_invalid_overrides_rejected(self):
        for extra in ('effort = "high"', 'agent = false', 'model = "--command"'):
            with self.subTest(extra=extra), self.assertRaises(config.ConfigError):
                config.load(step_config(extra))
