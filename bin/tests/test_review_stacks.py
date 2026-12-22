"""Which local stacks belong to a finished review."""
import unittest

from lib import autopilot


class ReviewStacks(unittest.TestCase):
    PATH = '/w/alice-shop-1-x'

    def test_stacks_and_slot(self):
        stacks = [{'name': 'pa1', 'compose': True, 'folder': self.PATH + '/apps/be'},
                  {'name': 'other', 'compose': True, 'folder': '/w/alice-shop-1-xy'},
                  {'name': 'review2', 'compose': True, 'folder': '/w/review-9'},
                  {'name': 'mcp', 'compose': False, 'folder': ''}]
        self.assertEqual(autopilot.stacks_to_stop(stacks, self.PATH), ['pa1'])
        self.assertEqual(autopilot.stacks_to_stop(stacks, '/w/review-9'), ['review2'])
        self.assertEqual(autopilot.review_slot({'Ports': 'slot 1 (9210-9219)'}), 1)
        self.assertEqual(autopilot.review_slot({'Ports': 'web 9231'}), 3)


if __name__ == '__main__':
    unittest.main()
