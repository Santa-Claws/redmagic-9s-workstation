"""Drop optional configuration screens and their library imports in private scratch."""
import apply_sdk
from minimal_res import link_resources
from apply_sdk import change, inventory, java_base, sdk_sources
from generate import PACKAGE, aggregate, check, files, regular

PUBLIC_SDK = True
PROTOCOL_ONLY = True
DEX = "f44d0cafc10ae2d9eb0373a27ae82af5d41aa4145b9c1b20cc3065951f0f88a4"
REPORT = "a92f2e0f986af0f72e2c9ede32912fdea780e850581722cdcf95ef19d716c812"
COUNTS = (355, 38)
UI = ("BaseCollapsingToolbarFragment", "GmsCompatNavGraph", "MainActivity", "MainFragment", "NavRoute",
      "configui/BaseGosConfigFragment", "configui/IssueCheck", "configui/PreferenceFragmentUtils",
      "configui/aauto/AndroidAutoConfig", "configui/gmscore/GmsCoreConfig")


def prepare(src, work, host, sdk, cc, j, options, revision=6):
    apply_sdk.prepare(src, work, host, sdk, cc, j, options, revision=revision)
    pkg = src / PACKAGE
    check(aggregate(pkg, files(pkg)) == "96769da869cf2dd91e86d66feccb6f2fa533098696a724bb34da3fb2e0196d7f",
          "unexpected SDK companion sources")
    for name in UI:
        regular(pkg, name + ".kt").unlink()
    change(pkg, "Utils.kt", *(("import androidx." + n + "\n", "") for n in
           ("fragment.app.Fragment", "navigation.NavController", "navigation.fragment.findNavController",
            "navigation.navOptions")))
    util = regular(pkg, "Utils.kt")
    text = util.read_text()
    util.write_text(text[:text.index("/** Press back and close the activity if this is the last fragment. */")].rstrip() + "\n")
    change(pkg, "PersistentFgService.java", ("import android.app.PendingIntent;\n", ""),
           ("""        nb.setContentIntent(PendingIntent.getActivity(this, 0,
            new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE));
""", ""))
    change(pkg, "Notifications.kt", ("import android.os.Bundle\n", ""),
           *(("import app.grapheneos.gmscompat.configui." + n + "\n", "")
             for n in ("IssueCheck", "getAllIssueRes", "gmscore.rcsIssueChecks")))
    notes = regular(pkg, "Notifications.kt")
    text = notes.read_text()
    notes.write_text(text[:text.index("\n    private var handledRcsNotification = false")]
                     + text[text.index("}\n\nfun Notification.Builder.setContentTitle"):])
    change(pkg, "BinderGms2Gca.kt",
           ("""        requireRole(ctx, PACKAGE_GMS_CORE)
        Notifications.handleRcsNotification(isTs43Verification)""",
            """        requireRole(ctx, PACKAGE_GMS_CORE)
        throw SecurityException("RCS configuration is unavailable")"""))
    check(len(files(pkg)) == 19, "unexpected retained source set")


def validate(frozen, stock, original, work):
    from linked import verify
    verify(frozen, stock, work, DEX)
