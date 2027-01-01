# SPDX-License-Identifier: Apache-2.0
"""Offline API 36 initial generation lifecycle. No installed hooks or live sends."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from types import FunctionType
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "services-startup-flags" / "test.py"
if sha256(BASE.read_bytes()).hexdigest() != "bd85fb26bbc3f540dddf4b646a5c056cfad9c75f0256515968458e8b3ffae009":
    raise ValueError("startup inputs changed")
base = run_path(str(BASE))
edit, check, pkg, rev = (base[k] for k in ("edit", "check", "pkg", "rev"))


def controller(s):
    s = edit(s, "import java.util.concurrent.TimeUnit;", """import java.util.concurrent.TimeUnit;
import com.android.internal.gmscompat.GmsHooks;
import com.android.internal.gmscompat.GmsCompatConfig;
import com.android.internal.gmscompat.flags.GmsFlag;""")
    s = edit(s, "this.checks = Objects.requireNonNull(checks);", """Objects.requireNonNull(checks);
        this.checks = (ctx, pkg) -> {
            String owner = OwnerCaller.snapshot(ctx, pkg);
            String peer = checks.snapshot(ctx, pkg);
            if (owner == null || owner.isBlank() || peer == null || peer.isBlank())
                throw new SecurityException();
            String holder = TypedHolder.generation(ctx);
            return owner.length() + "/" + owner + peer.length() + "/" + peer + holder;
        };""")
    s = edit(s, ' || "com.android.vending".equals(process)', '')
    s = edit(s, "return phase == expected", "return !dead && phase == expected")
    s = edit(s, "WORK.execute(() -> inspect(endpoint));\n        } catch (RuntimeException unavailable)",
             """endpoint.linkToDeath(lifetime, 0);
            linked = true;
            WORK.execute(() -> inspect(endpoint));
        } catch (RemoteException | RuntimeException unavailable)""")
    s = edit(s, "main.post(() -> finish(Result.MATCH, caps));",
             """Initial frozen = Initial.freeze(caps);
            main.post(() -> dispatch(READING, frozen));""")
    s = edit(s, "        server = null;", """        initialFlags = null;
        if (linked) {
            linked = false;
            try {
                server.unlinkToDeath(lifetime, 0);
            } catch (RuntimeException unavailable) {
                result = Result.REJECTED;
            }
        }
        server = null;""")
    s = edit(s, "        server = null;", "        initial = null;\n        server = null;")
    marker = "    private void inspect(IBinder endpoint)"
    check(s.index("TypedReview.read(") < s.index("Initial.freeze(caps)"), "review order")
    return edit(s, marker, (HERE / "Initial.java.in").read_text() + "\n" + marker)


def stage(out, *args):
    base["stage"](out, *args)
    folder = out / rev
    holder = folder / "TypedHolder.java"
    marker = "    static GmsCompatConfig readSnapshot(Context ctx)"
    holder.write_text(edit(holder.read_text(), marker, """    static String generation(Context ctx) {
        try {
            Selection s = new Selection(ctx.getPackageManager());
            return s.uid + "/" + s.installed + "/" + s.updated + "/" + s.path;
        } catch (Exception unavailable) {
            throw new SecurityException();
        }
    }

""" + marker))
    session = folder / "ReviewSession.java"
    session.write_text(controller(session.read_text()))
    (out / pkg / "GmsHooks.java").write_text((HERE / "GmsHooks.java.in").read_text())
    for name in ("GservicesFlags", "PhenotypeFlags"):
        f = out / pkg / "flags" / (name + ".java")
        text = edit(f.read_text(), "GmsCompat.appContext().sendBroadcast(intent);",
                    "com.android.internal.gmscompat.GmsHooks.capture(intent);")
        check("sendBroadcast" not in text and "Log." not in text, "unexpected output")
        f.write_text(text)
    suite = folder / "SessionTest.java"
    body = suite.read_text().split("    private static FlagLookup start(", 1)[0]
    body = edit(body, "volatile boolean alive = true;", """volatile boolean alive = true;
        final Set<IBinder.DeathRecipient> watches = ConcurrentHashMap.newKeySet();
        boolean failLink;""")
    body = edit(body, 'case "linkToDeath" -> null;', '''case "linkToDeath" -> {
                    if (failLink) throw new DeadObjectException();
                    assertTrue(watches.add((IBinder.DeathRecipient) args[0]));
                    yield null;
                }''')
    body = edit(body, "unlinked.countDown(); yield true;", "assertTrue(watches.remove(args[0])); yield true;")
    suite.write_text(body + (HERE / "Checks.java.in").read_text())


if __name__ == "__main__":
    if len(sys.argv) != 10:
        sys.exit("test.py FROZEN SDK_SYSTEM JOINED SESSION_SRC COMPANION_1011 DELIVERY CACHE OFFLINE_DEPS PRIVATE_SCRATCH")
    # Reuse the pinned previous harness, SDK compile and isolated installed-holder fixture.
    # Substitute only the temporary host staging callback in this private run_path namespace.
    prior = base["main"]
    main = FunctionType(prior.__code__, {**prior.__globals__, "stage": stage})
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
