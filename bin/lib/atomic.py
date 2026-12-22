"""Whole-file writes that a reader never sees half done, and that two writers of one file do not break."""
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


def symlink(target, path):
    """Point path at target, replacing an older link in one step."""
    tmp = f'{path}.{os.getpid()}.tmp'
    os.symlink(target, tmp)
    os.replace(tmp, path)


def write_json(path, data, indent=None):
    write(path, json.dumps(data, indent=indent))
