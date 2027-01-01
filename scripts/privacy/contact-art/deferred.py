# SPDX-License-Identifier: Apache-2.0
"""Build the optional delayed-delivery experiment from the same offline contact fixture."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEX = "317967917b72d471af17accf3d48ba9415ed9e7e4defc7dea4ee1b9665ec0589"


def patch(frozen, work, edit, reviewed):
    # Changing either side of the Android transport requires a new review of this experiment.
    database = frozen / "frameworks/base/core/java/android/database"
    for name, pin in {
        "CursorToBulkCursorAdaptor": "c1e6c2ff80e13bfb06e68e28f96ebf1380fd4e579357b48b2fe3f19d7e58cda0",
        "BulkCursorToCursorAdaptor": "bfce555375342b0bc16233ae4f4770fb8c52d2a16b880962de581cc78cb91dc9",
        "BulkCursorNative": "c0cc594ac66e61e550f47a95f165ccb1a0408aeaa67a122f67b41ed7842f0902",
        "AbstractCursor": "cf209fadf72c947e984abeff6b80c76507fd67e268aacc9efcc48c4fccb26127",
        "MatrixCursor": "bfb4adaefeabd906780699c0f22bca107f25a4247f9d8744f9febc5fe16d47cd",
    }.items():
        reviewed(database / (name + ".java"), pin)
    file = work / "ScopedContactsProvider.java"
    s = file.read_text()
    for old, new in (
        ("private GosPackageState getCallerGosPackageState()",
         "private GosPackageState getCallerGosPackageState(String pkg)"),
        ("Objects.requireNonNull(getCallingPackage())", "Objects.requireNonNull(pkg)"),
        ("getCallerGosPackageState();", "getCallerGosPackageState(pkg);"),
        ("SystemClock.elapsedRealtime() >= grant.expiresAt", "Fixture.now() >= grant.expiresAt"),
        ("final Snapshot grant = pending.get();", """final Object issuedAt = generation.get();
        final Snapshot grant = pending.get();"""),
        ('new MatrixCursor(new String[]{"data1"}, 1);', "new Deferred(grant, issuedAt);"),
        ("new Object[]{grant.value}", "new Object[]{null}"),
        ("""        final int uid = Binder.getCallingUid();
        String pkg = getCallingPackage();""", """        verifySelection(grant, getCallingPackage());
    }

    private void verifySelection(Snapshot grant, String pkg) {
        final int uid = Binder.getCallingUid();"""),
        ("    void armFixture(", (HERE / "Deferred.java.in").read_text() + "\n    void armFixture("),
    ):
        s = edit(s, old, new)
    file.write_text(s)

    file = work / "Fixture.java"
    s = file.read_text()
    for old, new in (
        ("!route.spentFixture()) throw new IllegalStateException();",
         '!route.spentFixture()) throw new IllegalStateException(mode + " sql " + reads'
         ' + "/" + sql + " state " + checks + "/" + state + " spent " + route.spentFixture());'),
        ('"revokeDuring", "shared"', '"revokeDuring", "shared", "beforeFill", "duringFill", '
         '"changedSelection", "renewed"'),
        ('"changedState",', '"changedState", "expiredLate", "sharedLate", "movedLate",'),
        ('return "shared".equals(mode);',
         'return "shared".equals(mode) || (checks >= 2 && "sharedLate".equals(mode));'),
        ("    public static synchronized void revoke()", """    public static synchronized boolean moved() {
        return checks >= 2 && "movedLate".equals(mode);
    }
    public static synchronized long now() {
        return checks >= 2 && "expiredLate".equals(mode)
                ? Long.MAX_VALUE : android.os.SystemClock.elapsedRealtime();
    }

    public static synchronized void revoke()"""),
        ("    public static synchronized void revoke()", """    public static synchronized void invalidate() {
        route.invalidateFixture();
        enabled = "renewed".equals(mode);
    }
    public static synchronized void revoke()"""),
        ('return new GosPackageState("changedState".equals(mode) ? ID + 1 : ID, enabled);',
         '''if (checks == 3 && "beforeFill".equals(mode)) enabled = false;
                if (checks == 4 && "duringFill".equals(mode)) enabled = false;
                boolean different = "changedState".equals(mode)
                        || (checks >= 3 && "changedSelection".equals(mode));
                return new GosPackageState(different ? ID + 1 : ID, enabled);'''),
    ):
        s = edit(s, old, new)
    file.write_text(s)

    file = work / "Smoke.java"
    s = file.read_text()
    for old, new in (
        ("info.applicationInfo.uid = CLIENT;", "info.applicationInfo.uid = moved() ? CLIENT + 1 : CLIENT;"),
        ("END = 105;", "INVALIDATE = 105, END = 106;"),
        ("case REVOKE -> Fixture.revoke();",
         "case REVOKE -> Fixture.revoke();\n            case INVALIDATE -> Fixture.invalidate();"),
        ("send(CHECK, null, 1, 2);", "send(CHECK, null, 1, matches ? 4 : 2);"),
    ):
        s = edit(s, old, new)
    a = s.index("        // The first read happens after revocation.")
    b = s.index("\n    }\n\n    public static void main(", a)
    file.write_text(s[:a] + (HERE / "DeferredCases.java.in").read_text().rstrip() + s[b:])
