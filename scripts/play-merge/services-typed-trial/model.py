# SPDX-License-Identifier: Apache-2.0
"""SDK-only data subset and independent host reference comparison."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
RT = BASE / "services-retire-trial"
FULL = BASE / "services-config-full"


def require(path, digest):
    if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review " + path.name)
    return path


prev = run_path(str(require(RT / "build.py", "9e938bcf544c7dd7462d8858a8bf92d1567b5bab523dbe49bd5a0954903efba2")))
typed = run_path(str(require(FULL / "test.py", "9e2de48f904b31188e7775716712e23a0d9a63fa5e9e34b3c91ca010f763c8b4")))
cfg = run_path(str(require(BASE / "services-read-trial/configuration.py",
                   "14f8d4c81750b8671b3b0af901c8ab5a0b0fe2e9f0131e70e2e4b2b8803804b3")))
change, check = prev["change"], prev["check"]
CLIENT, SERVER = (prev[k].replace("retiretrial", "typedtrial") for k in ("CLIENT", "SERVER"))
HOLDER = CLIENT + ".holder"
REMAINDER = "8bb6c2576a7d66b70f3e33f0a563d18b7b9945942bc92148a5e29cd45f57dc55"
CLASSES = {
    "GmsCompatConfig.java": ("47fe64d36cb60943074cf4bf651e40e5e808330c91ab296e023f8708479bca04", [(23, 65)]),
    "StubDef.java": ("13224fc796832ef0fcb330fb69aa375fd773202bdb1d0baceda1caad0e1aa0f5", [(26, 29), (32, 54)]),
    "flags/GmsFlag.java": ("5ee53a39a40d55b2d5d77b7d6f691f2b43631e41349f43f975b9b07c4750caa0", [(23, 48), (58, 62), (231, 235)])
}


def model(joined, delivery, own, pairs):
    require(FULL / "TypedReview.java", "2d58e29c45d5330073ac27da466435f2ef28a9e124d108ba5315c457624ab39f")
    require(delivery / "179", cfg["CONTENT"])
    package = "package " + own + ";"
    files = typed["generate"](delivery)
    for name, body in files.items():
        for t in ("GmsCompatConfig", "flags.GmsFlag", "StubDef"):
            body = body.replace("import com.android.internal.gmscompat." + t + ";", "")
        files[name] = change(body, (typed["PACKAGE"], package))
    files["TypedHolder.java"] = change(files["TypedHolder.java"],
            ("app.grapheneos.gmscompat.config", HOLDER), ("names.size() <= 13", "names.size() <= 3"),
            ("names.size() == 13", "names.size() == 3"), *pairs)
    files["TypedReview.java"] = change(files["TypedReview.java"],
            ('("com.google.android.gms".equals(process) || "com.android.vending".equals(process))',
             f'"{own}".equals(process)'),
            ("var result = compare(TypedHolder.readSnapshot(context), projection);",
             f'''var model = TypedHolder.readSnapshot(context);
        var result = compare(model, projection);
        require("{REMAINDER}".equals(Remainder.digest(model)));
        require(result.equals(new Counts(179, 21, 33, 2, 1, 6, 37, 109, 11, 1)));'''))
    files["Remainder.java"] = change((HERE / "Remainder.java.in").read_text(), ("package TRIAL;", package))
    files["Caps.java"] = change(require(delivery / "Caps.java", cfg["PINS"]["Caps.java"]).read_text(),
                                (typed["OLD"], package))
    for path, (pin, sections) in CLASSES.items():
        source = joined / "tree/frameworks/base/core/java" / typed["PKG"] / path
        lines = require(source, pin).read_text().splitlines(True)
        body = "".join("".join(lines[a-1:b]) for a, b in sections)
        files[source.name] = ("".join(lines[:5]) + package + """
import android.util.ArrayMap;
import android.util.ArraySet;
import android.util.SparseArray;
import java.util.ArrayList;

