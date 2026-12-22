"""The usage limit, read from the status line of an agent."""
import unittest

from lib import usage


class Usage(unittest.TestCase):
    def test_usage(self):
        lines = ['x', '  ➜ shop git:(main) | Sonnet 5.5 $65.57 5h 23% 7d 82%   ✔ Update installed', '  ⏵⏵ auto mode on']
        self.assertEqual(usage.parse(lines), {'five_hour': 23, 'seven_day': 82})
        self.assertIsNone(usage.parse(['nothing here']))
        self.assertTrue(usage.cap_state(92, False))
        self.assertTrue(usage.cap_state(85, True))
        self.assertFalse(usage.cap_state(85, False))
        self.assertFalse(usage.cap_state(79, True))


if __name__ == '__main__':
    unittest.main()
