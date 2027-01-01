"""Host-only fixtures. No ADB, subprocess listener, sockets or real application data."""
import importlib.util
import io
import queue
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trial", here / "trial.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)

APP = "org.redmagicworkstation.routecheck"
HEADER = "Policy for UIDs:\n"
END = "\nStatus for all known UIDs:\n"
ROW = "  UID=10001 policy=98304 (REJECT_WIFI|REJECT_CELLULAR)\n"
OTHER = "  UID=10002 policy=4 (ALLOW_METERED_BACKGROUND)\n"
STUBS = """
getprop() {
    case "$1" in
        ro.product.device) echo NX769J ;;
        ro.lineage.version) echo 23.2-test-tiro ;;
    esac
}
getenforce() { echo Enforcing; }
am() { echo 0; }
cmd() {
    case "$*" in
        'package list packages --user 0 -3 -U org.redmagicworkstation.routecheck') ;;
        'package list packages --user 0 --uid 10001 -U') ;;
        *) exit 1 ;;
    esac
    echo 'package:org.redmagicworkstation.routecheck uid:10001'
}
dumpsys() {
    [ "$1" = netpolicy ] || exit 1
    printf '%s' "$FAKE"
}
"""


def shell(dump, stub=STUBS):
    # Resolve all Android utilities to local shell functions. Only sed runs externally.
    return subprocess.run(["/bin/sh", "-s"], env={"FAKE": dump, "PATH": "/usr/bin"},
                          input=stub + (here / "sample.sh").read_text(), text=True,
                          capture_output=True, timeout=4)


class Sample(unittest.TestCase):
    def test_one_policy(self):
        result = shell("private\n" + HEADER + ROW + OTHER + END + "private\n")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "10001 98304\n", ""))

    def test_none(self):
        result = shell(HEADER + OTHER + END)
        self.assertEqual(result.stdout, "10001 0\n")

    def test_ignore_whitelist(self):
        dump = HEADER + "Power save whitelist app ids:\n  UID=10001: true\n" + END
        self.assertEqual(shell(dump).stdout, "10001 0\n")

    def test_bad_rows(self):
        for dump in (HEADER, ROW + END, HEADER + ROW, HEADER + ROW + ROW + END,
                     HEADER + "  UID=10001 policy=bad (BAD)\n" + END, HEADER + "unknown" + END):
            with self.subTest(dump=dump):
                result = shell(dump)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_guard_failure(self):
        for bad in (STUBS.replace("NX769J", "unsupported"), STUBS.replace("echo 0", "echo 11"),
                    STUBS.replace("23.2-test", "22.0-test"), STUBS.replace("Enforcing", "Permissive"),
                    STUBS.replace(APP, "other.app"), STUBS.replace("10001", "110001"),
                    STUBS.replace("uid:10001'", "uid:10001'\n    echo other")):
            result = shell(HEADER + ROW + END, bad)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_decode(self):
        self.assertEqual(trial.decode(b"10001 98308\n"), (10001, 98308))
        for invalid in (b"10001 5\n", b"10001 32\n", b"110001 0\n", b"10001 001\n", b"extra\n"):
            with self.assertRaises(ValueError):
                trial.decode(invalid)

    def test_transport(self):
        with patch.object(trial.subprocess, "run") as run:
            for val in ("", "1;whoami", "-1", "0", "network:port"):
                with self.assertRaises(ValueError):
                    trial.sample(val)
            run.assert_not_called()
            run.return_value.stdout = b"10001 0\n"
            trial.sample("7")
            self.assertEqual(run.call_args.args[0], ["adb", "-t", "7", "shell", "-T", "sh", "-s"])


class Session(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(trial.expected(4, "block"), trial.ALL | 4)
        self.assertEqual(trial.expected(1, "vpn-off"), trial.VPN | 1)
        self.assertEqual(trial.expected(trial.LOCKDOWN, "block"), trial.LOCKDOWN | trial.ALL)
        for policy in (trial.LOCKDOWN, trial.VPN, trial.CELLULAR, trial.ALL):
            with self.assertRaises(ValueError):
                trial.expected(policy, "vpn-off")

    def test_control(self):
        self.assertIn("45 echoes", trial.assess(0, "control", [(1, 0), (45, 0)], range(45), True))
        self.assertIn("Inconclusive", trial.assess(0, "control", [(1, 0), (45, 1)], range(45), True))

    def test_transition(self):
        readings = [(4, 0), (6, trial.VPN), (10, trial.VPN)]
        self.assertIn("Investigate", trial.assess(0, "vpn-off", readings, range(11), False))
        self.assertIn("1 listener", trial.assess(0, "vpn-off", readings, range(8), False))
        self.assertIn("No proof", trial.assess(0, "vpn-off", readings, range(6), False))
        self.assertIn("Inconclusive", trial.assess(0, "block", readings, range(6), False))

    def test_late_read(self):
        result = trial.assess(0, "block", [(5, 0), (7, trial.ALL), (8, trial.ALL)],
                              range(6), False, closed=6)
        self.assertIn("Inconclusive", result)

    def test_inconclusive(self):
        for readings in ([], [(1, 0)], [(5, 0), (7, trial.ALL)],
                         [(1, 0), (4, trial.ALL), (6, trial.ALL)],
                         [(5, 0), (7, trial.ALL), (9, 0)]):
            self.assertIn("Inconclusive", trial.assess(0, "block", readings, range(11), False))

    def test_restore(self):
        initial = (10001, 4)
        for masks, restored in (([4, trial.ALL, 4, 4], True), ([0, 0, 4], False)):
            values = iter((10001, m) for m in masks)
            self.assertEqual(trial.restored(lambda: next(values), initial, lambda _: None, len(masks)),
                             restored)
        self.assertFalse(trial.restored(lambda: (10002, 4), initial))

    def test_offline_session(self):
        def events(stream, inbox):
            for n in range(1, 12):
                inbox.put((n, ("Echo " + str(n)).encode()))
            inbox.put((12, None))

        stamps = iter([1, 3, 5, 7, 9, 11, 12, 13])
        masks = iter([0, 0, 0, trial.ALL, trial.ALL, trial.ALL, trial.ALL, trial.ALL])
        with patch.object(trial, "time") as clock, patch.object(trial, "read_listener", events), \
                patch.object(trial.subprocess, "Popen") as popen, patch("builtins.print"):
            clock.monotonic.side_effect = stamps
            result = trial.observe(lambda: (10001, next(masks)), (10001, 0), "block")
        self.assertIn("Investigate. 4 listener echoes", result)
        self.assertEqual(popen.call_args.args[0][-1], str(trial.LISTENER))

    def test_protocol(self):
        self.assertTrue(trial.LISTENER.is_file())
        events = queue.Queue()
        trial.read_listener(io.BytesIO(b"Echo 1\nEcho 2\n"), events)
        self.assertEqual([events.get_nowait()[1] for _ in range(3)], [b"Echo 1", b"Echo 2", None])


if __name__ == "__main__":
    unittest.main()