// Data subset for the typed trial. All runtime hooks and parcel helpers omitted.
public class """ + source.stem + " {\n" + body.replace("@Nullable ", "") + "}\n")
    for body in files.values():
        check(all(x not in body for x in ("import com.android.internal.", "GmsHooks", "Log.", "getContentResolver",
              "System.exit", "Class.forName", "import android.os.Parcel", ".applyTo", ".stubOutMethod(")), "model actions")
    return files


def reference(frozen, joined, session, source, delivery, cache, scratch):
    for file, pin in [
        ("Reference.java.in", "66bf3afc97e597dfe1d76ca35809600f281b3303ba85d2c0aac7367b7097d3ff"),
        ("TypedTest.java.in", "86b28b67134af3cc67bef902e2ba5109a4f61cebf73169455d3c2e47a9a6e76b"),
        ("InstalledTest.java.in", "bc8f73972a8d7a740d977e23cca07f34440875fda4e222fb464bcc018ff63088")]:
        require(FULL / file, pin)

    def stage(out):
        typed["stage"](out, joined, session, source, delivery)
        for name, body in model(joined, delivery, CLIENT, []).items():
            typed["write"](out / "trial" / name, body)
        test = (out / typed["REVIEW"] / "TypedTest.java").read_text()
        controls = test[test.index("    private static void flags("):test.index("    static TypedReview.Counts")]
        controls = change(controls,
            ("Map<String, GmsFlag> b", "Map<String, app.trial.GmsFlag> b"),
            ("GmsFlag y =", "var y ="), ("GmsCompatConfig b", "app.trial.GmsCompatConfig b"))
        test = test[:test.index("    private static void flags(")] + controls + """
    @Test public void stripped() throws Exception {
        var actual = GmsCompatConfigParser.inspect(DATA);
        compare(Reference.parse(DATA, 1011), actual);
        compare(Reference.parse(DATA, 1009), actual);
        assertEquals("DIGEST", Remainder.digest(actual));
        var compare = TypedReview.class.getDeclaredMethod("compare", app.trial.GmsCompatConfig.class, Caps.class);
        compare.setAccessible(true);
        assertEquals(new TypedReview.Counts(179, 21, 33, 2, 1, 6, 37, 109, 11, 1), compare.invoke(null, actual, CAPS));
        actual.maxGmsCoreVersion++;
        var failure = assertThrows(java.lang.reflect.InvocationTargetException.class, () -> compare.invoke(null, actual, CAPS));
        assertTrue(failure.getCause() instanceof SecurityException);
    }

    @Test public void protectedStub() {
        var actual = GmsCompatConfigParser.inspect(DATA);
        actual.stubs.valueAt(0).valueAt(0).integerVal ^= 1;
        assertNotEquals("DIGEST", Remainder.digest(actual));
    }

    @Test public void protectedSelfCheck() {
        var actual = GmsCompatConfigParser.inspect(DATA);
        actual.spoofSelfPermissionChecksMap.valueAt(0).set(0, "unknown");
        assertNotEquals("DIGEST", Remainder.digest(actual));
    }

    @Test public void protectedBroker() {
        var actual = GmsCompatConfigParser.inspect(DATA);
        var set = actual.gmsServiceBrokerPermissionBypasses.valueAt(0);
        set.removeAt(0);
        set.add("unknown");
        assertNotEquals("DIGEST", Remainder.digest(actual));
    }
}
"""
        test = change(test, ("package com.android.internal.gmscompat.review;", "package " + CLIENT + ";"),
                      ("class TypedTest", "class TrialTest"))
        typed["write"](out / "trial/TrialTest.java", test.replace("app.trial.", CLIENT + ".").replace("DIGEST", REMAINDER))

    typed["host"].run(frozen, cache, scratch, stage, CLIENT + ".TrialTest")


if __name__ == "__main__":
    if len(sys.argv) != 8:
        sys.exit("model.py FROZEN JOINED SESSION_SRC COMPANION_1011 DELIVERY OFFLINE_DEPS PRIVATE_SCRATCH")
    reference(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
