#!/usr/bin/env python3
"""Offline, release-pinned Termux review. No ADB, installs or network access."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

APK = "com.termux_1002.apk"
DIGEST = "e6265a57eb5ca363808488e3b01955958bed93bc0c8a0d281849b363b11027ec"
SIGNER = "228fb2cfe90831c1499ec3ccaf61e96e8e1ce70766b9474672ce427334d41c42"
SIZE = 113880067
DAY = 86400_000
FIRST_REVIEWED = 1798779729419


def require(test, why):
    if not test:
        raise ValueError(why)


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, "duplicate JSON member")
        result[key] = value
    return result


def read_file(path, limit):
    require(path.is_file() and not path.is_symlink(), "expected regular file")
    require(0 < path.stat().st_size <= limit, "size outside limit")
    return path.read_bytes()


def run(*command):
    env = dict(os.environ, LC_ALL="C", LANG="C")
    return subprocess.check_output(command, text=True, env=env, timeout=90)


def index_info(entry, now):
    when = entry["timestamp"]
    require(type(when) is int and FIRST_REVIEWED <= when <= now + 300_000,
            "entry predates review or is in the future")
    require(type(entry["maxAge"]) is int and entry["maxAge"] > 0 and
            now - when <= min(entry["maxAge"], 7) * DAY, "stale index")
    index = entry["index"]
    require(index["name"] == "/index-v2.json" and type(index["size"]) is int and
            0 < index["size"] <= 160_000_000 and
            re.fullmatch("[0-9a-f]{64}", index["sha256"]), "invalid index descriptor")
    return index


def check_index(entry, raw, now):
    spec = index_info(entry, now)
    require(len(raw) == spec["size"] and sha256(raw).hexdigest() == spec["sha256"],
            "index bytes differ from signed descriptor")
    index = json.loads(raw, object_pairs_hook=unique)
    require(index["repo"]["timestamp"] == entry["timestamp"], "snapshot mismatch")
    app = index["packages"]["com.termux"]
    meta = app["metadata"]
    require(meta["preferredSigner"] == SIGNER and not meta.get("antiFeatures"),
            "review signing key and package metadata")
    stable = [k for k, v in app["versions"].items() if not v.get("releaseChannels")
              and v["manifest"]["versionCode"] >= 1002]
    require(stable == [DIGEST], "stable catalog changed, review manually")
    version = app["versions"][DIGEST]
    f = version["file"]
    require((f["name"], f["sha256"], f["size"]) == ("/" + APK, DIGEST, SIZE),
            "package filename, size or hash mismatch")
    m = version["manifest"]
    require(not version.get("antiFeatures") and m["signer"]["sha256"] == [SIGNER] and
            (m["versionCode"], m["versionName"]) == (1002, "0.118.3") and
            m["usesSdk"] == {"minSdkVersion": 24, "targetSdkVersion": 28} and
            "arm64-v8a" in m["nativecode"], "review changed build metadata")


def check_apk(path):
    raw = read_file(path, SIZE)
    require(len(raw) == SIZE and sha256(raw).hexdigest() == DIGEST, "different APK bytes")
    del raw
    result = run("apksigner", "verify", "--verbose", "--print-certs", path)
    for n in ("2", "3"):
        require(f"Verified using v{n} scheme (APK Signature Scheme v{n}): true"
                in result.splitlines(), "missing APK signature")
    require("Number of signers: 1" in result.splitlines() and
            re.findall(r"^Signer #\d+ certificate SHA-256 digest: (\S+)$", result,
                       re.M) == [SIGNER], "APK signer changed")
    info = run("aapt2", "dump", "badging", path)
    require(info.startswith("package: name='com.termux' versionCode='1002' versionName='0.118.3' ")
            and "targetSdkVersion:'28'" in info.splitlines()
            and "minSdkVersion:'24'" in info.splitlines()
            and re.search("^native-code: .*'arm64-v8a'", info, re.M)
            and "application-debuggable" not in info, "unexpected APK manifest")


def verify(folder):
    jar = folder / "entry.jar"
    read_file(jar, 1_000_000)
    entry = json.loads(run("java", Path(__file__).with_name("SignedEntry.java"), jar),
                       object_pairs_hook=unique)
    spec = index_info(entry, int(time.time() * 1000))
    raw = read_file(folder / "index-v2.json", spec["size"])
    check_index(entry, raw, int(time.time() * 1000))
    check_apk(folder / APK)
    print("Verified F-Droid main, signed snapshot", entry["timestamp"])
    print("Termux 0.118.3 arm64, target SDK 28, APK v2 + v3")
    print(DIGEST, APK)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -I verify.py PRIVATE_DOWNLOAD_DIRECTORY")
    try:
        verify(Path(sys.argv[1]).resolve(strict=True))
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Termux verification stopped ({type(exc).__name__})")
