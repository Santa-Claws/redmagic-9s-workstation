"""Host-only, non-activating metadata transport for the restricted revision."""
from pathlib import Path
from subprocess import run
from generate import G, PACKAGE, regular, replace, check, files
from wire import NAMES, LOCAL, OLD, compare
from retire import cut
from full import pinned

HERE = Path(__file__).resolve().parent
CHANGED = ("IGms2Gca", "IGca2Gms")


def emit(path, pkg, name):
    path.write_text("package " + pkg.replace("/", ".") + ";\n\n" +
                    (HERE / (name + ".java.in")).read_text())


def app(src):
    pkg = src / PACKAGE
    parser = regular(pkg, "GmsCompatConfigParser.java")
    check("final long version = 170;" in parser.read_text(), "unknown config revision")
    parser.unlink()
    for name in ("Caps", "AssetCaps"):
        emit(pkg / (name + ".java"), PACKAGE, name)
    f = regular(pkg, "BinderGms2Gca.kt")
    text = replace(f.read_text(), "import com.android.internal.gmscompat.GmsCompatConfig\n", "")
    text = replace(text, ": GmsCompatConfig {", ": Long {", 3)
    text = replace(text, "private val config = GmsCompatConfigParser.exec(App.ctx())",
                   'private val metadata = App.ctx().assets.open("gmscompat_config").use { AssetCaps.read(it) }')
    # No successful connection, process registration, persistent service or power notice.
    text = cut(text, "        val boundProcess = BoundProcess(iGca2Gms,", "        return config")
    text = cut(text, "        if (processName == GmsHooks.PERSISTENT_GmsCore_PROCESS) {",
               "        return connect(PACKAGE_GMS_CORE, processName, iGca2Gms)")
    text = replace(text, "        return config\n", "        return metadata\n", 2)
    for line in ("requireRole(ctx, pkg)", "checkProcessRole(pkg, processName,",
                 "requireRole(ctx, PACKAGE_GMS_CORE)", "if (fileProxyService != null) throw SecurityException()",
                 "requireRole(ctx, PACKAGE_PLAY_STORE)\n        return metadata"):
        check(line in text, "caller gate missing")
    f.write_text(text)


def framework(fw):
    g = fw / G
    for n in ("Caps", "Boundary"):
        emit(g / (n + ".java"), G, n)
    for file, calls in {
        "GmsCompatApp": ["iGms2Gca.connectGmsCore(processName, gca2Gms, null)",
                         "iGms2Gca.connect(ctx.getPackageName(), processName, gca2Gms)"],
        "PlayStoreHooks": ["GmsCompatApp.iGms2Gca().requestConfigUpdate(updateRequestReason)"],
    }.items():
        f = regular(g, file + ".java")
        t = f.read_text()
        for call in calls:
            t = replace(t, call, "Boundary.requirePolicy(" + call + ")")
        f.write_text(t)
    f = regular(g, "BinderGca2Gms.java")
    t = replace(f.read_text(), "void updateConfig(GmsCompatConfig newConfig)", "void updateConfig(long word)")
    f.write_text(replace(t, "GmsHooks.setConfig(newConfig);", "throw Boundary.reject(word);"))
    return [g / (n + ".java") for n in ("Caps", "Boundary", "GmsCompatApp", "PlayStoreHooks", "BinderGca2Gms")]


def metadata_ipc(fw, work, aidl, pre, opts):
    # Assign fresh descriptors on both sides to prevent mixing with parcelable endpoints.
    for root, target, app_side in ((fw, G, False), (work / "contracts", LOCAL, True)):
        paths = []
        for n in NAMES:
            p = regular(root, target + "/" + n + ".aidl")
            paths.append(p)
            if n not in CHANGED:
                continue
            t = replace(p.read_text(), "import " + OLD + ".GmsCompatConfig;\n", "")
            if n == "IGms2Gca":
                t = replace(t, "    GmsCompatConfig ", "    long ", 3)
            else:
                t = replace(t, "in GmsCompatConfig newConfig", "long newConfig")
            desc = OLD + "." + n
            marker = "interface " + n + " {"
            if app_side:
                t = replace(t, '@Descriptor(value="' + desc + '")\n', "")
            p.write_text(replace(t, marker, '@Descriptor(value="' + desc + '.CapsV1")\n' + marker))
        out = "metadata-app" if app_side else "metadata-fw"
        run([aidl, "--lang=java", "--min_sdk_version=36", "-p" + str(pre),
             "-I" + str(root), "-o" + out, *paths], **opts)
    ipc = work / "metadata-app"
    expected = sorted(LOCAL + "/" + n + ".java" for n in NAMES)
    check(files(ipc) == expected, "unexpected metadata IPC outputs")
    count = 0
    for n in NAMES:
        def body(base, name):
            t = regular(base, name + "/" + n + ".java").read_text()
            check("GmsCompatConfig" not in t, "legacy policy type")
            if n in CHANGED:
                marker = 'DESCRIPTOR = "' + OLD + "." + n
                t = replace(t, marker + '.CapsV1";', marker + '";')
                check(t.count("writeLong(") == t.count("readLong()") ==
                      (4 if n == "IGms2Gca" else 1), "unexpected scalar transport")
            return t
        count += compare(body(work / "metadata-fw", G), body(ipc, LOCAL), n)
    check(count == 32, "unexpected transactions")
    return [ipc / n for n in expected]


def fixture(fw, work, cc, j, opts):
    asset = pinned(work / "module", "assets/gmscompat_config",
                   "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244")
    # Pinned companion 1009 selects the 1008 row in the legacy version map.
    check('android:versionCode="1009"' in regular(work / "module", "AndroidManifest.xml").read_text(),
          "unexpected companion release")
    check("[1008]\n245099999 84459999\n" in asset.read_text(), "version map mismatch")
    fixture = (HERE / "Fixture.java.in").read_text()
    word = (0xe1 << 56) | (245099999 << 28) | 84459999
    (work / "Fixture.java").write_text("package " + OLD + ";\n" +
                                       replace(fixture, "EXPECTED_WORD", hex(word) + "L"))
    emit(work / "AssetCaps.java", G, "AssetCaps")
    run([*cc, "--release", "17", "-proc:none", "-d", "fixture", "Fixture.java", "AssetCaps.java",
         fw / G / "Caps.java", fw / G / "Boundary.java"], **opts)
    run([*j, "-cp", "fixture", OLD + ".Fixture", asset], **opts)
