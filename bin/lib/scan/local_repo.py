"""Facts from a local checkout: remote, base branch, workflows, CODEOWNERS, templates, agent rules and skills,
test and lint commands, tracker references in commit subjects. Reads files and runs read-only git only."""
import collections
import glob
import json
import os
import re
import tomllib

from lib import proc
from lib.scan import Fact, releases

KEY = re.compile(r'\b([A-Z][A-Z0-9]{1,9})-\d+\b')
HASH = re.compile(r'(?<![\w/])#(\d+)\b')
DEPLOY_NAME = re.compile(r'deploy|release|publish|promote', re.I)


def _git(path, *args):
    result = proc.run(['git', '-C', path, *args], timeout=30)
    return result.stdout.strip() if result.returncode == 0 else ''


def _read(path):
    try:
        return open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return ''


def remote_and_base(path):
    facts = []
    url = _git(path, 'remote', 'get-url', 'origin')
    if url:
        found = re.search(r'github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$', url)
        facts.append(Fact('github', found.group(1) if found else url, 'git remote origin', url))
    head = _git(path, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD')
    base = head.split('/', 1)[1] if '/' in head else _git(path, 'rev-parse', '--abbrev-ref', 'HEAD')
    if base:
        facts.append(Fact('base_branch', base, 'git symbolic-ref origin/HEAD' if head else 'git current branch', head or base))
    return facts


def workflows(path, schemas=()):
    facts = []
    for wf in sorted(glob.glob(os.path.join(path, '.github', 'workflows', '*.y*ml'))):
        if os.path.realpath(wf) != os.path.abspath(wf):
            continue
        text, name = _read(wf), os.path.relpath(wf, path)
        jobs = releases.jobs(text)
        environments = releases.environments(jobs)
        title = (re.search(r'^name:\s*(.+)$', text, re.M) or [None, os.path.basename(wf)])[1].strip().strip('\'"')
        facts.append(Fact('workflow', {'file': name, 'name': title, 'jobs': sorted(jobs)}, name))
        envs = sorted(set(environments.values()))
        if envs or DEPLOY_NAME.search(name + ' ' + title):
            facts.append(Fact('deploy_workflow', {'file': name, 'name': title, 'environments': envs}, name,
                              f'{len(envs)} environment(s)'))
        facts.extend(releases.dependencies(name, jobs, environments, schemas))
    return facts


def codeowners(path):
    for candidate in ('.github/CODEOWNERS', 'CODEOWNERS', 'docs/CODEOWNERS'):
        text = _read(os.path.join(path, candidate))
        if text:
            rules = [line.split() for line in text.splitlines() if line.strip() and not line.startswith('#')]
            return [Fact('codeowners', [{'path': r[0], 'owners': r[1:]} for r in rules], candidate, f'{len(rules)} rules')]
    return []


def templates(path):
    facts = []
    for pattern, key in (('.github/pull_request_template.md', 'pr_template'), ('.github/PULL_REQUEST_TEMPLATE/*.md', 'pr_template'),
                         ('.github/ISSUE_TEMPLATE/*', 'issue_template')):
        for found in sorted(glob.glob(os.path.join(path, pattern))):
            facts.append(Fact(key, os.path.relpath(found, path), os.path.relpath(found, path)))
    return facts


def agent_rules(path):
    facts = []
    for name in ('AGENTS.md', 'CLAUDE.md', '.cursorrules'):
        found = sorted(os.path.relpath(p, path) for p in glob.glob(os.path.join(path, '**', name), recursive=True)
                       if 'node_modules' not in p)
        if found:
            facts.append(Fact('agent_rules', found, name, f'{len(found)} file(s)'))
    for folder, key in (('.claude/skills', 'repo_skills'), ('.agents/skills', 'repo_skills'), ('.claude/agents', 'repo_agents'),
                        ('.agents/agents', 'repo_agents')):
        names = sorted(os.path.basename(os.path.dirname(p)) if p.endswith('SKILL.md') else os.path.basename(p)[:-3]
                       for p in glob.glob(os.path.join(path, folder, '*', 'SKILL.md')) + glob.glob(os.path.join(path, folder, '*.md')))
        if names:
            facts.append(Fact(key, names, folder, f'{len(names)} found'))
    return facts


def commands(path):
    facts = []
    package = _read(os.path.join(path, 'package.json'))
    if package:
        try:
            scripts = json.loads(package).get('scripts') or {}
        except ValueError:
            scripts = {}
        found = {k: v for k, v in scripts.items() if re.search(r'test|lint|type|check|format|e2e', k)}
        if found:
            facts.append(Fact('commands', found, 'package.json scripts'))
    makefile = _read(os.path.join(path, 'Makefile'))
    targets = [t for t in re.findall(r'^([\w-]+):', makefile, re.M) if re.search(r'test|lint|check|format', t)]
    if targets:
        facts.append(Fact('commands', {t: f'make {t}' for t in targets}, 'Makefile'))
    pyproject = _read(os.path.join(path, 'pyproject.toml'))
    if pyproject:
        try:
            tools = sorted((tomllib.loads(pyproject).get('tool') or {}).keys())
        except tomllib.TOMLDecodeError:
            tools = []
        if tools:
            facts.append(Fact('python_tools', tools, 'pyproject.toml [tool]'))
    return facts


def tracker_refs(path, count=200):
    subjects = _git(path, 'log', f'-{count}', '--format=%s').splitlines()
    facts = []
    keys = collections.Counter(m for s in subjects for m in set(KEY.findall(s)))
    if keys:
        top = keys.most_common(5)
        facts.append(Fact('tracker_keys', [{'prefix': p, 'commits': n} for p, n in top], 'git log subjects',
                          f'{sum(keys.values())} of {len(subjects)} subjects hold a KEY-123 reference'))
    hashes = sum(1 for s in subjects if HASH.search(s))
    if hashes:
        facts.append(Fact('hash_refs', hashes, 'git log subjects', f'{hashes} of {len(subjects)} subjects hold a #123 reference'))
    return facts


def release_facts(path):
    path = os.path.realpath(os.path.expanduser(path))
    files = releases.files(path, _git(path, 'ls-files', '--stage', '-z'))
    schemas = {fact.value['path'] for fact in files if fact.key == 'api_schema'}
    return files + workflows(path, schemas)


def scan(path):
    path = os.path.realpath(os.path.expanduser(path))
    return (remote_and_base(path) + release_facts(path) + codeowners(path) + templates(path) + agent_rules(path)
            + commands(path) + tracker_refs(path))
