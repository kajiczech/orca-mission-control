"""Release evidence from tracked files and GitHub Actions. Never run generators or migrations."""
import json
from pathlib import Path
import re
import textwrap

from lib.scan import Fact

IGNORED = {'node_modules', 'vendor', '.venv', 'dist', 'build', 'fixtures', '__fixtures__', 'examples', 'testdata'}
MIGRATIONS = {
    'Django': r'migrations/\d+_[^/]+\.py',
    'Prisma': r'migrations/\d+_[^/]+/migration\.sql',
    'Rails': r'db/migrate/\d+_[^/]+\.rb',
    'Alembic': r'(?:alembic|migrations)/versions/[\w-]+_[^/]+\.py',
    'Flyway': r'db/migration/V[\d._]+__[^/]+\.sql',
    'SQL': r'migrations/\d+[_-][^/]+\.sql',
}
SCHEMA_NAME = re.compile(r'openapi|swagger|(?:^|[/._-])(?:schema|api|spec)\.', re.I)
MAX_SCHEMA_BYTES = 8 * 1024 * 1024


def _schema(file):
    """Verify a root version field. A JSON Schema or a generated client is not an API contract."""
    try:
        with file.open('rb') as stream:
            raw = stream.read(MAX_SCHEMA_BYTES + 1)
        if len(raw) > MAX_SCHEMA_BYTES:
            return None
        text = raw.decode('utf-8-sig')
        if file.suffix.lower() == '.json':
            doc = json.loads(text)
            if not isinstance(doc, dict):
                return None
            version = doc.get('openapi') or doc.get('swagger')
        else:
            match = re.search(r"""^(?:openapi|swagger):[ \t]*['"]?([\d.]+)['"]?[ \t\r]*(?:#.*)?$""", text, re.M)
            version = match[1] if match else None
        if isinstance(version, str) and re.fullmatch(r'(?:3\.\d+\.\d+|2\.0)', version):
            return version
    except (OSError, ValueError, RecursionError):
        pass
    return None


def service(directory):
    parts = directory.split('/')
    return '/'.join(parts[:2] if parts[0] in ('apps', 'services', 'packages') else parts[:1])


def files(root, index):
    """Group migration families by service so an unrelated app never widens the proposed pattern."""
    groups = {}
    facts = []
    for row in index.split('\0'):
        meta, _, name = row.partition('\t')
        if not meta.startswith('100') or not name or IGNORED.intersection(name.split('/')):
            continue
        if name.lower().endswith(('.json', '.yaml', '.yml')) and SCHEMA_NAME.search(name):
            file = Path(root, name)
            if file.is_file() and file.resolve() == file:
                version = _schema(file)
                if version:
                    facts.append(Fact('api_schema', {'path': name, 'version': version}, name))
        if 'migrat' not in name and 'alembic' not in name:
            continue
        for family, pattern in MIGRATIONS.items():
            match = re.search(r'(?:^|/)' + pattern + '$', name)
            if match:
                scope = service(name[:match.start()])
                groups.setdefault((scope, family), []).append(name)
                break
    for (scope, family), paths in sorted(groups.items()):
        prefix = re.escape(scope) + '/' if scope else ''
        pattern = '^' + (prefix + r'(?:.*/)?' if scope else '') + MIGRATIONS[family] + '$'
        facts.append(Fact('migration_files', {'family': family, 'scope': scope, 'count': len(paths),
                                               'migration_pattern': pattern}, paths[0]))
    return facts


def _field(body, key):
    """Read a job-level scalar, inline list or block list, ignoring similarly named step inputs."""
    match = re.search(r'^' + key + r':[ \t]*(.*)$', body, re.M)
    if not match:
        return []
    value = match[1].split(' #')[0].strip()
    if value:
        parts = value[1:-1].split(',') if value.startswith('[') and value.endswith(']') else [value]
        return [v.strip(" '\"") for v in parts]
    values = []
    for line in body[match.end():].splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if not line.startswith(' '):
            break
        item = re.match(r'\s+(?:- |name:\s*)([^#]+)', line)
        if item:
            values.append(item[1].strip(" '\""))
    return values


def jobs(text):
    """Read the job blocks needed for release discovery without evaluating workflow expressions."""
    blocks = {}
    current = None
    indent = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if not line.startswith(' '):
            current = '' if re.fullmatch(r'jobs:\s*(?:#.*)?', line) else None
        elif current is not None:
            job = re.fullmatch(r'( +)([\w-]+):\s*(?:#.*)?', line)
            if job and (indent is None or job[1] == indent):
                indent, current = job.groups()
                blocks[current] = []
            elif current:
                blocks[current].append(line)
    return {key: textwrap.dedent('\n'.join(lines)) for key, lines in blocks.items()}


def environments(blocks):
    return {job: values[0] for job, body in blocks.items() if (values := _field(body, 'environment'))}


def dependencies(source, blocks, envs, schemas):
    deployments = set(envs)
    for job, body in blocks.items():
        if any(re.search(r'(?:^|[/_-])(?:deploy|release)(?:$|[./_-])', name, re.I) for name in _field(body, 'uses')):
            deployments.add(job)
    for job in sorted(deployments):
        body = blocks[job]
        for dep in _field(body, 'needs'):
            if dep not in deployments or dep == job or (dep in envs and envs[dep] == envs.get(job)):
                continue
            yield Fact('deployment_dependency', {'before': dep, 'after': job, 'before_environment': envs.get(dep),
                       'after_environment': envs.get(job)}, source, 'needs')
        for path in sorted(schemas):
            literal = r'(?:\./)?' + re.escape(path) + r"""(?=$|[\s,'"])"""
            if not re.search(r"""(?:^|[\s:'"=])""" + literal, body):
                continue
            ref = {'schema_path': path, 'job': job, 'environment': envs.get(job)}
            gate = re.search(r"""^\s*(backend|api)[-_]paths?:\s*(?:[|>]-?\s*)?['"]?""" + literal, body, re.M | re.I)
            if gate:
                ref['provider'] = gate[1].lower()
            yield Fact('deployment_schema', ref, source, 'Deployment references this schema')
