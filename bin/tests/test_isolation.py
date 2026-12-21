"""The suite runs on a temp home with the shim first on PATH, and only lib/proc.py starts processes."""
import ast
import glob
import os
import pwd
import unittest

from lib import config

ROOT = config.PLUGIN
FORBIDDEN_OS = {'system', 'kill', 'killpg', 'popen', 'spawnv', 'spawnl', 'fork'}


def python_files():
    """Every .py file and every script with a python shebang under bin/ and skills/."""
    out = []
    for top in ('bin', 'skills'):
        for root, dirs, files in os.walk(os.path.join(ROOT, top)):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for name in files:
                path = os.path.join(root, name)
                if name.endswith('.py'):
                    out.append(path)
                elif '.' not in name:
                    with open(path, 'rb') as f:
                        first = f.readline()
                    if first.startswith(b'#!') and b'python' in first:
                        out.append(path)
    return out


def violations(path):
    tree = ast.parse(open(path, encoding='utf-8').read(), path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split('.')[0] == 'subprocess' for a in node.names):
            found.append(f'{path}:{node.lineno} imports subprocess')
        elif isinstance(node, ast.ImportFrom) and (node.module or '').split('.')[0] == 'subprocess':
            found.append(f'{path}:{node.lineno} imports subprocess')
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'os' \
                and (node.attr in FORBIDDEN_OS or node.attr.startswith('exec')):
            found.append(f'{path}:{node.lineno} calls os.{node.attr}')
    return found


class Isolation(unittest.TestCase):
    def test_suite_never_uses_default_home(self):
        real = pwd.getpwuid(os.getuid()).pw_dir
        self.assertFalse(config.HOME.startswith(real + '/'), config.HOME)
        self.assertTrue(config.load().home.startswith(os.path.realpath(os.environ['MC_TEST_ROOT'])))
        self.assertNotEqual(os.path.expanduser('~'), real)
        with self.assertRaises(OSError):
            open(os.path.expanduser('~/mission-control/config.toml'))
        self.assertTrue(os.environ['PATH'].startswith(os.path.join(ROOT, 'bin', 'shim')))

    def test_no_subprocess_outside_proc(self):
        proc = os.path.join(ROOT, 'bin', 'lib', 'proc.py')
        files = [p for p in python_files() if p != proc]
        self.assertGreater(len(files), 20)
        found = [v for p in files for v in violations(p)]
        self.assertEqual(found, [])

    def test_every_test_package_installs_env(self):
        packages = glob.glob(os.path.join(ROOT, 'bin', 'tests', '__init__.py')) + \
            glob.glob(os.path.join(ROOT, 'skills', '*', 'tests', '__init__.py'))
        for init in packages:
            self.assertIn('env.install()', open(init).read(), init)
        for folder in glob.glob(os.path.join(ROOT, 'skills', '*', 'tests')):
            self.assertTrue(os.path.isfile(os.path.join(folder, '__init__.py')), folder)


class ShimAlwaysFirst(unittest.TestCase):
    def test_proc_puts_the_shim_first_on_path(self):
        from lib import proc
        shim = os.path.join(config.PLUGIN, 'bin', 'shim')
        found = proc.run(['/bin/sh', '-c', 'echo "$PATH"'], env={'PATH': '/usr/bin:/bin'}).stdout.strip()
        self.assertEqual(found.split(os.pathsep)[0], shim)
        self.assertEqual(found.split(os.pathsep).count(shim), 1)


if __name__ == '__main__':
    unittest.main()
