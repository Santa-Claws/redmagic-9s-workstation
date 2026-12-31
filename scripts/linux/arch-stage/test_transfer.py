import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from send_trial import command


class Transfer(unittest.TestCase):
    def test_proof_uses_literal_loopback(self):
        cmd = command(1234, "/test", "a" * 64, proof=True)
        self.assertIn("f=keyproof;", cmd)
        self.assertIn("--noproxy 127.0.0.1 ", cmd)
        self.assertNotIn("*", cmd)

    def test_download(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            curl = root / "curl"
            curl.write_text("#!/bin/sh\nprintf example\n")
            curl.chmod(0o700)
            env = {"HOME": home, "PATH": home + ":" + os.defpath}
            dest = root / "tirolab.tar.xz"

            def run(data):
                digest = hashlib.sha256(data).hexdigest()
                return subprocess.run(["sh", "-c", command(1000, "/test", digest)],
                                      env=env, capture_output=True).returncode

            self.assertEqual(run(b"example"), 0)
            self.assertEqual(dest.read_bytes(), b"example")
            self.assertNotEqual(run(b"example"), 0)
            dest.unlink()
            dest.symlink_to(root / "absent")
            self.assertNotEqual(run(b"example"), 0)
            self.assertFalse(dest.exists())
            dest.unlink()
            self.assertNotEqual(run(b"incorrect"), 0)
