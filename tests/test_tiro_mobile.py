"""Exercise the phone helpers on isolated fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "configs/tiro-desktop"


class Mobile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for d in (".config/kitty", ".local/state/noctalia", "etc", "usr/local/bin",
                  "usr/bin", "usr/share/zoneinfo"):
            (self.root / d).mkdir(parents=True)
        self.k = self.root / ".config/kitty/kitty.conf"
        self.n = self.root / ".local/state/noctalia/settings.toml"
        self.k.write_text("font_size 13.0\n")
        self.orig = "".join(
            f"[desktop_widgets.widget.{name}_main]\ncx = 155.0\ncy = 333.0\n"
            "placement_width = 558.0\nplacement_height = 1240.0\n"
            for name in ("clock", "calendar"))
        self.n.write_text(self.orig)

    def call(self, script, *args, ok=True):
        env = dict(os.environ, TIRO_TEST_TREE=str(self.root),
                   PATH=str(self.root) + os.pathsep + os.environ["PATH"])
        result = subprocess.run(["sh", SRC / script, *args], env=env, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result)

    def test_layout(self):
        self.call("mobile.sh", "apply")
        self.call("mobile.sh", "apply", ok=False)
        applied = self.n.read_text().replace("224.0", "224.000015").rstrip()
        self.n.write_text(applied)
        self.call("mobile.sh", "check")
        self.n.write_text(applied + "\nother = true")
        self.call("mobile.sh", "restore", ok=False)
        self.assertEqual(self.k.read_text(), "font_size 15.0\n")
        self.n.write_text(applied)
        self.call("mobile.sh", "restore")
        self.assertEqual(self.n.read_text(), self.orig)
        self.assertEqual(self.k.read_text(), "font_size 13.0\n")

    def test_geometry(self):
        self.n.write_text(self.orig.replace("558", "600"))
        self.call("mobile.sh", "apply", ok=False)
        self.assertFalse((self.root / ".config/tiro-mobile-v2").exists())

    def test_clock(self):
        prop = self.root / "getprop"
        prop.write_text("#!/bin/sh\necho UTC\n")
        prop.chmod(0o700)
        (self.root / "usr/share/zoneinfo/UTC").write_bytes(b"TZif")
        for arg in ("apply", "check", "restore"):
            self.call("guest-links.sh", "clock", arg)
        self.assertFalse((self.root / "etc/localtime").is_symlink())

    def test_compiler(self):
        for alias, end in (("gcc", "gcc"), ("g++", "c++")):
            source = self.root / "usr/bin" / alias
            target = source.with_name(".l2s.aarch64-unknown-linux-gnu-" + end + "0001")
            target.touch(mode=0o700)
            source.symlink_to("/data/user/0/app.trierarch/files/rootfs/arch/usr/bin/" + target.name)
        self.call("guest-links.sh", "compiler", "apply")
        self.call("guest-links.sh", "compiler", "check")
        local = self.root / "usr/local/bin"
        (local / "cc").unlink()
        (local / "cc").symlink_to("different")
        self.call("guest-links.sh", "compiler", "restore", ok=False)
        self.assertTrue((local / "gcc").is_file())
        (local / "cc").unlink()
        (local / "cc").symlink_to("gcc")
        self.call("guest-links.sh", "compiler", "restore")
        self.assertFalse(list(local.iterdir()))


if __name__ == "__main__":
    unittest.main()
