"""Local offline refusal tests. No download required."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location("review", Path(__file__).with_name("verify.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class TestReview(unittest.TestCase):
    def setUp(self):
        self.when = v.FIRST_REVIEWED
        self.manifest = {"versionCode": 1002, "versionName": "0.118.3",
                         "usesSdk": {"minSdkVersion": 24, "targetSdkVersion": 28},
                         "nativecode": ["arm64-v8a"], "signer": {"sha256": [v.SIGNER]}}
        self.ver = {"manifest": self.manifest, "file": {"name": "/" + v.APK,
                    "size": v.SIZE, "sha256": v.DIGEST}}
        self.app = {"metadata": {"preferredSigner": v.SIGNER}, "versions": {v.DIGEST: self.ver}}
        self.data = {"repo": {"timestamp": self.when}, "packages": {"com.termux": self.app}}
        self.refresh()

    def refresh(self):
        self.raw = json.dumps(self.data).encode()
        self.entry = {"timestamp": self.when, "maxAge": 14, "index": {"name": "/index-v2.json",
                      "sha256": hashlib.sha256(self.raw).hexdigest(), "size": len(self.raw)}}

    def test_current(self):
        v.check_index(self.entry, self.raw, self.when)
        beta = copy.deepcopy(self.ver)
        beta["manifest"]["versionCode"] = 1022
        beta["releaseChannels"] = ["Beta"]
        self.app["versions"]["0" * 64] = beta
        self.refresh()
        v.check_index(self.entry, self.raw, self.when)

    def test_freshness(self):
        for now in [self.when - 300001, self.when + v.DAY * 7 + 1]:
            with self.assertRaises(ValueError):
                v.check_index(self.entry, self.raw, now)
        self.entry["maxAge"] = 1
        with self.assertRaises(ValueError):
            v.check_index(self.entry, self.raw, self.when + v.DAY + 1)
        self.entry["timestamp"] -= 1000
        with self.assertRaises(ValueError):
            v.check_index(self.entry, self.raw, self.when)

    def test_unauthenticated(self):
        with self.assertRaises(ValueError):
            v.check_index(self.entry, self.raw[:-1] + b"!", self.when)
        with self.assertRaises(ValueError):
            json.loads('{"version":1,"version":2}', object_pairs_hook=v.unique)

    def test_changes_require_review(self):
        for obj, key, new in [
                (self.app["metadata"], "preferredSigner", "other"),
                (self.manifest["signer"], "sha256", [v.SIGNER, "other"]),
                (self.manifest, "nativecode", ["x86_64"]),
                (self.manifest["usesSdk"], "targetSdkVersion", 25),
                (self.ver, "releaseChannels", ["Beta"]),
                (self.ver["file"], "sha256", "0" * 64),
                (self.ver["file"], "name", "/other.apk"),
                (self.ver["file"], "size", v.SIZE - 1),
                (self.data["repo"], "timestamp", 0),
                (self.app["versions"], "0" * 64, {"manifest": {"versionCode": 1003}})]:
            with self.subTest(key=key):
                previous = obj.get(key)
                obj[key] = new
                self.refresh()
                with self.assertRaises(ValueError):
                    v.check_index(self.entry, self.raw, self.when)
                if previous is None:
                    del obj[key]
                else:
                    obj[key] = previous

    def test_unsigned_jar(self):
        with tempfile.TemporaryDirectory() as temp:
            jar = Path(temp) / "entry.jar"
            with zipfile.ZipFile(jar, "w") as z:
                z.writestr("entry.json", json.dumps(self.entry))
                for filename in ("MANIFEST.MF", "TEST.SF", "TEST.RSA"):
                    z.writestr("META-INF/" + filename, b"")
            result = subprocess.run(["java", Path(__file__).with_name("SignedEntry.java"), jar],
                                    capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"SecurityException", result.stderr)


if __name__ == "__main__":
    unittest.main()
