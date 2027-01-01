"""Opt-in live drift alarm. Only fixed public metadata and source, never APKs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

index = runpy.run_path(str(Path(__file__).resolve().parents[1] / "play-index.py"))
require = index["require"]
STORE = "afd5ea746be3311dbb6fca940cb87ccf532dd279"
BASE = "ec7666502af6011bc3ed0356fa34746bde8e230e"
HEADS = {"17": "6eb7e619e22b067af3689fce3ea6768ada790500",
         "17-qpr2": "1e9a6448477e0b2ec4462fe3f96138bb4d94a85c"}
CONFIG = "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd"
API = "https://api.github.com/repos/GrapheneOS/"
RAW = "https://raw.githubusercontent.com/GrapheneOS/"
APP = "platform_packages_apps_GmsCompat/"


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect")


def get(url):
    limit = 1 << 20
    with build_opener(ProxyHandler({}), DirectOnly()).open(url, timeout=15) as response:
        data = response.read(limit + 1)
        require(response.status == 200 and len(data) <= limit, "Unexpected response")
        return data


def inventory(commit):
    tree = json.loads(get(API + APP + "git/trees/" + commit + "?recursive=1"))
    require(tree["truncated"] is False, "Incomplete Git inventory")
    return {f["path"]: (f["mode"], f["sha"]) for f in tree["tree"] if f["type"] != "tree"}


def compare_sources():
    baseline = inventory(BASE)
    for branch, head in HEADS.items():
        live = json.loads(get(API + APP + "branches/" + branch))["commit"]["sha"]
        require(live == head, f"Review new {branch} companion source {live}")
        current = inventory(head)
        delta = {p for p in current.keys() | baseline.keys() if current.get(p) != baseline.get(p)}
        code = {p for p in delta if not p.startswith((".github/", "config-holder/"))}
        require(code == {"gmscompat_config", "src/com/android/server/location/fudger/LocationFudger.java",
                         *("src/app/grapheneos/gmscompat/location/" + name + ".kt"
                           for name in ("GLocationService", "OsLocationListener", "OsLocationProvider"))},
                "Unexpected companion code drift")
        require("src/app/grapheneos/gmscompat/GmsCompatConfigParser.java" in current,
                "Missing parser")
        raw = RAW + APP + head + "/"
        require(b'android:versionCode="1011"' in get(raw + "AndroidManifest.xml"),
                "Unexpected companion version")
        require(b"        versionCode = 179" in get(raw + "config-holder/app/build.gradle.kts").splitlines(),
                "Unexpected holder version")
        cfg = get(raw + "gmscompat_config")
        require(sha256(cfg).hexdigest() == CONFIG, "Requalify holder payload")
        require(b"[1008]\n245099999 84459999\n" in cfg, "Unexpected version map")
        print(branch, "1011 source vs original 1011: parser unchanged, config 179, four location files differ")


def check_catalog():
    store = json.loads(get(API + "AppStore/commits?per_page=1"))[0]["sha"]
    require(store == STORE, "Review new AppStore source " + store)
    gradle = get(RAW + "AppStore/" + STORE + "/app/build.gradle.kts")
    signed = get("https://apps.grapheneos.org/metadata.1.0.sjson")
    packages = index["verified"](gradle, signed, index["FIRST_TIME"])
    require(sha256(signed).hexdigest() == index["FIRST_SHA256"],
            "Signed catalog changed. Requalify the whole set before comparison")
    holder = packages[index["COMPANION"] + ".config"]
    require(set(holder["variants"]) == {"179"} and index["candidate"](holder, 1011) == 179,
            "Unexpected holder")
    for name, cap, expected in zip(index["PACKAGES"], (245099999, 84459999), ([], [84251530]), strict=True):
        package = packages[name]
        require(all(v.get("channel", "stable") == "stable" for v in package["variants"].values()),
                "Unexpected channel")
        # Even ignoring all companion requirements, could an API 36 ARM64 variant fit?
        possible = sorted(v["versionCode"] for v in package["variants"].values()
                          if v.get("minSdk", 0) <= 36 <= v.get("maxSdk", 2**31 - 1)
                          and "arm64-v8a" in v.get("abis", ["arm64-v8a"]) and v["versionCode"] <= cap)
        require(possible == expected, "Revisit package availability")
        print(name, "catalog pick assuming 1011", index["candidate"](package, 1011),
              "under local ceiling before dependency checks", possible)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", required=True, action="store_true")
    parser.parse_args()
    check_catalog()
    compare_sources()
    print("Recorded incompatibility reproduced. No install or update qualified.")
