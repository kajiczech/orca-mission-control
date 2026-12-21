"""mc-scan local: facts from a fixture repo built in a temp folder."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

from lib import config, proc
from lib.scan import local_repo
from tests.test_phases import load_script

DEPLOY = '''name: Deploy
on: push
jobs:
  build:
    runs-on: ubuntu-latest
  prod:
    environment: production
    runs-on: ubuntu-latest
  staging:
    environment:
      name: staging
    runs-on: ubuntu-latest
'''


def git(path, *args):
    proc.check(['git', '-C', path, *args])


def fixture():
    path = os.path.realpath(tempfile.mkdtemp())
    git(path, 'init', '-q', '-b', 'main')
    git(path, 'remote', 'add', 'origin', 'git@github.com:acme/shop.git')
    files = {
        '.github/workflows/deploy.yml': DEPLOY,
        '.github/workflows/ci.yml': 'name: CI\njobs:\n  test:\n    runs-on: ubuntu-latest\n',
        '.github/CODEOWNERS': '# owners\n/api/ @acme/backend\n*.css alice\n',
        '.github/pull_request_template.md': '## What\n',
        'AGENTS.md': 'rules', 'web/AGENTS.md': 'web rules',
        '.claude/skills/deploy-web/SKILL.md': '---\nname: deploy-web\n---\n',
        '.claude/agents/reviewer.md': 'x',
        'package.json': json.dumps({'scripts': {'test': 'vitest', 'lint': 'eslint .', 'dev': 'vite'}}),
    }
    for name, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(path, name)), exist_ok=True)
        open(os.path.join(path, name), 'w').write(text)
    git(path, 'add', '-A')
    for subject in ('SHOP-1 add cart', 'Fix totals (#12)', 'SHOP-2 checkout', 'chore: deps', 'DOC-7 readme'):
        git(path, 'commit', '-q', '--allow-empty', '-m', subject)
    return path


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = fixture()
        cls.facts = {}
        for fact in local_repo.scan(cls.path):
            cls.facts.setdefault(fact.key, []).append(fact)

    def test_linear_keys_counted_as_fact(self):
        fact = self.facts['tracker_keys'][0]
        self.assertEqual(fact.value[0], {'prefix': 'SHOP', 'commits': 2})
        self.assertIn('3 of 5', fact.evidence)

    def test_hash_refs_counted_as_fact(self):
        self.assertEqual(self.facts['hash_refs'][0].value, 1)

    def test_codeowners_paths_listed(self):
        rules = self.facts['codeowners'][0].value
        self.assertEqual(rules, [{'path': '/api/', 'owners': ['@acme/backend']}, {'path': '*.css', 'owners': ['alice']}])

    def test_deploy_workflow_environments_listed(self):
        deploys = self.facts['deploy_workflow']
        self.assertEqual(len(deploys), 1)
        self.assertEqual(deploys[0].value['environments'], ['production', 'staging'])
        self.assertEqual(self.facts['github'][0].value, 'acme/shop')

    def test_repo_skills_listed(self):
        self.assertEqual(self.facts['repo_skills'][0].value, ['deploy-web'])
        self.assertEqual(self.facts['repo_agents'][0].value, ['reviewer'])
        self.assertEqual(self.facts['agent_rules'][0].value, ['AGENTS.md', 'web/AGENTS.md'])
        self.assertEqual(self.facts['commands'][0].value, {'test': 'vitest', 'lint': 'eslint .'})

    def test_scan_runs_no_write_command(self):
        log = os.path.join(tempfile.mkdtemp(), 'shim.log')
        env = {**os.environ, 'MC_SHIM_LOG': log, 'MC_DRY': '1'}
        result = proc.run([sys.executable, os.path.join(config.PLUGIN, 'bin', 'mc-scan'), 'local', self.path], env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in open(log)]
        self.assertTrue(rows)
        self.assertEqual({r['verdict'] for r in rows}, {'read'})


class ReleaseDiscovery(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        git(str(self.root), 'init', '-q', '-b', 'main')
        self.setup = load_script('mc-setup')

    def add(self, name, text=''):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        git(str(self.root), 'add', name)

    def test_contract_used_by_a_rollout_wins_and_migrations_are_scoped(self):
        api = 'apps/api.v2/schemas/openapi-v2.json'
        self.add(api, '{"openapi":"3.1.0"}')
        self.add('apps/api.v2/schemas/openapi-v1.yaml', "openapi: '3.0.1'\n")
        self.add('apps/api.v2/users/migrations/0001_init.py')
        self.add('apps/api.v2/payments/migrations/0002_charge.py')
        self.add('apps/api.v2/users/migrations/__init__.py')
        self.add('apps/other/migrations/001_init.sql')
        self.add('.github/workflows/deploy-web.yml', f"""jobs:
  web:
    environment:
      name: production
    steps:
      - uses: ./wait-for-api
        with:
          backend-paths: |
            {api}
