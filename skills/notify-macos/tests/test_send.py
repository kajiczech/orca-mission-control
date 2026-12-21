"""notify-macos: quotes are escaped; the shim logs the call in live mode and refuses it in a dry run."""
import json
import os
import sys
import unittest

from lib import config, proc
from testing import shimtools

ADAPTER = os.path.join(config.PLUGIN, 'skills', 'notify-macos', 'adapter')


class Send(unittest.TestCase):
    def send(self, dry):
        fakes = shimtools.fake_bin()
        env = shimtools.shim_env(fakes, dry=dry)
        result = proc.run([sys.executable, ADAPTER, 'send', 'Try "cart"', 'It says \\"hi\\"\nnow'], env=env, timeout=30)
        return result, fakes

    def test_notify_send_escapes_quotes(self):
        result, fakes = self.send(dry=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {'ok': True})
        rows = shimtools.log_rows(fakes)
        self.assertEqual(rows[-1]['argv'][:2], ['osascript', '-e'])
        script = rows[-1]['argv'][2]
        self.assertEqual(script, 'display notification "It says \\\\\\"hi\\\\\\" now" with title "Try \\"cart\\""')

    def test_dry_run_sends_nothing(self):
        result, fakes = self.send(dry=True)
        self.assertEqual(json.loads(result.stdout), {'ok': False})
        self.assertEqual(shimtools.ran(fakes), [])


if __name__ == '__main__':
    unittest.main()
