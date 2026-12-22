"""Release decisions: live deploy, waiting runs, which run ships which PRs, warnings, actions, apps from settings."""
import datetime
import os
import tempfile
import unittest
from unittest import mock

import release_lib
from lib import areas, config, proc

# The base branch, newest first: c6 is the tip, c1 the oldest.
ORDER = {f'c{n}': 6 - n for n in range(1, 7)}
SETTINGS = {
    'apps': [{'key': 'web', 'title': 'Web', 'environment': 'prod-web', 'paths': ['web/']},
             {'key': 'api', 'title': 'API', 'environment': 'prod-api', 'paths': ['api/'],
              'deploy_first': True},
             {'key': 'admin', 'title': 'Admin', 'environment': 'prod-admin', 'paths': ['admin/']}],
    'migration_pattern': r'^api/.*/migrations/\d+_[^/]+\.py$', 'schema_path': 'api/schema.json'}
REPO = {'id': 'shop', 'github': 'acme/shop', 'checkout': '/tmp/shop', 'base': 'main'}


def ctx(settings=SETTINGS):
    return release_lib.Context(REPO, settings)


def deploy(sha, state, at, run_id=None):
    live_at = at if state in ('success', 'inactive') else None
    return {'sha': sha, 'state': state, 'at': at, 'live_at': live_at, 'run_id': run_id, 'job_id': run_id and run_id + 1000}


def pr(sha, number):
    return {'sha': sha, 'number': number, 'migrations': [], 'schema': False}


class Settings(unittest.TestCase):
    def test_apps_come_from_settings(self):
        c = ctx()
        self.assertEqual([a.key for a in c.apps], ['web', 'api', 'admin'])
        self.assertEqual(c.first_app().key, 'api')
        self.assertEqual(c.by_key['web'].paths, ('web/',))
        self.assertEqual(ctx({'apps': []}).apps, ())

    def test_status_lists_deploy_first_app_first(self):
        c = ctx()
        with mock.patch.object(release_lib, 'fetch_base'), \
                mock.patch.object(release_lib, 'deployments', return_value=[]), \
                mock.patch.object(release_lib, 'base_order', return_value={}):
            found = release_lib.status(c)
        self.assertEqual([a['key'] for a in found], ['api', 'web', 'admin'])
        self.assertTrue(all('error' in a for a in found))

    def test_migration_pattern_from_settings(self):
        c = ctx()
        self.assertTrue(c.migration.match('api/orders/migrations/0013_alter.py'))
        self.assertFalse(c.migration.match('api/orders/migrations/__init__.py'))

    def test_approve_is_write_kind_merge(self):
        self.assertEqual(areas.COMMANDS['releases']['approve'], 'merge')
        self.assertEqual(areas.COMMANDS['releases']['rerun'], 'merge')
        home = os.path.realpath(tempfile.mkdtemp())
        base = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
        open(os.path.join(home, 'config.toml'), 'w').write(base + '\n[areas.releases]\nskill = "releases-github-environments"\n')
        with self.assertRaises(areas.WriteOff):
            areas.call('releases', 'approve', 'api', 7, home=home)


    def test_area_off_hides_release_tab(self):
        from lib import collect
        self.assertIsNone(config.load().area('releases'))
        self.assertIsNone(collect.releases_data({}))


class BaseHistory(unittest.TestCase):
    """The base branch must be linear: a merge commit hides its pull request, as SKILL.md says."""

    def test_reads_squashed_prs_with_their_migrations_and_no_merge_commit(self):
        checkout = os.path.realpath(self.enterContext(tempfile.TemporaryDirectory()))

        def git(*args):
            return proc.check(['git', *args], cwd=checkout).strip()

        def commit(path, subject):
            os.makedirs(os.path.dirname(os.path.join(checkout, path)), exist_ok=True)
            with open(os.path.join(checkout, path), 'w') as file:
                file.write(subject)
            git('add', '-A')
            git('commit', '-q', '-m', subject)
            return git('rev-parse', 'HEAD')

        git('init', '-q', '-b', 'main')
        base = commit('api/start.py', 'start')
        squashed = commit('api/orders/migrations/0002_total.py', 'Add totals (#7)')
        commit('web/page.ts', 'Another app (#8)')
        git('checkout', '-q', '-b', 'feature')
        commit('api/merged.py', 'work')
        git('checkout', '-q', 'main')
        git('merge', '-q', '--no-ff', '-m', 'Merge pull request #9', 'feature')
        c = release_lib.Context({**REPO, 'checkout': checkout}, SETTINGS)
        found = release_lib.commits(c, base, git('rev-parse', 'HEAD'), ['api/'])
        self.assertEqual([(f['sha'], f['number'], f['title'], f['migrations']) for f in found],
                         [(squashed, 7, 'Add totals', ['api/orders/migrations/0002_total.py'])])


