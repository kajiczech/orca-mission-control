"""The phase table comes from the workflow steps in config.toml."""
import importlib.machinery
import importlib.util
import os
import re
import tempfile
import unittest
from unittest import mock

from lib import config, phases, selfcheck

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def cfg_with(extra=''):
    home = tempfile.mkdtemp()
    open(os.path.join(home, 'config.toml'), 'w').write(BASE + extra)
    return config.load(home)


def steps(names, drivers=None, off=()):
    drivers = drivers or {}
    return ''.join(f'\n[[steps]]\nname = "{n}"\n' + (f'driver = "{drivers[n]}"\n' if n in drivers else '')
                   + ('on = false\n' if n in off else '') for n in names)


DEFAULT = [s.name for s in config.DEFAULT_STEPS]


def load_script(name):
    path = os.path.join(config.PLUGIN, 'bin', name)
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class Phases(unittest.TestCase):
    def use(self, cfg):
        patcher = mock.patch.object(config, 'load', return_value=cfg)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_default_table(self):
        self.assertEqual(phases.ORDER, DEFAULT)
        self.assertEqual(phases.parse('PLAN_REVIEW round 2')['phase'], 'PLAN_REVIEW')
        parsed = phases.parse('SIGNOFF_OWNER (plan v5)')
        self.assertEqual((parsed['phase'], parsed['side']), (None, 'SIGNOFF_OWNER'))
        self.assertEqual(phases.parse('QUEUED (Backlog)')['side'], 'QUEUED')
        self.assertEqual(phases.parse('SHEPHERD (ready, CI green)')['phase'], 'SHEPHERD')
        self.assertTrue(phases.needs_owner(phases.parse('OWNER_TRY')))
        self.assertTrue(phases.needs_owner(phases.parse('READY')))
        self.assertFalse(phases.needs_owner(phases.parse('BLOCKED_APPROVAL')))
        self.assertFalse(phases.needs_owner(phases.parse('BUILDING')))

    def test_alias_maps_legacy_name(self):
        self.assertIsNone(phases.parse('HUMAN_TEST (owner)')['phase'])
        self.use(cfg_with('\n[phases]\naliases = { HUMAN_TEST = "OWNER_TRY", MERGED = "SHIP_CHECK" }\n'))
        self.assertEqual(phases.parse('HUMAN_TEST (owner)')['phase'], 'OWNER_TRY')
        self.assertEqual(phases.parse('MERGED, waiting')['phase'], 'SHIP_CHECK')

    def test_alias_maps_legacy_side_state(self):
        self.use(cfg_with('\n[phases]\naliases = { SIGNOFF_ALICE = "SIGNOFF_OWNER", BLOCKED_OPS = "BLOCKED_APPROVAL" }\n'))
        parsed = phases.parse('SIGNOFF_ALICE (plan rev 3)')
        self.assertEqual((parsed['side'], parsed['unknown']), ('SIGNOFF_OWNER', None))
        self.assertTrue(phases.needs_owner(parsed))
        self.assertEqual(phases.parse('APPROVAL BLOCKED_OPS')['side'], 'BLOCKED_APPROVAL')
        self.assertEqual(phases.table()['side_aliases'], {'SIGNOFF_ALICE': 'SIGNOFF_OWNER', 'BLOCKED_OPS': 'BLOCKED_APPROVAL'})

    def test_unknown_phase_is_kept_and_flagged(self):
        parsed = phases.parse('LEGAL_CHECK waiting')
        self.assertEqual((parsed['phase'], parsed['unknown']), (None, 'LEGAL_CHECK'))
        data = {'needs': [], 'projects': [{'id': 'P', 'items': [{'Item': 'x', 'Phase': 'LEGAL_CHECK waiting'}],
                                           'issues': [], 'workers': [], 'log': []}]}
        found = selfcheck.findings(data)
        self.assertIn('unknown-phase:P:x', found)
        self.assertNotIn('finished:P', found)

    def test_custom_worker_step_is_stalled_without_worker(self):
        names = list(DEFAULT)
        names.insert(names.index('AUDIT') + 1, 'SECURITY_REVIEW')
        self.use(cfg_with(steps(names, {'SECURITY_REVIEW': 'WORKER'})))
        self.assertIn('SECURITY_REVIEW', phases.WORKER_PHASES)
        watchdog = load_script('watchdog')
        item = {'Item': 'x', 'Phase': 'SECURITY_REVIEW', '_path': '/w/x', '_phase': phases.parse('SECURITY_REVIEW')}
        project = mock.Mock(id='P', runs=[], board=mock.Mock(items=[item]))
        snap = mock.Mock(workers={'P': []}, failed=lambda *a: False)
        with mock.patch.object(watchdog.machine, 'agents_in', return_value=[]), \
                mock.patch.object(watchdog.orca, 'workspace_agents', return_value=[]) as sessions:
            found = watchdog.stalled_items(snap, project)
            sessions.return_value = [dict(kind='chat', agent='other')]
            self.assertIn('REUSE', watchdog.stalled_items(snap, project)['stalled:P:x'][1])
            sessions.side_effect = watchdog.orca.OrcaError('unavailable')
            self.assertEqual(watchdog.stalled_items(snap, project), {})
        self.assertIn('stalled:P:x', found)

    def test_custom_owner_step_needs_owner(self):
        names = list(DEFAULT)
        names.insert(names.index('MANUAL_TEST') + 1, 'LEGAL_REVIEW')
        self.use(cfg_with(steps(names, {'LEGAL_REVIEW': 'OWNER'})))
        self.assertTrue(phases.needs_owner(phases.parse('LEGAL_REVIEW')))

    def test_off_step_absent_from_order_and_api(self):
        self.use(cfg_with(steps(DEFAULT, off=('OWNER_TRY',))))
        self.assertNotIn('OWNER_TRY', phases.table()['order'])
        self.assertNotIn('OWNER_TRY', [s['name'] for s in phases.table()['steps']])
        self.assertIsNone(phases.parse('OWNER_TRY')['phase'])

    def test_core_has_no_alias_table(self):
        source = open(os.path.join(config.PLUGIN, 'bin', 'lib', 'phases.py')).read()
        for legacy in ('HUMAN_TEST', 'LABELLED', 'BRAINSTORM', 'RELEASED'):
            self.assertNotIn(legacy, source)
        self.assertEqual(sorted(set(re.findall(r'(?:SIGNOFF|BLOCKED)_[A-Z]+', source))),
                         ['BLOCKED_APPROVAL', 'BLOCKED_OWNER', 'SIGNOFF_OWNER'])


if __name__ == '__main__':
    unittest.main()
