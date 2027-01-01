"""Isolated signing histories for the Android startup fixtures. Never use a release key."""
import re

from dictionary import BASE, HERE, PKG, check, require

CLIENT = "org.redmagicworkstation.startupclient"


def source(package, pins, independent):
    """Keep the installed-UID and signer checks identical to the reviewed SDK preview."""
    identity = require(BASE / "sdk-identity/SdkIdentity.java.in",
                       "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98").read_text()

    def section(start, stop):
        return identity[identity.index(start):identity.index(stop)].rstrip()

    expected = {CLIENT: PKG, PKG: CLIENT}[package]
    check(len(pins) == (2 if independent and package == PKG else 1) and len(set(pins)) == len(pins)
          and all(re.fullmatch("[0-9a-f]{64}", p) for p in pins), "incorrect peer signing pins")
    parts = {
        "PACKAGE": package, "INDEPENDENT": str(independent).lower(), "EXPECTED": expected,
        "CONTROL": str(package == PKG and not independent).lower(),
        "SIGNERS": ", ".join(f'"{p}"' for p in pins),
        "IMPORTS": section("import android.content.Context;", "/** Identity checks"),
        "INSTALLED": section("    private static boolean ownerApp(", "    private static PackageInfo caller("),
        "SIGNATURES": section("    private static boolean matches(", "    private static boolean reviewedSnapshot("),
    }
    text = (HERE / "fixture/Peer.java.in").read_text()
    for k, v in parts.items():
        key = "@" + k + "@"
        check(text.count(key) == 1, "unexpected peer template")
        text = text.replace(key, v)
    check("@" not in text and "com.google." not in text and "android.vending" not in text, "unexpected peer role")
    return text


def keys(trial, tmp, data, independent, invoke, sig):
    labels = ["receiver"]
    if independent:
        labels += ["ancestor", "client", "foreignpeer"]
    pairs = {k: trial["disposable"](tmp, k) for k in labels}
    fingerprints = {trial["digest"](cert) for _, cert in pairs.values()}
    check(len(fingerprints) == len(labels) and not fingerprints.intersection(
          trial["digest"](p) for p in data.glob("*.der")), "test key reused")
    if independent:
        for old in ("ancestor", "foreignpeer"):
            invoke(*sig, "rotate", "--out", tmp / (old + ".history"),
                   "--old-signer", "--key", pairs[old][0], "--cert", pairs[old][1],
                   "--new-signer", "--key", pairs["client"][0], "--cert", pairs["client"][1])
    else:
        pairs["client"] = pairs["receiver"]
    return pairs


def variants(independent):
    # Output stem, exact package, signing material, version. All client copies use one DEX.
    yield "receiver", PKG, "receiver", 1
    yield "client", CLIENT, "client", 1
    yield "wrong", CLIENT + ".wrong", "client", 1
    if independent:
        yield "foreignclient", CLIENT, "foreignpeer", 1
        yield "foreignreceiver", PKG, "foreignpeer", 1
        yield "nohistory", CLIENT, "client", 1
        yield "otherhistory", CLIENT, "client", 1
        yield "newclient", CLIENT, "client", 2
        yield "newreceiver", PKG, "receiver", 2


def sign(invoke, sig, pair, aligned, apk, history, ancestor, digest, independent):
    key, cert = pair
    scheme = ["--v2-signing-enabled", str(not independent).lower(), "--v3-signing-enabled", str(independent).lower()]
    if history is not None:
        scheme += ["--lineage", history, "--rotation-min-sdk-version", "28"]
    invoke(*sig, "sign", "--key", key, "--cert", cert, "--v1-signing-enabled", "false", *scheme,
           "--v4-signing-enabled", "false", "--out", apk, aligned)
    report = invoke(*sig, "verify", "--verbose", "--print-certs", apk)
    v = 3 if independent else 2
    check(re.findall(r"Signer #\d+ certificate SHA-256 digest: (\w+)", report) == [digest(cert)]
          and f"Verified using v{v} scheme (APK Signature Scheme v{v}): true" in report, "trial signature")
    if history is not None:
        lineage = invoke(*sig, "lineage", "--in", apk, "--print-certs")
        pins = re.findall(r"Signer #\d+ in lineage certificate SHA-256 digest: (\w+)", lineage)
        check(pins == [digest(ancestor), digest(cert)], "APK signing lineage")
