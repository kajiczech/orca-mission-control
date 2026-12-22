"""approval-bot: the verdict from handwritten review fixtures."""
import json
import os
import sys
import unittest

import bot_lib
from lib import config, proc
from testing import shimtools
from testing.fakegh import fake_gh

BOT = {'login': 'review-bot[bot]', 'trigger': 'REQUEST', 'lock_marker': 'review-lock'}


def review(state, at, login='review-bot[bot]', body=''):
    return {'user': {'login': login}, 'state': state, 'submitted_at': at, 'body': body}


class Verdict(unittest.TestCase):
    def test_lock_review_gives_locked(self):
        reviews = [review('APPROVED', '2026-12-01T10:00:00Z'), review('CHANGES_REQUESTED', '2026-12-02T10:00:00Z', body='<!-- review-lock -->')]
        self.assertEqual(bot_lib.verdict(reviews, {}, BOT), 'LOCKED')

    def test_latest_bot_review_wins(self):
        reviews = [review('CHANGES_REQUESTED', '2026-12-01T10:00:00Z'), review('APPROVED', '2026-12-02T10:00:00Z'),
                   review('CHANGES_REQUESTED', '2026-12-03T10:00:00Z', login='alice'), review('COMMENTED', '2026-12-04T10:00:00Z')]
        self.assertEqual(bot_lib.verdict(reviews, {}, BOT), 'APPROVED')
        reviews.append(review('CHANGES_REQUESTED', '2026-12-05T10:00:00Z'))
        self.assertEqual(bot_lib.verdict(reviews, {}, BOT), 'CHANGES')

    def test_a_dismissed_review_does_not_bring_an_older_one_back(self):
        reviews = [review('CHANGES_REQUESTED', '2026-12-01T10:00:00Z'), review('DISMISSED', '2026-12-02T10:00:00Z')]
        self.assertEqual(bot_lib.verdict(reviews, {}, BOT), 'NONE')
        self.assertEqual(bot_lib.verdict(reviews, {'users': [{'login': BOT['login']}]}, BOT), 'PENDING')

    def test_no_bot_review_gives_none(self):
        self.assertEqual(bot_lib.verdict([review('APPROVED', 'x', login='alice')], {'users': []}, BOT), 'NONE')
        self.assertEqual(bot_lib.verdict([], {'users': [{'login': 'review-bot[bot]'}]}, BOT), 'PENDING')

    def adapter(self, answers):
        folder, data = fake_gh(answers)
        env = shimtools.shim_env(folder, dry=True)
        env.update(GH_FIXTURES=data, GH_CALLS=os.path.join(folder, 'calls.log'),
                   MC_SETTINGS=json.dumps({'mode': 'BOT', 'bot': BOT}), MC_REPO=json.dumps({'id': 'shop', 'github': 'acme/shop'}))
        adapter = os.path.join(config.PLUGIN, 'skills', 'approval-bot', 'adapter')
        return proc.run([sys.executable, adapter, 'verdict', '12'], env=env, timeout=30)

    def test_adapter_reads_every_page_and_fails_on_a_failed_read(self):
        pages = [[review('CHANGES_REQUESTED', '2026-12-01T10:00:00Z')], [review('APPROVED', '2026-12-02T10:00:00Z')]]
        answers = {'api repos/acme/shop/pulls/12/reviews?per_page=100 --paginate --slurp': pages,
                   'api repos/acme/shop/pulls/12/requested_reviewers': {'users': []}}
        result = self.adapter(answers)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {'state': 'APPROVED'})
        self.assertNotEqual(self.adapter({}).returncode, 0)


if __name__ == '__main__':
    unittest.main()
