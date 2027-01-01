"""Read-only host transform. Returns donor text only. Never stages an authority."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = "packages/providers/ContactsProvider/src/com/android/providers/contacts/"
PINS = {
    "ScopedContactsProvider.java": "89d041dd59f3115a5735822d6886457320975c57af596a23dfb8767b0a6d1cd2",
    "RedirectedContentProvider.java": "e2e5f4e639971025b7e3f6bb1d8eb8d77fa4729d157cc5e178bfc41bdb3df3a8",
    "ContactScope.java": "38c4688a6436dd7baae0c4f17a35a86b86da8db18c309f704e8b55bd42ac3a80",
    ROOT + "ContactsProvider2.java": "5234b6a814bcee2b9ac073d066785ad69c46e66e3cb40077bc627a6216a8c0ac",
    ROOT + "AbstractContactsProvider.java": "fdf3c9562a8278cf6dc70587fbfbc3ca37e740744b8ff18243efef357c83e10f",
    ROOT + "ContactsDatabaseHelper.java": "c26f29c4f3e316db38b59a650c197d2905c78580d2a9f5c50d6201834408c94f",
    "frameworks/base/core/java/android/provider/ContactsContract.java":
        "58ada44075d1009676685674baa13923906d04779953f74306d346feaa876a52",
}


def inputs(frozen, scopes):
    return {p: ((frozen if "/" in p else scopes) / p).read_bytes() for p in PINS}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("source mismatch: " + old)
    return text.replace(old, new)


def transform(source):
    for path, expected in PINS.items():
        if sha256(source[path]).hexdigest() != expected:
            raise ValueError("unreviewed input " + path)
    base = source["RedirectedContentProvider.java"].decode()
    base = base[:base.index("    @Override\n    public Uri validateIncomingUri(")] + "}\n"
    base = replace(base, "DEBUG = Log.isLoggable(TAG, Log.DEBUG);", "DEBUG = false;")
    base = replace(base, "return requireContext().getContentResolver().getType(uri);", "return null;")
    # Remove diagnostic access to caller arguments, even if DEBUG were changed.
    a = base.index("        if (DEBUG)", base.index("    public final Cursor query("))
    base = base[:a] + base[base.index("        return queryInner(", a):]
    provider = source["ScopedContactsProvider.java"].decode()
    provider = replace(provider, "import android.os.Binder;", """import android.os.Binder;
import android.os.UserHandle;
import android.os.SystemClock;
import android.content.pm.PackageManager;""")
    provider = replace(provider, "return GosPackageState.get(Objects.requireNonNull(getCallingPackage()), requireContext().getUser());",
                       """try {
            if (UserHandle.getUserId(Binder.getCallingUid()) != 0 || requireContext().getUserId() != 0) {
                throw new SecurityException();
            }
            GosPackageState state = android.app.AppGlobals.getPackageManager()
                    .getGosPackageState(Objects.requireNonNull(getCallingPackage()), 0);
            if (state == null) throw new SecurityException();
            return state;
        } catch (android.os.RemoteException e) {
            throw new SecurityException();
        }""")
    # Move the existing state and enable check inside the before/after caller checks.
    # Drop all broader selection builders, identity clearing and call() dispatch.
    start = provider.index("        GosPackageState callerPackageState = getCallerGosPackageState();")
    end = provider.index("        if (ContactScopesStorage.isEmpty(")
    route = replace((HERE / "route.java.in").read_text(), "        // CHECK_STATE", provider[start:end].rstrip())
    provider = provider[:start] + route
    return {"ScopedContactsProvider.java": provider, "RedirectedContentProvider.java": base}
