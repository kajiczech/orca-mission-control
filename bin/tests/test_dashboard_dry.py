"""Under MC_DRY every POST of the dashboard is refused with 403 before any action runs."""
import io
from pathlib import Path
import tempfile
import os
import unittest
from unittest import mock

from tests.test_phases import load_script


class FakeHandler:
    def __init__(self, module, path, headers=None):
        self.handler = module.Handler.__new__(module.Handler)
        self.handler.path = path
        self.handler.headers = headers or {
            'X-Mission-Control': 'release', 'Content-Length': '2', 'Host': '127.0.0.1:8765'}
        self.handler.rfile = io.BytesIO(b'{}')
        self.handler.wfile = io.BytesIO()
        self.codes = []
        self.handler.send_response = self.codes.append
        self.handler.send_header = lambda *a: None
        self.handler.end_headers = lambda: None


class Dry(unittest.TestCase):
    def test_post_refused_in_dry_mode(self):
        dashboard = load_script('dashboard')
        for path in ('/release', '/rollback', '/resolve', '/approve?item=review-12', '/check-reviews'):
            fake = FakeHandler(dashboard, path)
            with mock.patch.dict(os.environ, {'MC_DRY': '1'}), \
                    mock.patch.object(dashboard, 'data', side_effect=AssertionError('no action may run')), \
                    mock.patch.object(dashboard.areas, 'call', side_effect=AssertionError('no action may run')):
                fake.handler.do_POST()
            self.assertEqual(fake.codes, [403], path)
            self.assertIn(b'dry run', fake.handler.wfile.getvalue())



