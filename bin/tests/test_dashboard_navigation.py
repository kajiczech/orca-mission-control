"""Orca navigation from the dashboard."""
import unittest
from unittest import mock

from tests.test_phases import load_script


class DashboardNavigation(unittest.TestCase):
    def setUp(self):
        dashboard = load_script('dashboard')
        self.request = dashboard.Handler.__new__(dashboard.Handler)
        self.request.headers = {'Host': '127.0.0.1:8765'}
        self.request.reply = mock.Mock()
        self.url = 'http://localhost:9000'
        self.item = {'Item': 'cart', '_path': '/shop', '_human': {'url': self.url}}
        data = {'projects': [{'id': 'shop', 'items': [self.item]}]}
        orca = mock.Mock()
        orca.worktrees.return_value = [{'path': '/shop'}]
        self.call = orca.call
        self.call.return_value = {'terminals': [{'handle': 'agent'}], 'tabs': []}
        self.enterContext(mock.patch.multiple(dashboard, orca=orca, data=lambda: (data, 0)))

    def click(self, path):
        self.call.reset_mock()
        self.request.path = path
        self.request.headers['X-Mission-Control'] = self.request.path.split('?')[0][1:]
        self.request.do_POST()
        self.assertTrue(self.request.reply.call_args.args[0])
        self.assertIn(mock.call('terminal', 'switch', '--terminal', 'agent', timeout=30), self.call.call_args_list)
        return self.call.call_args.args

    def test_both_links_focus_the_preview_in_the_item_workspace(self):
        for link in ('/testtab?p=shop&item=cart', '/open?path=/shop'):
            with self.subTest(link=link):
                self.assertEqual(self.click(link), ('tab', 'create', '--worktree', 'path:/shop',
                                                    '--url', self.url, '--focus'))

    def test_reuses_matching_tab_even_when_orca_added_root_slash(self):
        self.call.return_value['tabs'] = [{'browserPageId': 'other', 'url': self.url + '/other'},
                                          {'browserPageId': 'cart', 'url': self.url + '/'}]
        self.assertEqual(self.click('/open?path=/shop'), ('tab', 'switch', '--worktree', 'path:/shop',
                                                         '--page', 'cart', '--focus'))

    def test_workspace_without_running_preview_still_opens(self):
        self.item['_human']['up'] = False
        self.assertEqual(self.click('/open?path=/shop'), ('terminal', 'switch', '--terminal', 'agent'))

    def test_unknown_workspace_cannot_open_a_tab(self):
        self.request.path = '/open?path=/unknown'
        self.request.headers['X-Mission-Control'] = self.request.path.split('?')[0][1:]
        self.request.do_POST()
        self.call.assert_not_called()
        self.assertFalse(self.request.reply.call_args.args[0])

    def test_navigation_requires_same_origin_post_with_action_header(self):
        for route in ('open', 'agent', 'sim', 'testtab'):
            self.request.path = f'/{route}?path=/shop'
            self.request.send_response = mock.Mock()
            self.request.end_headers = mock.Mock()
            self.request.do_GET()
            self.request.send_response.assert_called_with(404)
            self.request.headers = {'Host': 'localhost'}
            self.request.do_POST()
            self.request.headers.update({'X-Mission-Control': route, 'Origin': 'https://other.invalid'})
            self.request.do_POST()
            self.assertEqual(self.request.send_response.call_args_list, [mock.call(404)] * 3)
            self.request.reply.assert_not_called()
            self.call.assert_not_called()
