"""Area handlers: where the skill folder is, and calling its adapter (READ and WRITE commands)."""
import json
import os
import stat
import sys
import tempfile
import unittest

from lib import areas, config, proc

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def make_home(tracker_skill='my-tracker', writes='', front_area='tracker', adapter_body=None):
    home = os.path.realpath(tempfile.mkdtemp(prefix='mc-home-'))
    text = BASE.replace('skill = "tracker-files"', f'skill = "{tracker_skill}"') + (f'\n[writes]\n{writes}\n' if writes else '')
    open(os.path.join(home, 'config.toml'), 'w').write(text)
    folder = os.path.join(home, 'local', 'skills', 'my-tracker')
    os.makedirs(folder)
    open(os.path.join(folder, 'SKILL.md'), 'w').write(
        f'---\nname: my-tracker\narea: {front_area}\ncontract: 1\ndescription: test\n---\n# My tracker\n')
    if adapter_body is not None:
        path = os.path.join(folder, 'adapter')
        open(path, 'w').write(f'#!/usr/bin/env python3\nimport json, os, sys\n{adapter_body}\n')
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    return home


ISSUES = 'print(json.dumps([{"key": "SHOP-1", "title": "t", "state": "TODO", "url": "u"}]))'


class Resolve(unittest.TestCase):
    def test_local_skill_wins_over_default(self):
        home = make_home(tracker_skill='tracker-files')
        local = os.path.join(home, 'local', 'skills', 'tracker-files')
        os.makedirs(local)
        open(os.path.join(local, 'SKILL.md'), 'w').write('---\nname: tracker-files\narea: tracker\ncontract: 1\n---\n')
        self.assertEqual(areas.skill_dir('tracker', home=home), local)

    def test_default_skill_from_plugin(self):
        home = make_home()
        self.assertEqual(areas.candidates('tracker-files', home), [os.path.join(home, 'local', 'skills', 'tracker-files'),
                                                                   os.path.join(config.PLUGIN, 'skills', 'tracker-files')])
        self.assertEqual(areas.candidates('~/x/my-skill', home), [os.path.expanduser('~/x/my-skill')])

    def test_front_matter_area_must_match(self):
        home = make_home(front_area='bugs', adapter_body=ISSUES)
        with self.assertRaisesRegex(areas.AreaUnavailable, 'area: bugs'):
            areas.call('tracker', 'issues', 'P', home=home)

    def test_handler_for_another_contract_is_refused(self):
        home = make_home(adapter_body=ISSUES)
        path = os.path.join(home, 'local', 'skills', 'my-tracker', 'SKILL.md')
        text = open(path).read()
        for other in ('contract: 2', 'version: 1'):
            open(path, 'w').write(text.replace('contract: 1', other))
            with self.assertRaisesRegex(areas.AreaUnavailable, 'needs contract: 1'):
                areas.call('tracker', 'issues', 'P', home=home)

    def test_off_area_returns_none(self):
        home = make_home()
        self.assertIsNone(areas.skill_dir('bugs', home=home))
        self.assertIsNone(areas.call('bugs', 'rank', '--top', '3', home=home))