""")
        env = dict(os.environ, MC_DRY='1', MISSION_CONTROL_HOME=str(self.root / 'unused'))
        result = json.loads(proc.check([sys.executable, config.PLUGIN + '/bin/mc-setup',
                                       '--suggest-releases', str(self.root)], env=env))
        self.assertFalse((self.root / 'unused').exists())
        self.assertEqual(result['schema_consumers'][0]['job'], 'web')
        self.assertEqual(result['deploy_first_candidate'], {'role': 'backend'})
        self.assertEqual(result['settings']['schema_path'], api)
        self.assertEqual(result['migration_candidates'][0]['count'], 2)
        pattern = re.compile(result['settings']['migration_pattern'])
        self.assertTrue(pattern.match('apps/api.v2/new_service/migrations/0003_more.py'))
        for path in ('apps/apiXv2/migrations/0001_init.py', 'apps/api.v2/users/migrations/__init__.py',
                     'apps/other/migrations/0003_more.py'):
            self.assertFalse(pattern.match(path))

    def test_deploy_order_excludes_build_and_nested_step_inputs(self):
        self.add('.github/workflows/release.yaml', """jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - with:
          environment: test
  api:
    needs: build
    environment: prod-api
  web:
    needs: [build, api]
    environment: prod-web
  admin:
    needs:
      - api
    uses: ./.github/workflows/deploy-admin.yml
""")
        proposal = self.setup.suggest_releases(self.root)
        order = proposal['deployment_order']
        self.assertEqual(proposal['deploy_first_candidate']['job'], 'api')
        self.assertEqual([(d['before'], d['after']) for d in order], [('api', 'admin'), ('api', 'web')])
        self.assertEqual(order[1]['before_environment'], 'prod-api')
        self.assertEqual(order[1]['after_environment'], 'prod-web')

    def test_ambiguous_contracts_are_left_for_review(self):
        self.add('openapi.yaml', 'openapi: 3.0.0\n')
        self.add('swagger.json', '{"swagger": "2.0"}')
        self.add('schema.json', '{"properties": {"openapi": "3.1.0"}}')
        self.add('broken-openapi.json', '{')
        self.add('vendor/openapi.yml', 'openapi: 3.1.0\n')
        (self.root / 'untracked-openapi.json').write_text('{"openapi":"3.1.0"}')
        (self.root / 'linked-openapi.yml').symlink_to(self.root / 'openapi.yaml')
        git(str(self.root), 'add', 'linked-openapi.yml')
        info = self.setup.suggest_releases(self.root)
        self.assertEqual(info['schema_candidates'], ['openapi.yaml', 'swagger.json'])
        self.assertEqual(info['settings'], {})
        self.assertIsNone(info['deploy_first_candidate'])

    def test_approval_is_not_a_provider(self):
        self.add('.github/workflows/release.yaml', """jobs:
  sign:
    environment: approval
  publish:
    needs: sign
    environment: prod
""")
        self.assertIsNone(self.setup.suggest_releases(self.root)['deploy_first_candidate'])

    def test_selects_only_the_prerequisite_of_the_schema_consumer(self):
        self.add('api/openapi.yml', 'openapi: 3.0.0')
        self.add('.github/workflows/release.yaml', """jobs:
  backend:
    environment: prod-api
  web:
    needs: backend
    environment: prod-web
    env:
      SPEC: ./api/openapi.yml
  deploy-assets:
    environment: prod-assets
  docs:
    needs: deploy-assets
    environment: prod-docs
""")
        proposal = self.setup.suggest_releases(self.root)
        self.assertEqual(proposal['deploy_first_candidate']['job'], 'backend')

    def test_multiple_migration_families_require_a_choice(self):
        for name in ('db/migrate/20210101120000_orders.rb', 'prisma/migrations/20260101_init/migration.sql',
                     'alembic/versions/abc123_add_items.py', 'db/migration/V1__init.sql'):
            self.add(name)
        info = self.setup.suggest_releases(self.root)
        self.assertEqual(info['settings'], {})
        self.assertEqual({m['family'] for m in info['migration_candidates']}, {'Rails', 'Prisma', 'Alembic', 'Flyway'})
        for migration in info['migration_candidates']:
            self.assertRegex(migration['example'], migration['migration_pattern'])


if __name__ == '__main__':
    unittest.main()
