"""The /api frame: area flags, tracker per repo, dry mode and write kinds."""
import json
import os
import tempfile
import unittest
from unittest import mock

from lib import collect, config

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def cfg_from(extra=''):
    home = tempfile.mkdtemp()
    open(os.path.join(home, 'config.toml'), 'w').write(BASE + extra)
    return config.load(home)


class Frame(unittest.TestCase):
    def frame(self, cfg, describe=None):
        with mock.patch.object(config, 'load', return_value=cfg), \
                mock.patch.object(collect, 'tracker_describe', return_value=describe or {}):
            return collect.frame({})

    def test_api_has_area_flags(self):
        found = self.frame(cfg_from())['areas']
        self.assertEqual(found['tracker'], 'on')
        self.assertEqual(found['releases'], 'off')
        self.assertEqual(found['team_reviews'], 'off')
        self.assertEqual(set(found), set(config.AREAS))
        on = self.frame(cfg_from('\n[areas.releases]\nskill = "releases-github-environments"\n'))['areas']
        self.assertEqual(on['releases'], 'on')

    def test_api_has_tracker_key_pattern(self):
        describe = {'key_pattern': r'SHOP-\d+', 'issue_url': 'https://tracker.example/issue/{key}'}
        repos = self.frame(cfg_from(), describe)['repos']
        self.assertEqual(repos['shop']['tracker'], describe)
        self.assertEqual(repos['shop']['github'], 'acme/shop')

    def test_api_shows_write_kinds(self):
        frame = self.frame(cfg_from())
        self.assertEqual(frame['writes'], {k: 'off' for k in config.WRITE_KINDS})
        self.assertTrue(frame['read_only'])
        with mock.patch.dict(os.environ, {'MC_DRY': '1'}):
            self.assertTrue(self.frame(cfg_from())['dry'])
        with mock.patch.dict(os.environ, {'MC_DRY': ''}):
            self.assertFalse(self.frame(cfg_from())['dry'])

    def test_one_write_kind_on_is_not_read_only(self):
        text = BASE.replace('[writes]', '[writes]\npush = true') if '[writes]' in BASE else BASE + '\n[writes]\npush = true\n'
        home = tempfile.mkdtemp()
        open(os.path.join(home, 'config.toml'), 'w').write(text)
        frame = self.frame(config.load(home))
        self.assertEqual(frame['writes']['push'], 'on')
        self.assertFalse(frame['read_only'])


class ReviewStatus(unittest.TestCase):
    def test_latest_deciding_owner_review_controls_the_badge(self):
        def review(state, login='owner'):
            return {'state': state, 'user': {'login': login}, 'commit_id': 'current'}
        for state, approved in [('CHANGES_REQUESTED', False), ('DISMISSED', False), ('COMMENTED', True)]:
            reviews = [review('APPROVED'), review(state), review('APPROVED', 'other')]
            with self.subTest(state=state), tempfile.TemporaryDirectory() as folder, \
                    mock.patch.object(config, 'owner_login', return_value='owner'), \
                    mock.patch.object(collect.proc, 'run', return_value=mock.Mock(stdout='{"headRefOid":"current"}')), \
                    mock.patch.object(collect.gh, 'api', return_value=reviews) as api:
                card = collect.review_details(folder, 'review-7', 'example/shop')
                self.assertEqual(card['approved'], approved)
                self.assertIsNone(card['since'])
                api.assert_called_once()


class Actions(unittest.TestCase):
    def home(self, lines):
        home = tempfile.mkdtemp()
        open(os.path.join(home, 'actions.jsonl'), 'w').write('\n'.join(lines) + '\n')
        return home

    def test_api_has_last_50_actions_newest_first(self):
        lines = [json.dumps({'at': f'2026-12-17T10:{n:02d}:00', 'kind': 'push', 'argv': ['git', 'push', str(n)],
                             'item': 'cart', 'undo': 'force-push the previous SHA'}) for n in range(60)]
        errors = {}
        rows = collect.recent_actions(errors, home=self.home(lines))
        self.assertEqual(len(rows), 50)
        self.assertEqual(rows[0]['argv'][-1], '59')
        self.assertEqual(rows[0]['undo'], 'force-push the previous SHA')
        self.assertEqual(errors, {})

    def test_bad_action_line_skipped_with_one_error(self):
        good = json.dumps({'at': 'x', 'kind': 'merge', 'argv': ['gh', 'pr', 'merge', '9'], 'undo': 'revert PR #9'})
        errors = {}
        rows = collect.recent_actions(errors, home=self.home([good, '{not json', '[1, 2]', good]))
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(errors), ['actions'])
        self.assertIn('2 unreadable', errors['actions'])

    def test_item_cost_is_none_without_cost_data(self):
        self.assertIsNone(collect.item_cost('DEMO', {'Item': 'cart'}))


if __name__ == '__main__':
    unittest.main()
