"""Setup draft: answers survive an interruption; config.toml is written only when the whole config validates."""
import os
import tempfile
import tomllib
import unittest

from lib import config, setup_draft

REPO = {'id': 'shop', 'github': 'acme/shop', 'checkout': '~/src/shop', 'base': 'main', 'orca_repo': 'shop',
        'workspaces_root': '~/orca/workspaces/shop', 'areas': {'releases': {'skill': 'releases-github-environments'}}}


class Draft(unittest.TestCase):
    def test_every_string_and_key_survives(self):
        data = {'a': 'tab\t "quote" \\ line\n\x7f\x01 é 🎮', 'é key': {'x.y': 'z'}, 'plain-key_1': [True, 2]}
        self.assertEqual(tomllib.loads(setup_draft.dumps(data)), data)

    def test_partial_draft_resumes(self):
        home = tempfile.mkdtemp()
        setup_draft.save(home, 'repos', [REPO])
        setup_draft.save(home, 'areas.tracker', {'skill': 'tracker-github', 'settings': {'labels': {'TODO': 'to do'}}})
        found = setup_draft.resume(home)
        self.assertEqual(found['repos'][0]['areas']['releases']['skill'], 'releases-github-environments')
        self.assertEqual(found['areas']['tracker']['settings']['labels'], {'TODO': 'to do'})
        setup_draft.save(home, 'areas.tracker', {'skill': 'tracker-files'})
        self.assertEqual(setup_draft.resume(home)['areas']['tracker'], {'skill': 'tracker-files'})

    def test_config_written_atomically(self):
        home = tempfile.mkdtemp()
        setup_draft.save(home, 'repos', [REPO])
        setup_draft.save(home, 'writes', {'merge': True, 'deploy': True})
        with self.assertRaises(config.ConfigError):
            setup_draft.finish(home)
        self.assertFalse(os.path.exists(os.path.join(home, 'config.toml')))
        self.assertTrue(os.path.exists(setup_draft.path(home)))
        setup_draft.save(home, 'writes', {'merge': True})
        for area, skill in (('tracker', 'tracker-files'), ('approval', 'approval-human'), ('audit', 'audit-default')):
            setup_draft.save(home, f'areas.{area}', {'skill': skill})
        target = setup_draft.finish(home)
        cfg = config.load(home)
        self.assertEqual(cfg.repos[0].github, 'acme/shop')
        self.assertTrue(cfg.writes['merge'])
        self.assertEqual(tomllib.load(open(target, 'rb'))['version'], 1)
        self.assertFalse(os.path.exists(setup_draft.path(home)))

    def test_dumps_round_trips(self):
        data = {'version': 1, 'owner': {'github_login': 'alice', 'name': 'A "quoted" name'},
                'models': {'dispatcher': {'model': 'sonnet', 'effort': 'high'}}, 'repos': [REPO],
                'phases': {'aliases': {'HUMAN_TEST': 'OWNER_TRY'}}}
        self.assertEqual(tomllib.loads(setup_draft.dumps(data)), data)


if __name__ == '__main__':
    unittest.main()
