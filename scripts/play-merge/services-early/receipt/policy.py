# SPDX-License-Identifier: Apache-2.0
"""Add an immutable two-value model in a private staging tree. No checkout or APK changes."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVIEW = "com/android/internal/gmscompat/review"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, digest):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == digest, "review " + path.name)
    return data.decode()


def rewrite(path, digest, *pairs):
    data = read(path, digest)
    for old, new in pairs:
        check(data.count(old) == 1, "unexpected " + path.name + " source")
        data = data.replace(old, new)
    path.write_text(data)


def model(delivery, folder):
    source = read(delivery / "179", "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd")
    audit = ROOT / "sdk-core-flags/receivers.py"
    read(audit, "e717bca3dd90a834039dfc47ffc2696737b13e792fb180c47abeed0c4a308f1b")
    parser = run_path(str(audit))
    parser["rules"](source)
    path = folder / "Caps.java"
    if not path.exists():
        data = read(delivery / "Caps.java", "9bea3eb53b9803b41334606109a30c74d44cd3f7eb132c465f249ddc11fabc46")
        path.write_text(data.replace("org.redmagicworkstation.holderparser", REVIEW.replace("/", ".")))
    read(path, "555db615c19b91df6220d9ef95db6aa7b999409bf44ac4cb3d679167d096fae3")
    policy = HERE / "CorePolicy.java"
    for ns, key in parser["RULES"]:
        check(all('"' + tag + '"' in policy.read_text() for tag in (ns, key)), "different startup rule")
    return policy


def stage(delivery, src):
    folder = src / REVIEW
    policy = model(delivery, folder)
    read(folder / "ReviewSession.java", "01d7fc0c92614e3a0b31e4a727156a12e85c033e6be2c69c57073e611b835706")
    rewrite(folder / "OwnerCaller.java", "fc9d4737b56ae4d14d32b8e2e106183cfc3afddbc21480eddf3f8936de5367a4",
            ("    static String snapshot(Context ctx, String mainProcess) {", """    static String snapshot(Context ctx, String mainProcess) {
        return snapshot(ctx, mainProcess, null);
    }

    static String snapshot(Context ctx, String mainProcess, CorePolicy expected) {"""),
            ("            if (core) signer(p.signingInfo, OLD, MAIN, GMS);", """            if (expected != null) {
                require(core && expected.same(uid, mainProcess, path, p.getLongVersionCode(), p.lastUpdateTime)
                        && !pm.isPackageStopped(mainProcess));
            }
            if (core) signer(p.signingInfo, OLD, MAIN, GMS);"""))
    rewrite(folder / "ReviewPeer.java", "e7d17da8bfb97784f06808daee9a67838856dc5e14a4b0c08c1df3b664a9afeb",
            ("    private static final String SERVER =", """    private final CorePolicy expected;
    ReviewPeer() { this(null); }
    ReviewPeer(CorePolicy expected) { this.expected = expected; }
    private static final String SERVER ="""),
            ("OwnerCaller.snapshot(ctx, process)", "OwnerCaller.snapshot(ctx, process, expected)"))
    rewrite(folder / "FirstResume.java", "60ec3e76afdfc027a4bc5e126ee9af47f7a8f8fe8a9921dc060531cf5da84a6a",
            ("public static void afterCreate(Application app) {", """public static void afterCreate(Application app, CorePolicy expected) {"""),
            ("if (!eligible(Process.myUid(), process, app.getPackageName())) return;", """if (expected == null || !"com.google.android.gms".equals(process)
                    || !eligible(Process.myUid(), process, app.getPackageName())
                    || SystemClock.elapsedRealtime() >= expected.deadline()) return;"""),
            ("new ReviewPeer(), ignored -> {}", "new ReviewPeer(expected), ignored -> {}, expected"),
            ("    private long deadline;", "    private final long limit;\n    private long deadline;"),
            ("        this.app = app;", """        this(app, context, process, checks, listener, null);
    }

    FirstResume(Application app, Context context, String process, ReviewSession.Checks checks,
            Listener listener, CorePolicy expected) {
        if (expected != null && !"com.google.android.gms".equals(process)) throw new SecurityException();
        this.limit = expected == null ? Long.MAX_VALUE : expected.deadline();
        this.app = app;"""),
            ("checks, (result, ignored) -> {", """checks, (result, current) -> {
            if (result == ReviewSession.Result.MATCH && expected != null && !expected.agrees(current)) {
                result = ReviewSession.Result.REJECTED;
            }"""),
            ("        deadline = SystemClock.elapsedRealtime() + ReviewSession.LIMIT_MS;",
             """        long now = SystemClock.elapsedRealtime();
        deadline = Math.min(limit, now + ReviewSession.LIMIT_MS);
        if (deadline <= now) {
            phase = DONE;
            listener.finished(ReviewSession.Result.TIMED_OUT);
            return;
        }"""),
            ("ReviewSession.Result.TIMED_OUT), ReviewSession.LIMIT_MS)", "ReviewSession.Result.TIMED_OUT), deadline - now)"))
    return policy
