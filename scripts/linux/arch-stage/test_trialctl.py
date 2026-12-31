import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Controller(unittest.TestCase):
    def test_controller(self):
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            for directory in ("config/profiles", "rootfs/tirolab/root", "rootfs/tirolab/tmp", "rm9s-usb"):
                (root / directory).mkdir(parents=True)
            (root / "rootfs/tirolab/root/trialcheck").touch()
            shutil.copy(here / "../../slider/session.sh", root / "rm9s-usb/session.sh")
            profile = root / "config/profiles/tirolab.toml"
            raw = (f'id = "tirolab"\nruntime = "proot"\nrootfs = "{home}/rootfs/tirolab"\n'
                   'argv = ["sh","-lc","exec dbus-run-session -- start-hyprland --"]\n')
            profile.write_text(raw)
            cli = root / "libtrierarch-cli.so"
            cli.write_text("""#!/bin/sh
if [ "$1" = status ]; then
    if [ "$2" = slider ]; then s=$SLIDER; else s=$TRIAL; fi
    printf '%s\\t%s source=proot\n' "$2" "$s"
else echo "$1 $2" >> calls
fi
""")
            pidof = root / "pidof"
            pidof.write_text('#!/bin/sh\nexit "$PROCESS"\n')
            for f in (cli, pidof):
                f.chmod(0o700)

            def run(verb, slider="stopped", trial="stopped", process="1"):
                env = dict(HOME=home, TRIERARCH_NATIVE_LIB_DIR=home, PATH=home+":"+os.defpath,
                           SLIDER=slider, TRIAL=trial, PROCESS=process)
                return subprocess.run(["sh", here / "trialctl", verb], env=env,
                                      capture_output=True, timeout=8).returncode

            self.assertNotEqual(run("setup", slider="running"), 0)
            self.assertEqual(run("setup"), 0)
            self.assertEqual(Path(str(profile)+".before").read_text(), raw)
            self.assertNotEqual(run("setup"), 0)
            self.assertTrue((root / "rootfs/tirolab/tmp/rm9s-mode").is_fifo())
            for state in ("running", "unknown"):
                self.assertNotEqual(run("run", trial=state), 0)
            for result in ("0", "2"):
                self.assertNotEqual(run("run", process=result), 0)
            self.assertNotEqual(run("stop", trial="running"), 0)  # No listener
            self.assertFalse((root / "calls").exists())
            self.assertEqual(run("run"), 0)
            self.assertEqual((root / "calls").read_text(), "run tirolab\n")
