"""Offline Linux tests. Real signature cases use the reviewed public Dec 21 snapshot."""
from hashlib import sha256
import multiprocessing
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature

script = Path(__file__).with_name('checkpoint.py').resolve()
cp = runpy.run_path(str(script))
record = cp['record']
index = cp['index']
time0 = index['FIRST_TIME']


def row(offset):
    return str(time0 + offset).encode()


def synthetic(source, data, floor):
    # Exercise real storage and replay checks without manufacturing a signed update.
    return int(data.split(b':')[0]), sha256(data).hexdigest()


def writer(event, state, offset):
    event.wait(5)
    try:
        record(state, b'', row(offset), now=time0 + 10, max_age=20)
    except ValueError as e:
        if str(e) != 'Replay or conflict':
            raise


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / 'checkpoint'
        self.file = self.state / cp['FILE']

    def attempt(self, data=None, now=time0, age=1, init=False):
        return record(self.state, source, signed if data is None else data,
                      now=now, max_age=age, bootstrap=init)

    def test_restart(self):
        self.assertEqual(self.attempt(init=True), (time0, index['FIRST_SHA256']))
        before = self.file.stat().st_ino
        result = subprocess.check_output([sys.executable, '-IB', script, catalog, self.state,
                                          '--now', str(time0 + 1), '--max-age', '1'])
        self.assertIn(b'No install authorization', result)
        self.assertEqual(before, self.file.stat().st_ino)

    def test_time(self):
        for now, age in [(time0 - 1, 1), (time0 + 2, 1), (time0, 0), (time0, True)]:
            with self.assertRaises(ValueError):
                self.attempt(now=now, age=age, init=True)
        self.assertFalse(self.state.exists())
        self.attempt(init=True)
        with self.assertRaises(ValueError):
            self.attempt(now=time0 + 2)
        self.assertEqual(self.file.read_bytes(), signed)

    def test_absence(self):
        with self.assertRaises(FileNotFoundError):
            self.attempt()
        self.attempt(init=True)
        self.file.unlink()
        with self.assertRaises(FileNotFoundError):
            self.attempt()
        with self.assertRaises(FileExistsError):
            self.attempt(init=True)

    def test_corruption(self):
        self.attempt(init=True)
        bad = b'[' + signed[1:]
        with self.assertRaises(InvalidSignature):
            self.attempt(bad)
        self.assertEqual(self.file.read_bytes(), signed)
        for old in [bad, b'', signed[:100]]:
            self.file.write_bytes(old)
            with self.assertRaises((ValueError, InvalidSignature)):
                self.attempt()
            self.assertEqual(self.file.read_bytes(), old)

    def test_private(self):
        self.attempt(init=True)
        self.file.chmod(0o644)
        with self.assertRaises(ValueError):
            self.attempt()
        self.file.unlink()
        self.file.symlink_to(catalog / 'metadata.1.0.sjson')
        with self.assertRaises(OSError):
            self.attempt()

    def test_transition(self):
        with patch.dict(record.__globals__, authenticated=synthetic):
            self.attempt(row(1), time0 + 1, init=True)
            self.attempt(row(5), time0 + 5)
            for data in (row(5) + b':fork', row(4)):
                with self.assertRaisesRegex(ValueError, 'Replay or conflict'):
                    self.attempt(data, time0 + 5)
            with patch.object(os, 'replace', side_effect=OSError):
                with self.assertRaises(OSError):
                    self.attempt(row(6), time0 + 6)
            self.assertEqual(self.file.read_bytes(), row(5))
            self.assertEqual(list(self.state.iterdir()), [self.file])

    def test_interruption_after_rename(self):
        with patch.dict(record.__globals__, authenticated=synthetic):
            self.attempt(row(1), time0 + 1, init=True)
            replace = os.replace
            def interrupted(*args):
                replace(*args)
                raise OSError('Interrupted after rename')
            with patch.object(os, 'replace', side_effect=interrupted):
                with self.assertRaises(OSError):
                    self.attempt(row(3), time0 + 3)
            self.assertEqual(self.file.read_bytes(), row(3))
            with self.assertRaisesRegex(ValueError, 'Replay or conflict'):
                self.attempt(row(2), time0 + 3)
            self.assertEqual(self.attempt(row(3), time0 + 3)[0], time0 + 3)

    def test_race(self):
        with patch.dict(record.__globals__, authenticated=synthetic):
            self.attempt(row(1), time0 + 1, init=True)
            ctx = multiprocessing.get_context('fork')
            start = ctx.Event()
            jobs = [ctx.Process(target=writer, args=(start, self.state, i))
                    for i in (4, 2, 9, 7, 3, 6)]
            for job in jobs:
                job.start()
            start.set()
            for job in jobs:
                job.join(10)
                if job.is_alive():
                    job.kill()
                    job.join()
                self.assertEqual(job.exitcode, 0)
            self.assertEqual(self.file.read_bytes(), row(9))


if __name__ == '__main__':
    catalog = Path(sys.argv.pop(1)).resolve()
    source = index['read'](catalog / 'build.gradle.kts', 128 * 1024)
    signed = index['read'](catalog / 'metadata.1.0.sjson', cp['LIMIT'])
    unittest.main()
