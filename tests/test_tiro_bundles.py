"""Run with python3 tests/test_tiro_bundles.py. No phone or network required."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parents[1] / "configs/tiro-desktop"
sys.path.insert(0, str(HERE))
import tools


class Bundles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_bad_keyring(self):
        (self.home / "keyring.gpg").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "Keyring"):
            tools.bundle(self.home)

    def test_bad_entries(self):
        for path, link in [("usr/bin/../../escape", ""), ("usr/lib/x", "/etc/passwd"),
                           ("usr/bin/x", "../../../outside")]:
            with self.subTest(path=path):
                source = self.home / "fixture.xz"
                with tarfile.open(source, "w:xz") as tar:
                    m = tarfile.TarInfo(path)
                    if link:
                        m.type, m.linkname = tarfile.SYMTYPE, link
                    tar.addfile(m)
                with tarfile.open(fileobj=io.BytesIO(), mode="w") as out:
                    with self.assertRaises(ValueError):
                        tools.collect(out, source, [], set(), "tools")

    def test_install(self):
        root = self.home / "rootfs/trierarch-arch"
        path = root / "usr/local/bin"
        path.mkdir(parents=True)
        (root / "opt").mkdir()
        archive = self.home / "tools.tar"
        with tarfile.open(archive, "w") as tar:
            for name in ("usr/bin/fish", "nvim", "toolscheck"):
                m = tarfile.TarInfo(name)
                m.mode = 0o755
                tar.addfile(m)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()

        def run(action, sha=digest):
            return subprocess.run(["sh", HERE / "bundles.sh", "tools", action, sha],
                                  env=dict(os.environ, HOME=str(self.home)),
                                  capture_output=True).returncode

        self.assertNotEqual(run("apply", "0"*64), 0)
        fish = path / "fish"
        fish.symlink_to("missing")
        self.assertNotEqual(run("apply"), 0)
        fish.unlink()
        self.assertEqual(run("apply"), 0)
        self.assertEqual(run("check"), 0)
        target = fish.readlink()
        fish.unlink()
        fish.symlink_to("nvim")
        self.assertNotEqual(run("restore"), 0)
        self.assertTrue((path / "nvim").is_symlink())
        fish.unlink()
        fish.symlink_to(target)
        self.assertEqual(run("restore"), 0)
        self.assertFalse(list(path.iterdir()))
        self.assertTrue(list((root / "opt").glob("tiro-tools.disabled.*/nvim")))


if __name__ == "__main__":
    unittest.main()
