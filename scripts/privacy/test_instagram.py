"""Run the on-device helper against synthetic Android shell responses only."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("instagram-review.sh")
ROW = "package:/data/app/hidden/path/base.apk=com.instagram.android versionCode:17 uid:12345"
OP = "MANAGE_EXTERNAL_STORAGE: "
UID_OP = "Uid mode: " + OP
ALLOWED = "All-files AppOps mode reports allow."
UNCONFIRMED = "All-files access unconfirmed."


def policy(mask):
    return ("hidden-header\nPolicy for UIDs:\n  UID=11222 policy=1 (hidden)\n" +
            ("" if mask is None else f"  UID=12345 policy={mask} (hidden)\n") +
            "Status for all known UIDs:\nhidden-footer\n")


DUMP = """Packages:
  Package [com.instagram.android] (hidden-id):
    install permissions:
      android.permission.READ_PHONE_STATE: granted=true
    User 0: ceDataInode=0 installed=true hidden=false
      runtime permissions:
        android.permission.CAMERA: granted=true, flags=[hidden-flag]
        android.permission.READ_CONTACTS: granted=false
        android.permission.READ_MEDIA_IMAGES: granted=true
        android.permission.READ_MEDIA_VISUAL_USER_SELECTED: granted=true
        android.permission.hidden-unknown: granted=true
    User 10: ceDataInode=0 installed=true hidden=false
      runtime permissions:
        android.permission.READ_SMS: granted=true
