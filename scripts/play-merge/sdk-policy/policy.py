"""Host-only immutable dictionary for one reviewed startup data projection."""
from pathlib import Path
import re
from subprocess import run
from generate import G, PACKAGE, regular, replace, check, files
from wire import NAMES, LOCAL, OLD
from metadata import CHANGED
from full import pinned

HERE = Path(__file__).resolve().parent
DIGEST = "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244"
EXPECTED = 0xe2d1aaff4d000011
DESCRIPTOR = ".StartupV1_" + DIGEST
GUARDS = {"android.permission.ACCESS_COARSE_LOCATION": 1, "android.permission.READ_CONTACTS": 2}
COMPONENTS = "force_ComponentEnabledSettings"
SKIP = {"stubs", "stubs_12.1", "GmsServiceBroker_self_permission_bypass", "spoof_self_permission_checks_v2"}


def identifier(s):
    check(re.fullmatch(r"[A-Za-z0-9_.#]{1,192}", s), "invalid dictionary key")
    return '"' + s + '"'


def projection(text, *, version=170):
    # The tag identifies a layout. The caller still checks the complete SHA-256.
    check(version in (170, 179), "unsupported startup projection")
    spaces, booleans, components_count, tag = (
        (17, 27, 5, 0xe2d1aa) if version == 170 else (21, 33, 6, 0xd2dc)
    )
    # Compile the dictionary locally. Never accept keys from the IPC peer.
    seen, rows = set(), {}
    section = key = None
    for line in map(str.strip, text.splitlines()):
        if not line or line.startswith("#"):
            continue
        if line.startswith("[["):
            section = line[2:-2]
            check(line.endswith("]]") and section not in seen, "bad section")
            seen.add(section)
            key = None
        elif section in SKIP:
            continue
        elif line.startswith("["):
            key = line[1:-1]
            identifier(key)
            group = rows.setdefault(section, {})
            check(line.endswith("]") and key not in group, "invalid or duplicate namespace")
            group[key] = []
        else:
            check(key, "ungrouped row")
            rows[section][key].append(line.split())
    required = {"flags", "force_default_flags", COMPONENTS, "versionMap"}
    check(seen == required | SKIP and rows.keys() == required, "unexpected section inventory")
    check(rows["versionMap"] == {"1000": [["242199999", "84459999"]], "1008": [["245099999", "84459999"]]},
          "unreviewed cap")
    check(rows["force_default_flags"] == {"com.google.android.gms.fido": [[".+"]]}, "unknown default")
    flags = rows["flags"]
    services = flags.pop("gservices")
    components = rows[COMPONENTS]
    check(len(flags) == spaces and len(services) == 2 and list(components) == ["com.google.android.gms"],
          "dictionary changed")
    code = []
    word = tag << (booleans + 6 + 2 + components_count)
    index = guards = 0
    for ns, entries in flags.items():
        check(entries and len({e[0] for e in entries}) == len(entries), "empty or duplicate flag")
        for entry in entries:
            check(entry[-1] in ("false", "true"), "unknown value")
            guard = "-1"
            if len(entry) != 2:
                check(len(entry) == 4 and entry[1] == "perms-none-of" and entry[2] in GUARDS, "bad guard")
                guard = str(booleans + guards * 2)
                word |= GUARDS[entry[2]] << int(guard)
                guards += 1
            word |= int(entry[-1] == "true") << index
            code.append(f'add(f, {identifier(ns)}, {identifier(entry[0])}, bits, {index}, {guard});')
            index += 1
    check((index, guards) == (booleans, 3), "wrong dictionary dimensions")
    check(len({e[0] for e in services}) == 2, "duplicate service")
    for i, entry in enumerate(services, booleans + 6):
        check(entry[1:] == ["set-string", "0"], "unknown string")
        code.append(f's.put({identifier(entry[0])}, bit(bits, {i}) ? "0" : "1");')
        word |= 1 << i
    names = components["com.google.android.gms"]
    check(len(names) == len({e[-1] for e in names}) == components_count, "duplicate or missing component")
    for i, entry in enumerate(names, booleans + 8):
        check(len(entry) == 2 and entry[0] == "disable" and entry[1].startswith("com.google.android.gms."),
              "unexpected component")
        code.append(f'c.put({identifier(entry[1])}, disabled(bits, {i}));')
        word |= 1 << i
    return word, "\n        ".join(code)


def check_drift(text, *, version=170, expected=EXPECTED):
    # Exercise shape validation independently of the mandatory full-file digest.
    for before, after in (
        ("[[flags]]", "[[unexpected]]"),
        ("[[flags]]", "[[flags]]\n[[flags]]"),
        ("[gservices]", "[gservices]\n[gservices]"),
        ("d_psl false", "d_psl false\nd_psl false"),
        ("update_service_enabled set-string 0", "finsky.kill_switch_phenotype_gservices_check set-string 0"),
        ("disable com.google.android.gms.update.UpdateJobService", "disable com.google.android.gms.update.SystemUpdateService"),
        ("d_psl false", 'd_psl" false'),
        ("d_psl false", "d_psl set-string 0"),
        ("fwm true", "fwm perms-none-of android.permission.CAMERA true"),
        ("disable com.google.android.gms.update.UpdateJobService",
         "enable com.google.android.gms.update.UpdateJobService"),
        ("update_service_enabled set-string 0", "update_service_enabled set-string 1"),
        ("245099999", "245099998"),
    ):
        changed = replace(text, before, after)
        try:
            projection(changed, version=version)
        except ValueError:
            continue
        raise AssertionError("unchecked shape drift: " + before)
    check(projection(replace(text, "d_psl false", "d_psl true"), version=version)[0] != expected,
          "changed value lost")


