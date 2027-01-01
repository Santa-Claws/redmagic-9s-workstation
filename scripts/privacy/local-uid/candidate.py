"""Review-only transformation of Android 16 PermissionMonitor. No source writes."""
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = Path("packages/modules/Connectivity/service/src/com/android/server")
MONITOR = SERVICE / "connectivity/PermissionMonitor.java"
PM = Path("frameworks/base/services/core/java/com/android/server/pm")
CORE = Path("frameworks/base/core/java/android")
PINS = {
    CORE/"os/UserManager.java": "5189b7db5afdef7d4fe959a872c1b33ba325b2119c1a70b30f6d61947aba17a9",
    PM/"DeletePackageHelper.java": "547dd56b7519e55149c1d4a3615e09bc944716ec1c987edf01fa2344ee24e449",
    PM/"RemovePackageHelper.java": "45fe464c3b7652ec41340cfbdf10a1b7b2873c68ac4c88cf49e3f38d9da6c7bf",
    CORE.parent.parent/"res/AndroidManifest.xml": "b3b23d8a4308d37f472b923d4bc488be6107737ea595c9a683ea81b7279529e5",
    CORE/"content/Intent.java": "ee0a4c02cde0f2183062d4e85d9b6d2c9a4ac5e5b61110f66454756d3f1c833a",
    MONITOR: "a3b7cf85411cb2b525f34d900cf3ab0b8c1b5eadf190ca74b1aeae84e9fca59d",
    SERVICE/"connectivity/BroadcastReceiveHelper.java": "3b392d7ac549ac2fa61bfbd31b61970dccfc0e81abf2fcd05c9d8d4985d01dd8",
    SERVICE/"ConnectivityService.java": "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    SERVICE/"BpfNetMaps.java": "c6c88800cf78a3288e81949a73ae439b434e2626c2fcbdcbca5e4426cde5e5f9",
    PM.parent/"compat/PlatformCompat.java": "233da326fc494e956fa45988ab10edef2b1479cdb6b8c0e06e143e3be1b52588",
    PM/"BroadcastHelper.java": "fae122a95ddfc354c0fa99397bdb7feaaae6f080a3a5fe282a6780ba48df76e6",
    PM/"UserManagerService.java": "ad3ba90437e0c1ff7113986eb1e5a7a0a3d66e790b3e1fb05f5209ad2d85c83e",
    PM/"ComputerEngine.java": "b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147",
    CORE/"app/compat/CompatChanges.java": "2230aaea3fa8f2cdc6a3662036e1fb4d0fa632cca4603ae82cd3876f89796c1e",
    CORE/"permission/PermissionManager.java": "e5fcf4882d5fe5fc58240a5045d7d1927f7532c448044c1295e11883a80590e4",
}

REMOVED = """        if (BpfNetMaps.isAtLeast25Q2()) {
            mBpfNetMaps.removeUidFromLocalNetBlockMap(uid);
            if (hasSdkSandbox(uid)) mBpfNetMaps.removeUidFromLocalNetBlockMap(
                    sProcessShim.toSdkSandboxUid(uid));
        }"""


def candidate(tree):
    for file, pin in PINS.items():
        if sha256((tree/file).read_bytes()).hexdigest() != pin:
            raise ValueError("review changed " + file.name)
    src = (tree/MONITOR).read_text()
    receive = "        public void onReceive(Context context, Intent intent) {"
    context = "        final Context userAllContext = mContext.createContextAsUser(UserHandle.ALL, 0 /* flags */);"
    removed = "        mUsers.remove(user);"
    indexed = "                if (mDeps.shouldEnforceLocalNetRestrictions(uid)) {"
    replacements = [
        (indexed, indexed + """
                    mLocalPending.remove(uid);
                    mLocalPairs.remove(uid);"""),
        (receive, receive + """
            if (Intent.ACTION_UID_REMOVED.equals(intent.getAction())) {
                localUidRemoved(intent.getIntExtra(Intent.EXTRA_UID, -1),
                        intent.getBooleanExtra(Intent.EXTRA_REPLACING, false),
                        intent.getBooleanExtra(Intent.EXTRA_ARCHIVAL, false));
                return;
            }"""),
        (context, context + """
        if (BpfNetMaps.isAtLeast25Q2()) {
            userAllContext.registerReceiver(mIntentReceiver,
                    new IntentFilter(Intent.ACTION_UID_REMOVED), NETWORK_STACK, handler);
        }"""),
        (removed, removed + """
        if (BpfNetMaps.isAtLeast25Q2()) {
            new Handler(mThread.getLooper()).postDelayed(() -> recheckRemovedUser(user), 1000);
        }"""),
        ("    @VisibleForTesting\n    void setLocalNetworkPermissions(",
         (ROOT/"Owner.java.in").read_text() + "\n" +
         "    @VisibleForTesting\n    synchronized void setLocalNetworkPermissions("),
        ("        if (!mDeps.shouldEnforceLocalNetRestrictions(uid)) return;",
         """        mLocalPending.remove(uid);
        if (!mDeps.shouldEnforceLocalNetRestrictions(uid)) {
            try {
                clearInactiveLocalPair(uid, packageName);
            } catch (IllegalArgumentException | SecurityException unavailable) {
                // Ownership lookup failed during a package or user transition.
                return;
            }
            return;
        }
        applyActiveLocalPermissions(uid, packageName);
    }

    @GuardedBy("this")
    private void applyActiveLocalPermissions(final int uid, @Nullable final String packageName) {
        if (hasSdkSandbox(uid)) mLocalPairs.add(uid);"""),
        (REMOVED, "        localNetworkPackageRemoved(uid);"),
    ]
    for old, new in replacements:
        if src.count(old) != 1:
            raise ValueError("review monitor anchor")
        src = src.replace(old, new)
    if sha256(src.encode()).hexdigest() != "88dbb1bfa4102d42debe7d1c551731208777d2febb0cce303e0a9d5aae15408a":
        raise ValueError("review candidate")
    return src
