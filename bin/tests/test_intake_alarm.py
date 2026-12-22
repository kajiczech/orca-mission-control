"""The self-check reports a team review intake that stopped."""
import time
import unittest

from lib import selfcheck


class ReviewsIntakeStale(unittest.TestCase):
    def keys(self, log, now):
        return [k for k in selfcheck.findings({'projects': [{'id': 'REVIEWS', 'items': [], 'workers': [], 'log': log}]}, now)]

    def test_stale_intake_alarms(self):
        now = time.mktime(time.strptime('2026-12-15 18:30', '%Y-%m-%d %H:%M'))
        self.assertEqual(self.keys(['- 2026-12-11 17:15 intake'], now), ['reviews-intake:REVIEWS'])
        self.assertEqual(self.keys(['- 2026-12-15 17:45 intake'], now), [])


if __name__ == '__main__':
    unittest.main()
