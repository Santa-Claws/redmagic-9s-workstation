import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Profile(unittest.TestCase):
    def test_profile(self):
        with tempfile.TemporaryDirectory() as home:
            base = Path(home)
            profiles = base / "config/profiles"
            profiles.mkdir(parents=True)
            dest = profiles / "tirolab.toml"
            source = profiles / "slider.toml"
            check = base / "rootfs/tirolab/root/trialcheck"
            check.parent.mkdir(parents=True)
            raw = ('id = "slider"\nname = "RedMagic slider"\nruntime = "proot"\n'
                   f'rootfs = "{home}/rootfs/trierarch-arch"\n'
                   '[launch]\nargv = ["sh", "-lc", "exec /bin/bash /root/rm9s-session.sh '
                   'dbus-run-session -- start-hyprland --"]\n')
            source.write_text(raw)

            def run():
                return subprocess.run(["sh", Path(__file__).with_name("trial-profile.sh")],
                                      env={"HOME": home, "PATH": os.defpath}).returncode

            self.assertNotEqual(run(), 0)
            check.touch()
            dest.symlink_to(base / "missing")
            self.assertNotEqual(run(), 0)
            self.assertFalse(dest.exists())
            dest.unlink()
            source.write_text(raw.replace("proot", "chroot"))
            self.assertNotEqual(run(), 0)
            source.write_text(raw)
            self.assertEqual(run(), 0)
            self.assertEqual(source.read_text(), raw)
            self.assertIn(f'rootfs = "{home}/rootfs/tirolab"', dest.read_text())
            self.assertIn("exec dbus-run-session", dest.read_text())
            self.assertNotEqual(run(), 0)
