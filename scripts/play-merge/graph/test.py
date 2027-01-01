"""Dry-run and negative tests. No mount, namespace, Android or build actions."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run


class Dry(unittest.TestCase):
    def test_mounts(self):
        root = Path("/snapshot")
        mount = "2 1 8:3 / /snapshot ro - ext4 /dev/example rw\n"
        run.snapshot(root, mount)
        for invalid in ("", mount.replace(" ro ", " rw "),
                        mount + mount.replace("/snapshot", "/snapshot/out")):
            with self.assertRaises(SystemExit):
                run.snapshot(root, invalid)

    def test_inputs(self):
        with TemporaryDirectory(dir=scratch) as d:
            temp = Path(d)
            for bad in ("bad:path", "bad,path", "bad space"):
                (temp / bad).mkdir()
                with self.assertRaises(SystemExit):
                    run.path(temp / bad)
            (temp / "link").symlink_to(xml)
            with self.assertRaises(SystemExit):
                run.path(temp / "link")
            (temp / "wrong").write_bytes(b"<manifest/>")
            with self.assertRaises(SystemExit):
                run.extras(source, temp / "wrong")
            temp.chmod(0o750)
            with self.assertRaises(SystemExit):
                run.private(temp)
            temp.chmod(0o700)
            with self.assertRaises(SystemExit):
                run.inputs(source, overlay, xml, overlay)
            with self.assertRaises(SystemExit):
                run.inputs(source, overlay, xml, temp.parent / temp.name / "link")

    def test_stage(self):
        files = run.inputs(source, overlay, xml, scratch)
        with TemporaryDirectory(dir=scratch) as d:
            temp = Path(d)
            run.stage(temp, files)
            extras = temp / "extras"
            self.assertEqual({str(p.relative_to(extras)): p.read_bytes()
                              for p in extras.rglob("*") if p.is_file()}, files)
            self.assertEqual(list((extras / "out").iterdir()), [])
            self.assertEqual(list((temp / "out").iterdir()), [])

    def test_cli(self):
        cmd = [sys.executable, "-IB", run.HERE / "run.py", source, overlay, xml, scratch]
        output = subprocess.check_output(cmd, text=True)
        self.assertIn("Dry run only.", output)
        for bad in ("--ru", "systemimage", "--target", "otapackage"):
            with self.subTest(arg=bad):
                stderr = StringIO()
                with patch.object(sys, "argv", list(map(str, [*cmd[2:], bad]))), \
                        patch.object(run.subprocess, "run", side_effect=AssertionError), \
                        redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                    run.main()
                self.assertEqual(2, error.exception.code)
                self.assertIn("unrecognized arguments", stderr.getvalue())

    def test_launch_plan(self):
        # Intercept every child launch, including the Bash syntax check.
        commands = []

        def intercept(cmd, **kwargs):
            commands.append(cmd)
            if len(commands) == 2:
                self.assertEqual(set(kwargs["env"]), {"PATH", "LC_ALL"})
                return subprocess.CompletedProcess(cmd, 1)
            return subprocess.CompletedProcess(cmd, 0)

        with TemporaryDirectory(dir=scratch) as d:
            argv = ["run.py", source, overlay, xml, d, "--run"]
            with patch.object(sys, "argv", list(map(str, argv))), \
                    patch.object(run.subprocess, "run", side_effect=intercept), \
                    self.assertRaisesRegex(SystemExit, "offline graph failed"):
                run.main()
        self.assertEqual(len(commands), 2)
        self.assertIn("--net", commands[1])
        self.assertIn("--mount", commands[1])
        script = commands[1][commands[1].index("-c") + 1]
        self.assertIn("--clearenv", script)
        self.assertIn("--unshare-net", script)
        self.assertIn("check_product lineage_tiro bp4a", script)
        self.assertIn("_lunch_meat lineage_tiro bp4a userdebug", script)
        self.assertEqual([line.strip() for line in script.splitlines() if line.strip().startswith("m ")],
                         ["m -j6 nothing || exit $?"])


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: test.py SOURCE PREVIEW PRIVATE_MANIFEST PRIVATE_SCRATCH")
    os.umask(0o077)
    source, overlay, xml, scratch = map(run.path, sys.argv[1:])
    run.inputs(source, overlay, xml, scratch)
    unittest.main(argv=sys.argv[:1])
