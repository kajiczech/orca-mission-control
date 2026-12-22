"""tracker-files: one error per broken file, repo prefixes, status writes, the adapter through areas."""
import json
import os
import sys
import tempfile
import unittest

import files_lib
from lib import config, proc

ADAPTER = os.path.join(config.PLUGIN, 'skills', 'tracker-files', 'adapter')
SHOP = {'id': 'shop', 'github': 'acme/shop'}
DOCS = {'id': 'docs', 'github': 'acme/docs'}


def issue_file(home, name, **fields):
    os.makedirs(os.path.join(home, 'issues'), exist_ok=True)
    text = ''.join(f'{k}: {v}\n' for k, v in fields.items()) + '\nThe text.\n'
    open(os.path.join(home, 'issues', f'{name}.md'), 'w').write(text)


class Files(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())

    def test_file_without_status_is_one_error(self):
        issue_file(self.home, 'SHOP-1', key='SHOP-1', title='Cart', status='TODO', repo='shop')
        issue_file(self.home, 'SHOP-2', key='SHOP-2', title='No status', repo='shop')
        env = {**os.environ, 'MC_REPO': json.dumps(SHOP), 'MISSION_CONTROL_HOME': self.home}
        result = proc.run([sys.executable, ADAPTER, 'issues', '*'], env=env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([r['key'] for r in json.loads(result.stdout)], ['SHOP-1'])
        self.assertEqual(len(result.stderr.strip().splitlines()), 1)
        self.assertIn('SHOP-2', result.stderr)

    def test_files_named_with_repo_prefix(self):
        issue_file(self.home, 'SHOP-3', key='SHOP-3', title='Shop three', status='TODO', repo='shop')
        issue_file(self.home, 'DOCS-3', key='DOCS-3', title='Docs three', status='DONE', repo='docs')
        shop, _ = files_lib.issues('*', SHOP, self.home)
        docs, _ = files_lib.issues('*', DOCS, self.home)
        self.assertEqual([(r['key'], r['state']) for r in shop], [('SHOP-3', 'TODO')])
        self.assertEqual([(r['key'], r['state']) for r in docs], [('DOCS-3', 'DONE')])
        self.assertEqual(files_lib.describe(SHOP, self.home)['key_pattern'], r'SHOP-\d+')

    def test_project_filter(self):
        issue_file(self.home, 'SHOP-1', key='SHOP-1', title='a', status='TODO', repo='shop', project='cart')
        issue_file(self.home, 'SHOP-2', key='SHOP-2', title='b', status='TODO', repo='shop', project='search')
        issue_file(self.home, 'SHOP-3', key='SHOP-3', title='c', status='BACKLOG', repo='shop')
        rows, _ = files_lib.issues('cart', SHOP, self.home)
        self.assertEqual([r['key'] for r in rows], ['SHOP-1'])
        rows, errors = files_lib.issues('*', SHOP, self.home)
        self.assertEqual([r['state'] for r in rows], ['TODO', 'TODO', 'BACKLOG'])
        self.assertEqual(errors, [])

    def test_set_status_rewrites_one_line(self):
        issue_file(self.home, 'SHOP-4', key='SHOP-4', title='status: in the title', status='TODO', repo='shop')
        out = files_lib.set_status('SHOP-4', 'IN_PROGRESS', SHOP, self.home)
        self.assertTrue(out['ok'])
        self.assertIn('status: TODO', out['undo'])
        fields = files_lib.read(os.path.join(self.home, 'issues', 'SHOP-4.md'))
        self.assertEqual((fields['status'], fields['title']), ('IN_PROGRESS', 'status: in the title'))
        self.assertFalse(files_lib.set_status('DOCS-4', 'DONE', SHOP, self.home)['ok'])
        self.assertFalse(files_lib.set_status('SHOP-4', 'FINISHED', SHOP, self.home)['ok'])


if __name__ == '__main__':
    unittest.main()
