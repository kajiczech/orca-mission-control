"""A fake gh: it answers from a JSON map of argv (joined by spaces) to output; any other call fails."""
import json
import os
import stat
import sys
import tempfile

FAKE_GH = '''#!{python}
import json, os, sys
calls = json.load(open(os.environ['GH_FIXTURES']))
key = ' '.join(sys.argv[1:])
open(os.environ['GH_CALLS'], 'a').write(key + '\\n')
if key not in calls:
    sys.stderr.write('HTTP 404: unknown call: ' + key + '\\n')
    sys.exit(1)
answer = calls[key]
if isinstance(answer, dict) and 'exit' in answer:
    sys.stderr.write(answer['stderr'])
    sys.exit(answer['exit'])
print(json.dumps(answer))
'''


def fake_gh(fixtures):
    """(folder with a gh, path of its answers file)."""
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 'gh')
    with open(path, 'w') as f:
        f.write(FAKE_GH.format(python=sys.executable))
    os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
    data = os.path.join(folder, 'calls.json')
    with open(data, 'w') as f:
        json.dump(fixtures, f)
    return folder, data
