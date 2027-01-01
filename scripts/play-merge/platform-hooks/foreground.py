"""Optional second stage. Input must be hooks.py's exact disabled output."""
from pathlib import Path
import runpy

h = runpy.run_path(str(Path(__file__).with_name("hooks.py")))
INPUT = h["OUTPUT"]
OUTPUT = "dfadbd7d16ec670151415beaf009dd8fe6fb34bed30e0b54b02bfd9326bb3676"
digest, once, cut = h["digest"], h["once"], h["cut"]
APP = h["CORE"] + "android/app/"
GMC = h["INTERNAL"]
POWER = "frameworks/base/apex/jobscheduler/framework/java/android/os/PowerExemptionManager.java"
COMP = "packages/apps/GmsCompat/"
RPC = COMP + "src/app/grapheneos/gmscompat/BinderGms2Gca.kt"
LIB_AM = COMP + "lib/src/app/grapheneos/gmscompat/lib/sysservice/GmcActivityManager.java"


def pending(src):
    src = once(src, b"import android.app.compat.gms.GmsCompat;\n")
    src = cut(src, b"import com.android.internal.gmscompat.GmsHooks;",
              b"import com.android.internal.os.IResultReceiver;")
    src = once(src, b"int checkPendingIntent2(", b"void checkPendingIntent(")
    src = once(src, 43 * b" " + b"@NonNull Context context, boolean isActivityResultType)",
               12 * b" " + b"@NonNull Context context, boolean isActivityResultType)")
    src = once(src, b"""
            Log.e(TAG, msg);
            return flags | PendingIntent.FLAG_IMMUTABLE;""",
               b"                throw new IllegalArgumentException(msg);")
    src = once(src, b"        return flags;\n")
    src = src.replace(b"flags = checkPendingIntent2(", b"checkPendingIntent(")
    return cut(src, b"        if (GmsCompat.isEnabled()) {",
               b"        if (sendAndReturnResult(context, code,")


def context(src):
    src = once(src, b"import static com.android.internal.gmscompat.GmcDebug.maybeLogStartService;\n")
    src = once(src, b"import com.android.internal.gmscompat.GmsCompatApp;\n")
    src = src.replace(b"            options = GmsHooks.filterBroadcastOptions(intent, options);\n", b"")
    src = once(src, b"""        if (GmsCompat.isEnabled()) {
            maybeLogStartService(service, requireForeground);
        }
""")
    src = cut(src, b"                        if (GmsCompat.isEnabled() && i == 0) {",
              b"                        throw ServiceStartNotAllowedException.")
    start = src.index(b"            ComponentName cn;\n            for (int i = 0;; ++i)")
    body = src.index(b"                cn = ActivityManager.getService().startService(", start)
    stop = src.index(b"                break;\n            }", body)
    end = src.index(b"            // If we started a foreground service", stop)
    block = b"".join(line[4:] for line in src[body:stop].splitlines(keepends=True))
    src = src[:start] + once(block, b"cn =", b"ComponentName cn =") + src[end:]
    return cut(src, b"        validateServiceIntent(service);\n\n        if (GmsCompat.isEnabled())",
               b"        try {", b"        validateServiceIntent(service);\n")


def transform(frame: dict[str, bytes]) -> dict[str, bytes]:
    if digest(frame) != INPUT:
        raise ValueError("Expected hooks.py output")
    out = frame.copy()
    out[h["CONTEXT"]] = context(frame[h["CONTEXT"]])
    out[APP + "PendingIntent.java"] = pending(frame[APP + "PendingIntent.java"])
    compat = b"import android.app.compat.gms.GmsCompat;\n"
    power = once(frame[POWER], compat)
    power = once(power, b"import com.android.internal.gmscompat.GmsCompatApp;\n\n")
    out[POWER] = once(power, b"""        if (GmsCompat.isEnabled()) {
            GmsCompatApp.raisePackageToForeground(packageName, durationMs, reason, reasonCode);
            return;
        }

""")
    broadcast = APP + "BroadcastOptions.java"
    out[broadcast] = once(frame[broadcast], compat).replace(b"""        if (GmsCompat.isEnabled()) {
            return;
        }

""", b"")
    activity = APP + "Activity.java"
    out[activity] = cut(frame[activity], b"            if (intent != null) {\n                String pkg = intent.getCreatorPackage();",
                        b"            options = transferSpringboardActivityOptions(options);")
    util = GMC + "util/GmcActivityUtils.java"
    out[util] = cut(once(frame[util], b"import android.app.ActivityOptions;\n"),
                    b"    // See https://developer.android.com/about/versions/14/behavior-changes-14#background-activity-restrictions",
                    b"    public static Intent overrideStartActivityIntent(")
    instr = APP + "Instrumentation.java"
    out[instr] = once(once(frame[instr], b"import com.android.internal.gmscompat.GmsHooks;\n"), b"""
            if (GmsCompat.isEnabled()) {
                GmsHooks.onActivityStart(result, intent, requestCode, options);
            }
""")
    hooks = frame[h["HOOKS"]]
    for name in (b"android.app.ActivityManager", b"android.app.PendingIntent", b"java.util.UUID",
                 b"android.app.BroadcastOptions", b"android.os.PowerExemptionManager"):
        hooks = once(hooks, b"import " + name + b";\n")
    hooks = cut(hooks, b"    // Instrumentation#execStartActivity(", b"    // Activity#onCreate(")
    out[h["HOOKS"]] = cut(hooks, b"    // ContextImpl#sendBroadcast\n", b"    // Parcel#readException")
    bridge = GMC + "GmsCompatApp.java"
    out[bridge] = cut(frame[bridge], b"    // Bypass some background activity restrictions",
                      b"    static void maybeShowContactsSyncNotification()")
    # No retry even in the disabled library. Inherit the regular proxy's startService.
    proxy = cut(frame[LIB_AM], b"import android.app.ForegroundServiceStartNotAllowedException;",
                b"class GmcActivityManager", b"import android.app.IActivityManager;\nimport android.os.IBinder;\n\n")
    out[LIB_AM] = proxy[:proxy.index(b"\n    @Override")] + b"}\n"
    # Retain both AIDL slots and caller validation. No temporary binding or notification.
    rpc = once(frame[RPC], b"""        val caller = requireRole(ctx, null)
        if (!allowLift(caller, targetPkg, durationMs)) return
        TempServiceBinding.create(targetPkg, durationMs, null, reasonCode)""",
               b"        requireRole(ctx, null)")
    out[RPC] = cut(rpc, b"        val ctx = App.ctx()\n        Notifications.builder(Notifications.CH_BACKGROUND_ACTIVITY_START)",
                   b"    }\n")
    if digest(out) != OUTPUT:
        raise ValueError(f"Unexpected transformed digest {digest(out)}")
    return out
