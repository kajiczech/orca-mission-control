"""approval-bot: the verdict from handwritten review fixtures."""
import json
import os
import sys
import unittest

import bot_lib
from lib import config, proc
from testing import shimtools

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

    def test_no_bot_review_gives_none(self):
        self.assertEqual(bot_lib.verdict([review('APPROVED', 'x', login='alice')], {'users': []}, BOT), 'NONE')
        self.assertEqual(bot_lib.verdict([], {'users': [{'login': 'review-bot[bot]'}]}, BOT), 'PENDING')

    def test_adapter_reads_through_gh(self):
        fakes = shimtools.fake_bin(outputs={'gh': json.dumps([review('APPROVED', '2026-12-02T10:00:00Z')])})
        env = shimtools.shim_env(fakes, dry=True)
        env.update(MC_SETTINGS=json.dumps({'mode': 'BOT', 'bot': BOT}), MC_REPO=json.dumps({'id': 'shop', 'github': 'acme/shop'}))
        adapter = os.path.join(config.PLUGIN, 'skills', 'approval-bot', 'adapter')
        result = proc.run([sys.executable, adapter, 'verdict', '12'], env=env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {'state': 'APPROVED'})
        self.assertEqual(shimtools.ran(fakes)[0][:3], ['gh', 'api', 'repos/acme/shop/pulls/12/reviews?per_page=100'])


if __name__ == '__main__':
    unittest.main()
