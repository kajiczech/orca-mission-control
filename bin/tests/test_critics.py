"""A critic step with a pinned model counts only with a run that the session files prove."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib import build, config, critics, shipping
from tests.test_config import home_with
from tests.test_phases import BASE
from tests.test_shipping import APPROVAL, HEAD, REVIEW_PASS, facts

PIN = '\n[models]\nAUDIT = { agent = "claude", model = "opus" }\n'
WORKSPACE = '/work/cart'


class Pins(unittest.TestCase):
    def test_models_table_pins_one_step_and_keeps_the_others(self):
        cfg = config.load(home_with(BASE + PIN))
        self.assertEqual((cfg.step('AUDIT').agent, cfg.step('AUDIT').model), ('claude', 'opus'))
        self.assertEqual(cfg.step('AUDIT').driver, 'WORKER')
        self.assertIsNone(cfg.step('REVIEW').model)

    def test_a_pin_that_would_not_work_is_refused(self):
        for text in ('audit = { agent = "claude", model = "opus" }', 'AUDIT = "opus"', 'AUDIT = { model = "opus" }',
                     'AUDIT = { agent = "claude", model = "opus", on = false }'):
            with self.subTest(text), self.assertRaises(config.ConfigError):
                config.load(home_with(f'{BASE}\n[models]\n{text}\n'))

    def test_the_playbook_tells_the_agent(self):
        steps = {s.name: s for s in config.load(home_with(BASE + PIN)).steps}
        skill = os.path.join(config.PLUGIN, 'skills', 'mission-control')
        self.assertIn('Mission Control step: AUDIT', build._step_part(steps['AUDIT'], '', skill)[1])
        self.assertNotIn('Pinned model', build._step_part(steps['REVIEW'], '', skill)[1])


class Proof(unittest.TestCase):
    def setUp(self):
        self.user = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, HOME=str(self.user)))
        cfg = config.load(home_with(BASE + PIN))
        self.enterContext(mock.patch.object(config, 'load', return_value=cfg))
        self.step = cfg.step('AUDIT')
        self.item = {'Item': 'cart', '_path': WORKSPACE, '_phase': {'phase': 'SHEPHERD', 'side': None}}
        self.count = 0

    def run_of(self, *models, first='Mission Control step: AUDIT\nCheck the diff', folder='session/subagents'):
        self.count += 1
        path = self.user / '.claude' / 'projects' / '-work-cart' / folder / f'agent-{self.count}.jsonl'
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [{'type': 'attachment'}, {'type': 'user', 'message': {'content': first}}]
        rows += [{'type': 'assistant', 'message': {'model': model, 'content': []}} for model in models]
        path.write_text('\n'.join(map(json.dumps, rows)) + '\n{"cut')
        os.utime(path, (self.count, self.count))

    def problem(self):
        return critics.problem(self.step, WORKSPACE)

    def test_only_a_marked_run_on_the_pinned_model_counts(self):
        self.assertIn('no such run', self.problem())
        self.run_of('claude-opus-5-5', first='You own the item. AUDIT comes later.')
        self.assertIn('no such run', self.problem())
        self.run_of('claude-sonnet-5-5')
        self.assertIn('claude-sonnet-5-5', self.problem())
        self.run_of('claude-opus-5-5', '<synthetic>')
        self.assertIsNone(self.problem())

    def test_the_newest_run_decides_and_every_reply_counts(self):
        self.run_of('claude-opus-5-5')
        self.run_of('claude-opus-5-5', 'claude-sonnet-5-5')
        self.assertIn('claude-sonnet-5-5', self.problem())
        self.run_of()
        self.assertIn('no model yet', self.problem())

    def test_an_independent_worker_counts_too(self):
        brief = [{'type': 'text', 'text': 'You are working inside Orca.\n\nMission Control step: AUDIT\nCheck it'}]
        self.run_of('claude-opus-5-6', first=brief, folder='.')
        self.assertIsNone(self.problem())

    def test_a_full_model_id_fits_only_itself(self):
        self.assertTrue(critics.matches('claude-opus-5-5', 'claude-opus-5-5'))
        self.assertFalse(critics.matches('claude-opus-5-5', 'claude-opus-5-6'))

    def test_a_gate_line_alone_never_ships(self):
        def action(*gates):
            rows = [*REVIEW_PASS, *gates]
            item = {**self.item, 'Item': REVIEW_PASS[0]['item']}
            rows = [{**row, 'item': item['Item']} for row in rows]
            return shipping.decide(facts(), item, rows, True, True, APPROVAL, pins=critics.blockers(item, rows))['action']
        passed = {'step': 'AUDIT', 'verdict': 'PASS', 'head': HEAD}
        self.assertIsNone(action())
        self.assertIsNone(action(passed))
        self.run_of('claude-sonnet-5-5')
        self.assertIsNone(action(passed))
        self.assertIsNone(action({'step': 'AUDIT', 'verdict': 'SKIP', 'reason': 'small change'}))
        self.assertEqual(action({'step': 'AUDIT', 'verdict': 'SKIP', 'reason': 'owner said skip'}), 'label')
        self.run_of('claude-opus-5-5')
        self.assertEqual(action(passed), 'label')
        self.assertIsNone(action(passed, {**passed, 'verdict': 'FAIL'}))

    def test_ship_status_asks_for_the_proof(self):
        project = mock.Mock(gates=mock.Mock(return_value=[]), workflow={}, repo_id='shop')
        project.repo.github = 'acme/shop'
        with mock.patch.object(shipping, 'approval', return_value=dict(APPROVAL)), \
                mock.patch.object(shipping.gh, 'gate_files', return_value=[]), \
                mock.patch.object(shipping.gh, 'ship_facts', return_value=facts()):
            found = shipping.ship_status(project, self.item, 7, fresh=True)
        self.assertTrue(any('AUDIT has not passed' in b for b in found['queue_blockers']))


if __name__ == '__main__':
    unittest.main()
