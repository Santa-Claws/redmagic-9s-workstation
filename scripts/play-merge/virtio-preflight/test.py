"""Offline regression checks with an optional, read-only public metadata cache."""
import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("preflight", Path(__file__).with_name("check.py"))
pre = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pre)
cache = Path(sys.argv.pop()) if len(sys.argv) == 2 else None


class Preflight(unittest.TestCase):
    def test_plan(self):
        rows = pre.inventory()
        self.assertEqual(len(rows), 14)
        self.assertEqual(list(rows)[-1], pre.TARGET)
        seen = set()
        for name, item in rows.items():
            self.assertTrue(set(item.get("dependencies", ())) <= seen)
            seen.add(name)
        self.assertEqual(len(dict(pre.urls(rows))), 50)

    def test_incremental(self):
        self.assertEqual(pre.capacity(150, 100, 20, 20, 10), ("FITS_ESTIMATE", 150))
        self.assertEqual(pre.capacity(149, 100, 20, 20, 10), ("SHORT", 150))
        self.assertEqual(pre.capacity(100, 100, None, 0, 0), ("UNKNOWN", 100))
        self.assertEqual(pre.capacity(99, 100, None, None, None), ("SHORT", 100))
        for amounts in ((100, 0, 0, 0, 0), (100, 1, 5, -1, 3)):
            with self.assertRaises(ValueError):
                pre.capacity(*amounts)

    @unittest.skipUnless(cache, "pass metadata folder to verify real public files")
    def test_replay_and_tampering(self):
        rows = pre.inventory()
        with contextlib.redirect_stdout(io.StringIO()):
            pre.verify(rows, cache)
        original = pre.read
        for name, old, new in (
                (pre.TARGET + ".ref", b"lineage-23.2", b"lineage-24.0"),
                (pre.TARGET + ".commit", rows[pre.TARGET]["tree"].encode(), b"0"*40),
                ("android_kernel_virt_virtio.tree", b"Makefile", b"Other"),
                (pre.TARGET + ".deps", b"virtio-common", b"other"),
                ("AndroidProducts.mk", b"userdebug", b"eng")):
            with self.subTest(name=name):
                path = cache / name
                raw = original(path)
                self.assertIn(old, raw)
                with patch.object(pre, "read", lambda p: raw.replace(old, new)
                                  if p == path else original(p)):
                    with self.assertRaises(ValueError):
                        pre.verify(rows, cache)


if __name__ == "__main__":
    unittest.main()