"""
STUB = r'''#!/bin/sh
echo "${0##*/} $*" >> "$CALLS"
echo hidden-error >&2
case "${0##*/} $*" in
    'getprop ro.product.device') echo "$DEVICE" ;;
    'getprop ro.lineage.version') echo "$ROM" ;;
    getenforce*) echo "$SELINUX" ;;
    'am get-current-user') echo "$OWNER" ;;
    'pm list packages --user 0 android') echo package:android ;;
    'pm list packages --user 0 com.instagram.android') printf %s "$PACKAGES" ;;
    'cmd package list packages --user 0 -3 -U -f --show-versioncode com.instagram.android')
        if [ -e "$CALLS.uid" ]; then echo "$LATER"; else echo "$ROW"; fi ;;
    'cmd package list packages --user 0 --uid 1234'[56]' -U -f --show-versioncode')
        if [ -e "$CALLS.uid" ]; then echo "$LATER"; else echo "$OWNERS"; fi
        : > "$CALLS.uid" ;;
    'dumpsys netpolicy')
        if [ -e "$CALLS.net" ]; then echo "$NET2"; else echo "$NET"; fi
        : > "$CALLS.net" ;;
    'dumpsys package com.instagram.android') printf %s "$DUMP" ;;
    'cmd appops get --user 0 com.instagram.android MANAGE_EXTERNAL_STORAGE')
        printf '%s\n' "$OPS"
        exit "$OPS_EXIT" ;;
    'am start -W --user 0 -a android.settings.APPLICATION_DETAILS_SETTINGS -p com.android.settings -d package:com.instagram.android')
        echo "$LAUNCH" ;;
    *) echo unexpected >> "$CALLS"; exit 2 ;;
esac
'''


class Review(unittest.TestCase):
    def simulate(self, *args, success=True, **kwargs):
        with tempfile.TemporaryDirectory() as temp:
            for name in ("getprop", "getenforce", "am", "cmd", "pm", "dumpsys"):
                stub = Path(temp) / name
                stub.write_text(STUB)
                stub.chmod(0o700)
            calls = Path(temp) / "calls"
            calls.touch()
            env = dict(PATH=temp + os.pathsep + os.defpath, CALLS=str(calls),
                       DEVICE="NX769J", ROM="23.2-test-tiro", SELINUX="Enforcing",
                       OWNER="0", PACKAGES="package:com.instagram.android",
                       ROW=ROW, LATER=ROW, OWNERS=ROW, NET=policy(None), NET2=policy(None),
                       DUMP=DUMP, OPS=OP + "allow; time=+2m0s17ms ago", OPS_EXIT="0",
                       LAUNCH="Status: ok")
            env.update(kwargs)
            env.setdefault("LC_ALL", "C")
            if "NET2" not in kwargs:
                env["NET2"] = env["NET"]
            proc = subprocess.run(["sh", "-s", *args], input=SCRIPT.read_text(), env=env,
                                  capture_output=True, text=True, timeout=5)
            self.assertEqual(proc.returncode == 0, success, proc)
            self.assertNotIn("hidden", proc.stdout + proc.stderr)
            self.assertNotIn("12345", proc.stdout + proc.stderr)
            self.assertNotIn("MANAGE_EXTERNAL_STORAGE", proc.stdout + proc.stderr)
            for field in ("time=", "rejectTime=", "duration=", "(running)"):
                self.assertNotIn(field, proc.stdout + proc.stderr)
            self.assertNotIn("unexpected", calls.read_text())
            self.assertEqual("am start" in calls.read_text(),
                             bool(args) and (success and "Opened App info" in proc.stdout
                                             or "LAUNCH" in kwargs))
            return proc.stdout

    def test_owner_and_redaction(self):
        report = self.simulate()
        self.assertIn("CAMERA  granted", report)
        self.assertIn("READ_CONTACTS  denied", report)
        self.assertIn("READ_MEDIA_IMAGES  granted (review for denial)", report)
        self.assertIn("READ_MEDIA_VISUAL_USER_SELECTED  granted (optional)", report)
        self.assertIn(ALLOWED, report)
        self.assertNotIn("READ_SMS", report)
        self.assertNotIn("READ_PHONE_STATE", report)

    def test_all_files_uid_precedence(self):
        # AppOpsService emits a non-default UID override before the package row.
        for uid in (None, "allow", "deny", "ignore", "foreground"):
            for package in (None, "allow", "deny", "ignore", "foreground", "default"):
                with self.subTest(uid=uid, package=package):
                    rows = [prefix + mode for prefix, mode in ((UID_OP, uid), (OP, package))
                            if mode is not None]
                    out = self.simulate(OPS="\n".join(rows))
                    allow = (uid or package) == "allow"
                    self.assertEqual(ALLOWED in out, allow)
                    self.assertEqual(UNCONFIRMED in out, not allow)

    def test_all_files_history(self):
        # The package record can still show an earlier allow after the Owner switch is off.
        denied = UID_OP + "deny\n" + OP + "allow; time=+2s5ms ago"
        self.assertIn(UNCONFIRMED, self.simulate(OPS=denied))
        for history in ("; time=+1d2h3m4s5ms ago; rejectTime=0 ago; duration=+20ms",
                        "; rejectTime=-3s5ms ago", "; duration=0", " (running)",
                        "; time=+40ms ago (running)"):
            with self.subTest(history=history):
                self.assertIn(ALLOWED, self.simulate(OPS=OP + "allow" + history))

    def test_all_files_ambiguous(self):
        package, uid = OP + "allow", UID_OP + "allow"
        for ops in ("No operations.\nDefault mode: default", package + "ed", "hidden " + package,
                    OP + "unknown", UID_OP + "default\n" + package, UID_OP + "other\n" + package,
                    package + "\n" + uid, uid + "\n" + uid, package + "\n" + package,
                    uid + "\n" + OP + "unknown", uid + "\n\n" + package, package + "\nhidden",
                    uid + "; time=+5ms ago", package + "; time=hidden", package + "; " + uid):
            with self.subTest(ops=ops):
                out = self.simulate(OPS=ops)
                self.assertIn(UNCONFIRMED, out)
                self.assertNotIn(ALLOWED, out)
                self.assertIn("READ_CONTACTS  denied", out)
        self.assertIn(UNCONFIRMED, self.simulate(OPS=uid, OPS_EXIT="1"))

    def test_reselection_hint(self):
        selected = "READ_MEDIA_VISUAL_USER_SELECTED: granted=true"
        for dump in (DUMP, DUMP.replace("READ_MEDIA_IMAGES: granted=true",
                                       "READ_MEDIA_IMAGES: granted=false")):
            report = self.simulate(DUMP=dump)
            self.assertIn("cannot prove limited access", report)
            self.assertIn("use its pencil", report)
            self.assertIn("even if you cancel", report)
        for dump in (DUMP.replace(selected, selected.replace("true", "false")),
                     DUMP.replace(selected, "POST_NOTIFICATIONS: granted=true")):
            self.assertNotIn("pencil", self.simulate(DUMP=dump))

    def test_parser_alignment(self):
        reference = (SCRIPT.parent / "routing-trial/sample.sh").read_text()
        parser = reference[reference.index("policy() {"):reference.index("\n\ncheck\ninitial=")]
        self.assertIn(parser, SCRIPT.read_text())

    def test_masks(self):
        wifi, mobile, vpn, block = 32768, 65536, 131072, 262144
        for combination in range(16):
            for background in (0, 1, 4):
                bits = combination * wifi
                out = self.simulate(NET=policy(bits + background))
                self.assertEqual("master setting" in out, bool(bits & block))
                self.assertEqual("Saved switches" in out, bool(bits & block))
                self.assertEqual("Restoring access" in out, bool(bits & block))
                if bits & block:
                    switches = ", ".join(f"{name} {'off' if bits & flag else 'on'}"
                                         for name, flag in (("Wi-Fi", wifi), ("mobile data", mobile),
                                                            ("VPN", vpn)))
                    self.assertIn(f"Saved switches if restored — {switches}.", out)
                    self.assertEqual("would request a VPN" in out, bits == block + wifi + mobile)
                    self.assertEqual("over Ethernet" in out, bits == block + wifi + mobile + vpn)
                    self.assertEqual("could allow direct traffic" in out, bits != block + wifi + mobile)
                self.assertEqual("Wi-Fi denied" in out, bool(bits & wifi and not bits & block))
                self.assertEqual("Mobile data denied" in out, bool(bits & mobile and not bits & block))
                self.assertEqual("VPN data denied" in out, bool(bits & vpn and not bits & block))
                self.assertEqual("VPN required" in out, bits == wifi + mobile)
                self.assertEqual("no wi-fi" in out.lower(), bits == 0)
                self.assertEqual("Background data restricted" in out, background == 1)
                self.assertEqual("under Data Saver" in out, background == 4)
                self.assertIn("cannot verify routing", out)

    def test_reinstallation_or_ambiguous_owner(self):
        for override in (dict(LATER=ROW.replace("17 ", "18 ")),
                         dict(LATER=ROW.replace("hidden/", "hidden-new/")),
                         dict(LATER=ROW.replace("12345", "12346")),
                         dict(OWNERS=ROW + "\nhidden"), dict(OWNERS=""),
                         dict(ROW=ROW.replace("12345", "999")),
                         dict(ROW=ROW.replace("android ", "android2 ")),
                         dict(ROW=ROW.replace("17 ", "NaN "))):
            self.assertEqual(self.simulate("open", success=False, NET=policy(262144), **override), "")

    def test_missing_or_ambiguous_policy(self):
        self.assertIn("No Wi-Fi", self.simulate())
        for net in ("hidden-error", policy(5), policy(8), policy(131072).split("Status")[0],
                    policy(262144 + 5), policy(262144 + 8), policy(262144).split("Status")[0],
                    policy(-2), policy("01"), policy("1+2"), policy("9" * 50),
                    policy(32768).replace("11222", "12345"), policy(4) * 2):
            out = self.simulate(NET=net)
            self.assertIn("restrictions unknown", out)
            self.assertNotIn("No Wi-Fi", out)
            self.assertNotIn("Saved switches", out)
            self.assertNotIn("Restoring access", out)
            self.assertIn("READ_CONTACTS  denied", out)
        for earlier in (None, 262144 + 32768):
            out = self.simulate(NET=policy(earlier), NET2=policy(262144))
            self.assertIn("policy changed", out)
            self.assertNotIn("master setting", out)
            self.assertNotIn("Saved switches", out)
            self.assertNotIn("Restoring access", out)

    def test_explicit_launch(self):
        self.assertIn("Opened App info", self.simulate("open"))
        self.simulate("open", LAUNCH="hidden-failure", success=False)

    def test_absent_or_similar_package(self):
        for packages in ("", "package:com.instagram.android.clone"):
            self.assertIn("absent", self.simulate("open", PACKAGES=packages))

    def test_reject_unrecognized_state(self):
        for override in (dict(DEVICE="other"), dict(ROM="23.2-test-other"),
                         dict(SELINUX="Permissive"), dict(OWNER="10"),
                         dict(PACKAGES="hidden-failure"), dict(DUMP="hidden-error"),
                         dict(DUMP=DUMP.replace("User 0:", "User 1:")),
                         dict(DUMP=DUMP.replace("granted=false", "granted=unknown"))):
            with self.subTest(override=override):
                self.simulate("open", success=False, **override)
        self.simulate("grant", success=False)


if __name__ == "__main__":
    unittest.main()