class Guards(unittest.TestCase):
    def setUp(self):
        self.dashboard = load_script('dashboard')

    def test_get_never_frees_ports(self):
        fake = FakeHandler(self.dashboard, '/freeports')
        with mock.patch.object(self.dashboard.proc, 'run', side_effect=AssertionError('no action may run')):
            fake.handler.do_GET()
        self.assertEqual(fake.codes, [404])

    def test_foreign_host_refused(self):
        for method in ('do_GET', 'do_POST'):
            fake = FakeHandler(self.dashboard, '/api', {'Host': 'evil.example:8765', 'X-Mission-Control': 'resolve'})
            with mock.patch.object(self.dashboard, 'data', side_effect=AssertionError('no data for another host')):
                getattr(fake.handler, method)()
            self.assertEqual(fake.codes, [403], method)

    def test_click_needs_header_and_own_origin(self):
        cases = [({'Host': 'localhost:8790', 'X-Mission-Control': 'resolve', 'Origin': 'http://localhost:8790'}, True),
                 ({'Host': '127.0.0.1:8790', 'X-Mission-Control': 'resolve'}, True),
                 ({'Host': '127.0.0.1:8790', 'X-Mission-Control': 'resolve', 'Origin': 'http://127.0.0.1:9999'}, False),
                 ({'Host': '127.0.0.1:8790', 'X-Mission-Control': 'release'}, False)]
        for headers, expected in cases:
            fake = FakeHandler(self.dashboard, '/resolve', headers)
            self.assertEqual(fake.handler.clicked('resolve'), expected, headers)

    def test_review_click_must_match_displayed_commit(self):
        d = self.dashboard
        project = mock.Mock(id='REVIEWS')
        project.repo.github = 'example/shop'
        item = {'Item': 'review-12', '_review': {'head': 'current', 'state': 'OPEN'}}
        data = {'projects': [{'id': 'REVIEWS', 'items': [item]}]}
        fake = FakeHandler(d, '/approve?item=review-12')
        fake.handler.headers['X-Mission-Control'] = 'approve'
        fake.handler.json_body = mock.Mock(return_value={'head': 'old'})
        with mock.patch.object(d.projects, 'all_projects', return_value=[project]), \
                mock.patch.object(d, 'data', return_value=(data, 0)), mock.patch.object(d.build, 'ensure'), \
                mock.patch.object(d.proc, 'run', return_value=mock.Mock(returncode=0)) as run, \
                mock.patch.object(d.orca, 'dispatcher_target', side_effect=d.orca.OrcaError), \
                mock.patch.object(d, 'open', mock.mock_open()):
            fake.handler.do_POST()
            self.assertEqual(fake.codes, [409])
            run.assert_not_called()
            fake.handler.json_body.return_value = {'head': 'current'}
            fake.handler.do_POST()
            run.assert_called_once()
            self.assertIn('commit_id=current', run.call_args.args[0])
            self.assertEqual(fake.codes, [409, 200])
            self.assertIn('The dispatcher could not be told.', fake.handler.wfile.getvalue().decode())

    def test_failed_cleanup_is_not_an_empty_success(self):
        fake = FakeHandler(self.dashboard, '/freeports')
        for code, status, text in [(1, 500, b'Cleanup failed: broken'), (0, 200, b'Stopped')]:
            result = mock.Mock(returncode=code, stdout='Stopped', stderr='broken')
            with mock.patch.object(self.dashboard.proc, 'run', return_value=result):
                fake.handler.free_ports()
            self.assertEqual(fake.codes.pop(), status)
            self.assertTrue(fake.handler.wfile.getvalue().endswith(text))

    def test_a_refusal_is_plain_text(self):
        fake = FakeHandler(self.dashboard, '/release')
        headers = {}
        fake.handler.send_header = headers.__setitem__
        fake.handler.send_error(409, 'Deployment changed.')
        self.assertEqual((fake.codes, fake.handler.wfile.getvalue()), ([409], b'Deployment changed.'))
        self.assertEqual(headers['Content-Type'], 'text/plain; charset=utf-8')

    def test_old_release_click_cannot_approve_or_rerun(self):
        d = self.dashboard
        data = {'releases': [{'repo': 'shop', 'key': 'web', 'revision': 'new'}]}
        with mock.patch.object(d, 'data', return_value=(data, 0)), mock.patch.object(d.build, 'ensure'), \
                mock.patch.object(d.areas, 'call') as call:
            for action in ('release', 'rollback'):
                fake = FakeHandler(d, '/' + action)
                fake.handler.headers['X-Mission-Control'] = action
                fake.handler.json_body = lambda: dict(repo='shop', app='web', run_id=7, revision='old')
                fake.handler.do_POST()
                self.assertEqual(fake.codes, [409])
                call.assert_not_called()

    def test_only_runs_on_the_page_can_be_released_or_rolled_back(self):
        d = self.dashboard
        app = {'repo': 'shop', 'key': 'web', 'revision': 'r', 'latest': {'run_id': 42},
               'prs': [{'run': {'run_id': 41}}],
               'history': [{'run_id': 39, 'can_rerun': True, 'job_id': 5}, {'run_id': 38, 'can_rerun': False}]}
        cases = [('release', 42, 'old', 409), ('release', 42, 'r', 200), ('release', 41, 'r', 200),
                 ('release', 39, 'r', 409), ('rollback', 39, 'old', 409), ('rollback', 39, 'r', 200),
                 ('rollback', 38, 'r', 409), ('rollback', 42, 'r', 409)]
        with mock.patch.object(d, 'data', return_value=({'releases': [app]}, 0)), \
                mock.patch.object(d.build, 'ensure'), \
                mock.patch.object(d.areas, 'call', return_value={'ok': True, 'message': 'done'}) as call:
            for action, run_id, revision, code in cases:
                call.reset_mock()
                fake = FakeHandler(d, '/' + action)
                fake.handler.headers['X-Mission-Control'] = action
                fake.handler.json_body = lambda: dict(repo='shop', app='web', run_id=run_id, revision=revision)
                fake.handler.do_POST()
                self.assertEqual((fake.codes, call.called), ([code], code == 200), (action, run_id))

    def test_approve_without_reviews_project_runs_nothing(self):
        headers = {'Host': '127.0.0.1:8790', 'X-Mission-Control': 'approve', 'Content-Length': '2'}
        fake = FakeHandler(self.dashboard, '/approve?item=review-12', headers)
        with mock.patch.object(self.dashboard.projects, 'all_projects', return_value=[]), \
                mock.patch.object(self.dashboard.proc, 'run', side_effect=AssertionError('no approval may run')):
            os.environ.pop('MC_DRY', None)
            fake.handler.do_POST()
        self.assertEqual(fake.codes, [404])

    def test_bad_body_lengths_give_an_empty_body(self):
        for length in ('x', '-1', '0', str(10 ** 9)):
            fake = FakeHandler(self.dashboard, '/resolve', {'Content-Length': length})
            fake.handler.rfile = io.BytesIO(b'{"note": "x"}')
            self.assertEqual(fake.handler.json_body(), {}, length)
        fake = FakeHandler(self.dashboard, '/resolve', {'Content-Length': '13'})
        fake.handler.rfile = io.BytesIO(b'{"note": "x"}')
        self.assertEqual(fake.handler.json_body(), {'note': 'x'})

    def test_standalone_pages_have_only_local_scripts_and_treat_plan_as_text(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(self.dashboard, 'HOME', home), \
                mock.patch.object(self.dashboard, 'data', return_value=({'projects': []}, 0)):
            plan = Path(home, 'projects/P/plans/notes.md')
            plan.parent.mkdir(parents=True)
            plan.write_text('<b>source</b> & "quotes"')
            for path, script in [('/', 'start'), ('/plan?f=P/plans/notes.md', 'plan')]:
                fake = FakeHandler(self.dashboard, path)
                fake.handler.do_GET()
                page = fake.handler.wfile.getvalue().decode()
                self.assertIn(f'<script type="module" src="/ui/{script}.js">', page)
                self.assertNotIn('jsdelivr', page)
                self.assertNotIn('<script>', page)
            self.assertIn('&lt;b&gt;source&lt;/b&gt; &amp; &quot;quotes&quot;', page)

    def test_the_page_can_load_every_ui_module(self):
        modules = {f'/ui/{path.name}' for path in (Path(self.dashboard.__file__).parent / 'ui').glob('*.js')}
        self.assertEqual(modules, {path for path in self.dashboard.SCRIPTS if path.startswith('/ui/')})

    def test_script_sources_are_local_and_static_routes_are_allowlisted(self):
        fake = FakeHandler(self.dashboard, '/')
        fake.handler.send_header = mock.Mock()
        with mock.patch.object(self.dashboard.http.server.BaseHTTPRequestHandler, 'end_headers'):
            self.dashboard.Handler.end_headers(fake.handler)
        headers = dict(call.args for call in fake.handler.send_header.call_args_list)
        directives = headers['Content-Security-Policy'].split('; ')
        self.assertIn("script-src 'self'", directives)
        self.assertIn("base-uri 'none'", directives)
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        for path in self.dashboard.SCRIPTS:
            fake = FakeHandler(self.dashboard, path)
            fake.handler.do_GET()
            self.assertEqual(fake.codes, [200], path)
            self.assertTrue(fake.handler.wfile.getvalue())
        other = FakeHandler(self.dashboard, '/ui/../dashboard')
        other.handler.do_GET()
        self.assertEqual(other.codes, [404])


if __name__ == '__main__':
    unittest.main()
