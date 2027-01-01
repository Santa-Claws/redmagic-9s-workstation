"""Keep the inactive Play and scopes experiment internal to the Android framework."""
from hashlib import sha256
from pathlib import Path
import os
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preview
import reviewed
from trim import check, digest

BASE = "frameworks/base/core/"
JAVA = BASE + "java/android/"
MODULES = "packages/modules/"
DENIED = ("Bluetooth/", "ConfigInfrastructure/", "Connectivity/", "Nfc/", "StatsD/", "Permission/")
EXISTING = {
    JAVA + "content/pm/ApplicationInfo.java": b"public @NonNull AppInfoExt ext()",
    JAVA + "content/pm/PackageManager.java": b"public void sendBootCompletedBroadcastToPackage(",
}
RESTORED = "f0066dcfb6b2f35f7f8e8f456f52aa118576cb8f0533996bf0a6bd95749c9b8e"
BEFORE = "b5eb1ca28f24c5757e8db732406272f2fe089f1b2108d6ea32c8ce4969b9bbae"
AFTER = "707bace429eec42e0dfede1a280bcc91b717a8bdc66e31dd96c21b65dd9d4a70"


def once(data, old, new):
    check(data.count(old) == 1, "Unexpected annotation or constructor")
    return data.replace(old, new)


def manager(data):
    # Preserve the original reflection descriptor. The private implementation also
    # calls the protected Context overload from its subclass.
    head = b"protected ApplicationPackageManager(Context context, IPackageManager pm) {\n"
    data = once(data, head,
                b"protected ApplicationPackageManager(ContextImpl context, IPackageManager pm) {\n"
                b"        this((Context) context, pm);\n    }\n\n    " + head)
    for method in (b"public PackageInfo findPackage(", b"public boolean updateListOfBusyPackages("):
        data = once(data, b"    @UnsupportedAppUsage\n    " + method, b"    " + method)
    return data


def transform(source, before):
    check(digest(before) == BEFORE, "Unknown API boundary input")
    files = before.copy()
    revert = {name for name in files if name.startswith(tuple(MODULES + p for p in DENIED))}
    check(len(revert) == 17, "Module patch set changed")
    revert.update(BASE + "api/" + label + "-current.txt" for label in ("system", "module-lib"))
    revert.add(JAVA + "content/Context.java")
    pristine = {}
    for name in sorted(revert):
        del files[name]
        stock = source / name
        check(stock.resolve() == stock, "Unexpected symlink in reverted module")
        if os.path.lexists(stock):
            check(stock.is_file(), "Unexpected pristine module")
            pristine[name] = stock.read_bytes()
    check(len(pristine) == 17 and digest(pristine) == RESTORED, "Unexpected restored modules or API")
    new = 0
    for name, data in list(files.items()):
        if name.startswith(JAVA) and name.endswith(".java") and not (source / name).exists():
            if b"@SystemApi" in data:
                check(b"@hide" in data and data.count(b"@SystemApi") == 1, name)
                data, count = re.subn(rb"(?m)^@SystemApi(?:\(client = SystemApi.Client.MODULE_LIBRARIES\))?\n",
                                      b"", data)
                check(count == 1, "unexpected api visibility " + name)
                files[name] = data.replace(b"import android.annotation.SystemApi;\n", b"")
                new += 1
    check(new == 26, "unexpected class count " + str(new))
    for name, head in EXISTING.items():
        files[name] = once(files[name], b"    @SystemApi\n    " + head, b"    " + head)
    key = JAVA + "os/BaseBundle.java"
    check(files[key].count(b"@SystemApi") == 2, "unexpected bundle annotation")
    files[key] = files[key].replace(b"    @SystemApi\n", b"").replace(
        b"import android.annotation.SystemApi;\n", b"")
    key = JAVA + "app/ApplicationPackageManager.java"
    files[key] = manager(files[key])
    return files


def verify(source, original):
    files, manifest = preview.inventory(source, transform(source, preview.tree_entries(original / "tree")))
    actual = sha256(manifest).hexdigest()
    check(actual == AFTER, f"Unexpected internal overlay {actual} ({len(files)} files)")
    return files, manifest


def write(dest, files, manifest):
    dest.mkdir(mode=0o700)
    reviewed.write_new(files, dest / "tree")
    with (dest / "inventory.json").open("xb") as out:
        out.write(manifest)
    return dest / "tree"


def materialize(source, original, dest):
    return write(dest, *verify(source, original))
