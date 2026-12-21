"""mc-demo: a dry home with one item at each default step; nothing is written outside the home."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from lib import collect, config, demo, machine
from testing import shimtools

COLLECT = ('import json, sys; sys.path.insert(0, sys.argv[1]); from lib import collect; d = collect.collect(); '
           'print(json.dumps({"items": [i for p in d["projects"] for i in p["items"]], "issues": d["projects"][0]["issues"], '
           '"dry": d["dry"]}))')


class Demo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fakes = shimtools.fake_bin()
        cls.outside = os.path.realpath(tempfile.mkdtemp())
        cls.home = os.path.join(cls.outside, 'home')
        cls.made = shimtools.through([sys.executable, os.path.join(config.PLUGIN, 'bin', 'mc-demo'), cls.home, '--no-serve'],
                                     cls.fakes, home=cls.home)
        env = shimtools.shim_env(cls.fakes, dry=True, home=cls.home)
        from lib import proc
        cls.api = proc.run([sys.executable, '-c', COLLECT, os.path.join(config.PLUGIN, 'bin')], env=env, timeout=120)

    def test_demo_home_builds_and_api_has_every_step(self):
        self.assertEqual(self.made.returncode, 0, self.made.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.home, 'PLAYBOOK.md')))
        self.assertEqual(self.api.returncode, 0, self.api.stderr[-800:])
        found = json.loads(self.api.stdout)
        self.assertTrue(found['dry'])
        steps = {str(item['Phase']).split()[0] for item in found['items']}
        self.assertEqual(steps, {s.name for s in config.DEFAULT_STEPS})
        self.assertEqual(len(found['issues']), len(config.DEFAULT_STEPS))

    def test_demo_never_writes_outside_its_home(self):
        self.assertEqual([r for r in shimtools.log_rows(self.fakes) if r['verdict'] != 'read'], [])
        self.assertEqual(sorted(os.listdir(self.outside)), ['home'])


    def test_demo_shows_no_service_of_this_machine(self):
        home = demo.make(os.path.join(tempfile.mkdtemp(), 'home'))
        server = {'pid': 1, 'ports': ['8000'], 'age_s': 60, 'cwd': '/private/work/app', 'command': 'vite'}
        with mock.patch.object(config, 'load', return_value=config.load(home)), \
                mock.patch.object(machine, 'listening_servers', return_value=[server]), \
                mock.patch.object(machine, 'docker_stacks', return_value=[{'name': 'private-stack'}]):
            snap = mock.Mock(protected_paths=lambda: [])
            self.assertEqual(collect.services(snap, [], {}), ([], []))


if __name__ == '__main__':
    unittest.main()