class Call(unittest.TestCase):
    def test_read_returns_json(self):
        home = make_home(adapter_body=ISSUES)
        self.assertEqual(areas.call('tracker', 'issues', 'P', home=home)[0]['key'], 'SHOP-1')

    def test_adapter_gets_settings_and_repo(self):
        home = make_home(adapter_body='print(json.dumps({"key_pattern": "x", "issue_url": [os.environ["MC_REPO"], os.environ["MC_SETTINGS"]]}))')
        found = areas.call('tracker', 'describe', home=home, repo_id='shop')
        repo, settings = map(json.loads, found['issue_url'])
        self.assertEqual((repo['github'], settings), ('acme/shop', {}))

    def test_local_adapter_can_delegate_to_a_shipped_handler(self):
        home = make_home(adapter_body='shipped = os.path.join(os.environ["MC_PLUGIN"], "skills", "tracker-files", "adapter")\n'
                                      'os.execv(sys.executable, [sys.executable, shipped, *sys.argv[1:]])')
        found = areas.call('tracker', 'describe', home=home, repo_id='shop')
        self.assertIn('key_pattern', found)

    def test_adapter_nonzero_raises_unavailable(self):
        home = make_home(adapter_body='sys.exit(3)')
        with self.assertRaises(areas.AreaUnavailable):
            areas.call('tracker', 'issues', 'P', home=home)

    def test_adapter_bad_json_raises_unavailable(self):
        home = make_home(adapter_body='print("not json")')
        with self.assertRaises(areas.AreaUnavailable):
            areas.call('tracker', 'issues', 'P', home=home)

    def test_issue_state_outside_enum_raises_unavailable(self):
        home = make_home(adapter_body=ISSUES.replace('TODO', 'Started'))
        with self.assertRaisesRegex(areas.AreaUnavailable, 'Started'):
            areas.call('tracker', 'issues', 'P', home=home)

    def test_area_call_refuses_write_command_in_dry_mode(self):
        marker = os.path.join(tempfile.mkdtemp(), 'ran')
        home = make_home(writes='tracker = true', adapter_body=f'open({marker!r}, "w").write("x"); print("{{}}")')
        os.environ['MC_DRY'] = '1'
        try:
            with self.assertRaises(proc.DryRefused):
                areas.call('tracker', 'set-status', 'SHOP-1', 'DONE', home=home)
        finally:
            del os.environ['MC_DRY']
        self.assertFalse(os.path.exists(marker))

    def test_write_command_needs_its_kind_on(self):
        marker = os.path.join(tempfile.mkdtemp(), 'ran')
        body = f'open({marker!r}, "w").write("x"); print("{{}}")'
        with self.assertRaises(areas.WriteOff):
            areas.call('tracker', 'set-status', 'SHOP-1', 'DONE', home=make_home(adapter_body=body))
        self.assertFalse(os.path.exists(marker))
        home = make_home(writes='tracker = true', adapter_body=body)
        areas.call('tracker', 'set-status', 'SHOP-1', 'DONE', home=home)
        self.assertTrue(os.path.exists(marker))
        rows = [json.loads(line) for line in open(os.path.join(home, 'actions.jsonl'))]
        self.assertEqual(rows[0]['argv'], ['area', 'tracker', 'set-status', 'SHOP-1', 'DONE'])

    def test_a_failed_write_leaves_a_line_with_its_exit_code(self):
        home = make_home(writes='tracker = true', adapter_body='raise SystemExit(4)')
        with self.assertRaises(areas.AreaUnavailable):
            areas.call('tracker', 'set-status', 'SHOP-1', 'DONE', home=home)
        rows = [json.loads(line) for line in open(os.path.join(home, 'actions.jsonl'))]
        self.assertEqual([(r['exit_code'], r['undo']) for r in rows], [(4, '')])

    def test_a_key_pattern_that_does_not_compile_is_refused(self):
        body = 'print(json.dumps({"key_pattern": "[", "issue_url": "u"}))'
        with self.assertRaisesRegex(areas.AreaUnavailable, 'key_pattern'):
            areas.call('tracker', 'describe', home=make_home(adapter_body='import json; ' + body))

    def test_a_backlog_issue_is_a_valid_state(self):
        home = make_home(adapter_body=ISSUES.replace('TODO', 'BACKLOG'))
        self.assertEqual(areas.call('tracker', 'issues', 'P', home=home)[0]['state'], 'BACKLOG')

    def test_unknown_command_rejected(self):
        home = make_home(adapter_body=ISSUES)
        with self.assertRaises(areas.UnknownCommand):
            areas.call('tracker', 'delete', 'SHOP-1', home=home)

    def test_no_adapter_is_unavailable(self):
        home = make_home()
        with self.assertRaisesRegex(areas.AreaUnavailable, 'no adapter'):
            areas.call('tracker', 'issues', 'P', home=home)


if __name__ == '__main__':
    unittest.main()
