"""Pinned 1011 input set. This runs in private scratch before the Android host test."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
VERSIONS = {"com.google.android.gms": 264032035, "com.android.vending": 85354840}


def prepare(frozen, overlay, source, root, tools, verify, copy_file, require):
    planner = HERE.parent / "sdk-split-plan"
    verify(planner / "Checks.java.in", "c98dd8dd1dcd21eb9f8d348034594f19b8e259df2d73a3ad976c6707e26ea215")
    plan = runpy.run_path(str(verify(planner / "test.py",
        "f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459")))
    verifier = runpy.run_path(str(plan["verify_tools"](frozen, tools)))
    app, index = verifier["EXPECTED"], verifier["index"]
    for name in ("build.gradle.kts", "metadata.1.0.sjson"):
        copy_file(source / name, root / name, 4 * 1024**2)
    data = (root / "metadata.1.0.sjson").read_bytes()
    require(sha256(data).hexdigest() == index["FIRST_SHA256"], "unknown catalog")
    packages = index["verified"]((root / "build.gradle.kts").read_bytes(), data, index["FIRST_TIME"])
    require(app.keys() == VERSIONS.keys(), "changed package set")
    clusters, roles = {}, {}
    for name, version in VERSIONS.items():
        package = packages[name]
        previous, history, count = app[name]
        require(index["candidate"](package, 1009) == previous
                and index["candidate"](package, 1011) == version
                and history[-1] in package["signatures"], "wrong generation or signer")
        variant = package["variants"][str(version)]
        require(variant["staticDeps"] == ["app.grapheneos.gmscompat >= 1011"], "changed dependency")
        files = {f: (size, digest) for f, size, digest in zip(
            variant["apks"], variant["apkSizes"], variant["apkHashes"], strict=True)
            if f == "split_config.en.apk" or not re.fullmatch(r"split_config\.[a-z]{2}\.apk", f)}
        path = Path(name) / str(version)
        parts = {"base.apk" if key == "base" else f"split_{key}.apk"
                 for key in plan["expected"](name, companion=1011)}
        require(len(files) == count and set(files) == parts == {p.name for p in (source / path).iterdir()},
                "unexpected file set")
        dest = root / path
        dest.mkdir(mode=0o700, parents=True)
        for file, (size, _) in files.items():
            require(0 < size <= 512 * 1024**2, "size limit")
            copy_file(source / path / file, dest / file, size)
        native = set()
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(verifier["inspect"], tools, dest / f, name, variant, history, *info)
                    for f, info in files.items()]
            for job in jobs:
                native.update(job.result()[1])
        require(native == set(variant["abis"]), "unexpected native code")
        roles[name] = plan["inspect"](tools / "aapt2", name, dest, companion=1011)
        require(roles[name] != plan["expected"](name, companion=1009), "ambiguous split plan")
        clusters[name] = dest
        print(name, version, len(files), "APKs checked for the 1011 fixture", flush=True)
    plan["replay"](frozen, overlay, roles)
    return clusters, app


def specialize(source, target, require):
    # Build one revision only. A running app has no selector, fallback or override.
    text = source.read_text()
    for old, new in (
            ("CORE, 263234035,", f'CORE, {VERSIONS["com.google.android.gms"]},'),
            ("STORE, 85312740,", f'STORE, {VERSIONS["com.android.vending"]},'),
            ('if (CORE.equals(process) || (CORE + ".persistent").equals(process)) return SERVICES;',
             'if (CORE.equals(process)) return SERVICES;')):
        require(text.count(old) == 1, "identity source drift")
        text = text.replace(old, new)
    require(all(x not in text for x in ("263234035", "85312740", '".persistent"')),
            "legacy generation still present")
    target.parent.mkdir(mode=0o700)
    with target.open("x") as writer:
        writer.write(text)
    return target
