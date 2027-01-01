"""Replay pinned contact and SystemUI branches on the offline Android 16 host."""
from hashlib import sha256
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host


def source(path, digest):
    data = path.read_bytes()
    host.require(sha256(data).hexdigest() == digest, "review " + path.name)
    return data.decode()


def stage(dst):
    app = frozen / "packages/apps/Contacts/src/com/android/contacts"
    base = frozen / "frameworks/base"
    ui = base / "packages/SystemUI/src/com/android/systemui/clipboardoverlay"
    quick = source(app / "quickcontact/QuickContactActivity.java",
                   "132d87810b7d40c13195967a89bfb13667953784e3b9015d818d1850bef4f139")
    constants = source(app / "ContactsUtils.java",
                       "7045aa04de479b4f8944c72669b08f56e8f17914cb36019a5677e620fab4b095")
    copy = source(app / "ClipboardUtils.java",
                  "51ac5cfdff0f3c11af59cb1fee54b0868540a2374135dcce36356e7cbca8fde8")
    call = source(app / "CallUtil.java",
                  "6230cf862d4ba6d35441ea8e042f9c34b3895bcb07495efa31a1e357831f5c3f")
    share = source(ui / "DefaultIntentCreator.java",
                   "3e83f1c3939db7872331172dc30d38ffd09310ffd108ded0a41705c6243a40d8")
    kotlin = source(ui / "ActionIntentCreator.kt",
                    "1f4458b82f15fedbac18ba0a455cc9bcb91316066b17cd60e10a4a8d1d3e1a19")
    grants = source(base / "services/core/java/com/android/server/uri/UriGrantsManagerService.java",
                    "8a19c73006dd0c2529d13d3ae7f2cbac9de60d5b42a168784c667c1b05b2d06a")
    menu = quick[quick.index("public void onCreateContextMenu("):]
    host.require(menu.index("ContextMenuIds.COPY_TEXT") < menu.index("if (!isContactEditable())"),
                 "review copy availability")
    host.require("putExtra(Intent.EXTRA_TEXT, clipData.getItemAt(0).coerceToText(context).toString())"
                 in kotlin and 'setType("text/plain")' in kotlin, "Kotlin payload drift")
    sms = quick.index("Uri.fromParts(ContactsUtils.SCHEME_SMSTO, phone.getNumber(), null)")
    start = grants.index("private boolean isContentUriWithAccessModeFlags(")
    method = share.index("public Intent getShareIntent(")
    parts = {
        "SCHEME": next(line for line in constants.splitlines() if "String SCHEME_SMSTO =" in line),
        "COPY": next(line for line in copy.splitlines() if "ClipData.newPlainText" in line),
        "SHARE": share[method:share.index("if (clipboardOverlayMultiuser())", method)],
        "SMS": quick[quick.rindex("new Intent(", 0, sms):quick.index(";", sms) + 1],
        "TEL": next(line for line in call.splitlines() if "return Uri.fromParts(PhoneAccount.SCHEME_TEL" in line),
        "CALL": next(line for line in call.splitlines() if "return new Intent(Intent.ACTION_CALL, uri);" in line),
        "FILTER": grants[start:grants.index("\n    }", start) + 6],
    }
    java = (HERE / "BoundaryTest.java.in").read_text()
    for name, value in parts.items():
        java = java.replace("@" + name + "@", value)
    (dst / "BoundaryTest.java").write_text(java)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_DEPS SCRATCH")
    frozen, deps, scratch = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    host.run(frozen, deps, host.private(scratch), stage, "trial.BoundaryTest")
