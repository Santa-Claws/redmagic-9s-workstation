"""Run the on-device helper against synthetic Android shell responses only."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("instagram-review.sh")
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
    'dumpsys package com.instagram.android') printf %s "$DUMP" ;;
    'cmd appops get --user 0 com.instagram.android MANAGE_EXTERNAL_STORAGE')
        echo "MANAGE_EXTERNAL_STORAGE: allow; time=hidden-time" ;;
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
                       DUMP=DUMP, LAUNCH="Status: ok")
            env.update(kwargs)
            proc = subprocess.run(["sh", "-s", *args], input=SCRIPT.read_text(), env=env,
                                  capture_output=True, text=True, timeout=5)
            self.assertEqual(proc.returncode == 0, success, proc)
            self.assertNotIn("hidden", proc.stdout + proc.stderr)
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
        self.assertIn("All-files access allowed by AppOps", report)
        self.assertNotIn("READ_SMS", report)
        self.assertNotIn("READ_PHONE_STATE", report)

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
