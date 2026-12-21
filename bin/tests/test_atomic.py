"""atomic.write: two writers of one file at the same time never fail and leave no temp file."""
import os
import tempfile
import threading
import unittest

from lib import atomic


class Atomic(unittest.TestCase):
    def test_parallel_writers_of_one_file(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, 'state.json')
        errors = []

        def writer(n):
            try:
                for i in range(200):
                    atomic.write_json(path, {'writer': n, 'i': i})
            except OSError as error:
                errors.append(error)
        threads = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(os.listdir(folder), ['state.json'])


if __name__ == '__main__':
    unittest.main()
