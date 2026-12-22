"""Projects, their WORKFLOW.md front matter, the board item table (keyed by header), gates.jsonl and needs.jsonl."""
import glob
import json
import os
import re

from lib import atomic, config


VERDICTS = ('PASS', 'FAIL', 'SKIP', 'TODO')


class Project:
    def __init__(self, folder):
        self.folder = folder
        self.id = os.path.basename(folder)
        self.workflow_text = _read(f'{folder}/WORKFLOW.md')
        self.workflow = front_matter(self.workflow_text)
        self.board = Board.load(f'{folder}/board.md')

    @property
    def active(self):
        return self.workflow.get('status') == 'ACTIVE'

    @property
    def runs(self):
        run = self.workflow.get('orca_run') or ''
        return [run] if re.fullmatch(r'run_[0-9a-f]+', run) else []

    @property
    def repo_id(self):
        """The repo of the project: `repo:` in WORKFLOW.md (needed when config.toml lists more than one repo)."""
        return self.workflow.get('repo') or None

    @property
    def repo(self):
        return config.load().repo(self.repo_id)

    def allows(self, key):
        return (self.workflow.get('allow') or {}).get(key) == 'true'

    def gates(self):
        return read_jsonl(f'{self.folder}/gates.jsonl')

    def path(self, name):
        return f'{self.folder}/{name}'


def all_projects():
    return [Project(os.path.dirname(path)) for path in sorted(glob.glob(f'{config.PROJECTS}/*/WORKFLOW.md'))]


def active_projects():
    return [p for p in all_projects() if p.active]


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return ''


def front_matter(text):
    """The YAML front matter subset the WORKFLOW files use: `key: value` and one level of nested keys."""
    match = re.match(r'---\n(.*?)\n---', text, re.S)
    out, parent = {}, None
    for line in (match.group(1) if match else '').splitlines():
        body = re.sub(r'\s+#.*$', '', line).rstrip()
        found = re.match(r'^(\s*)([\w-]+):\s*(.*)$', body)
        if not found:
            continue
        indent, key, value = found.groups()
        if indent and parent is not None:
            out[parent][key] = value
        elif value:
            out[key], parent = value, None
        else:
            out[key], parent = {}, key
    return out


def split_row(line):
    return [cell.strip() for cell in line.strip().strip('|').split('|')]


class Board:
    """The item table (the first table whose header starts with `Item`) and the `## <name>` sections."""

    def __init__(self, text):
        self.text = text
        lines = text.splitlines()
        start = next((i for i, line in enumerate(lines) if re.match(r'^\|\s*Item\s*\|', line)), None)
        self.header = split_row(lines[start]) if start is not None else []
        self.items = []
        self.item_lines = []
        first = start + 1 if start is not None else len(lines)
        for i, line in enumerate(lines[first:], first):
            if not line.startswith('|'):
                break
            if re.match(r'^\|\s*:?-', line):
                continue
            self.items.append(dict(zip(self.header, split_row(line))))
            self.item_lines.append(i)
        self.sections = {}
        current = None
        for line in lines:
            if line.startswith('## '):
                current = self.sections.setdefault(line[3:].strip(), [])
            elif current is not None and line.startswith('- '):
                current.append(line[2:])

    @classmethod
    def load(cls, path):
        return cls(_read(path))

    def log(self, last=8):
        return self.sections.get('Log', [])[-last:]

    def decisions(self):
        return self.sections.get('Decisions', [])


def set_phase(board_path, item_name, phase, *, expected=None):
    """Only update a unique board row. A repair must still match the row read before the GitHub call."""
    return update_item(board_path, item_name, {'Phase': phase}, expected=expected)


def update_item(board_path, item_name, changes, *, expected=None, event=None):
    """Update a unique row and optionally append to the log in the same file write."""
    board = Board.load(board_path)
    rows = [(i, row) for i, row in zip(board.item_lines, board.items) if row.get('Item') == item_name]
    if len(rows) != 1 or os.path.islink(board_path) or not changes.keys() <= set(board.header):
        return False
    i, row = rows[0]
    if expected is not None and row != {k: v for k, v in expected.items() if not k.startswith('_')}:
        return False
    lines = board.text.splitlines(keepends=True)
    cells = lines[i].split('|')
    if len(row) != len(board.header) or len(split_row(lines[i])) != len(board.header):
        return False
    for key, value in changes.items():
        if '|' in value or len(value.splitlines()) != 1 or value != value.strip():
            return False
        column = board.header.index(key) + 1
        cells[column] = cells[column].replace(row[key], value, 1) if row[key] else f' {value} '
    lines[i] = '|'.join(cells)
    if event:
        headers = [i for i, line in enumerate(lines) if line.rstrip() == '## Log']
        if event.splitlines() != [event] or len(headers) != 1:
            return False
        start = headers[0] + 1
        end = next((j for j in range(start, len(lines)) if lines[j].startswith('## ')), len(lines))
        lines.insert(end, ('' if lines[end - 1].endswith('\n') else '\n') + '- ' + event + '\n')
    if _read(board_path) != board.text:
        return False
    atomic.write(board_path, ''.join(lines))
    return True


def workspace_cell(item):
    return item.get('Worktree') or item.get('Orca workspace (branch)') or ''


def pr_numbers(item):
    return sorted({int(n) for n in re.findall(r'#(\d+)\b', item.get('PR', ''))})


def stamp(text):
    """The time that a line or cell starts with, as 'YYYY-MM-DD HH:MM' so that it sorts, or ''."""
    found = re.match(r'(?:- )?(\d{4}-\d\d-\d\d) (\d{1,2}):(\d\d)', str(text or ''))
    return f'{found[1]} {int(found[2]):02}:{found[3]}' if found else ''


def parsed_lines(path):
    """The JSON object of each line, None for a line that holds none."""
    rows = []
    for line in filter(str.strip, _read(path).splitlines()):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            row = None
        rows.append(row if isinstance(row, dict) else None)
    return rows


def read_lines(path):
    """(the JSON objects of the file, the number of lines that are none)."""
    rows = parsed_lines(path)
    return [row for row in rows if row is not None], rows.count(None)


def read_jsonl(path):
    return read_lines(path)[0]


def append_jsonl(path, row):
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


def gate_summary(rows, item):
    """Latest verdict and failure count per gate step of one item."""
    out = {}
    for g in rows:
        if g.get('item') != item or not g.get('step'):
            continue
        step = out.setdefault(g['step'], {'fails': 0})
        step['fails'] += g.get('verdict') == 'FAIL'
        step.update(last=g.get('verdict'), round=g.get('round'), time=g.get('time'), report=g.get('report'),
                    reason=g.get('reason'), after=g.get('after') or step.get('after'),
                    label=g.get('label') or step.get('label'), head=g.get('head'))
    return out
