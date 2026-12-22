"""bugs-sentry ranking: weights from settings, neutral order, handled issues skipped, adapter end to end."""
import json
import os
import sys
import tempfile
import unittest

import bugs_lib
from lib import config, proc
from testing import shimtools

ADAPTER = os.path.join(config.PLUGIN, 'skills', 'bugs-sentry', 'adapter')


def issue(short, title, users, events, level='error'):
    per_day = events // 14
    return {'shortId': short, 'title': title, 'culprit': '', 'userCount': users, 'count': str(events), 'level': level,
            'firstSeen': '2026-12-01T00:00:00Z', 'permalink': f'https://sentry.example/{short}',
            'stats': {'14d': [[i, per_day] for i in range(14)]}}


class Rank(unittest.TestCase):
    def test_rank_uses_configured_weights(self):
        found = {'web': [issue('A-1', 'checkout failed', 10, 140), issue('A-2', 'avatar missing', 20, 140)]}
        neutral = bugs_lib.rank(found, {}, set())
        self.assertEqual([r['id'] for r in neutral], ['A-2', 'A-1'])
        weighted = bugs_lib.rank(found, {'weights': [{'weight': 3, 'name': 'money', 'pattern': 'checkout'}]}, set())
        self.assertEqual([r['id'] for r in weighted], ['A-1', 'A-2'])
        self.assertEqual(weighted[0]['why']['area'], 'money')

    def test_patterns_ignore_upper_and_lower_case(self):
        found = issue('A-1', 'checkout: Connection Refused', 10, 140)
        weights = [{'weight': 3, 'name': 'money', 'pattern': 'Checkout'}]
        _, why = bugs_lib.score(found, weights, infra_pattern='Connection refused')
        self.assertEqual((why['area'], why['likely_infra']), ('money', True))

    def test_neutral_weights_rank_by_users_then_events(self):
        found = {'web': [issue('A-1', 'x', 5, 140), issue('A-2', 'y', 9, 140), issue('A-3', 'z', 9, 280)]}
        rows = bugs_lib.rank(found, {}, set())
        self.assertEqual([r['id'] for r in rows][0], 'A-3')
        self.assertEqual([r['id'] for r in rows][-1], 'A-1')

    def test_filed_and_ignored_are_skipped(self):
        home = os.path.realpath(tempfile.mkdtemp())
        open(os.path.join(home, 'state.json'), 'w').write(json.dumps({'filed': {'A-1': 'SHOP-9'}, 'ignored': {'A-2': 'noise'}}))
        listing = json.dumps([issue('A-1', 'x', 5, 140), issue('A-2', 'y', 9, 140), issue('A-3', 'z', 1, 140)])
        fakes = shimtools.fake_bin(outputs={'curl': listing, 'security': 'token'})
        env = {**os.environ, 'PATH': os.pathsep.join([os.path.join(config.PLUGIN, 'bin', 'shim'), fakes, '/usr/bin', '/bin']),
               'MISSION_CONTROL_HOME': home, 'MC_SHIM_LOG': os.path.join(fakes, 'shim.log'),
               'MC_SETTINGS': json.dumps({'org': 'acme', 'projects': ['web'], 'state_file': 'state.json',
                                          'key_item': 'mc-sentry-token'})}
        result = proc.run([sys.executable, ADAPTER, 'rank', '--top', '5'], env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r['id'] for r in json.loads(result.stdout)], ['A-3'])


if __name__ == '__main__':
    unittest.main()
