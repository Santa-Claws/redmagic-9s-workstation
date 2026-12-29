import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import stage

ROW = f"core bash 5.3-1 100 {'a'*64} {stage.MIRROR}/core/bash-5.3-1-aarch64.pkg.tar.xz"


class Checks(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(stage.parse(ROW)[1:4], ("bash", "5.3-1", 100))
        for old, new in [("https:", "http:"), ("core/", "core/../"),
                         ("100", "0"), ("100", "9999999999"), ("aarch64.pkg", "x86_64.pkg"),
                         ("bash-", "other-"), ("a"*64, "X"*64)]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                stage.parse(ROW.replace(old, new))

    @patch("stage.subprocess.run")
    def test_offline(self, run):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing"
            with self.assertRaises(ValueError):
                stage.fetch("invalid", path, 10, True)
            path.symlink_to(os.devnull)
            with self.assertRaises(ValueError):
                stage.fetch("invalid", path, 10, False)
            run.assert_not_called()

    def test_bad_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            item = stage.parse(ROW)
            (cache / item[0]).write_bytes(b"x"*100)
            with self.assertRaises(ValueError):
                stage.verify(item, cache, Path("unused"), True)