class LiveAndWaiting(unittest.TestCase):
    def test_live_is_the_newest_success_by_success_time(self):
        rows = [deploy('c5', 'waiting', '2026-12-11T10:00:00Z', 5), deploy('c3', 'success', '2026-12-11T09:00:00Z', 3),
                deploy('c1', 'success', '2026-12-11T09:30:00Z', 1)]  # a re-run of an old commit went live last
        self.assertEqual([r['sha'] for r in release_lib.live_and_history(rows)], ['c1', 'c3'])

    def test_an_inactive_deploy_was_live_before(self):
        rows = [deploy('c3', 'success', '2026-12-11T09:00:00Z', 3), deploy('c2', 'inactive', '2026-12-10T09:00:00Z', 2)]
        self.assertEqual([r['sha'] for r in release_lib.live_and_history(rows)], ['c3', 'c2'])

    def test_read_status_takes_the_success_time_behind_inactive(self):
        statuses = [{'state': 'inactive', 'created_at': '2026-12-11T12:00:00Z'},
                    {'state': 'success', 'created_at': '2026-12-10T09:00:00Z', 'log_url': 'https://x/actions/runs/1/job/2'}]
        with mock.patch.object(release_lib.gh, 'api', return_value=statuses):
            status = release_lib.read_status(ctx(), -1, '2026-12-10T08:00:00Z')
        self.assertEqual((status['state'], status['live_at']), ('inactive', '2026-12-10T09:00:00Z'))
        self.assertIn('/job/2', status['log'])

    def test_old_waiting_deploys_are_read_seldom(self):
        fresh = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.assertEqual(release_lib.status_ttl(fresh), release_lib.STATUS_TTL_S)
        self.assertEqual(release_lib.status_ttl('2026-12-01T00:00:00Z'), release_lib.OLD_STATUS_TTL_S)

    def test_one_history_entry_per_commit(self):
        rows = [deploy('c3', 'success', '2026-12-11T09:00:00Z', 3), deploy('c3', 'success', '2026-12-10T09:00:00Z', 2)]
        self.assertEqual(len(release_lib.live_and_history(rows)), 1)

    def test_waiting_runs_older_than_live_are_stale(self):
        rows = [deploy('c5', 'waiting', 'x', 5), deploy('c2', 'waiting', 'x', 2), deploy('c4', 'failure', 'x', 4)]
        self.assertEqual([r['sha'] for r in release_lib.waiting_runs(rows, 'c3', ORDER)], ['c5'])

    def test_waiting_runs_newest_first(self):
        rows = [deploy('c4', 'waiting', 'x', 4), deploy('c6', 'waiting', 'x', 6)]
        self.assertEqual([r['sha'] for r in release_lib.waiting_runs(rows, 'c3', ORDER)], ['c6', 'c4'])


class AssignRuns(unittest.TestCase):
    def assign(self, prs, waiting):
        return release_lib.assign_runs(ctx(), prs, waiting, ORDER)

    def test_each_pr_gets_the_run_on_its_commit(self):
        prs = self.assign([pr('c6', 6), pr('c4', 4)], [deploy('c6', 'waiting', 'x', 60), deploy('c4', 'waiting', 'x', 40)])
        self.assertEqual([p['run']['run_id'] for p in prs], [60, 40])
        self.assertEqual(prs[0]['run']['url'], 'https://github.com/acme/shop/actions/runs/60')

    def test_a_later_run_that_ships_no_newer_pr_counts(self):
        prs = self.assign([pr('c6', 6), pr('c4', 4)], [deploy('c5', 'waiting', 'x', 50)])
        self.assertIsNone(prs[0]['run'])
        self.assertEqual(prs[1]['run']['run_id'], 50)

    def test_no_button_when_only_a_newer_pr_run_waits(self):
        prs = self.assign([pr('c6', 6), pr('c4', 4)], [deploy('c6', 'waiting', 'x', 60)])
        self.assertIsNone(prs[1]['run'])
        self.assertIn('newer button', prs[1]['no_run'])

    def test_no_button_and_reason_when_nothing_waits(self):
        prs = self.assign([pr('c6', 6)], [])
        self.assertIsNone(prs[0]['run'])
        self.assertIn('still building', prs[0]['no_run'])

    def test_run_older_than_the_pr_does_not_ship_it(self):
        self.assertIsNone(self.assign([pr('c5', 5)], [deploy('c4', 'waiting', 'x', 40)])[0]['run'])


