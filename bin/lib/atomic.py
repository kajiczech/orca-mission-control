"""State files: whole-file writes that a reader never sees half done, and reads that survive a missing or broken file."""
import json
import os
import tempfile


def write(path, text):
    """Write text to a unique temp file in the same folder, then rename it over path."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix='.' + os.path.basename(path) + '-',
                               suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def create(path, text):
    """Write a new file. An existing one stays as it is."""
    try:
        with open(path, 'x', encoding='utf-8') as f:
            f.write(text)
    except FileExistsError:
        pass


def symlink(target, path):
    """Point path at target, replacing an older link in one step."""
    tmp = f'{path}.{os.getpid()}.tmp'
    os.symlink(target, tmp)
    os.replace(tmp, path)


def write_json(path, data, indent=None):
    write(path, json.dumps(data, indent=indent))


def read_json(path):
    """The saved object, or {} when the file is missing, unreadable or not an object."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}
