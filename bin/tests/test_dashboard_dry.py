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
        self.handler.headers = headers or {'X-Mission-Control': 'release', 'Content-Length': '2', 'Host': '127.0.0.1:8765'}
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
            self.assertEqual(fake.codes, [] if expected else [404])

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
