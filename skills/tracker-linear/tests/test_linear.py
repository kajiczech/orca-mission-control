"""tracker-linear: state mapping, project filter, paging, set-status."""
import unittest

import linear_lib


class States(unittest.TestCase):
    def test_linear_state_names_map_to_enum(self):
        settings = {'states': {'Ready for QA': 'IN_REVIEW'}}
        cases = [({'name': 'Backlog', 'type': 'backlog'}, 'BACKLOG'), ({'name': 'Triage', 'type': 'triage'}, 'BACKLOG'),
                 ({'name': 'New', 'type': 'a new type'}, 'BACKLOG'), ({'name': 'Todo', 'type': 'unstarted'}, 'TODO'),
                 ({'name': 'In Progress', 'type': 'started'}, 'IN_PROGRESS'),
                 ({'name': 'In Review', 'type': 'started'}, 'IN_REVIEW'),
                 ({'name': 'Ready for QA', 'type': 'started'}, 'IN_REVIEW'),
                 ({'name': 'Done', 'type': 'completed'}, 'DONE'), ({'name': 'Duplicate', 'type': 'canceled'}, 'CANCELED')]
        for state, wanted in cases:
            self.assertEqual(linear_lib.state_of(state, settings), wanted, state)

    def test_project_url_filters_by_slug_id(self):
        self.assertEqual(linear_lib.project_filter('https://linear.app/acme/project/cart-redesign-0a1b2c3d4e5f'),
                         {'slugId': {'eq': '0a1b2c3d4e5f'}})
        self.assertEqual(linear_lib.project_filter('Cart redesign'), {'name': {'eq': 'Cart redesign'}})

    def test_issues_follow_pages(self):
        pages = iter([
            {'issues': {'nodes': [{'identifier': 'SHOP-1', 'title': 'a', 'url': 'u1', 'state': {'name': 'Todo', 'type': 'unstarted'}}],
                        'pageInfo': {'hasNextPage': True, 'endCursor': 'c1'}}},
            {'issues': {'nodes': [{'identifier': 'SHOP-2', 'title': 'b', 'url': 'u2', 'state': {'name': 'Done', 'type': 'completed'}}],
                        'pageInfo': {'hasNextPage': False, 'endCursor': None}}}])
        rows = linear_lib.issues('Cart', {}, read=lambda q, v: next(pages))
        self.assertEqual([(r['key'], r['state']) for r in rows], [('SHOP-1', 'TODO'), ('SHOP-2', 'DONE')])

    def test_set_status_picks_mapped_state(self):
        states = [{'id': 's1', 'name': 'In Progress', 'type': 'started'}, {'id': 's2', 'name': 'Ready for QA', 'type': 'started'}]
        calls = []

        def read(query, variables):
            calls.append(variables)
            if 'issueUpdate' in query:
                return {'issueUpdate': {'success': True}}
            return {'issue': {'id': 'i1', 'team': {'states': {'nodes': states}}}}
        out = linear_lib.set_status('SHOP-1', 'IN_REVIEW', {'states': {'Ready for QA': 'IN_REVIEW'}}, read=read)
        self.assertTrue(out['ok'])
        self.assertEqual(calls[-1], {'id': 'i1', 'state': 's2'})

    def test_a_state_mapped_to_another_status_is_never_the_target(self):
        states = [{'name': 'Triage', 'type': 'triage'}, {'name': 'Backlog', 'type': 'backlog'},
                  {'name': 'Ready for QA', 'type': 'started'}, {'name': 'Doing', 'type': 'started'},
                  {'name': 'Todo', 'type': 'unstarted'}]
        settings = {'states': {'Ready for QA': 'IN_REVIEW'}}
        for wanted, name in [('IN_PROGRESS', 'Doing'), ('TODO', 'Todo'), ('BACKLOG', 'Backlog')]:
            self.assertEqual(linear_lib.target_state(states, wanted, settings)['name'], name)
        self.assertIsNone(linear_lib.target_state(states, 'DONE', settings))

    def test_describe_uses_team(self):
        self.assertEqual(linear_lib.describe({'team': 'SHOP', 'workspace': 'acme'}),
                         {'key_pattern': r'SHOP-\d+', 'issue_url': 'https://linear.app/acme/issue/{key}'})


if __name__ == '__main__':
    unittest.main()
