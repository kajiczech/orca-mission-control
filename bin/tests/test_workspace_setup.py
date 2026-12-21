"""Rehearse the setup commands from an unrelated home with real local Git and simulated online tools."""
import http.server
import json
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from lib import autopilot, build, config, doctor, proc, setup_draft
from testing import shimtools
from tests.test_phases import load_script

BIN = Path(config.PLUGIN) / 'bin'


class WorkspaceSetup(unittest.TestCase):
    def setUp(self):
        self.user = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.user / 'Work space'
        self.tools = shimtools.fake_bin([n for n in shimtools.SHIMMED if n != 'git'] + ['lsof'],
                                        {'orca': '{"result":{"terminals":[],"agents":[{"id":"new-provider","default":true}]}}', 'gh': "Token scopes: 'repo'"})
        self.addCleanup(shutil.rmtree, self.tools)
        self.env = {k: v for k, v in os.environ.items() if k.startswith(('GIT_AUTHOR_', 'GIT_COMMITTER_'))}
        self.env.update(HOME=str(self.user), MISSION_CONTROL_HOME=str(self.home), MC_PYTHON=sys.executable,
                        MC_SHIM_LOG=str(self.user / 'shim.log'), GIT_CONFIG_NOSYSTEM='1',
                        PATH=self.tools + ':/usr/bin:/bin', PYTHONDONTWRITEBYTECODE='1')

    def command(self, *args, dry=True):
        env = dict(self.env, MC_DRY='1') if dry else self.env
        return proc.check(list(map(str, args)), env=env, cwd=str(self.user), timeout=90)

    def setup_cli(self, *args, dry=True):
        return json.loads(self.command(sys.executable, BIN / 'mc-setup', *args, dry=dry))

    def repo(self, name, branch):
        path = self.user / ('Test ' + name)
        self.command('git', 'init', '-q', '-b', branch, path, dry=False)
        self.command('git', '-C', path, 'remote', 'add', 'origin', 'git@github.com:sample/' + name + '.git', dry=False)
        self.command('git', '-C', path, 'commit', '-qm', 'First', '--allow-empty', dry=False)
        return path

    def test_native_setup_needs_no_provider_executable_and_keeps_dry_mode(self):
        self.setup_cli('--prepare', dry=False)
        self.env['MC_CANDIDATE'] = "Alex's app $(touch should-not-exist)"
        request = json.loads(self.command(sys.executable, BIN / 'agents', '--prepare', '--role', 'setup'))
        self.assertEqual(request['agent'], 'new-provider')
        self.assertIn('mission-control-setup/SKILL.md', request['prompt'])
        self.assertIn('mission-control/reference/owner.md', request['prompt'])
        self.assertNotIn(self.env['MC_CANDIDATE'], request['prompt'])
        first = shlex.split(request['prompt'].split('First run: ')[1].splitlines()[0])
        self.assertIn('Mission Control setup', self.command(*first, dry=False))
        output = self.command(first[0], 'sh', '-c', 'echo "$PWD|$MC_DRY|$MC_CANDIDATE"; command -v git', dry=False)
        self.assertEqual(output.splitlines(), [f"{self.home}|1|{self.env['MC_CANDIDATE']}", str(BIN / 'shim/git')])
        denied = proc.run([first[0], 'gh', 'issue', 'create'], env=self.env, cwd=str(self.user))
        self.assertEqual(denied.returncode, 97)
        self.assertIn('MC_DRY=1', denied.stderr)
        self.assertFalse((self.user / 'should-not-exist').exists())
        self.assertFalse((self.home / 'should-not-exist').exists())
        self.assertTrue(all(call[0] == 'orca' and call[1:3] == ['agent', 'installed'] for call in shimtools.ran(self.tools)))

    def test_front_desk_uses_orca_even_when_dispatcher_is_pinned_elsewhere(self):
        self.home.mkdir()
        config_text = (BIN / 'testing/home_config.toml').read_text()
        (self.home / 'config.toml').write_text(config_text + '\n[models.dispatcher]\nagent = "other"\nmodel = "special"\n')
        selected = json.loads(self.command(sys.executable, BIN / 'agents', '--select', '--role', 'desk'))
        self.assertEqual(selected['flags'], ['--agent', 'new-provider'])
        launch = json.loads(self.command(sys.executable, BIN / 'agents', '--prepare', '--role', 'desk'))
        self.assertEqual(launch['agent'], 'new-provider')
        self.assertIn('mission-control/reference/owner.md', launch['prompt'])
        self.assertNotIn('mission-control-setup', launch['prompt'])

    def test_same_desk_tracks_heartbeat_but_never_overrides_explicit_dry(self):
        self.home.mkdir()

        def runner(dry):
            cmd = self.command(sys.executable, BIN / 'agents', '--prepare', '--role', 'desk', dry=dry)
            return shlex.split(json.loads(cmd)['prompt'].split('First run: ')[1].splitlines()[0])[0]

        desk, preview = runner(False), runner(True)

        def send(script):
            return proc.run([script, 'orca', 'terminal', 'send', '--terminal', 'fake', '--text', 'test'],
                            env=self.env, cwd=str(self.user)).returncode

        self.assertEqual(send(desk), 97)
        heartbeat = self.home / 'watchdog.json'
        heartbeat.write_text(json.dumps({'panel': True, 'checked_at': time.time()}))
        self.assertEqual(send(desk), 0)
        self.assertEqual(send(preview), 97)
        heartbeat.write_text(json.dumps({'panel': True, 'checked_at': time.time() - 601}))
        self.assertEqual(send(desk), 97)

    def test_autonomous_proposal_and_explicit_start(self):
        repo = self.repo('shop', 'trunk')
        self.setup_cli('--prepare', dry=False)
        draft = self.setup_cli('--suggest', repo)
        self.assertEqual(draft['writes'], dict.fromkeys(config.WRITE_KINDS, True))
        setup_draft.save(self.home, 'owner', {'github_login': 'someone'})
        for key, value in draft.items():
            setup_draft.save(self.home, key, value)
        setup_draft.finish(self.home)
        self.assertIsNone(self.setup_cli('--scaffold')['activation'])
        plan = self.setup_cli('--status', dry=False)['activation']
        self.assertEqual(plan['repos'], ['sample/shop'])
        self.assertEqual(plan['writes'], list(config.WRITE_KINDS))
        setup_draft.save(self.home, 'writes', {'tracker': True})
        self.assertEqual(self.setup_cli('--suggest', repo)['writes'], {'tracker': True})
        setup_draft.finish(self.home)
        self.command(sys.executable, BIN / 'mc-build')
        self.assertFalse(self.setup_cli('--suggest', repo)['writes']['merge'])
        changed = self.setup_cli('--status', dry=False)['activation']
        self.assertEqual(changed['writes'], ['tracker'])
        for revision, dry in [(plan['revision'], False), (changed['revision'], True)]:
            with self.assertRaisesRegex(proc.CommandFailed, 'changed'):
                self.command(sys.executable, BIN / 'mc-setup', '--start', revision, dry=dry)
        self.assertFalse(any(c[1:3] == ['terminal', 'create'] for c in shimtools.ran(self.tools)))
        output = {'agents': [{'id': 'claude', 'default': True}], 'repos': [], 'terminals': [],
                  'terminal': {'handle': 'test-watchdog'}}

        def activate():
            tools = shimtools.fake_bin(['orca'], {'orca': json.dumps({'result': output})})
            self.addCleanup(shutil.rmtree, tools)
            with mock.patch.dict(self.env, PATH=tools + ':' + self.env['PATH']):
                self.command(sys.executable, BIN / 'mc-setup', '--start', changed['revision'], dry=False)
            return shimtools.ran(tools)

        calls = activate()
        self.assertEqual((self.home / '.watchdog-terminal').read_text().strip(), 'test-watchdog')
        create, = [c for c in calls if c[1:3] == ['terminal', 'create']]
        command = shlex.split(create[create.index('--command') + 1])
        self.assertIn('MISSION_CONTROL_HOME=' + str(self.home), command)
        self.assertEqual(command[-2:], ['--panel', '--with-dispatcher'])
        output['terminals'] = [{'title': 'mission-control-watchdog'}]
        with self.assertRaisesRegex(proc.CommandFailed, 'already exists'):
            activate()

    def test_setup_resume_two_repositories_and_refresh(self):
        state = lambda: self.setup_cli('--status')['state']
        self.assertEqual(state(), 'new')
        self.assertFalse(self.home.exists())
        paths = [self.repo('shop', 'trunk'), self.repo('docs', 'stable')]
        self.env['MC_CANDIDATE'] = paths[0]
        self.assertEqual(self.setup_cli('--prepare', dry=False)['state'], 'new')
        suggested = json.loads((self.home / '.cache/setup-proposal.json').read_text())
        self.assertEqual(suggested['repos'][0]['github'], 'sample/shop')
        self.assertFalse((self.home / 'config.toml').exists())
        draft = self.setup_cli('--suggest', *paths)
        self.assertEqual([r['base'] for r in draft['repos']], ['trunk', 'stable'])
        draft['repos'][1]['areas'] = {'approval': {'skill': 'approval-bot', 'settings': {'mode': 'BOT'}}}
        setup_draft.save(self.home, 'owner', {'github_login': 'someone'})
        self.assertEqual(state(), 'resume')
        for k, v in draft.items():
            setup_draft.save(self.home, k, v)
        setup_draft.finish(self.home)
        self.assertEqual(state(), 'projects')
        self.assertEqual(self.setup_cli('--scaffold')['state'], 'ready')
        self.assertTrue((self.home / 'projects/.git').is_dir())
        playbook = self.home / 'PLAYBOOK.md'
        text = playbook.read_text()
        self.assertIn('approval applies only to `docs` (sample/docs, base `stable`)', text)
        self.assertIn('approval applies only to `shop` (sample/shop, base `trunk`)', text)
        self.assertTrue(any('/approval-bot/adapter' in rule for rule in doctor.permissions(self.home)))
        playbook.write_text(text.replace('Never merge over red checks.', ''))
        self.assertEqual(state(), 'playbook')
        self.command(sys.executable, BIN / 'mc-build')
        self.assertEqual(playbook.read_text(), text)
        setup_draft.save(self.home, 'areas.tracker', {'skill': 'tracker-files', 'settings': {'custom': True}})
        setup_draft.finish(self.home)
        self.assertEqual(config.load(self.home).repo('docs').areas['approval'].skill, 'approval-bot')
        self.command(sys.executable, BIN / 'mc-build')
        self.command(sys.executable, BIN / 'mc-doctor', '--config')
        self.assertEqual(state(), 'ready')
        (self.home / 'issues').mkdir()
        for repo in ('shop', 'docs'):
            key = repo.upper() + '-1'
            (self.home / 'issues' / (key + '.md')).write_text(f'key: {key}\ntitle: First\nstatus: TODO\nrepo: {repo}\n')
            board = self.home / 'projects' / repo / 'board.md'
            board.write_text(board.read_text().replace('\n\n## Decisions',
                             f'\n| first | {key} | | | | BUILDING | | 1 | | |\n\n## Decisions'))
        result = self.command(sys.executable, '-c', 'import json,sys;sys.path.insert(0,sys.argv[1]);'
                              'from lib import collect;print(json.dumps(collect.collect()))', BIN)
        data = json.loads(result)
        self.assertTrue(data['dry'])
        self.assertFalse(data['read_only'])
        self.assertEqual(set(data['errors']) - {'usage'}, set())
        self.assertEqual(data['doctor'], [])
        self.assertEqual({p['repo']: [i['key'] for i in p['issues']] for p in data['projects'] if p['show_tab']},
                         {'docs': ['DOCS-1'], 'shop': ['SHOP-1']})
        self.assertTrue(all(call[0] == 'orca' for call in shimtools.ran(self.tools)))
        for path in paths:
            self.assertEqual(self.command('git', '-C', path, 'status', '--porcelain'), '')

    def test_quoted_false_never_enables_a_write(self):
        import tomllib
        source = tomllib.loads((BIN / 'testing/home_config.toml').read_text())
        with self.assertRaises(config.ConfigError):
            config.parse(dict(source, writes={'merge': 'false'}), self.home)

    def test_dashboard_identity_detects_wrong_home(self):
        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), load_script('dashboard').Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                self.assertTrue(doctor.dashboard_check(server.server_port).ok)
                self.assertFalse(doctor.dashboard_check(server.server_port, home=self.home).ok)
            finally:
                server.shutdown()
                thread.join()

    def test_broken_policy_blocks_automation_before_it_reads_or_acts(self):
        with mock.patch.object(build, 'ensure', side_effect=build.BuildError('missing limits')), \
                mock.patch.object(autopilot.snapshot, 'Snapshot') as snapshot:
            with self.assertRaises(build.BuildError):
                autopilot.tick(apply=True)
            snapshot.assert_not_called()
