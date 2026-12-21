"""reviews-github-requests: output shape through a fake gh."""
import json
import os
import sys
import unittest

from lib import config, proc
from testing import shimtools

ADAPTER = os.path.join(config.PLUGIN, 'skills', 'reviews-github-requests', 'adapter')


class Requests(unittest.TestCase):
    def test_requests_shape(self):
        found = [{'number': 12, 'title': 'Cart totals', 'author': {'login': 'bob'}, 'url': 'https://github.com/acme/shop/pull/12',
                  'createdAt': '2026-12-17T09:00:00Z'}]
        fakes = shimtools.fake_bin(outputs={'gh': json.dumps(found)})
        env = shimtools.shim_env(fakes, dry=True)
        env['MC_REPO'] = json.dumps({'id': 'shop', 'github': 'acme/shop'})
        result = proc.run([sys.executable, ADAPTER, 'requests'], env=env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [{'number': 12, 'title': 'Cart totals', 'author': 'bob',
                                                      'url': 'https://github.com/acme/shop/pull/12',
                                                      'requested_at': '2026-12-17T09:00:00Z'}])
        argv = shimtools.ran(fakes)[0]
        self.assertEqual(argv[:3], ['gh', 'search', 'prs'])
        self.assertIn('--review-requested=@me', argv)
        self.assertEqual(argv[-2:], ['--repo', 'acme/shop'])


if __name__ == '__main__':
    unittest.main()