def generate(src, fw, work):
    asset = pinned(work / "module", "assets/gmscompat_config", DIGEST)
    check('android:versionCode="1009"' in regular(work / "module", "AndroidManifest.xml").read_text(),
          "unknown app version")
    word, code = projection(asset.read_text())
    check_drift(asset.read_text())
    check(word == EXPECTED, "dictionary mapping changed")
    app = regular(src / PACKAGE, "Caps.java")
    app.write_text("package " + PACKAGE.replace("/", ".") + ";\n"
                   "final class Caps { static long pinned() { return " + hex(word) + "L; } }\n")
    receiver = replace((HERE / "Caps.java.in").read_text(), "DICTIONARY", code)
    regular(fw / G, "Caps.java").write_text("package " + OLD + ";\n" + receiver)
    b = regular(fw / G, "Boundary.java")
    b.write_text(replace(b.read_text(), "Version metadata only", "Startup projection only"))


def startup_ipc(fw, work, aidl, pre, opts):
    for root, pkg, side in ((fw, G, "fw"), (work / "contracts", LOCAL, "app")):
        paths = []
        for name in NAMES:
            path = regular(root, pkg + "/" + name + ".aidl")
            paths.append(path)
            if name in CHANGED:
                path.write_text(replace(path.read_text(), ".CapsV1", DESCRIPTOR))
        out = "startup-" + side
        run([aidl, "--lang=java", "--min_sdk_version=36", "-p" + str(pre),
             "-I" + str(root), "-o" + out, *paths], **opts)
        expected = sorted(pkg + "/" + n + ".java" for n in NAMES)
        check(files(work / out) == expected, "unexpected IPC output")
        for name in expected:
            old = regular(work / ("metadata-" + side), name).read_text()
            if Path(name).stem in CHANGED:
                old = replace(old, ".CapsV1", DESCRIPTOR)
            actual = regular(work / out, name).read_text()
            check(actual.split("*/\n", 1)[1] == old.split("*/\n", 1)[1], "transaction drift")
    return [work / "startup-app" / name for name in expected]


def fixture(fw, work, cc, j, opts, src, ref, host, base):
    # Only this host-side oracle sees the old parser. Filter after its own digest
    # check, keeping the real namespace dispatch, strict grammar and typed maps.
    parser = regular(ref / "observer/module/src" / PACKAGE, "GmsCompatConfigParser.java").read_text()
    parser = replace(parser, "PublicApis.selfVersion(App.ctx())", "1009L")
    parser = replace(parser, "parser.parse(lines, res);", """
            ArrayList<String> selected = new ArrayList<>();
            boolean include = false;
            for (String line : lines) {
                if (line.startsWith("[[")) {
                    include = line.equals("[[flags]]") || line.equals("[[versionMap]]")
                            || line.equals("[[force_ComponentEnabledSettings]]")
                            || line.equals("[[force_default_flags]]");
                }
                if (include) selected.add(line);
            }
            parser.parse(selected, res);""")
    for method in ("static void checkStubDef(", "private void checkPermission(", "StubDef parseStubDef("):
        start = parser.index("{", parser.index(method))
        end = parser.index("\n    }", start)
        parser = parser[:start] + "{ throw new AssertionError();" + parser[end:]
    for name in ("Field", "Method"):
        parser = replace(parser, "import java.lang.reflect." + name + ";\n", "")
    check("Class.forName" not in parser and "getDeclaredFields" not in parser, "oracle reflection")
    (work / "GmsCompatConfigParser.java").write_text(parser)
    (work / "Sender.java").write_text("package " + PACKAGE.replace("/", ".") + """;
public class Sender {
    public static long read(byte[] b) { return AssetCaps.read(new java.io.ByteArrayInputStream(b)); }
}
""")
    (work / "Fixture.java").write_text((HERE / "Fixture.java.in").read_text())
    cp = str(host / "classes") + ":" + str(base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar")
    helper = HERE.parent / "parser"
    run([*cc, "--release", "17", "-proc:none", "-d", "fixture", "-cp", cp,
         *(helper / (name + ".java") for name in ("Context", "ArrayMap", "ArraySet", "SparseArray", "Log", "Build")),
         "Sender.java", "Fixture.java", "GmsCompatConfigParser.java", fw / G / "Caps.java",
         fw / G / "Boundary.java", src / PACKAGE / "Caps.java", src / PACKAGE / "AssetCaps.java"], **opts)
    run([*j, "-cp", "fixture:" + cp, OLD + ".Fixture", work / "module/assets/gmscompat_config"], **opts)
