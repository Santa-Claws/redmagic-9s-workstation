"""Generate an isolated storage revocation prototype from hash-pinned inputs."""
from pathlib import Path
import sys


def splice(source, start, end, replacement):
    if source.count(start) != 1:
        raise ValueError(start)
    pos = source.index(start)
    return source[:pos] + replacement + source[source.index(end, pos + len(start)):]


def prepare(scopes):
    # Use the existing package manager invalidation domain on every scope decision.
    # A retained identity must not pin permission bytes or fragments across edits.
    identity = (scopes / "LocalCallingIdentity.java").read_text()
    identity = identity[:identity.index("    private volatile GosPackageState gosPackageState;")]
    # Only narrow an otherwise positive cached legacy permission. Never manufacture a grant.
    identity = splice(identity, "        return (hasPermission & permission) != 0;", "\n    }",
                      """        if ((hasPermission & permission) == 0) {
            return false;
        }
        int legacy = PERMISSION_IS_LEGACY_GRANTED | PERMISSION_IS_LEGACY_READ | PERMISSION_IS_LEGACY_WRITE;
        return (permission & legacy) == 0
                || !getGosPackageState().hasFlag(GosPackageStateFlag.STORAGE_SCOPES_ENABLED);""")
    pos = identity.index("    public boolean hasPermission(int permission, boolean forDataDelivery)")
    check = identity[pos:identity.index("\n    }", pos) + 6]
    getters = """    @NonNull
    public GosPackageState getGosPackageState() {
        return GosPackageState.get(getPackageName(), getUser());
    }

    @Nullable
    StorageScope[] getStorageScopes() {
        GosPackageState ps = getGosPackageState();
        return ps.hasFlag(GosPackageStateFlag.STORAGE_SCOPES_ENABLED)
                ? StorageScope.deserializeArray(ps) : null;
    }
"""
    Path("LocalCallingIdentity.java").write_text(identity + getters + "}\n")

    hooks = (scopes / "StorageScopesHooks.java").read_text()
    hooks = splice(hooks, "        String cache = forWrite ?", "        final int scopeCount", "")
    hooks = hooks.replace("getWhereClauseInner(scopes, callingIdentity, forWrite)",
                          "getWhereClauseInner(scopes, forWrite)")
    hooks = hooks.replace("getWhereClauseInner(StorageScope[] scopes, LocalCallingIdentity callingIdentity,",
                          "getWhereClauseInner(StorageScope[] scopes,")
    hooks = hooks.replace(" // empty fragments are cached too", "")
    hooks = hooks.replace("        boolean atLeastOneReadOnly = false;\n\n", "")
    hooks = splice(hooks, "            if (!scope.isWritable()) {", "            int pathLen",
                   """            if (forWrite && !scope.isWritable()) {
                continue;
            }

""")
    hooks = splice(hooks, "        String res = sb.toString();", "\n    }", "        return sb.toString();")
    Path("StorageScopesHooks.java").write_text(hooks)

    app = (scopes / "StorageScopesAppHooks.java").read_text()
    app = splice(app, "    private static volatile boolean isEnabled;", "    public static boolean shouldSkip",
                 """    // Disabled is distinct from enabled with no derived flags.
    private static volatile Integer activeFlags;

    @AnyThread
    public static void maybeEnable(GosPackageState ps) {
        activeFlags = ps.hasFlag(GosPackageStateFlag.STORAGE_SCOPES_ENABLED)
                ? Integer.valueOf(ps.derivedFlags) : null;
    }

    public static boolean isEnabled() {
        return activeFlags != null;
    }

""")
    app = app.replace("    // call only if isEnabled == true\n", "")
    app = app.replace("        if (permDerivedFlag == 0) {",
                      "        Integer gosPsDerivedFlags = activeFlags;\n"
                      "        if (gosPsDerivedFlags == null || permDerivedFlag == 0) {")
    app = app.replace("if (!isEnabled) {", "if (!isEnabled()) {")
    Path("StorageScopesAppHooks.java").write_text(app)

    # Use precisely the same getters in the host caller that lacks Android Binder.
    template = Path(__file__).with_name("Revoke.java.in").read_text()
    Path("Revoke.java").write_text(template.replace("// GETTERS", getters + check))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
