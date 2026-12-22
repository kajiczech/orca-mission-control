"""Which deploy runs concern a PR: apps[].workflow_name and run_filters in the releases settings."""
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch

from lib import gh

SETTINGS = {
    'apps': [{'key': 'api', 'environment': 'prod-api', 'workflow_name': 'api-deploy', 'paths': ['services/api/']}],
    'run_filters': [{'workflow_name': 'Site', 'paths': ['apps/site', 'libs/'], 'except_paths': ['libs/shop-']}],
}


def concerns(run_name, paths):
    return gh.deploys_this_pr({'name': run_name}, paths, SETTINGS)


class DeployRuns(unittest.TestCase):
    def test_app_run_concerns_only_its_paths(self):
        self.assertTrue(concerns('api-deploy', ['services/api/x.py']))
        self.assertFalse(concerns('api-deploy', ['apps/site/x.ts']))

    def test_run_filter_paths_and_except_paths(self):
        self.assertTrue(concerns('Site deploy', ['libs/ui/x.ts']))
        self.assertFalse(concerns('Site deploy', ['libs/shop-cart/x.ts']))
        self.assertFalse(concerns('Site deploy', ['services/api/x.py']))

    def test_unknown_run_concerns_every_pr(self):
        self.assertTrue(concerns('web deploy', ['anything']))


class Superseded(unittest.TestCase):
    def setUp(self):
        gh.contains.cache_clear()

    def check(self, later, **run):
        with patch.object(gh, 'api', side_effect=[{'workflow_runs': later}, {'status': 'ahead'}]):
            return gh.superseded({'workflow_id': 1, 'created_at': '2026-03-01T09:00:00Z', **run}, 'merged', 'o/r', 'main')

    def test_a_later_success_replaces_every_run_that_did_not_succeed(self):
        for run in ({'status': 'queued'}, {'status': 'waiting'}, {'status': 'in_progress'}, {'conclusion': 'failure'},
                    {'conclusion': 'timed_out'}):
            self.assertTrue(self.check([{'head_sha': 'x'}], **run), run)
            self.assertFalse(self.check([], **run), run)

    def test_a_finished_run_needs_no_lookup(self):
        with patch.object(gh, 'api') as api:
            self.assertFalse(gh.superseded({'workflow_id': 1, 'conclusion': 'success'}, 'merged', 'o/r', 'main'))
        api.assert_not_called()


class NothingShipped(unittest.TestCase):
    PR = {'repo': 'o/r', 'merge_sha': 'm', 'url': 'u'}

    def test_a_cancelled_deploy_alone_is_not_released(self):
        def state(*conclusions):
            runs = [{'status': 'completed', 'conclusion': c, 'html_url': 'x', 'name': 'deploy'} for c in conclusions]
            return gh.release_from_runs(runs, self.PR, {})['state']
        self.assertEqual(state('cancelled'), 'releasing')
        self.assertEqual(state('cancelled', 'success'), 'released')
        self.assertEqual(state('cancelled', 'failure'), 'failed')

    def test_a_merge_that_started_no_deploy_is_finished_after_a_day(self):
        for age_h, expected in ((2, 'releasing'), (30, 'released')):
            merged = (datetime.now(timezone.utc) - timedelta(hours=age_h)).strftime('%Y-%m-%dT%H:%M:%SZ')
            def api(path, paginate=False):
                empty = {'workflow_runs': [], 'total_count': 0}
                return {'commit': {'committer': {'date': merged}}} if '/commits/' in path else [empty] if paginate else empty
            with self.subTest(age_h), patch.object(gh, 'api', side_effect=api):
                self.assertEqual(gh._release_state({**self.PR, 'number': 1}, {'x': 1}, 'main')['state'], expected)


class MergeQueueHistory(unittest.TestCase):
    def setUp(self):
        gh.contains.cache_clear()

    def test_uses_earliest_containing_batch_across_pages(self):
        def batch(name, hour):
            return {'name': 'deploy', 'head_sha': name, 'created_at': f'2026-03-01T{hour}:30:00Z'}
        with patch.object(gh, 'api', side_effect=[
            {'commit': {'committer': {'date': '2026-03-01T09:12:34Z'}}},
            [{'workflow_runs': [batch('later', 11)]}, {'workflow_runs': [batch('first', 10)]}],
            {'status': 'ahead'}, {'status': 'ahead'},
        ]) as api:
            found = gh.later_deploy_runs('merged', 'owner/repo', 'main', {})
        self.assertEqual([x['head_sha'] for x in found], ['first'])
        self.assertIn('created=2026-03-01T09:12:00Z..2026-03-02T09:12:00Z', api.call_args_list[1].args[0])


if __name__ == '__main__':
    unittest.main()
