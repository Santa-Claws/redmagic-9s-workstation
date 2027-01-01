"""Pinned in-memory checks. Run with python3 -IB test.py OVERLAY5_TREE FROZEN."""
from argparse import ArgumentParser
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
h = runpy.run_path(str(HERE / "hooks.py"))
transform = h["transform"]


def require(condition, reason):
    if not condition:
        raise AssertionError(reason)


def reject(data, stage=transform):
    try:
        stage(data)
    except ValueError:
        return
    raise AssertionError("accepted drift")


def test(tree, frozen):
    frame = {}
    for path in tree.rglob("*"):
        require(not path.is_symlink(), "symlink")
        if path.is_dir():
            continue
        require(path.is_file(), "non-file")
        frame[path.relative_to(tree).as_posix()] = path.read_bytes()
    before = frame.copy()
    out = transform(frame)
    require(before == frame and out is not frame and transform(frame) == out, "purity")
    require(out.keys() == frame.keys(), "file set")
    changed = {h[n] for n in ("LIB", "HOOKS", "BINDER", "PROXY", "CONTEXT", "ENTRY")}
    require(changed == {p for p in frame if frame[p] != out[p]}, "scope")
    for path in changed:
        reject({**frame, path: frame[path] + b" "})
    reject(out)
    reject({**frame, "extra": b""})
    reject({k: v for k, v in frame.items() if k != h["ENTRY"]})
    reject({**frame, h["LIB"]: frame[h["LIB"]].replace(b"LIB_PIN = null", b'LIB_PIN = "test"')})
    reject({**frame, h["BINDER"]: bytearray(frame[h["BINDER"]])})

    # Scan every non-companion source, excluding only the retained interface declaration.
    iface = h["INTERNAL"] + "IGmsCompatLib.java"
    callers = {h["INTERNAL"] + "GmsCompatApp.java": 4,
               "packages/apps/Settings/src/com/android/settings/applications/GmsCompatAppController.java": 1}
    for path, data in out.items():
        if path.startswith("packages/apps/GmsCompat/") or path == iface:
            continue
        for token in (b"IGmsCompatLib", b"GmsCompatLibImpl", b"maybeReplaceServiceConnection",
                      b"maybeProvideBinderProxyInterface", b"maybeInterceptBinderProxyDump",
                      b"parseVerifyPhoneNumberRequestForPolicy", b"GmsConstellationService",
                      b"GMS_CONSTELLATION_SERVICE_INTERFACE_DESCRIPTOR"):
            require(token not in data, (path, token))
        if path != h["LIB"]:
            for token in (b"GmsCompatLib", b"GmsCompatLib.isTrusted("):
                require(data.count(token) == callers.get(path, 0), (path, token))
    gate = out[h["LIB"]]
    require(b"LIB_PIN = null;" in gate and b"APP_PIN = null;" in gate, "pins")
    for token in (b"createPackageContext", b"ClassLoader", b"CONTEXT_INCLUDE_CODE",
                  b"CONTEXT_IGNORE_SECURITY", b"static void init("):
        require(token not in gate, token)
    require(b"// Disabled host profile." in out[h["ENTRY"]], "dormant")
    require(out[h["PROXY"]] == (frozen / h["PROXY"]).read_bytes(), "BinderProxy")
    require(b"GmsHooks.onBeginGmsServiceBrokerCall(code, data);" in out[h["BINDER"]],
            "adjacent broker branch")
    for bp in ("Android.bp", "lib/Android.bp"):
        require(b"enabled: false," in out["packages/apps/GmsCompat/" + bp], bp)
    print("PASS: 343 files, six edits, 11 rejected inputs, stock BinderProxy, five trust checks")
    print(h["digest"](out))
    test_foreground(frame, out, frozen)


def test_foreground(original, frame, frozen):
    fg = runpy.run_path(str(HERE / "foreground.py"))
    stage = fg["transform"]
    before = frame.copy()
    out = stage(frame)
    require(before == frame and out is not frame and out == stage(frame), "second stage purity")
    require(out.keys() == frame.keys(), "second stage files")
    app, gmc = fg["APP"], fg["GMC"]
    stock = {app + "PendingIntent.java", fg["POWER"], app + "BroadcastOptions.java"}
    changed = stock | {app + "Instrumentation.java", app + "Activity.java", h["CONTEXT"],
                       h["HOOKS"], gmc + "util/GmcActivityUtils.java", gmc + "GmsCompatApp.java",
                       fg["RPC"], fg["LIB_AM"]}
    require(changed == {p for p in frame if frame[p] != out[p]}, "second stage scope")
    for path in changed:
        reject({**frame, path: frame[path] + b" "}, stage)
    reject(original, stage)
    reject(out, stage)
    for path in stock:
        require(out[path] == (frozen / path).read_bytes(), path)
    for method in (b"private ComponentName startServiceCommon(", b"private boolean bindServiceCommon("):
        def extract(data):
            start = data.index(method)
            return data[start:data.index(b"\n    }", start)].replace(b"\n\n", b"\n")
        require(extract(out[h["CONTEXT"]]) == extract((frozen / h["CONTEXT"]).read_bytes()), method)
    for path, data in out.items():
        for token in (b"allowActivityLaunchFromPendingIntent", b"filterBroadcastOptions",
                      b"TempServiceBinding.create", b"GmsHooks.onActivityStart",
                      b"GmsCompat.isGmsAppAndUnprivilegedProcess("):
            require(token not in data, (path, token))
        for method in (b"startActivityFromTheBackground", b"raisePackageToForeground"):
            expect = int(path in (fg["RPC"], gmc + "IGms2Gca.aidl"))
            require(data.count(method) == expect, (path, method))
    rpc = out[fg["RPC"]]
    for method, body in (
        (b"raisePackageToForeground", b"requireRole(ctx, null)"),
        (b"startActivityFromTheBackground", b"""requireRole(ctx, callerPkg)
        checkActivity(callerPkg, intent.creatorPackage, intent.creatorUid, intent.isImmutable, intent.isActivity)"""),
    ):
        i = rpc.index(b"override fun " + method)
        require(rpc[rpc.index(b"{", i) + 1:rpc.index(b"\n    }", i)].strip() == body, method)
    require(b"startService(" not in out[fg["LIB_AM"]], "proxy retry")
    print("PASS: optional second stage, 11 edits, 13 rejected inputs, three frozen files, two stock service methods")
    print(h["digest"](out))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("frozen", type=Path)
    args = parser.parse_args()
    test(args.tree, args.frozen)