class Warnings(unittest.TestCase):
    def test_deploy_first_app_blocks_other_app(self):
        prs = release_lib.needs_first([pr('c6', 6), pr('c3', 3)], [pr('c4', 4)], ORDER)
        self.assertEqual(prs[0]['deploy_first'], [4])
        self.assertEqual(prs[1]['deploy_first'], [])

    def test_rerun_limit_is_thirty_days(self):
        now = 1_800_000_000
        self.assertTrue(release_lib.can_rerun('2027-01-15T08:00:00Z', now=now))
        self.assertFalse(release_lib.can_rerun('2026-12-01T00:00:00Z', now=now))

    def test_rollback_warns_on_migrations_and_schema(self):
        c = ctx()
        with mock.patch.object(release_lib, 'commits', return_value=[{'migrations': ['m/0002_x.py']}]), \
                mock.patch.object(release_lib, 'schema_blob', side_effect=lambda _, sha: 'new' if sha in ('web-live', 'live') else 'old'):
            warnings = release_lib.rollback_warnings(c, c.by_key['api'], 'target', 'live', {'web': 'web-live', 'admin': 'target'})
        self.assertEqual(len(warnings), 2)
        self.assertIn('m/0002_x.py', warnings[0])
        self.assertIn('the live Web', warnings[1])

    def test_other_app_rollback_warns_when_older_than_the_live_schema(self):
        c = ctx()
        with mock.patch.object(release_lib, 'schema_blob', side_effect=lambda _, sha: sha):
            self.assertEqual(len(release_lib.rollback_warnings(c, c.by_key['web'], 'old', 'live', {'api': 'be'})), 1)
            self.assertEqual(release_lib.rollback_warnings(c, c.by_key['web'], 'be', 'live', {'api': 'be'}), [])

    def test_no_schema_path_no_schema_warning(self):
        c = ctx({'apps': SETTINGS['apps']})
        with mock.patch.object(release_lib, 'commits', return_value=[]):
            self.assertEqual(release_lib.rollback_warnings(c, c.by_key['web'], 'old', 'live', {'api': 'be'}), [])


class Actions(unittest.TestCase):
    def pending(self, name='prod-api', can=True):
        return [{'environment': {'id': 11, 'name': name}, 'current_user_can_approve': can}]

    def test_approve_posts_only_the_app_environment(self):
        with mock.patch.object(release_lib.gh, 'api', return_value=self.pending() + self.pending('prod-other')), \
                mock.patch.object(release_lib.proc, 'run', return_value=mock.Mock(returncode=0)) as run:
            ok, _ = release_lib.approve(ctx(), 'api', 7)
        self.assertTrue(ok)
        command = run.call_args[0][0]
        self.assertIn('environment_ids[]=11', command)
        self.assertIn(f'comment={release_lib.COMMENT}', command)
        self.assertIn('repos/acme/shop/actions/runs/7/pending_deployments', command)

    def test_no_approval_when_the_run_stopped_waiting_or_user_cannot(self):
        with mock.patch.object(release_lib.gh, 'api', return_value=self.pending('prod-web')), \
                mock.patch.object(release_lib.proc, 'run') as run:
            self.assertFalse(release_lib.approve(ctx(), 'api', 7)[0])
        with mock.patch.object(release_lib.gh, 'api', return_value=self.pending(can=False)):
            self.assertFalse(release_lib.approve(ctx(), 'api', 7)[0])
        run.assert_not_called()

    def test_rollback_reruns_only_the_job(self):
        with mock.patch.object(release_lib.proc, 'run', return_value=mock.Mock(returncode=0)) as run:
            ok, message = release_lib.rerun(ctx(), 'api', 3, 33)
        self.assertTrue(ok)
        self.assertEqual(run.call_args[0][0][:6], ['gh', 'run', 'rerun', '3', '--job', '33'])
        self.assertIn('approval', message)


class RollBackThis(unittest.TestCase):
    def test_each_row_restores_the_deploy_before_it_and_lists_what_it_removes(self):
        c = ctx()
        rows = [{'sha': f's{i}', 'live_at': f'2026-12-1{9 - i}', 'run_id': 10 + i, 'job_id': 20 + i, 'state': 'success', 'at': ''}
                for i in range(3)]
        removed = lambda _, base, head, paths: [{'number': int(base[1:]) * 100, 'title': 't'}] if head == 's0' else []
        with mock.patch.object(release_lib, 'commits', side_effect=removed), \
                mock.patch.object(release_lib, 'subject', side_effect=lambda _, sha: f'PR {sha} (#{sha[1:]})'), \
                mock.patch.object(release_lib, 'run_created', return_value='2026-12-11T00:00:00Z'), \
                mock.patch.object(release_lib, 'rollback_warnings', return_value=[]), \
                mock.patch.object(release_lib, 'can_rerun', return_value=True):
            history = release_lib.app_state(c, c.by_key['admin'], rows, {}, {}, [])['history']
        self.assertEqual([h['sha'] for h in history], ['s0', 's1'])
        self.assertEqual([(h['run_id'], h['target_sha']) for h in history], [(11, 's1'), (12, 's2')])
        self.assertEqual([h['removes'][0]['number'] for h in history], [100, 200])

    def test_cache_survives_in_its_file(self):
        path = os.path.join(tempfile.mkdtemp(), 'c.json')
        c = release_lib.Context(REPO, SETTINGS, path)
        release_lib.once(c, ['subject', 'x'], lambda: 'title')
        c.save()
        again = release_lib.Context(REPO, SETTINGS, path)
        self.assertEqual(release_lib.once(again, ['subject', 'x'], lambda: 'other'), 'title')


if __name__ == '__main__':
    unittest.main()
