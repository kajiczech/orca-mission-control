"""watchdog: MC_DRY also makes it a dry run; "a waiter runs" means the waiter of this home holds its lock."""
import fcntl
import os
import tempfile
import unittest
from unittest import mock

from lib import config
from tests.test_phases import load_script


class Watchdog(unittest.TestCase):
    def test_autonomous_start_boots_dispatcher_before_first_tick_only_when_live(self):
        watchdog = load_script('watchdog')
        for dry in ('1', '0'):
            with mock.patch.dict(os.environ, MC_DRY=dry), \
                    mock.patch('sys.argv', ['watchdog', '--panel', '--with-dispatcher', '--once']), \
                    mock.patch.object(watchdog, 'restart_dispatcher', return_value='started') as launch, \
                    mock.patch.object(watchdog, 'run_autopilot', side_effect=StopIteration) as tick:
                if dry == '1':
                    with self.assertRaises(SystemExit):
                        watchdog.main()
                    launch.assert_not_called()
                    tick.assert_not_called()
                else:
                    with self.assertRaises(StopIteration):
                        watchdog.main()
                    launch.assert_called_once()

    def test_mc_dry_makes_the_watchdog_dry(self):
        with mock.patch.dict(os.environ, {'MC_DRY': '1'}):
            self.assertTrue(load_script('watchdog').dry())
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('MC_DRY', None)
            self.assertFalse(load_script('watchdog').dry())

    def test_waiter_of_this_home_found_by_its_lock(self):
        watchdog = load_script('watchdog')
        home = tempfile.mkdtemp()
        with mock.patch.object(config, 'HOME', home):
            self.assertFalse(watchdog.waiter_running())
            with open(os.path.join(home, '.wait-event.lock'), 'w') as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertTrue(watchdog.waiter_running())


if __name__ == '__main__':
    unittest.main()
